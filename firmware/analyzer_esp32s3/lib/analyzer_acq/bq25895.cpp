#include "bq25895.h"

#include <stdio.h>

namespace bq {

namespace {

// Tensão de circuito aberto (mV) e carga (%), Li-ion NMC a 25 °C.
const struct {
  float mv, pct;
} kOcv[] = {{3000, 0},  {3300, 2},  {3450, 5},  {3600, 10}, {3670, 20}, {3710, 30}, {3750, 40},
            {3790, 50}, {3850, 60}, {3920, 70}, {4000, 80}, {4100, 90}, {4200, 100}};

uint8_t ichgCode(uint16_t ma) {
  const unsigned code = ma / 64u;  // arredonda para baixo: nunca acima do pedido
  return (uint8_t)(code > 0x7F ? 0x7F : code);
}

uint8_t iinlimCode(uint16_t ma) {
  if (ma < 100) ma = 100;
  const unsigned code = (ma - 100u) / 50u;
  return (uint8_t)(code > 0x3F ? 0x3F : code);
}

}  // namespace

uint16_t typecSourceMa(uint16_t cc1Mv, uint16_t cc2Mv) {
  // Faixas sobre o Rd (USB Type-C 2.x): padrão 0,25–0,61 V, 1,5 A 0,70–1,16 V, 3 A 1,31–2,04 V.
  const uint16_t mv = cc1Mv > cc2Mv ? cc1Mv : cc2Mv;
  if (mv < 200) return 0;
  if (mv < 660) return 500;
  if (mv < 1230) return 1500;
  return 3000;
}

bool Bq25895::readRegs(uint8_t first, uint8_t *out, uint8_t n) {
  return bus_.write(kAddr, &first, 1) && bus_.read(kAddr, out, n);
}

bool Bq25895::writeReg(uint8_t reg, uint8_t v) {
  const uint8_t b[] = {reg, v};
  return bus_.write(kAddr, b, sizeof b);
}

bool Bq25895::update(uint8_t reg, uint8_t mask, uint8_t bits) {
  uint8_t v;
  if (!readRegs(reg, &v, 1)) return false;
  v = (uint8_t)((v & ~mask) | (bits & mask));
  return writeReg(reg, v);
}

bool Bq25895::identify(uint8_t &revision) {
  uint8_t v;
  if (!readRegs(kRegPart, &v, 1)) return false;
  revision = v & 0x03;
  return ((v >> 3) & 0x07) == kPartNumber;
}

bool Bq25895::configure(const Setup &s) {
  return update(kRegIchg, 0x7F, ichgCode(s.ichgMa)) && update(kRegCtrl2, kConvRate | kAutoDetect, kConvRate) &&
         update(kRegTimer, kWatchdogMask, kWatchdog40s);
}

bool Bq25895::configured(const Setup &s, bool &same) {
  uint8_t ctrl2, ichg;
  if (!readRegs(kRegCtrl2, &ctrl2, 1) || !readRegs(kRegIchg, &ichg, 1)) return false;
  same = (ichg & 0x7F) == ichgCode(s.ichgMa) && (ctrl2 & (kConvRate | kAutoDetect)) == kConvRate;
  return true;
}

bool Bq25895::kick() { return update(kRegCtrl3, kWdRst, kWdRst); }

bool Bq25895::clearFaults() {
  uint8_t v;
  return readRegs(kRegFault, &v, 1);
}

bool Bq25895::inputLimit(uint16_t &ma) {
  uint8_t v;
  if (!readRegs(kRegInput, &v, 1)) return false;
  ma = (uint16_t)(100 + 50 * (v & 0x3F));
  return true;
}

bool Bq25895::setInputLimit(uint16_t ma) { return update(kRegInput, 0x3F, iinlimCode(ma)); }

bool Bq25895::setShip(bool off) {
  return off ? update(kRegCtrl9, kBatfetDis | kBatfetDly, kBatfetDis | kBatfetDly) : update(kRegCtrl9, kBatfetDis, 0);
}

bool Bq25895::read(Reading &r) {
  uint8_t st[10];  // REG0B..REG14
  if (!readRegs(kRegStatus, st, sizeof st)) return false;
  const bool vbus = st[6] & 0x80;  // VBUS_GD
  r.input = vbus ? Input::Usb : Input::None;
  r.powerGood = st[0] & 0x04;
  static const uint8_t kCharge[] = {0, 2, 3, 7};  // CHRG_STAT: sem carga, pré, rápida, terminada
  r.charge = kCharge[(st[0] >> 3) & 0x03];
  r.watchdogExpired = st[1] & 0x80;
  r.fault = st[1] & 0x78;
  const uint8_t tsCode = st[5] & 0x7F;
  r.tsPct = 21.0f + 0.465f * tsCode;
  if (!vbus) {
    r.ts = Ts::Normal;  // sem fonte o chip não mede o NTC
  } else if (tsCode >= kTsOpenCode) {
    r.ts = Ts::Open;
  } else {
    switch (st[1] & 0x07) {  // NTC_FAULT: 2 morno, 3 fresco, 5 frio, 6 quente
      case 2: r.ts = Ts::Warm; break;
      case 3: r.ts = Ts::Cool; break;
      case 5: r.ts = Ts::Cold; break;
      case 6: r.ts = Ts::Hot; break;
      default: r.ts = Ts::Normal; break;
    }
  }
  r.battery = !vbus || r.ts != Ts::Open;  // sem fonte e respondendo: a bateria alimenta o aparelho
  r.thermal = st[3] & 0x80;
  r.vbatMv = (uint16_t)(2304 + 20 * (st[3] & 0x7F));
  r.vsysMv = (uint16_t)(2304 + 20 * (st[4] & 0x7F));
  r.vbusMv = vbus ? (uint16_t)(2600 + 100 * (st[6] & 0x7F)) : 0;
  r.ichgMa = (uint16_t)(50 * (st[7] & 0x7F));
  r.inputLimited = st[8] & 0xC0;  // VDPM_STAT, IDPM_STAT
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

uint16_t Charger::targetLimit() const {
  const uint16_t src = sourceMa_ ? sourceMa_ : kNoCcMa;
  return src < setup_.iinlimMaxMa ? src : setup_.iinlimMaxMa;
}

void Charger::service(uint32_t nowMs) {
  if (!present_) {
    if (tried_ && nowMs - lastTry_ < kRetryMs) return;
    tried_ = true;
    lastTry_ = nowMs;
    uint8_t rev;
    if (!chip_.identify(rev) || !chip_.configure(setup_)) return;
    chip_.clearFaults();  // o WATCHDOG_FAULT de antes da partida não conta como reinício
    present_ = true;
    gauge_.reset();
    lastStep_ = nowMs - kStepMs;  // lê já
  }
  if (nowMs - lastStep_ < (wake_ ? kWakeMinMs : kStepMs)) return;
  wake_ = false;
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
  if (r.input == Input::Usb) {
    const uint16_t target = targetLimit();
    uint16_t limit;
    if (chip_.inputLimit(limit) && limit != target) chip_.setInputLimit(target);
    r.inputLimitMa = target;
  }
  // O REG0C zera na leitura: a falha fica na linha de estado por kFaultHoldMs.
  if (r.fault) {
    faultHeld_ = r.fault;
    faultAt_ = nowMs;
  }
  r.fault = faultHeld_ && nowMs - faultAt_ < kFaultHoldMs ? faultHeld_ : 0;
  reading_ = r;
  // Desligamento pendente: a fonte plugada religa o BATFET (e o aparelho fica ligado);
  // se passou do atraso e ainda há energia, o pack não desligou. Nos dois casos o bit
  // volta a 0, senão o aparelho apagaria ao tirar a fonte depois.
  if (shipPending_ && (r.input == Input::Usb || nowMs - shipAt_ >= kShipGiveUpMs)) {
    shipCancel_ = r.input == Input::Usb ? ShipCancel::Input : ShipCancel::Timeout;
    if (chip_.setShip(false)) shipPending_ = false;
  }
  if (r.battery) {
    // Sem fonte, a descarga é estimada pela potência típica; com fonte, vale a carga medida
    // (com a fonte no limite e a bateria ajudando, a queda fica sem correção).
    const float vbat = r.vbatMv > 3000 ? (float)r.vbatMv : 3000.0f;
    const float ibat = r.input == Input::None ? -(float)setup_.loadMw * 1000.0f / vbat : (float)r.ichgMa;
    pct_ = gauge_.feed(r.vbatMv, ibat, dtS, r.charge == 7);
  } else {
    gauge_.reset();
    pct_ = -1;
  }
}

Ship Charger::ship(uint32_t nowMs) {
  if (!present_) return Ship::NoChip;
  Reading r;
  if (!chip_.read(r)) return Ship::Failed;
  if (r.input == Input::Usb) return Ship::OnInput;
  if (!chip_.setShip(true)) return Ship::Failed;
  shipPending_ = true;
  shipCancel_ = ShipCancel::None;
  shipAt_ = nowMs;
  return Ship::Ok;
}

bool Charger::cancelShip() {
  if (!shipPending_) return true;
  if (!chip_.setShip(false)) return false;
  shipPending_ = false;
  return true;
}

uint32_t Charger::shipLeftMs(uint32_t nowMs) const {
  if (!shipPending_) return 0;
  const uint32_t gone = nowMs - shipAt_;
  return gone < kShipDelayMs ? kShipDelayMs - gone : 0;
}

ShipCancel Charger::takeShipCancel() {
  const ShipCancel c = shipCancel_;
  shipCancel_ = ShipCancel::None;
  return c;
}

size_t Charger::statusFields(char *out, size_t size) const {
  if (!size) return 0;
  if (!present_) {
    const int n = snprintf(out, size, ",\"chg\":0");
    return n > 0 && (size_t)n < size ? (size_t)n : 0;
  }
  const Reading &r = reading_;
  char pct[24] = "", ma[24] = "";
  if (r.battery) snprintf(pct, sizeof pct, ",\"bat_pct\":%.1f", (double)pct_);
  if (r.input == Input::Usb) snprintf(ma, sizeof ma, ",\"bat_ma\":%u", (unsigned)r.ichgMa);
  const int n = snprintf(out, size,
                         ",\"chg\":1,\"bat\":%d,\"bat_mv\":%u%s%s,\"bat_in\":%u,\"bat_chg\":%u,\"bat_ts\":%u,"
                         "\"bat_fault\":%u,\"sys_mv\":%u,\"vbus_mv\":%u,\"in_ma\":%u,\"in_src_ma\":%u,"
                         "\"in_dpm\":%d,\"chg_hot\":%d,\"chg_restore\":%lu%s",
                         r.battery ? 1 : 0, (unsigned)r.vbatMv, ma, pct, (unsigned)r.input, (unsigned)r.charge,
                         (unsigned)r.ts, (unsigned)r.fault, (unsigned)r.vsysMv, (unsigned)r.vbusMv,
                         (unsigned)r.inputLimitMa, (unsigned)sourceMa_, r.inputLimited ? 1 : 0,
                         r.thermal ? 1 : 0, (unsigned long)restores_, shipPending_ ? ",\"chg_ship\":1" : "");
  if (n <= 0 || (size_t)n >= size) {
    out[0] = 0;
    return 0;
  }
  return (size_t)n;
}

}  // namespace bq
