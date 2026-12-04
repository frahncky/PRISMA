#include "analyzer_cal.h"

#include <math.h>
#include <string.h>

#include <cmath>

namespace cal {

namespace {
bool validGain(uint8_t g) { return g && g <= 128 && (g & (g - 1)) == 0; }
}  // namespace

Settings defaults(float fNominal, float uDin, uint8_t wiring, float vScale, float iScale, float iDelayUs,
                  uint8_t pgaV, uint8_t pgaI) {
  Settings s;
  memset(static_cast<void *>(&s), 0, sizeof s);  // padding zerado: o CRC não muda com a cópia
  s.version = kVersion;
  s.wiring = wiring;
  s.fNominal = fNominal;
  s.uDin = uDin;
  for (unsigned c = 0; c < pq::kCh; ++c) {
    const bool v = c < pq::I1;
    s.ch[c].scale = v ? vScale : iScale;
    s.ch[c].offset = 0;
    s.ch[c].delayUs = v ? 0 : iDelayUs;
    s.pga[c] = s.calPga[c] = v ? pgaV : pgaI;
  }
  return s;
}

const char *check(const Settings &s) {
  if (s.fNominal != 50 && s.fNominal != 60) return "f_nominal deve ser 50 ou 60";
  if (!(s.uDin >= 1 && s.uDin <= 1000)) return "udin fora de 1..1000 V";
  if (s.wiring != 1 && s.wiring != 3 && s.wiring != 4) return "wiring deve ser 1p, 3w ou 4w";
  for (unsigned c = 0; c < pq::kCh; ++c) {
    const pq::ChannelCal &k = s.ch[c];
    if (!std::isfinite(k.scale) || !(k.scale >= 1e-3f && k.scale <= 1e6f)) return "scale fora de 0.001..1e6";
    if (!std::isfinite(k.offset) || fabsf(k.offset) > 0.12f) return "offset fora de +-0.12 V";
    if (!std::isfinite(k.delayUs) || fabsf(k.delayUs) > 2000) return "delay_us fora de +-2000";
    if (!validGain(s.pga[c]) || !validGain(s.calPga[c])) return "pga deve ser 1, 2, 4 ... 128";
  }
  bool ended = false;
  for (size_t i = 0; i < kIdLen; ++i) {
    const char ch = s.id[i];
    if (!ch) {
      ended = true;
      break;
    }
    if (ch < 0x20 || ch > 0x7E || ch == '"' || ch == 0x5C) return "id com caractere invalido";
  }
  return ended ? nullptr : "id longo demais";
}

uint32_t crc32(const void *data, size_t len) {
  const uint8_t *p = static_cast<const uint8_t *>(data);
  uint32_t crc = 0xFFFFFFFFu;
  while (len--) {
    crc ^= *p++;
    for (int k = 0; k < 8; ++k) crc = (crc >> 1) ^ (0xEDB88320u & (0u - (crc & 1u)));
  }
  return ~crc;
}

void seal(Settings &s) {
  s.version = kVersion;
  s.crc = crc32(&s, offsetof(Settings, crc));
}

bool intact(const Settings &s) {
  return s.version == kVersion && s.crc == crc32(&s, offsetof(Settings, crc)) && check(s) == nullptr;
}

bool rogowski(const Settings &s, unsigned ch) { return ch >= pq::I1 && ch < pq::kCh && (s.sensor >> (ch - pq::I1)) & 1; }

bool calRogowski(const Settings &s, unsigned ch) {
  return ch >= pq::I1 && ch < pq::kCh && (s.sensor >> (ch - pq::I1 + 4)) & 1;
}

void setRogowski(Settings &s, unsigned ch, bool on) {
  if (ch < pq::I1 || ch >= pq::kCh) return;
  const uint8_t bit = (uint8_t)(1u << (ch - pq::I1));
  s.sensor = on ? (uint8_t)(s.sensor | bit) : (uint8_t)(s.sensor & ~bit);
}

bool sensorsMatch(const Settings &s) { return (s.sensor & 0x0F) == (s.sensor >> 4); }

bool gainsMatch(const Settings &s) {
  for (unsigned c = 0; c < pq::kCh; ++c)
    if (s.pga[c] != s.calPga[c]) return false;
  return true;
}

float rangeRms(const Settings &s, unsigned ch) {
  return 1.2f / (float)s.pga[ch] / 1.41421356f * s.ch[ch].scale;
}

void setId(Settings &s, const char *id) {
  memset(s.id, 0, sizeof s.id);
  for (size_t i = 0; id && id[i] && i + 1 < kIdLen; ++i) s.id[i] = id[i];
}

pq::Wiring wiringOf(uint8_t wiring) {
  return wiring == 1 ? pq::Wiring::OnePhase : wiring == 3 ? pq::Wiring::ThreePhase3W : pq::Wiring::ThreePhase4W;
}

void apply(const Settings &s, pq::Config &cfg) {
  cfg.fNominal = s.fNominal;
  cfg.uDin = s.uDin;
  cfg.wiring = wiringOf(s.wiring);
  memcpy(cfg.cal, s.ch, sizeof cfg.cal);
  cfg.integrate = (uint8_t)((s.sensor & 0x0F) << pq::I1);
}

}  // namespace cal
