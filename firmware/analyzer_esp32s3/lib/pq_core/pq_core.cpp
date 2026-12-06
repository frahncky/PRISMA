#include "pq_core.h"

#include <math.h>

#include <cmath>
#include <string.h>

namespace pq {
namespace {

constexpr double kPi = 3.14159265358979323846;
constexpr float kSqrt2 = 1.41421356f;

// Detector de cruzamentos da referência (com histerese, um cruzamento por semiciclo).
enum : int8_t { kUnknown, kLowSeen, kWaitHigh, kHighSeen, kWaitLow };

struct Cplx {
  double re, im;
};
inline Cplx mul(Cplx a, Cplx b) { return {a.re * b.re - a.im * b.im, a.re * b.im + a.im * b.re}; }
inline Cplx scale(Cplx a, double k) { return {a.re * k, a.im * k}; }
inline Cplx add(Cplx a, Cplx b) { return {a.re + b.re, a.im + b.im}; }
inline double norm2(Cplx a) { return a.re * a.re + a.im * a.im; }
inline Cplx ofPhasor(Phasor p) { return {p.re, p.im}; }
inline Cplx div(Cplx a, Cplx b) {
  const double d = norm2(b);
  return {(a.re * b.re + a.im * b.im) / d, (a.im * b.re - a.re * b.im) / d};
}

}  // namespace

namespace {

uint32_t nominalWindowOf(const Config &c) {
  return (uint32_t)lround((c.fNominal < 55 ? 10 : 12) * c.fs / c.fNominal);
}

bool usableLin(const Linearity &l) {
  if (l.n > kLinPoints) return false;
  for (unsigned k = 0; k < l.n; ++k) {
    if (!std::isfinite(l.level[k]) || !(l.gain[k] > 0) || !std::isfinite(l.gain[k]) || !std::isfinite(l.delayUs[k]))
      return false;
    if (k && !(l.level[k] > l.level[k - 1])) return false;
  }
  return true;
}

bool usable(const Config &c, uint32_t capacity) {
  if (!(c.fs > 0) || !(c.fNominal >= 40 && c.fNominal <= 70) || !(c.uDin > 0)) return false;
  for (unsigned k = 0; k < kCh; ++k)
    if (!std::isfinite(c.cal[k].scale) || !std::isfinite(c.cal[k].offset) || !std::isfinite(c.cal[k].delayUs) ||
        !usableLin(c.lin[k]) || (k < I1 && c.lin[k].n))
      return false;
  if (c.integrate && !(c.integHpHz > 0 && c.integHpHz < c.fNominal / 10)) return false;
  return capacity <= kMaxWindow && capacity >= nominalWindowOf(c) * 3 / 2;
}

bool sameExceptCalAndClock(const Config &a, const Config &b) {
  return a.fs == b.fs && a.osr == b.osr && a.rcFc == b.rcFc && a.fNominal == b.fNominal && a.uDin == b.uDin &&
         a.wiring == b.wiring && a.dipPct == b.dipPct && a.swellPct == b.swellPct &&
         a.interruptPct == b.interruptPct && a.hysteresisPct == b.hysteresisPct && a.integrate == b.integrate &&
         a.integHpHz == b.integHpHz;
}

}  // namespace

void linearityAt(const Linearity &l, float rms, float &gain, float &delayUs) {
  gain = 1;
  delayUs = 0;
  if (!l.n || !(rms >= 0)) return;
  if (rms <= l.level[0]) {
    gain = l.gain[0];
    delayUs = l.delayUs[0];
    return;
  }
  const unsigned last = l.n - 1u;
  if (rms >= l.level[last]) {
    gain = l.gain[last];
    delayUs = l.delayUs[last];
    return;
  }
  unsigned k = 1;
  while (l.level[k] < rms) ++k;
  const float t = (rms - l.level[k - 1]) / (l.level[k] - l.level[k - 1]);
  gain = l.gain[k - 1] + t * (l.gain[k] - l.gain[k - 1]);
  delayUs = l.delayUs[k - 1] + t * (l.delayUs[k] - l.delayUs[k - 1]);
}

bool Engine::begin(const Config &config, float *buffer, uint32_t capacity, Listener *listener) {
  if (!buffer || !usable(config, capacity)) return false;
  cfg_ = config;
  out_ = listener;
  buf_ = buffer;
  cap_ = capacity;
  total_ = 0;
  seq_ = 0;
  memset(&energy_, 0, sizeof energy_);
  restart();
  return true;
}

bool Engine::reconfigure(const Config &config) {
  if (!buf_ || !usable(config, cap_)) return false;
  if (sameExceptCalAndClock(config, cfg_)) {
    memcpy(cfg_.cal, config.cal, sizeof cfg_.cal);
    return true;
  }
  closeIntervals();
  const int64_t epoch = cfg_.epochMsAtSample0;
  cfg_ = config;
  cfg_.epochMsAtSample0 = epoch;
  restart();
  return true;
}

void Engine::setClock(int64_t epochMsAtSample0) {
  const double before = msAt(total_);
  cfg_.epochMsAtSample0 = epochMsAtSample0;
  if (fabs(msAt(total_) - before) < kClockStepMs) {
    // Correção pequena (deriva do cristal): as fronteiras do relógio continuam as
    // mesmas, só mudam de amostra.
    freqEnd_ = sampleAtMs(freqEndMs_);
    if (freqEnd_ <= freqStart_) freqEnd_ = freqStart_ + 1;
    return;
  }
  closeIntervals();
  alignIntervals();
  freqFlags_ |= kFlagPartial;
}

// Recomeça a medição na amostra total_ (begin e reconfigure).
void Engine::restart() {
  const Config &config = cfg_;
  cyclesPerWindow_ = config.fNominal < 55 ? 10 : 12;
  nominalWindow_ = nominalWindowOf(config);
  nominalHalf_ = config.fs / (2 * config.fNominal);

  bufStart_ = total_;
  used_ = 0;
  windowOpen_ = synced_ = false;
  crossings_ = winFlags_ = 0;

  // Passa-baixas Butterworth de 2ª ordem em 1,5 × fNominal: a referência fica
  // praticamente só com a fundamental, e o atraso dele é o mesmo em todos os ciclos.
  const double k = tan(kPi * 1.5 * config.fNominal / config.fs);
  const double norm = 1 / (1 + kSqrt2 * k + k * k);
  b0_ = (float)(k * k * norm);
  b1_ = 2 * b0_;
  b2_ = b0_;
  a1_ = (float)(2 * (k * k - 1) * norm);
  a2_ = (float)((1 - kSqrt2 * k + k * k) * norm);
  z1_ = z2_ = 0;
  refDc_ = prevY_ = 0;
  hyst_ = 0.03f * kSqrt2 * config.uDin;
  armed_ = kUnknown;
  lastRise_ = -1e18;
  plausible_ = 0;
  memset(prevRow_, 0, sizeof prevRow_);

  // Integrador: passa-altas de 1ª ordem (polo em integHpHz) e ganho 1 na nominal.
  memset(integY_, 0, sizeof integY_);
  memset(integX_, 0, sizeof integX_);
  integA_ = exp(-2 * kPi * config.integHpHz / config.fs);
  integG_ = 2 * kPi * config.fNominal / config.fs;
  integSettleEnd_ = total_ + integratorSettle();

  memset(half2_, 0, sizeof half2_);
  memset(prevHalf2_, 0, sizeof prevHalf2_);
  halfN_ = prevHalfN_ = 0;
  havePrevHalf_ = false;
  dip_ = swell_ = interr_ = eventInWindow_ = false;

  accClear(acc150_);
  accClear(acc10_);
  accClear(acc2h_);
  alignIntervals();
}

// Fronteiras de 10 s, 10 min e 2 h a partir da amostra total_, pelo relógio atual.
// Um intervalo que começa fora da fronteira sai marcado como parcial.
void Engine::alignIntervals() {
  const double ms = msAt(total_);
  freqStart_ = total_;
  freqEndMs_ = floor(ms / 10000) * 10000 + 10000;
  freqEnd_ = sampleAtMs(freqEndMs_);
  freqCount_ = 0;
  freqFlags_ = fmod(ms, 10000) == 0 ? 0 : kFlagPartial;
  idx10_ = (int64_t)floor(ms / 600000);
  idx2h_ = (int64_t)floor(ms / 7200000);
  first10_ = fmod(ms, 600000) != 0;
  first2h_ = fmod(ms, 7200000) != 0;
}

// Fecha como parciais as agregações abertas (salto do relógio ou nova configuração).
void Engine::closeIntervals() {
  if (acc150_.open) {
    acc150_.flags |= kFlagPartial;
    accEmit(acc150_, Level::Cycles150);
  }
  if (acc10_.open) {
    acc10_.flags |= kFlagPartial;
    accEmit(acc10_, Level::Min10);  // também soma no de 2 h
  }
  if (acc2h_.open) {
    acc2h_.flags |= kFlagPartial;
    accEmit(acc2h_, Level::Hour2);
  }
}

double Engine::msAt(uint64_t sample) const {
  return (double)cfg_.epochMsAtSample0 + (double)sample * 1000.0 / cfg_.fs;
}

uint64_t Engine::sampleAtMs(double ms) const {
  const double s = ceil((ms - (double)cfg_.epochMsAtSample0) * cfg_.fs / 1000.0 - 1e-9);
  return s < 0 ? 0 : (uint64_t)s;
}

void Engine::push(const float volts[kCh], uint8_t flags) {
  const uint64_t n = total_;
  if (n >= freqEnd_) frequencyTick();

  if (used_ == cap_) {  // só acontece abaixo de ~40 Hz ou sem cruzamentos por muito tempo
    const uint64_t last = n - 1;  // a última amostra guardada abre a janela seguinte
    closeWindow(last, windowOpen_ ? (uint8_t)lround(used_ * cfg_.fNominal / cfg_.fs) : 0, winFlags_ | kFlagNoSync,
                (double)last);
  }

  float *row = buf_ + (size_t)used_ * kCh;
  for (unsigned c = 0; c < kCh; ++c) {
    double x = volts[c] - cfg_.cal[c].offset;
    if (cfg_.integrate & (1u << c)) {
      integY_[c] = integA_ * integY_[c] + integG_ * 0.5 * (x + integX_[c]);
      integX_[c] = x;
      x = integY_[c];
    }
    row[c] = (float)(x * cfg_.cal[c].scale);
  }
  ++used_;
  ++total_;
  winFlags_ |= flags & (kFlagAdc | kFlagOverrange);
  if (total_ <= integSettleEnd_) winFlags_ |= kFlagAdc;

  // Urms(1/2): soma dos quadrados do meio ciclo em curso (fase–N ou fase–fase).
  if (cfg_.wiring == Wiring::ThreePhase3W) {
    const float d[kPhases] = {row[V1] - row[V2], row[V2] - row[V3], row[V3] - row[V1]};
    for (unsigned k = 0; k < kPhases; ++k) half2_[k] += (double)d[k] * d[k];
  } else {
    for (unsigned k = 0; k < kPhases; ++k) half2_[k] += (double)row[k] * row[k];
  }
  ++halfN_;

  // Referência filtrada e cruzamentos por zero.
  const float x = row[V1] - refDc_;
  const float y = b0_ * x + z1_;
  z1_ = b1_ * x - a1_ * y + z2_;
  z2_ = b2_ * x - a2_ * y;
  const double t = (double)n - 1 + (prevY_ != y ? prevY_ / (prevY_ - y) : 1.0);
  switch (armed_) {
    case kLowSeen:
      if (prevY_ < 0 && y >= 0) {
        armed_ = kWaitHigh;
        crossing(true, t);
      }
      break;
    case kWaitHigh:
      if (y >= hyst_) armed_ = kHighSeen;
      break;
    case kHighSeen:
      if (prevY_ > 0 && y <= 0) {
        armed_ = kWaitLow;
        crossing(false, t);
      }
      break;
    case kWaitLow:
      if (y <= -hyst_) armed_ = kLowSeen;
      break;
    default:
      if (y <= -hyst_) armed_ = kLowSeen;
      else if (y >= hyst_) armed_ = kHighSeen;
      break;
  }
  prevY_ = y;

  // Perda de sincronismo: nenhum cruzamento ascendente em 1,5 ciclo nominal.
  const double gap = (double)n - lastRise_;
  if (synced_ && gap > 3 * nominalHalf_) {
    synced_ = false;
    plausible_ = 0;
    winFlags_ |= kFlagNoSync;
    freqFlags_ |= kFlagNoSync;
  }
  if (!synced_) {
    if (halfN_ >= nominalHalf_) halfCycle();
    if (!windowOpen_ && gap > 3 * nominalHalf_) {
      closeWindow(n, 0, 0, (double)n);  // sem tensão: janelas de duração nominal,
      windowOpen_ = true;               // marcadas, a partir desta amostra
      crossings_ = 0;
      winFlags_ |= kFlagNoSync;
    } else if (windowOpen_ && used_ > nominalWindow_) {
      closeWindow(n, cyclesPerWindow_, winFlags_ | kFlagNoSync, (double)n);
      winFlags_ |= kFlagNoSync;
    }
  }
  if (!windowOpen_ && used_ > 2) closeWindow(n - 1, 0, 0, (double)(n - 1));  // antes da 1ª janela, guarda 2
}

void Engine::crossing(bool rising, double t) {
  if (synced_) halfCycle();
  if (!rising) return;

  const double period = t - lastRise_;
  const bool ok = period >= cfg_.fs / 70.0 && period <= cfg_.fs / 40.0;
  lastRise_ = t;
  if (!ok) {
    if (synced_) {
      synced_ = false;
      winFlags_ |= kFlagNoSync;
      freqFlags_ |= kFlagNoSync;
    }
    plausible_ = 0;
    return;
  }

  // t está entre as amostras n−1 e n: a janela termina no instante t, e a amostra
  // n (a atual) é a primeira da janela seguinte.
  const uint64_t b = (uint64_t)ceil(t);
  if (synced_ || ++plausible_ >= 2) {
    if (freqCount_ == 0) freqFirst_ = t;
    freqLast_ = t;
    ++freqCount_;
  }
  if (!synced_) {
    if (plausible_ < 2) return;
    synced_ = true;  // dois períodos plausíveis seguidos: começa a janela sincronizada
    if (windowOpen_ && t - tStart_ < nominalHalf_) {
      // Sobra curta da janela sem sincronismo: entra na primeira janela
      // sincronizada, que sai marcada. Nenhuma amostra fica de fora.
      winFlags_ |= kFlagNoSync;
    } else {
      const uint8_t c = windowOpen_ ? (uint8_t)lround((t - tStart_) * cfg_.fNominal / cfg_.fs) : 0;
      closeWindow(b, c ? c : (windowOpen_ ? 1 : 0), winFlags_ | kFlagNoSync, t);
    }
    windowOpen_ = true;
    crossings_ = 0;
    halfN_ = 0;
    memset(half2_, 0, sizeof half2_);
    return;
  }
  if (++crossings_ == cyclesPerWindow_) {
    closeWindow(b, cyclesPerWindow_, winFlags_, t);
    crossings_ = 0;
  }
}

void Engine::halfCycle() {
  const uint32_t n = halfN_ + prevHalfN_;
  if (havePrevHalf_ && n > 0) {
    const unsigned channels = cfg_.wiring == Wiring::OnePhase ? 1 : kPhases;
    float minV = 1e9f, maxV = -1e9f;
    uint8_t minC = 0, maxC = 0;
    for (unsigned k = 0; k < channels; ++k) {
      const float u = (float)(sqrt((half2_[k] + prevHalf2_[k]) / n) / cfg_.uDin * 100.0);
      if (u < minV) minV = u, minC = (uint8_t)k;
      if (u > maxV) maxV = u, maxC = (uint8_t)k;
    }
    const uint64_t now = total_;
    const float hy = cfg_.hysteresisPct;

    // Regra polifásica (IEC 61000-4-30 §5.4): o afundamento começa quando um canal
    // cai abaixo do limiar e termina quando todos voltam acima de limiar + histerese.
    if (!dip_) {
      if (minV < cfg_.dipPct) dip_ = true, dipE_ = {EventType::Dip, minC, now, 0, minV};
    } else {
      if (minV < dipE_.extremePct) dipE_.extremePct = minV, dipE_.channel = minC;
      if (minV >= cfg_.dipPct + hy) {
        dip_ = false;
        dipE_.duration = (uint32_t)(now - dipE_.start);
        if (out_) out_->onEvent(dipE_);
      }
    }
    if (!swell_) {
      if (maxV > cfg_.swellPct) swell_ = true, swellE_ = {EventType::Swell, maxC, now, 0, maxV};
    } else {
      if (maxV > swellE_.extremePct) swellE_.extremePct = maxV, swellE_.channel = maxC;
      if (maxV <= cfg_.swellPct - hy) {
        swell_ = false;
        swellE_.duration = (uint32_t)(now - swellE_.start);
        if (out_) out_->onEvent(swellE_);
      }
    }
    // A interrupção começa quando todos os canais caem abaixo do limiar e termina
    // quando um deles volta acima de limiar + histerese.
    if (!interr_) {
      if (maxV < cfg_.interruptPct) interr_ = true, interrE_ = {EventType::Interruption, minC, now, 0, minV};
    } else {
      if (minV < interrE_.extremePct) interrE_.extremePct = minV, interrE_.channel = minC;
      if (maxV >= cfg_.interruptPct + hy) {
        interr_ = false;
        interrE_.duration = (uint32_t)(now - interrE_.start);
        if (out_) out_->onEvent(interrE_);
      }
    }
    if (dip_ || swell_ || interr_) eventInWindow_ = true;
  }
  memcpy(prevHalf2_, half2_, sizeof half2_);
  prevHalfN_ = halfN_;
  memset(half2_, 0, sizeof half2_);
  halfN_ = 0;
  havePrevHalf_ = true;
}

void Engine::closeWindow(uint64_t boundary, uint8_t cycles, uint8_t flags, double tEnd) {
  if (boundary < bufStart_) boundary = bufStart_;
  uint32_t n = (uint32_t)(boundary - bufStart_);
  if (n >= used_) n = used_ - 1;  // a amostra da fronteira tem de existir
  if (windowOpen_ && cycles && n >= 4) processWindow(n, cycles, flags, tStart_, tEnd);
  if (n) memcpy(prevRow_, buf_ + (size_t)(n - 1) * kCh, sizeof prevRow_);
  tStart_ = tEnd;
  const uint32_t rest = used_ - n;
  if (rest && n) memmove(buf_, buf_ + (size_t)n * kCh, (size_t)rest * kCh * sizeof(float));
  used_ = rest;
  bufStart_ += n;
  winFlags_ = 0;
  eventInWindow_ = dip_ || swell_ || interr_;
}

void Engine::processWindow(uint32_t n, uint8_t cycles, uint8_t flags, double tStart, double tEnd) {
  Window &w = win_;
  const float fs = cfg_.fs;
  // A janela vai do instante tStart ao tEnd (cruzamentos interpolados), não de
  // amostra a amostra: integra-se pela regra do trapézio com as bordas fracionárias
  // (amostra −1 = prevRow_, amostra n = a primeira da janela seguinte). Assim a
  // janela cobre exatamente os ciclos inteiros, sem o erro de ±1 amostra.
  const double T = tEnd - tStart;
  double a = (double)bufStart_ - tStart, r = tEnd - (double)(bufStart_ + n - 1);
  a = a < 0 ? 0 : a > 1 ? 1 : a;
  r = r < 0 ? 0 : r > 1 ? 1 : r;
  const float wm1 = (float)(a * a / 2), w0 = (float)(0.5 + a * (2 - a) / 2);
  const float wl = (float)(0.5 + r * (2 - r) / 2), wn = (float)(r * r / 2);
  auto rowAt = [&](int32_t i) -> const float * { return i < 0 ? prevRow_ : buf_ + (size_t)i * kCh; };
  const int32_t edge[4] = {-1, 0, (int32_t)n - 1, (int32_t)n};
  const float edgeW[4] = {wm1, w0, wl, wn};

  w.seq = seq_++;
  w.start = bufStart_;
  w.n = (uint16_t)n;
  w.length = (float)T;
  w.cycles = cycles;
  w.flags = flags | (eventInWindow_ ? kFlagEvent : 0);
  w.freq = (float)(cycles * fs / T);

  // Somas para o RMS verdadeiro (com CC), CC, fase–fase e potência média.
  double s1[kCh] = {0}, s2[kCh] = {0}, ll2[kPhases] = {0}, pr[kPhases] = {0};
  auto sums = [&](const float *x, double wt) {
    for (unsigned c = 0; c < kCh; ++c) {
      s1[c] += wt * x[c];
      s2[c] += wt * x[c] * x[c];
    }
    for (unsigned k = 0; k < kPhases; ++k) {
      const double d = (double)x[k] - x[(k + 1) % kPhases];
      ll2[k] += wt * d * d;
      pr[k] += wt * x[k] * x[I1 + k];
    }
  };
  for (int e = 0; e < 4; ++e) sums(rowAt(edge[e]), edgeW[e]);
  for (uint32_t i = 1; i + 1 < n; ++i) sums(rowAt((int32_t)i), 1.0);

  // Curva de nível: ganho e atraso da janela pelo RMS (sem a CC de um canal integrado).
  double gain[kCh], delayUs[kCh];
  for (unsigned c = 0; c < kCh; ++c) {
    float g = 1, d = 0;
    if (cfg_.lin[c].n) {
      const double dc = s1[c] / T;
      double ms = s2[c] / T;
      if (cfg_.integrate & (1u << c)) ms -= dc * dc;
      linearityAt(cfg_.lin[c], (float)sqrt(ms > 0 ? ms : 0), g, d);
    }
    gain[c] = g;
    delayUs[c] = cfg_.cal[c].delayUs + d;
    s1[c] *= g;
    s2[c] *= (double)g * g;
  }
  for (unsigned k = 0; k < kPhases; ++k) pr[k] *= gain[k] * gain[I1 + k];
  for (unsigned c = 0; c < kCh; ++c) w.dc[c] = (float)(s1[c] / T);
  // A referência usa a CC desta janela na próxima (o detector não vê offset).
  refDc_ = w.dc[V1];

  // Harmônicas: DFT nas frequências m/T (ciclos por amostra) com m = h·C−1, h·C,
  // h·C+1 (subgrupo da IEC 61000-4-7). A raia h·C é exatamente a harmônica h.
  // Fasor girante em float, recalculado em double a cada 32 amostras.
  double h2[kCh][kMaxH + 1];
  memset(h2, 0, sizeof h2);
  double dp[kPhases] = {0}, d2[kCh] = {0}, dll[kPhases] = {0};
  const double kNorm = sqrt(2.0) / T;
  for (unsigned h = 1; h <= kMaxH; ++h) {
    for (int d = -1; d <= 1; ++d) {
      const int32_t m = (int32_t)(h * cycles) + d;
      if (m <= 0 || 2.0 * m >= T) continue;
      const double omega = 2 * kPi * m / T;  // rad por amostra
      auto phase = [&](int32_t i) {
        const double ang = fmod(omega * (i + a), 2 * kPi);
        return Cplx{cos(ang), -sin(ang)};
      };
      float re[kCh] = {0}, im[kCh] = {0};
      for (int e = 0; e < 4; ++e) {
        const Cplx z = phase(edge[e]);
        const float *x = rowAt(edge[e]);
        for (unsigned c = 0; c < kCh; ++c) {
          re[c] += edgeW[e] * x[c] * (float)z.re;
          im[c] += edgeW[e] * x[c] * (float)z.im;
        }
      }
      const float sr = (float)cos(omega), si = (float)-sin(omega);
      for (uint32_t i0 = 1; i0 + 1 < n; i0 += 32) {
        const Cplx z0 = phase((int32_t)i0);
        float zr = (float)z0.re, zi = (float)z0.im;
        const uint32_t stop = i0 + 32 < n - 1 ? i0 + 32 : n - 1;
        for (uint32_t i = i0; i < stop; ++i) {
          const float *x = buf_ + (size_t)i * kCh;
          for (unsigned c = 0; c < kCh; ++c) {
            re[c] += x[c] * zr;
            im[c] += x[c] * zi;
          }
          const float t = zr * sr - zi * si;
          zi = zr * si + zi * sr;
          zr = t;
        }
      }
      // Correção da raia: resposta sinc3 do ADC, polo RC da entrada e atraso do canal.
      const double f = m * (double)fs / T;
      Cplx common = {1, 0};
      if (cfg_.osr) {
        const double ah = kPi * f / fs;
        const double hs = sin(ah) / (cfg_.osr * sin(ah / cfg_.osr));
        common = scale(common, 1 / (hs * hs * hs));
      }
      if (cfg_.rcFc > 0) common = mul(common, Cplx{1, f / cfg_.rcFc});
      // Integrador real → ideal (fNominal / jf): trapézio, passa-altas e ganho, exato na raia.
      Cplx integ = {1, 0};
      if (cfg_.integrate) {
        const double th = 2 * kPi * f / fs;
        const Cplx zi = {cos(th), -sin(th)};  // z⁻¹
        const Cplx real = div(scale(Cplx{1 + zi.re, zi.im}, integG_ / 2), Cplx{1 - integA_ * zi.re, -integA_ * zi.im});
        integ = div(Cplx{0, -cfg_.fNominal / f}, real);
      }
      Cplx raw[kCh], cor[kCh];
      for (unsigned c = 0; c < kCh; ++c) {
        raw[c] = {re[c] * kNorm * gain[c], im[c] * kNorm * gain[c]};
        const double th = 2 * kPi * f * delayUs[c] * 1e-6;
        cor[c] = mul(mul(raw[c], common), Cplx{cos(th), sin(th)});
        if (cfg_.integrate & (1u << c)) cor[c] = mul(cor[c], integ);
        h2[c][h] += norm2(cor[c]);
        d2[c] += norm2(cor[c]) - norm2(raw[c]);
      }
      for (unsigned k = 0; k < kPhases; ++k) {
        const Cplx v = cor[k], i = cor[I1 + k], vr = raw[k], ir = raw[I1 + k];
        dp[k] += (v.re * i.re + v.im * i.im) - (vr.re * ir.re + vr.im * ir.im);
        const unsigned b = (k + 1) % kPhases;
        dll[k] += norm2({v.re - cor[b].re, v.im - cor[b].im}) - norm2({vr.re - raw[b].re, vr.im - raw[b].im});
      }
      if (d == 0 && h == 1) {
        for (unsigned c = 0; c < kCh; ++c) w.fund[c] = {(float)cor[c].re, (float)cor[c].im};
      }
    }
  }
  // RMS corrigido raia a raia pela mesma resposta (o resto do espectro fica como veio).
  // Canal integrado: a CC é só o offset do integrador (a bobina não vê corrente contínua).
  double integDc[kCh] = {0};
  for (unsigned c = 0; c < kCh; ++c) {
    double ms = s2[c] / T + d2[c];
    if (cfg_.integrate & (1u << c)) {
      integDc[c] = w.dc[c];
      ms -= (double)w.dc[c] * w.dc[c];
      w.dc[c] = 0;
    }
    w.rms[c] = (float)sqrt(ms > 0 ? ms : 0);
  }
  for (unsigned k = 0; k < kPhases; ++k) w.rmsLL[k] = (float)sqrt(ll2[k] / T + dll[k]);
  for (unsigned c = 0; c < kCh; ++c) {
    w.harm[c][0] = w.dc[c];
    double sum = 0;
    for (unsigned h = 1; h <= kMaxH; ++h) {
      w.harm[c][h] = (float)sqrt(h2[c][h]);
      if (h >= 2) sum += h2[c][h];
    }
    w.thd[c] = w.harm[c][1] > 0 ? (float)(sqrt(sum) / w.harm[c][1] * 100) : 0;
  }

  // Potências por fase: P = média de v·i corrigida raia a raia; Q1 da fundamental.
  const double dtH = T / fs / 3600.0;
  for (unsigned k = 0; k < kPhases; ++k) {
    const Phasor v = w.fund[k], i = w.fund[I1 + k];
    w.p[k] = (float)(pr[k] / T + dp[k] - (double)w.dc[k] * integDc[I1 + k]);
    w.q1[k] = (float)((double)v.im * i.re - (double)v.re * i.im);
    w.s[k] = w.rms[k] * w.rms[I1 + k];
    if (w.p[k] >= 0) energy_.whImport[k] += w.p[k] * dtH;
    else energy_.whExport[k] -= w.p[k] * dtH;
    if (w.q1[k] >= 0) energy_.varhInductive[k] += w.q1[k] * dtH;
    else energy_.varhCapacitive[k] -= w.q1[k] * dtH;
  }

  // Desequilíbrio pelas componentes simétricas da fundamental.
  w.u2 = w.u0 = 0;
  if (cfg_.wiring != Wiring::OnePhase) {
    Cplx v[kPhases];
    for (unsigned k = 0; k < kPhases; ++k) {
      v[k] = ofPhasor(w.fund[k]);
      if (cfg_.wiring == Wiring::ThreePhase3W) {
        const Phasor b = w.fund[(k + 1) % kPhases];
        v[k] = {v[k].re - b.re, v[k].im - b.im};
      }
    }
    const Cplx a = {-0.5, sqrt(3.0) / 2}, a2 = {-0.5, -sqrt(3.0) / 2};
    const Cplx pos = add(v[0], add(mul(a, v[1]), mul(a2, v[2])));
    const Cplx neg = add(v[0], add(mul(a2, v[1]), mul(a, v[2])));
    const Cplx zero = add(v[0], add(v[1], v[2]));
    const double mp = sqrt(norm2(pos));
    if (mp > 0) {
      w.u2 = (float)(sqrt(norm2(neg)) / mp * 100);
      if (cfg_.wiring == Wiring::ThreePhase4W) w.u0 = (float)(sqrt(norm2(zero)) / mp * 100);
    }
  }

  if (out_) {
    out_->onSamples(w, buf_, n);
    out_->onWindow(w);
  }
  aggregate(w);
}

uint32_t Engine::integratorSettle() const {
  // 6 constantes de tempo do passa-altas: o transitório da partida cai a 0,25 %.
  if (!cfg_.integrate) return 0;
  return (uint32_t)lround(6 * cfg_.fs / (2 * kPi * cfg_.integHpHz));
}

void Engine::accClear(Acc &a) { memset(&a, 0, sizeof a); }

void Engine::accAdd(Acc &a, const float rms[], const float ll[], const float (*harm)[kMaxH + 1], const float thd[],
                    const float p[], const float q1[], const float s[], float u2, float u0, uint64_t start,
                    uint32_t samples, uint8_t flags) {
  if (!a.open) {
    a.open = true;
    a.start = start;
  }
  a.samples += samples;
  ++a.count;
  a.flags |= flags & (kFlagNoSync | kFlagEvent | kFlagAdc | kFlagOverrange | kFlagPartial);
  for (unsigned c = 0; c < kCh; ++c) {
    a.rms2[c] += (double)rms[c] * rms[c];
    a.thd2[c] += (double)thd[c] * thd[c];
    for (unsigned h = 0; h <= kMaxH; ++h) a.h2[c][h] += (double)harm[c][h] * harm[c][h];
  }
  for (unsigned k = 0; k < kPhases; ++k) {
    a.ll2[k] += (double)ll[k] * ll[k];
    a.p[k] += p[k];
    a.q1[k] += q1[k];
    a.s[k] += s[k];
  }
  a.u2sq += (double)u2 * u2;
  a.u0sq += (double)u0 * u0;
}

void Engine::accEmit(Acc &a, Level level) {
  if (!a.open || !a.count) return;
  static Aggregate g;  // grande demais para a pilha do ESP32
  const double n = a.count;
  g.level = level;
  g.start = a.start;
  g.samples = a.samples;
  g.count = a.count;
  g.flags = a.flags;
  for (unsigned c = 0; c < kCh; ++c) {
    g.rms[c] = (float)sqrt(a.rms2[c] / n);
    g.thd[c] = (float)sqrt(a.thd2[c] / n);
    for (unsigned h = 0; h <= kMaxH; ++h) g.harm[c][h] = (float)sqrt(a.h2[c][h] / n);
  }
  for (unsigned k = 0; k < kPhases; ++k) {
    g.rmsLL[k] = (float)sqrt(a.ll2[k] / n);
    g.p[k] = (float)(a.p[k] / n);
    g.q1[k] = (float)(a.q1[k] / n);
    g.s[k] = (float)(a.s[k] / n);
  }
  g.u2 = (float)sqrt(a.u2sq / n);
  g.u0 = (float)sqrt(a.u0sq / n);
  accClear(a);
  if (out_) out_->onAggregate(g);
  // O intervalo de 2 h é a agregação dos de 10 min.
  if (level == Level::Min10) {
    accAdd(acc2h_, g.rms, g.rmsLL, g.harm, g.thd, g.p, g.q1, g.s, g.u2, g.u0, g.start, g.samples, g.flags);
  }
}

void Engine::aggregate(const Window &w) {
  const double ms = msAt(w.start);
  const int64_t i10 = (int64_t)floor(ms / 600000);
  if (i10 > idx10_) {  // um ajuste pequeno do relógio para trás não volta o intervalo
    // Fronteira de 10 min do relógio: o intervalo de 150/180 ciclos recomeça nela.
    if (acc150_.open) {
      acc150_.flags |= kFlagPartial;
      accEmit(acc150_, Level::Cycles150);
    }
    if (acc10_.open) {
      if (first10_) acc10_.flags |= kFlagPartial;
      accEmit(acc10_, Level::Min10);
    }
    first10_ = false;
    idx10_ = i10;
    const int64_t i2h = (int64_t)floor(ms / 7200000);
    if (i2h > idx2h_) {
      if (acc2h_.open) {
        if (first2h_) acc2h_.flags |= kFlagPartial;
        accEmit(acc2h_, Level::Hour2);
      }
      first2h_ = false;
      idx2h_ = i2h;
    }
  }
  accAdd(acc150_, w.rms, w.rmsLL, w.harm, w.thd, w.p, w.q1, w.s, w.u2, w.u0, w.start, w.n, w.flags);
  if (acc150_.count == 15) accEmit(acc150_, Level::Cycles150);
  accAdd(acc10_, w.rms, w.rmsLL, w.harm, w.thd, w.p, w.q1, w.s, w.u2, w.u0, w.start, w.n, w.flags);
}

void Engine::frequencyTick() {
  Frequency f{freqStart_, 0, 0, freqFlags_};
  if (freqCount_ >= 2 && freqLast_ > freqFirst_) {
    f.cycles = (uint16_t)(freqCount_ - 1);
    f.hz = (float)(f.cycles * (double)cfg_.fs / (freqLast_ - freqFirst_));
  } else {
    f.flags |= kFlagNoSync;
  }
  if (out_) out_->onFrequency(f);
  freqStart_ = freqEnd_;
  // Próxima fronteira do relógio, sem acumular arredondamento.
  freqEndMs_ += 10000;
  freqEnd_ = sampleAtMs(freqEndMs_);
  if (freqEnd_ <= freqStart_) freqEnd_ = freqStart_ + 1;
  freqCount_ = 0;
  freqFlags_ = synced_ ? 0 : kFlagNoSync;
}

}  // namespace pq
