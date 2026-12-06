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
  s.tCal[0] = s.tCal[1] = NAN;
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
    if (fromSensor(s, c) && !(k.scale >= 0.5f && k.scale <= 4)) return "ganho da entrada fora de 0.5..4 V/V";
  }
  if (s.fromSensor & 0xF0) return "from_sensor so nas correntes";
  if (!std::isfinite(s.divTcPpm) || fabsf(s.divTcPpm) > 200) return "div_tc fora de +-200 ppm/C";
  for (int k = 0; k < 2; ++k) {
    if (!std::isnan(s.tCal[k]) && !(s.tCal[k] >= -40 && s.tCal[k] <= 125)) return "t_cal fora de -40..125 C";
    if (!std::isfinite(s.rCal[k]) || !(s.rCal[k] >= 0 && s.rCal[k] <= 1.2f)) return "r_cal fora de 0..1.2 V";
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

bool sensorsMatch(const Settings &s) { return ((s.sensor ^ (s.sensor >> 4)) & 0x0F & ~s.fromSensor) == 0; }

bool fromSensor(const Settings &s, unsigned ch) {
  return ch >= pq::I1 && ch < pq::kCh && (s.fromSensor >> (ch - pq::I1)) & 1;
}

void setFromSensor(Settings &s, unsigned ch, bool on) {
  if (ch < pq::I1 || ch >= pq::kCh) return;
  const uint8_t bit = (uint8_t)(1u << (ch - pq::I1));
  s.fromSensor = on ? (uint8_t)(s.fromSensor | bit) : (uint8_t)(s.fromSensor & ~bit);
}

bool gainsMatch(const Settings &s) {
  for (unsigned c = 0; c < pq::kCh; ++c)
    if (s.pga[c] != s.calPga[c]) return false;
  return true;
}

float rangeRms(const Settings &s, unsigned ch, const pq::Config *cfg) {
  return 1.2f / (float)s.pga[ch] / 1.41421356f * (cfg ? cfg->cal[ch].scale : s.ch[ch].scale);
}

void setId(Settings &s, const char *id) {
  memset(s.id, 0, sizeof s.id);
  for (size_t i = 0; id && id[i] && i + 1 < kIdLen; ++i) s.id[i] = id[i];
}

pq::Wiring wiringOf(uint8_t wiring) {
  return wiring == 1 ? pq::Wiring::OnePhase : wiring == 3 ? pq::Wiring::ThreePhase3W : pq::Wiring::ThreePhase4W;
}

bool load(const void *data, size_t len, Settings &out) {
  if (len == sizeof(Settings)) {
    Settings s;
    memcpy(static_cast<void *>(&s), data, sizeof s);
    if (!intact(s)) return false;
    out = s;
    return true;
  }
  if (len != sizeof(v2::Settings)) return false;
  v2::Settings old;
  memcpy(static_cast<void *>(&old), data, sizeof old);
  if (old.version != 2 || old.crc != crc32(&old, offsetof(v2::Settings, crc))) return false;
  Settings s;
  memset(static_cast<void *>(&s), 0, sizeof s);
  s.wiring = old.wiring;
  s.sensor = old.sensor;
  s.fNominal = old.fNominal;
  s.uDin = old.uDin;
  memcpy(s.ch, old.ch, sizeof s.ch);
  memcpy(s.pga, old.pga, sizeof s.pga);
  memcpy(s.calPga, old.calPga, sizeof s.calPga);
  s.whenMs = old.whenMs;
  memcpy(s.id, old.id, sizeof s.id);
  s.tCal[0] = s.tCal[1] = NAN;  // a v2 não media temperatura nem ROM
  seal(s);
  if (!intact(s)) return false;
  out = s;
  return true;
}

void stamp(Settings &s, const Live &live) {
  // A escala das tensões em uso inclui a correção térmica (apply): ela passa para a
  // escala gravada, que vale de agora em diante na temperatura nova.
  if (s.divTcPpm != 0 && std::isfinite(live.temp[0]) && std::isfinite(s.tCal[0])) {
    const float k = 1 + s.divTcPpm * 1e-6f * (live.temp[0] - s.tCal[0]);
    for (unsigned c = pq::V1; c < pq::I1; ++c) s.ch[c].scale *= k;
  }
  for (unsigned k = 0; k < kPorts; ++k)
    s.calRom[k] = live.ports && live.ports[k].state == sensor::State::Identified ? live.ports[k].rom : 0;
  for (int k = 0; k < 2; ++k) {
    s.tCal[k] = std::isfinite(live.temp[k]) && live.temp[k] >= -40 && live.temp[k] <= 125 ? live.temp[k] : NAN;
    s.rCal[k] = std::isfinite(live.ref[k]) && live.ref[k] > 0 && live.ref[k] <= 1.2f ? live.ref[k] : 0;
  }
}

Effect apply(const Settings &s, const Live &live, pq::Config &cfg) {
  Effect fx;
  cfg.fNominal = s.fNominal;
  cfg.uDin = s.uDin;
  cfg.wiring = wiringOf(s.wiring);
  memcpy(cfg.cal, s.ch, sizeof cfg.cal);
  for (pq::Linearity &l : cfg.lin) l = pq::Linearity{};
  uint8_t integrate = (uint8_t)(s.sensor & 0x0F & ~s.fromSensor);
  // Tensões: coeficiente térmico do divisor, se houver as duas temperaturas.
  if (s.divTcPpm != 0 && std::isfinite(live.temp[0]) && std::isfinite(s.tCal[0])) {
    const float k = 1 + s.divTcPpm * 1e-6f * (live.temp[0] - s.tCal[0]);
    for (unsigned c = pq::V1; c < pq::I1; ++c) cfg.cal[c].scale *= k;
  }
  for (unsigned k = 0; k < kPorts; ++k) {
    const unsigned c = pq::I1 + k;
    const uint8_t bit = (uint8_t)(1u << k);
    const sensor::Port *port = live.ports ? &live.ports[k] : nullptr;
    const bool identified = port && port->state == sensor::State::Identified;
    if (s.fromSensor & bit) {
      if (!identified) {
        fx.missing |= (uint8_t)(1u << c);
        cfg.cal[c].scale = 0;  // sem os coeficientes do sensor não há medida
        continue;
      }
      const sensor::Channel sc = sensor::channel(port->record, s.fNominal, s.ch[c].scale);
      cfg.cal[c].scale = sc.scale;
      cfg.cal[c].delayUs = s.ch[c].delayUs + sc.delayUs;
      sensor::linearity(port->record, cfg.lin[c]);  // erro de razão e fase por corrente
      if (sc.rogowski) integrate |= bit;
      // Rogowski: a escala vale na frequência nominal; a faixa também.
      if (port->record.iMax > rangeRms(s, c, &cfg)) fx.overrange |= (uint8_t)(1u << c);
    } else if (live.ports && s.calRom[k] && (!identified || port->rom != s.calRom[k])) {
      fx.changed |= (uint8_t)(1u << c);
    }
  }
  cfg.integrate = (uint8_t)(integrate << pq::I1);
  return fx;
}

}  // namespace cal
