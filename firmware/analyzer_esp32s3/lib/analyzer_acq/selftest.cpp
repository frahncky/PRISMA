#include "selftest.h"

#include <math.h>

namespace selftest {

namespace {

constexpr double kLsb = acq::kFullScaleV / 8388608.0;  // V por código, ganho 1

// Filtro de primeira ordem; o primeiro valor (ou depois de NAN) entra direto.
float follow(float prev, float x, float blockS, float tau) {
  if (!isfinite(x)) return NAN;
  if (!isfinite(prev)) return x;
  const float a = blockS / (tau + blockS);
  return prev + a * (x - prev);
}

}  // namespace

float ntcCelsius(float ratio) {
  if (!(ratio > 0.005f && ratio < 0.98f)) return NAN;  // NTC aberto, em curto ou sem referência
  const float r = kNtcTop * ratio / (1 - ratio);
  const float t = 1 / (1 / 298.15f + logf(r / kNtcR25) / kNtcB) - 273.15f;
  return t >= -40 && t <= 150 ? t : NAN;
}

void SelfTest::add(const acq::DiagBlock &b, float blockS) {
  bad_ += b.bad;
  if (b.n < acq::kDiagBlock / 2) return;  // metade do bloco marcada: não vale
  ++blocks_;
  for (unsigned k = 0; k < kSides; ++k) {
    Side &s = side_[k];
    const unsigned base = k * acq::kDiagPerAdc;
    double mean[acq::kDiagPerAdc], sd[acq::kDiagPerAdc];
    for (unsigned c = 0; c < acq::kDiagPerAdc; ++c) {
      const double m = (double)b.sum[base + c] / b.n;
      const double var = (double)b.sum2[base + c] / b.n - m * m;
      mean[c] = m * kLsb;
      sd[c] = sqrt(var > 0 ? var : 0) * kLsb;
    }
    const float ref = (float)mean[0];
    const bool refOk = ref > kRefNominal * 0.9f && ref < kRefNominal * 1.1f;
    s.refBlock = refOk ? ref : NAN;
    s.ref = refOk ? follow(s.ref, ref, blockS, kRefTauS) : NAN;
    // Razão-métrica: o ADR4525 inteiro é 3 × a leitura do canal 4 (rede casada).
    const float t = refOk ? ntcCelsius((float)(mean[1] / (3.0 * mean[0]))) : NAN;
    s.temp = follow(s.temp, t, blockS, kFastTauS);
    for (unsigned c = 0; c < 2; ++c) {
      s.offsetUv[c] = follow(s.offsetUv[c], (float)(mean[2 + c] * 1e6), blockS, kFastTauS);
      s.noiseUv[c] = follow(s.noiseUv[c], (float)(sd[2 + c] * 1e6), blockS, kFastTauS);
    }
    s.valid = true;
  }
}

float SelfTest::gain(unsigned k, float rCal) const {
  const float ref = side_[k].ref;
  return isfinite(ref) && rCal > 0 ? rCal / ref : NAN;
}

}  // namespace selftest
