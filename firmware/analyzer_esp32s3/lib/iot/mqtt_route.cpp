#include "mqtt_route.h"

#include <cstdio>
#include <cstring>

namespace iot {
namespace {

// Valor de texto de "chave":"valor" (só o primeiro), sem aspas. Devolve o tamanho, 0 se não achar.
size_t textField(const char *line, size_t len, const char *key, const char **value) {
  char pat[32];
  const int k = snprintf(pat, sizeof pat, "\"%s\":\"", key);
  if (k <= 0 || static_cast<size_t>(k) >= sizeof pat) return 0;
  for (size_t i = 0; i + k <= len; ++i) {
    if (memcmp(line + i, pat, k) != 0) continue;
    const char *v = line + i + k;
    size_t n = 0;
    while (v + n < line + len && v[n] != '"') ++n;
    if (v + n >= line + len) return 0;
    *value = v;
    return n;
  }
  return 0;
}

bool intField(const char *line, size_t len, const char *key, long *out) {
  char pat[32];
  const int k = snprintf(pat, sizeof pat, "\"%s\":", key);
  if (k <= 0 || static_cast<size_t>(k) >= sizeof pat) return false;
  for (size_t i = 0; i + k < len; ++i) {
    if (memcmp(line + i, pat, k) != 0) continue;
    size_t j = i + k;
    bool neg = false;
    if (line[j] == '-') neg = true, ++j;
    if (j >= len || line[j] < '0' || line[j] > '9') return false;
    long v = 0;
    while (j < len && line[j] >= '0' && line[j] <= '9' && v < 100000000) v = v * 10 + (line[j++] - '0');
    *out = neg ? -v : v;
    return true;
  }
  return false;
}

bool is(const char *v, size_t n, const char *s) { return n == strlen(s) && memcmp(v, s, n) == 0; }

void set(Route &r, const char *suffix, uint8_t qos, bool retain) {
  snprintf(r.suffix, sizeof r.suffix, "%s", suffix);
  r.qos = qos;
  r.retain = retain;
}

}  // namespace

size_t payloadLen(const char *line, size_t len) {
  while (len && (line[len - 1] == '\n' || line[len - 1] == '\r')) --len;
  return len;
}

bool Router::slow(uint32_t &last, bool &sent, uint32_t nowMs) {
  if (sent && nowMs - last < o_.slowPeriodMs) return false;
  last = nowMs;
  sent = true;
  return true;
}

bool Router::route(const char *line, size_t len, uint32_t nowMs, Route &r) {
  len = payloadLen(line, len);
  if (len < 2 || line[0] != '{') return false;
  const char *type = nullptr;
  const size_t tn = textField(line, len, "type", &type);
  if (!tn) return false;

  if (is(type, tn, "pq_info")) return set(r, "info", 1, true), true;
  if (is(type, tn, "pq_config")) return set(r, "config", 1, true), true;
  if (is(type, tn, "pq_event")) return set(r, "event", 1, false), true;
  if (is(type, tn, "pq_freq")) return set(r, "freq", 0, false), true;
  if (is(type, tn, "pq_sensor")) {
    long port = -1;
    if (!intField(line, len, "port", &port) || port < 0 || port > 99) return false;
    snprintf(r.suffix, sizeof r.suffix, "sensor/%ld", port);
    r.qos = 1;
    r.retain = true;
    return true;
  }
  if (is(type, tn, "pq_agg")) {
    const char *level = nullptr;
    const size_t ln = textField(line, len, "level", &level);
    if (is(level, ln, "10min")) return set(r, "agg/10min", 1, false), true;
    if (is(level, ln, "2h")) return set(r, "agg/2h", 1, false), true;
    if (is(level, ln, "150c") && o_.agg3s) return set(r, "agg/150c", 0, false), true;
    return false;
  }
  if (is(type, tn, "pq_window")) return o_.windows && (set(r, "window", 0, false), true);
  if (is(type, tn, "status")) return slow(lastStatus_, statusSent_, nowMs) && (set(r, "status", 0, false), true);
  if (is(type, tn, "pq_selftest"))
    return slow(lastSelfTest_, selfTestSent_, nowMs) && (set(r, "selftest", 0, false), true);
  return false;  // pq_wave, pq_ack: resposta a quem pediu
}

size_t topic(const char *prefix, const char *serial, const char *suffix, char *out, size_t cap) {
  const int n = snprintf(out, cap, "%s/%s/%s", prefix, serial, suffix);
  return n > 0 && static_cast<size_t>(n) < cap ? static_cast<size_t>(n) : 0;
}

}  // namespace iot
