#include "sensor_id.h"

#include <math.h>
#include <string.h>

#include <cmath>

#include "analyzer_cal.h"

namespace sensor {

namespace {

// Campos do registro (little-endian).
constexpr size_t kType = 4, kPga = 5, kFRef = 6, kRatio = 8, kDelay = 12, kINom = 16, kIMax = 20, kClass = 24;
constexpr size_t kModel = 28, kCalUtc = 44, kCert = 48, kPts = 64, kPtSize = 6, kCrc = 124;

uint16_t u16(const uint8_t *p) { return (uint16_t)(p[0] | p[1] << 8); }
int16_t i16(const uint8_t *p) { return (int16_t)u16(p); }
uint32_t u32(const uint8_t *p) { return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24; }
float f32(const uint8_t *p) {
  const uint32_t v = u32(p);
  float f;
  memcpy(&f, &v, sizeof f);
  return f;
}
void put16(uint8_t *p, uint16_t v) {
  p[0] = (uint8_t)v;
  p[1] = (uint8_t)(v >> 8);
}
void put32(uint8_t *p, uint32_t v) {
  for (int k = 0; k < 4; ++k) p[k] = (uint8_t)(v >> (8 * k));
}
void putF(uint8_t *p, float f) {
  uint32_t v;
  memcpy(&v, &f, sizeof v);
  put32(p, v);
}

bool validGain(unsigned g) { return g && g <= 128 && (g & (g - 1)) == 0; }

// Texto ASCII imprimível completado com NUL (sem NUL obrigatório no fim).
bool text(const uint8_t *p, char *out) {
  size_t n = 0;
  while (n < kTextLen && p[n]) ++n;
  for (size_t i = 0; i < n; ++i)
    if (p[i] < 0x20 || p[i] > 0x7E || p[i] == '"' || p[i] == 0x5C) return false;
  for (size_t i = n; i < kTextLen; ++i)
    if (p[i]) return false;
  memcpy(out, p, n);
  out[n] = 0;
  return true;
}

const char *check(const Record &r) {
  const unsigned t = (unsigned)r.type;
  if (t < 1 || t > 4) return "tipo desconhecido";
  if (!validGain(r.pga)) return "pga deve ser 1, 2, 4 ... 128";
  if (r.fRef != 50 && r.fRef != 60) return "f_ref deve ser 50 ou 60";
  if (!std::isfinite(r.ratio) || !(r.ratio > 0)) return "razao invalida";
  if (!std::isfinite(r.delayUs) || fabsf(r.delayUs) > 2000) return "atraso fora de +-2000 us";
  if (!std::isfinite(r.iNom) || !(r.iNom > 0) || !std::isfinite(r.iMax) || r.iMax < r.iNom) return "corrente invalida";
  if (!(r.classPct > 0 && r.classPct <= 10)) return "classe fora de 0..10 %";
  if (r.nPoints > kPoints) return "pontos demais";
  for (unsigned k = 0; k < r.nPoints; ++k) {
    const Point &p = r.points[k];
    if (!(p.pctIn > 0 && p.pctIn <= 6553.5f) || (k && p.pctIn <= r.points[k - 1].pctIn))
      return "pontos fora de ordem";
    if (!(fabsf(p.ratioErr) <= 0.32f) || !(fabsf(p.delayUs) <= 327)) return "ponto fora da faixa";
  }
  return nullptr;
}

}  // namespace

const char *parse(const uint8_t raw[kSize], Record &out) {
  if (memcmp(raw, "PRS", 3) != 0) return "sem registro PRISMA";
  if (raw[3] != kVersion) return "versao do registro desconhecida";
  if (u32(raw + kCrc) != cal::crc32(raw, kCrc)) return "CRC nao confere";
  Record r{};
  r.type = (Type)raw[kType];
  r.pga = raw[kPga];
  r.fRef = u16(raw + kFRef);
  r.ratio = f32(raw + kRatio);
  r.delayUs = f32(raw + kDelay);
  r.iNom = f32(raw + kINom);
  r.iMax = f32(raw + kIMax);
  r.classPct = u16(raw + kClass) / 100.0f;
  r.calUtc = u32(raw + kCalUtc);
  if (!text(raw + kModel, r.model) || !text(raw + kCert, r.cert)) return "texto invalido";
  bool ended = false;
  for (unsigned k = 0; k < kPoints; ++k) {
    const uint8_t *p = raw + kPts + k * kPtSize;
    const uint16_t pct = u16(p);
    if (!pct) {
      ended = true;
      continue;
    }
    if (ended) return "ponto depois de um vazio";
    r.points[r.nPoints++] = {pct / 10.0f, i16(p + 2) * 1e-5f, i16(p + 4) * 0.01f};
  }
  if (const char *why = check(r)) return why;
  out = r;
  return nullptr;
}

bool encode(const Record &r, uint8_t raw[kSize]) {
  if (check(r) || strlen(r.model) > kTextLen || strlen(r.cert) > kTextLen) return false;
  memset(raw, 0, kSize);
  memcpy(raw, "PRS", 3);
  raw[3] = kVersion;
  raw[kType] = (uint8_t)r.type;
  raw[kPga] = r.pga;
  put16(raw + kFRef, r.fRef);
  putF(raw + kRatio, r.ratio);
  putF(raw + kDelay, r.delayUs);
  putF(raw + kINom, r.iNom);
  putF(raw + kIMax, r.iMax);
  put16(raw + kClass, (uint16_t)lroundf(r.classPct * 100));
  memcpy(raw + kModel, r.model, strlen(r.model));
  put32(raw + kCalUtc, r.calUtc);
  memcpy(raw + kCert, r.cert, strlen(r.cert));
  for (unsigned k = 0; k < r.nPoints; ++k) {
    uint8_t *p = raw + kPts + k * kPtSize;
    put16(p, (uint16_t)lroundf(r.points[k].pctIn * 10));
    put16(p + 2, (uint16_t)(int16_t)lroundf(r.points[k].ratioErr * 1e5f));
    put16(p + 4, (uint16_t)(int16_t)lroundf(r.points[k].delayUs * 100));
  }
  put32(raw + kCrc, cal::crc32(raw, kCrc));
  return true;
}

Channel channel(const Record &r, float fNominal, float boardGain) {
  Channel c{};
  c.pga = r.pga;
  c.rogowski = r.type == Type::Rogowski;
  // Rogowski passivo: sensibilidade em V/A na nominal = razão × fNominal.
  c.scale = (c.rogowski ? 1.0f / (r.ratio * fNominal) : r.ratio) * boardGain;
  // O atraso de um TC é declarado na fRef e vale como atraso puro; o da bobina idem.
  c.delayUs = r.delayUs;
  return c;
}

float ratioCorrection(const Record &r, float iRms) {
  if (!r.nPoints || !(iRms > 0)) return 1;
  const float pct = iRms / r.iNom * 100;
  const Point *p = r.points;
  float err;
  if (pct <= p[0].pctIn) {
    err = p[0].ratioErr;
  } else if (pct >= p[r.nPoints - 1].pctIn) {
    err = p[r.nPoints - 1].ratioErr;
  } else {
    unsigned k = 1;
    while (p[k].pctIn < pct) ++k;
    const float t = (pct - p[k - 1].pctIn) / (p[k].pctIn - p[k - 1].pctIn);
    err = p[k - 1].ratioErr + t * (p[k].ratioErr - p[k - 1].ratioErr);
  }
  return 1 / (1 + err);
}

void linearity(const Record &r, pq::Linearity &out) {
  out = pq::Linearity{};
  const unsigned n = r.nPoints < pq::kLinPoints ? r.nPoints : pq::kLinPoints;
  for (unsigned k = 0; k < n; ++k) {
    out.level[k] = r.points[k].pctIn / 100 * r.iNom;
    out.gain[k] = 1 / (1 + r.points[k].ratioErr);
    out.delayUs[k] = r.points[k].delayUs;
  }
  out.n = (uint8_t)n;
}

}  // namespace sensor
