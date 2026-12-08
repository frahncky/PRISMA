#include "analyzer_acq.h"

namespace acq {

void combine(const ads131m::Frame &fi, const ads131m::Frame &fv, bool missed, Raw &out, Counters &counters,
             bool ackV) {
  uint8_t flags = missed ? pq::kFlagAdc : 0;
  if (!fi.crcOk) {
    flags |= pq::kFlagAdc;
    ++counters.crcI;
  }
  if (!fv.crcOk) {
    flags |= pq::kFlagAdc;
    ++counters.crcV;
  } else if (!ackV && (fv.response & 0xFFu) != ads131m::drdyAll(fv.channels)) {
    flags |= pq::kFlagAdc;  // o ADC de tensão não tinha dado novo: perdeu o sincronismo
    ++counters.notReadyV;
  }
  for (unsigned ch = 0; ch < ads131m::kChannels; ++ch) {
    out.code[ch] = fv.data[ch];
    out.code[ads131m::kChannels + ch] = fi.data[ch];
  }
  for (unsigned c = 0; c < pq::kCh; ++c) {
    if (out.code[c] >= kOverrange || out.code[c] <= -kOverrange) {
      flags |= pq::kFlagOverrange;
      ++counters.overrange;
      break;
    }
  }
  out.flags = flags;
  out.pga[0] = out.pga[1] = out.pga[2] = 0;
}

void toVolts(const Raw &raw, float volts[pq::kCh]) {
  constexpr float kLsb = kFullScaleV / 8388608.0f;
  for (unsigned c = 0; c < pq::kCh; ++c) volts[c] = (float)raw.code[c] * kLsb / (float)gainOf(raw, c);
}

uint32_t packPga(const uint8_t gains[pq::kCh]) {
  uint32_t packed = 0;
  for (unsigned c = 0; c < pq::kCh; ++c) {
    const int code = ads131m::gainCode(gains[c]);
    if (code < 0) return 0;
    packed |= (uint32_t)code << (3 * c);
  }
  return packed | 0x1000000u;  // válido (todos com ganho 1 daria 0)
}

unsigned gainOf(uint32_t packed, unsigned ch) { return 1u << ((packed >> (3 * ch)) & 7u); }

unsigned gainOf(const Raw &raw, unsigned ch) {
  const uint32_t packed = raw.pga[0] | ((uint32_t)raw.pga[1] << 8) | ((uint32_t)raw.pga[2] << 16);
  return gainOf(packed, ch);
}

void stampPga(Raw &raw, uint32_t packed) {
  raw.pga[0] = (uint8_t)packed;
  raw.pga[1] = (uint8_t)(packed >> 8);
  raw.pga[2] = (uint8_t)(packed >> 16);
}

namespace {

// Os 4 ganhos de um ADC (first = 0: tensão, 4: corrente) mudaram?
bool differs(uint32_t a, uint32_t b, unsigned first) {
  const uint32_t mask = 0xFFFu << (3 * first);
  return ((a ^ b) & mask) != 0;
}

size_t gainFrame(uint32_t packed, unsigned first, uint8_t *tx, size_t frameBytes) {
  unsigned g[ads131m::kChannels];
  for (unsigned k = 0; k < ads131m::kChannels; ++k) g[k] = gainOf(packed, first + k);
  const uint16_t words[] = {ads131m::wreg(ads131m::kRegGain, 1), ads131m::gainReg(g)};
  return ads131m::buildFrame(3, words, 2, frameBytes / 3, tx, frameBytes);  // 6 ou 10 palavras
}

}  // namespace

void PgaSwitch::begin(uint32_t packed) {
  active_ = next_ = packed;
  sentV_ = sentI_ = awaitV_ = awaitI_ = false;
  settle_ = 0;
}

void PgaSwitch::prepare(uint32_t target, uint8_t *txI, uint8_t *txV, size_t frameBytes) {
  awaitV_ = sentV_;
  awaitI_ = sentI_;
  sentV_ = sentI_ = false;
  for (size_t k = 0; k < frameBytes; ++k) txI[k] = txV[k] = 0;
  if (!target || target == active_) return;
  sentV_ = differs(target, active_, 0) && gainFrame(target, 0, txV, frameBytes) > 0;
  sentI_ = differs(target, active_, 4) && gainFrame(target, 4, txI, frameBytes) > 0;
  next_ = target;
}

void PgaSwitch::finish(const ads131m::Frame &fi, const ads131m::Frame &fv, Raw &raw, Counters &counters) {
  const uint16_t ack = ads131m::wregAck(ads131m::kRegGain, 1);
  if ((awaitV_ && fv.crcOk && fv.response != ack) || (awaitI_ && fi.crcOk && fi.response != ack)) {
    ++counters.gainErr;  // o ADC não confirmou: o ganho real é incerto
    raw.flags |= pq::kFlagAdc;
  }
  stampPga(raw, active_);  // esta amostra foi convertida antes do WREG deste quadro
  if (settle_) {
    raw.flags |= pq::kFlagAdc;
    --settle_;
  }
  if (sentV_ || sentI_) {
    active_ = next_;
    settle_ = kPgaSettle;
  }
}

bool DiagAcc::add(const ads131m::Frame &fv, const ads131m::Frame &fi, uint8_t flags, DiagBlock &out) {
  if (fv.channels < ads131m::kMaxChannels || fi.channels < ads131m::kMaxChannels) return false;
  if (flags & pq::kFlagAdc) {
    ++cur_.bad;  // CRC, DRDY ou troca de ganho: a amostra não entra nas somas
  } else {
    for (unsigned k = 0; k < kDiagPerAdc; ++k) {
      const int64_t v = fv.data[ads131m::kChannels + k], i = fi.data[ads131m::kChannels + k];
      cur_.sum[k] += v;
      cur_.sum2[k] += (uint64_t)(v * v);
      cur_.sum[kDiagPerAdc + k] += i;
      cur_.sum2[kDiagPerAdc + k] += (uint64_t)(i * i);
    }
    ++cur_.n;
  }
  if (cur_.n + cur_.bad < kDiagBlock) return false;
  cur_.seq = seq_++;
  out = cur_;
  cur_ = DiagBlock{};
  return true;
}

}  // namespace acq
