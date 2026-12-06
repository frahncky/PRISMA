#include "ads131m.h"

namespace ads131m {

uint32_t osrValue(Osr osr) { return 128u << static_cast<uint8_t>(osr); }

uint32_t dataRateMilliHz(Osr osr, uint32_t clkinHz) {
  // fMOD = fCLKIN / 2; taxa = fMOD / OSR. Em mHz, sem estourar 32 bits.
  const uint64_t num = static_cast<uint64_t>(clkinHz) * 1000u;
  return static_cast<uint32_t>(num / (2u * osrValue(osr)));
}

uint16_t clockReg(uint8_t channelMask, Osr osr) {
  return static_cast<uint16_t>((static_cast<uint16_t>(channelMask) << 8) | (static_cast<uint8_t>(osr) << 2) | 0x2u);
}

int gainCode(unsigned gain) {
  for (int code = 0; code < 8; ++code) {
    if (gain == (1u << code)) return code;
  }
  return -1;
}

uint16_t gainReg(const unsigned gains[kChannels]) {
  uint16_t value = 0;
  for (unsigned ch = 0; ch < kChannels; ++ch) {
    const int code = gainCode(gains[ch]);
    value = static_cast<uint16_t>(value | ((code < 0 ? 0 : code) << (4 * ch)));
  }
  return value;
}

uint16_t crc16(const uint8_t *data, size_t length, uint16_t crc) {
  for (size_t i = 0; i < length; ++i) {
    crc = static_cast<uint16_t>(crc ^ (static_cast<uint16_t>(data[i]) << 8));
    for (int bit = 0; bit < 8; ++bit) {
      crc = static_cast<uint16_t>((crc & 0x8000u) ? ((crc << 1) ^ 0x1021u) : (crc << 1));
    }
  }
  return crc;
}

size_t buildFrame(uint8_t wordBytes, const uint16_t *words, size_t nWords, size_t frameWords, uint8_t *out,
                  size_t capacity) {
  if (wordBytes < 2 || wordBytes > 4 || frameWords * wordBytes > capacity || nWords > frameWords) return 0;
  for (size_t i = 0; i < frameWords; ++i) {
    const uint16_t w = i < nWords ? words[i] : 0;
    uint8_t *p = out + i * wordBytes;
    p[0] = static_cast<uint8_t>(w >> 8);
    p[1] = static_cast<uint8_t>(w & 0xFFu);
    for (uint8_t b = 2; b < wordBytes; ++b) p[b] = 0;  // MSB alinhado: LSBs em zero
  }
  return frameWords * wordBytes;
}

bool parseFrame(const uint8_t *in, uint8_t wordBytes, Frame &out, unsigned channels) {
  if ((wordBytes != 2 && wordBytes != 3) || (channels != kChannels && channels != kMaxChannels)) return false;
  out.channels = static_cast<uint8_t>(channels);
  out.response = static_cast<uint16_t>((in[0] << 8) | in[1]);
  for (unsigned ch = channels; ch < kMaxChannels; ++ch) out.data[ch] = 0;
  for (unsigned ch = 0; ch < channels; ++ch) {
    const uint8_t *p = in + (1 + ch) * wordBytes;
    if (wordBytes == 2) {
      out.data[ch] = static_cast<int16_t>((p[0] << 8) | p[1]);
    } else {
      int32_t v = (static_cast<int32_t>(p[0]) << 16) | (p[1] << 8) | p[2];
      if (v & 0x800000) v -= 0x1000000;
      out.data[ch] = v;
    }
  }
  const uint8_t *c = in + (1 + channels) * wordBytes;
  out.crc = static_cast<uint16_t>((c[0] << 8) | c[1]);
  out.crcOk = crc16(in, (1u + channels) * wordBytes) == out.crc;
  return true;
}

}  // namespace ads131m
