#include "bq25798.h"

#include <stdio.h>

namespace bq {

namespace {

uint16_t be16(const uint8_t *p) { return (uint16_t)((p[0] << 8) | p[1]); }

// Tensão de circuito aberto (mV) e carga (%), Li-ion NMC a 25 °C.
const struct {
  float mv, pct;
} kOcv[] = {{3000, 0},  {3300, 2},  {3450, 5},  {3600, 10}, {3670, 20}, {3710, 30}, {3750, 40},
            {3790, 50}, {3850, 60}, {3920, 70}, {4000, 80}, {4100, 90}, {4200, 100}};

}  // namespace

bool Bq25798::readRegs(uint8_t first, uint8_t *out, uint8_t n) {
  return bus_.write(kAddr, &first, 1) && bus_.read(kAddr, out, n);
}

bool Bq25798::writeRegs(uint8_t first, const uint8_t *data, uint8_t n) {
  uint8_t b[4] = {first};
  if (n > 3) return false;
  for (uint8_t i = 0; i < n; ++i) b[1 + i] = data[i];
  return bus_.write(kAddr, b, (size_t)n + 1);
}

bool Bq25798::write16(uint8_t reg, uint16_t v) {
  const uint8_t b[] = {(uint8_t)(v >> 8), (uint8_t)v};
  return writeRegs(reg, b, 2);
}

bool Bq25798::update(uint8_t reg, uint8_t mask, uint8_t bits) {
  uint8_t v;
  if (!readRegs(reg, &v, 1)) return false;
  v = (uint8_t)((v & ~mask) | (bits & mask));
  return writeRegs(reg, &v, 1);
}

bool Bq25798::identify(uint8_t &revision) {
  uint8_t v;
  if (!readRegs(kRegPartInfo, &v, 1)) return false;
  revision = v & 0x07;
  return ((v >> 3) & 0x07) == kPartNumber;
}

bool Bq25798::configure(const Setup &s) {
  return write16(kRegIchg, (uint16_t)(s.ichgMa / 10)) && update(kRegCtrl1, 0x07, kWatchdog40s) &&
         update(kRegCtrl5, kEnIbat, kEnIbat) && update(kRegAdcCtrl, 0xFF, kAdcOn);
}

bool Bq25798::configured(const Setup &s, bool &same) {
  uint8_t ichg[2], ctrl5, adc;
  if (!readRegs(kRegIchg, ichg, 2) || !readRegs(kRegCtrl5, &ctrl5, 1) || !readRegs(kRegAdcCtrl, &adc, 1))
    return false;
  same = (be16(ichg) & 0x01FF) == s.ichgMa / 10 && (ctrl5 & kEnIbat) && (adc & kAdcOn);
  return true;
}

bool Bq25798::kick() { return update(kRegCtrl1, kWdRst, kWdRst); }

bool Bq25798::inputLimit(uint16_t &ma) {
  uint8_t b[2];
  if (!readRegs(kRegIindpm, b, 2)) return false;
  ma = (uint16_t)((be16(b) & 0x01FF) * 10);
  return true;
}

bool Bq25798::setInputLimit(uint16_t ma) { return write16(kRegIindpm, (uint16_t)(ma / 10)); }

bool Bq25798::read(Reading &r) {
  uint8_t st[7], adc[18];
  if (!readRegs(kRegStat0, st, sizeof st) || !readRegs(kRegIbusAdc, adc, sizeof adc)) return false;
  // STATUS0: AC2 (bit 2, USB-C), AC1 (bit 1, jack: porta 1, prioritária), PG (bit 3), WD (bit 5).
  r.input = (st[0] & 0x02) ? Input::Jack : (st[0] & 0x04) ? Input::Usb : Input::None;
  r.bothInputs = (st[0] & 0x06) == 0x06;
  r.powerGood = st[0] & 0x08;
  r.watchdogExpired = st[0] & 0x20;
  r.charge = (uint8_t)(st[1] >> 5);
  r.battery = st[2] & 0x01;
  // STATUS4: TS_COLD (3), TS_COOL (2), TS_WARM (1), TS_HOT (0).
  r.ts = (st[4] & 0x08) ? Ts::Cold : (st[4] & 0x01) ? Ts::Hot : (st[4] & 0x04) ? Ts::Cool
       : (st[4] & 0x02) ? Ts::Warm : Ts::Normal;
  r.fault = (uint16_t)((st[5] << 8) | st[6]);
  r.ibusMa = (int16_t)be16(adc + 0);
  r.ibatMa = (int16_t)be16(adc + 2);
  r.vbusMv = be16(adc + 4);
  r.vbatMv = be16(adc + 10);
  r.vsysMv = be16(adc + 12);
  r.dieC = (int16_t)be16(adc + 16) * 0.5f;
  return true;
}

float socFromOcv(float mv) {
  const size_t n = sizeof kOcv / sizeof kOcv[0];
  if (mv <= kOcv[0].mv) return 0;
  if (mv >= kOcv[n - 1].mv) return 100;
  size_t k = 1;
  while (mv > kOcv[k].mv) ++k;
  const float t = (mv - kOcv[k - 1].mv) / (kOcv[k].mv - kOcv[k - 1].mv);
  return kOcv[k - 1].pct + t * (kOcv[k].pct - kOcv[k - 1].pct);
}

float Gauge::feed(float vbatMv, float ibatMa, float dtS, bool full) {
  // IBAT em mA × Ω = mV: carregando, VBAT fica acima da tensão de circuito aberto.
  const float target = full ? 100.0f : socFromOcv(vbatMv - ibatMa * kPackOhm);
  if (!have_) {
    pct_ = target;
    have_ = true;
  } else {
    pct_ += dtS / (kGaugeTauS + dtS) * (target - pct_);
  }
  return pct_;
}

void Charger::service(uint32_t nowMs) {
  if (!present_) {
    if (tried_ && nowMs - lastTry_ < kRetryMs) return;
    tried_ = true;
    lastTry_ = nowMs;
    uint8_t rev;
    if (!chip_.identify(rev) || !chip_.configure(setup_)) return;
    present_ = true;
    gauge_.reset();
    lastStep_ = nowMs - kStepMs;  // lê já
  }
  if (nowMs - lastStep_ < kStepMs) return;
  const float dtS = (nowMs - lastStep_) / 1000.0f;
  lastStep_ = nowMs;
  Reading r;
  bool same = true;
  if (!chip_.kick() || !chip_.read(r) || !chip_.configured(setup_, same)) {
    present_ = false;  // tenta de novo em kRetryMs
    lastTry_ = nowMs;
    pct_ = -1;
    return;
  }
  if (!same || r.watchdogExpired) {  // voltou aos padrões: o watchdog do chip expirou ou ele reiniciou
    if (!chip_.configure(setup_)) {  // não reprogramou: chg 0 (o app avisa) e nova tentativa em kRetryMs
      present_ = false;
      lastTry_ = nowMs;
      pct_ = -1;
      return;
    }
    ++restores_;
  }
  // Com as duas entradas presentes, AC1/AC2 não dizem qual o chip escolheu (ele troca de
  // caminho numa falha): vale o menor limite, que serve às duas.
  const uint16_t target = r.bothInputs ? (setup_.iindpmJackMa < setup_.iindpmUsbMa ? setup_.iindpmJackMa
                                                                                    : setup_.iindpmUsbMa)
                        : r.input == Input::Jack ? setup_.iindpmJackMa
                        : r.input == Input::Usb  ? setup_.iindpmUsbMa
                                                 : 0;
  uint16_t limit;
  if (target && chip_.inputLimit(limit) && limit != target) chip_.setInputLimit(target);
  reading_ = r;
  if (r.battery) {
    pct_ = gauge_.feed(r.vbatMv, r.ibatMa, dtS, r.charge == 7);
  } else {
    gauge_.reset();
    pct_ = -1;
  }
}

size_t Charger::statusFields(char *out, size_t size) const {
  if (!size) return 0;
  if (!present_) {
    const int n = snprintf(out, size, ",\"chg\":0");
    return n > 0 && (size_t)n < size ? (size_t)n : 0;
  }
  const Reading &r = reading_;
  char pct[24] = "";
  if (r.battery) snprintf(pct, sizeof pct, ",\"bat_pct\":%.1f", (double)pct_);
  const int n = snprintf(out, size,
                         ",\"chg\":1,\"bat\":%d,\"bat_mv\":%u,\"bat_ma\":%d%s,\"bat_in\":%u,\"bat_chg\":%u,"
                         "\"bat_ts\":%u,\"bat_fault\":%u,\"sys_mv\":%u,\"vbus_mv\":%u,\"chg_temp\":%.1f,"
                         "\"chg_restore\":%lu",
                         r.battery ? 1 : 0, (unsigned)r.vbatMv, (int)r.ibatMa, pct, (unsigned)r.input,
                         (unsigned)r.charge, (unsigned)r.ts, (unsigned)r.fault, (unsigned)r.vsysMv,
                         (unsigned)r.vbusMv, (double)r.dieC, (unsigned long)restores_);
  if (n <= 0 || (size_t)n >= size) {
    out[0] = 0;
    return 0;
  }
  return (size_t)n;
}

}  // namespace bq
