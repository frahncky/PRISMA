#include "hmi_link.h"

namespace hmilink {

namespace {

int hexValue(char c) {
  if (c >= '0' && c <= '9') return c - '0';
  if (c >= 'A' && c <= 'F') return c - 'A' + 10;
  if (c >= 'a' && c <= 'f') return c - 'a' + 10;
  return -1;
}

// Próxima linha de data a partir de pos: [start, end) sem o fim de linha; pos vai além do \n.
bool nextLine(const uint8_t *data, size_t len, size_t &pos, size_t &start, size_t &end) {
  if (pos >= len) return false;
  start = pos;
  while (pos < len && data[pos] != '\n') ++pos;
  end = pos;
  if (pos < len) ++pos;  // o \n
  if (end > start && data[end - 1] == '\r') --end;
  return true;
}

}  // namespace

uint32_t crc32(const void *data, size_t n) {
  const uint8_t *p = static_cast<const uint8_t *>(data);
  uint32_t crc = 0xFFFFFFFFu;
  for (size_t i = 0; i < n; ++i) {
    crc ^= p[i];
    for (int b = 0; b < 8; ++b) crc = (crc >> 1) ^ (0xEDB88320u & (0u - (crc & 1u)));
  }
  return ~crc;
}

void suffix(const char *line, size_t n, char out[kSuffix]) {
  static const char kHex[] = "0123456789ABCDEF";
  const uint32_t crc = crc32(line, n);
  out[0] = '\t';
  for (int i = 0; i < 8; ++i) out[1 + i] = kHex[(crc >> (28 - 4 * i)) & 0x0F];
}

Check verify(const char *line, size_t &n) {
  if (n < kSuffix || line[n - kSuffix] != '\t') return Check::Missing;
  uint32_t want = 0;
  for (size_t i = n - 8; i < n; ++i) {
    const int v = hexValue(line[i]);
    if (v < 0) return Check::Bad;
    want = (want << 4) | (uint32_t)v;
  }
  const size_t body = n - kSuffix;
  if (crc32(line, body) != want) return Check::Bad;
  n = body;
  return Check::Ok;
}

size_t framedSize(const uint8_t *data, size_t len) {
  size_t pos = 0, start, end, total = 0;
  while (nextLine(data, len, pos, start, end))
    if (end > start) total += (end - start) + kSuffix + 2;
  return total;
}

void frame(const uint8_t *data, size_t len, Write write, void *context) {
  size_t pos = 0, start, end;
  while (nextLine(data, len, pos, start, end)) {
    if (end == start) continue;  // linha vazia: nada a mandar
    char tail[kSuffix + 2];
    suffix(reinterpret_cast<const char *>(data + start), end - start, tail);
    tail[kSuffix] = '\r';
    tail[kSuffix + 1] = '\n';
    write(data + start, end - start, context);
    write(reinterpret_cast<const uint8_t *>(tail), sizeof tail, context);
  }
}

}  // namespace hmilink
