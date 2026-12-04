#include "analyzer_acq.h"

namespace acq {

void combine(const ads131m::Frame &fi, const ads131m::Frame &fv, bool missed, Raw &out, Counters &counters) {
  uint8_t flags = missed ? pq::kFlagAdc : 0;
  if (!fi.crcOk) {
    flags |= pq::kFlagAdc;
    ++counters.crcI;
  }
  if (!fv.crcOk) {
    flags |= pq::kFlagAdc;
    ++counters.crcV;
  } else if ((fv.response & ads131m::kStatusDrdyMask) != 0x0F) {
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
}

void toVolts(const Raw &raw, const uint8_t gains[pq::kCh], float volts[pq::kCh]) {
  constexpr float kLsb = kFullScaleV / 8388608.0f;
  for (unsigned c = 0; c < pq::kCh; ++c) volts[c] = (float)raw.code[c] * kLsb / (float)gains[c];
}

}  // namespace acq
