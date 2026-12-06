#include "rtc_ds3231.h"

namespace rtc {

namespace {

// Registradores do DS3231.
constexpr uint8_t kRegSeconds = 0x00, kRegControl = 0x0E, kRegStatus = 0x0F, kRegTempMsb = 0x11;
constexpr uint8_t kOsf = 0x80;        // STATUS: o oscilador parou desde a última gravação
constexpr uint8_t kCentury = 0x80;    // MONTH: século (ano ≥ 2100)
constexpr uint8_t kHour12 = 0x40;     // HOURS: modo de 12 h (o firmware sempre grava 24 h)
constexpr uint8_t kControl = 0x04;    // INTCN = 1, sem alarmes, EOSC = 0 (oscila na bateria)

uint8_t toBcd(int v) { return (uint8_t)(((v / 10) << 4) | (v % 10)); }
int fromBcd(uint8_t b) { return (b >> 4) * 10 + (b & 0x0F); }
bool bcdOk(uint8_t b) { return (b & 0x0F) <= 9 && (b >> 4) <= 9; }

// Dias desde 1970-01-01 (H. Hinnant, "days_from_civil").
int64_t daysFromCivil(int y, int m, int d) {
  y -= m <= 2;
  const int64_t era = (y >= 0 ? y : y - 399) / 400;
  const unsigned yoe = (unsigned)(y - era * 400);
  const unsigned doy = (153 * (m + (m > 2 ? -3 : 9)) + 2) / 5 + d - 1;
  const unsigned doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
  return era * 146097 + (int64_t)doe - 719468;
}

int daysInMonth(int y, int m) {
  static const int days[] = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};
  const bool leap = (y % 4 == 0 && y % 100 != 0) || y % 400 == 0;
  return m == 2 && leap ? 29 : days[m - 1];
}

}  // namespace

int64_t toUnix(const Fields &f) {
  return daysFromCivil(f.year, f.month, f.day) * 86400 + f.hour * 3600 + f.minute * 60 + f.second;
}

Fields fromUnix(int64_t s) {
  int64_t z = (s >= 0 ? s : s - 86399) / 86400;
  const int64_t secs = s - z * 86400;
  z += 719468;
  const int64_t era = (z >= 0 ? z : z - 146096) / 146097;
  const unsigned doe = (unsigned)(z - era * 146097);
  const unsigned yoe = (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365;
  const unsigned doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
  const unsigned mp = (5 * doy + 2) / 153;
  Fields f;
  f.day = (int)(doy - (153 * mp + 2) / 5 + 1);
  f.month = (int)(mp < 10 ? mp + 3 : mp - 9);
  f.year = (int)(yoe + era * 400 + (f.month <= 2));
  f.hour = (int)(secs / 3600);
  f.minute = (int)(secs % 3600 / 60);
  f.second = (int)(secs % 60);
  return f;
}

bool Ds3231::readRegs(uint8_t first, uint8_t *out, uint8_t n) {
  return bus_.write(kDs3231, &first, 1) && bus_.read(kDs3231, out, n);
}

bool Ds3231::writeReg(uint8_t reg, uint8_t value) {
  const uint8_t b[] = {reg, value};
  return bus_.write(kDs3231, b, sizeof b);
}

bool Ds3231::begin() {
  uint8_t st;
  if (!readRegs(kRegStatus, &st, 1)) return false;
  // STATUS: mantém OSF, desliga a saída de 32 kHz e limpa as marcas de alarme.
  return writeReg(kRegControl, kControl) && writeReg(kRegStatus, (uint8_t)(st & kOsf));
}

bool Ds3231::read(int64_t &unixS, bool &valid) {
  uint8_t r[7], st;
  if (!readRegs(kRegSeconds, r, sizeof r) || !readRegs(kRegStatus, &st, 1)) return false;
  valid = !(st & kOsf) && !(r[2] & kHour12);
  for (int k = 0; k < 7; ++k)
    if (!bcdOk((uint8_t)(r[k] & (k == 5 ? 0x1F : 0x7F)))) valid = false;
  Fields f;
  f.second = fromBcd(r[0] & 0x7F);
  f.minute = fromBcd(r[1] & 0x7F);
  f.hour = fromBcd(r[2] & 0x3F);
  f.day = fromBcd(r[4] & 0x3F);
  f.month = fromBcd(r[5] & 0x1F);
  f.year = 2000 + fromBcd(r[6]) + (r[5] & kCentury ? 100 : 0);
  if (f.second > 59 || f.minute > 59 || f.hour > 23 || f.month < 1 || f.month > 12 || f.day < 1 ||
      f.day > daysInMonth(f.year, f.month))
    valid = false;
  unixS = valid ? toUnix(f) : 0;
  return true;
}

bool Ds3231::seconds(uint8_t &reg) { return readRegs(kRegSeconds, &reg, 1); }

bool Ds3231::write(int64_t unixS) {
  const Fields f = fromUnix(unixS);
  if (f.year < 2000 || f.year > 2199) return false;
  const int64_t days = daysFromCivil(f.year, f.month, f.day);
  const int weekday = (int)(((days % 7) + 7 + 3) % 7) + 1;  // 1 = segunda (1970-01-01 foi quinta)
  const uint8_t b[] = {kRegSeconds,
                       toBcd(f.second),
                       toBcd(f.minute),
                       toBcd(f.hour),  // 24 h
                       (uint8_t)weekday,
                       toBcd(f.day),
                       (uint8_t)(toBcd(f.month) | (f.year >= 2100 ? kCentury : 0)),
                       toBcd(f.year % 100)};
  uint8_t st;
  return bus_.write(kDs3231, b, sizeof b) && readRegs(kRegStatus, &st, 1) &&
         writeReg(kRegStatus, (uint8_t)(st & ~kOsf & ~0x08));  // limpa OSF; 32 kHz desligado
}

bool Ds3231::temperature(float &celsius) {
  uint8_t t[2];
  if (!readRegs(kRegTempMsb, t, 2)) return false;
  celsius = (float)(int8_t)t[0] + (t[1] >> 6) * 0.25f;
  return true;
}

void TickCatcher::start(uint32_t nowMs) {
  active_ = true;
  have_ = false;
  startMs_ = nowMs;
}

bool TickCatcher::feed(uint32_t nowMs, uint8_t secondsReg) {
  if (!active_) return false;
  const bool tick = have_ && secondsReg != last_;
  last_ = secondsReg;
  have_ = true;
  if (!tick) return false;
  tickMs_ = nowMs;
  active_ = false;
  return true;
}

}  // namespace rtc
