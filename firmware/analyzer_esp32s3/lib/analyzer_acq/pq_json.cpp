#include "pq_json.h"

#include <math.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

namespace pqjson {
namespace {

// Escritor que para de escrever (e passa a falhar) quando o buffer acaba.
struct Out {
  char *p;
  size_t cap, len;
  bool ok;
  void f(const char *fmt, ...) {
    if (!ok) return;
    va_list args;
    va_start(args, fmt);
    const int n = vsnprintf(p + len, cap - len, fmt, args);
    va_end(args);
    if (n < 0 || (size_t)n >= cap - len) ok = false;
    else len += (size_t)n;
  }
  void arr(const char *name, const float *v, unsigned n, unsigned stride = 1) {
    f(",\"%s\":[", name);
    for (unsigned i = 0; i < n; ++i) f("%s%.6g", i ? "," : "", (double)v[i * stride]);
    f("]");
  }
  void raw(char c) {
    if (!ok) return;
    if (len + 1 >= cap) {
      ok = false;
      return;
    }
    p[len++] = c;
    p[len] = 0;
  }
  size_t end() {
    f("}\r\n");
    return ok ? len : 0;
  }
};

// base64 incremental (RFC 4648, com '=' no fim).
struct Base64 {
  Out &o;
  uint8_t buf[3];
  unsigned have = 0;
  static char sym(unsigned v) {
    return "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"[v & 63];
  }
  void byte(uint8_t b) {
    buf[have++] = b;
    if (have == 3) {
      o.raw(sym(buf[0] >> 2));
      o.raw(sym((buf[0] << 4) | (buf[1] >> 4)));
      o.raw(sym((buf[1] << 2) | (buf[2] >> 6)));
      o.raw(sym(buf[2]));
      have = 0;
    }
  }
  void finish() {
    if (!have) return;
    if (have == 1) buf[1] = 0;
    buf[2] = 0;
    o.raw(sym(buf[0] >> 2));
    o.raw(sym((buf[0] << 4) | (buf[1] >> 4)));
    o.raw(have == 2 ? sym(buf[1] << 2) : '=');
    o.raw('=');
    have = 0;
  }
};

const char *wiringName(pq::Wiring w) {
  switch (w) {
    case pq::Wiring::OnePhase: return "1p";
    case pq::Wiring::ThreePhase3W: return "3w";
    default: return "4w";
  }
}

const char *levelName(pq::Level level) {
  switch (level) {
    case pq::Level::Cycles150: return "150c";
    case pq::Level::Min10: return "10min";
    default: return "2h";
  }
}

template <typename T>
void common(Out &o, const T &x) {
  o.arr("v", x.rms, 4);
  o.arr("i", x.rms + pq::I1, 4);
  o.arr("vll", x.rmsLL, 3);
  o.arr("thd_v", x.thd, 3);
  o.arr("thd_i", x.thd + pq::I1, 3);
  o.arr("p", x.p, 3);
  o.arr("q1", x.q1, 3);
  o.arr("s", x.s, 3);
  o.f(",\"u2\":%.5g,\"u0\":%.5g", (double)x.u2, (double)x.u0);
}

}  // namespace

size_t info(const Info &i, char *out, size_t capacity) {
  Out o{out, capacity, 0, capacity > 0};
  o.f("{\"type\":\"pq_info\",\"device\":\"PRISMA-ANALYZER\",\"protocol\":%u,\"firmware\":\"%s\","
      "\"method\":\"IEC 61000-4-30 classe S\",\"fs\":%.6g,\"f_nominal\":%.6g,\"udin\":%.6g,\"wiring\":\"%s\","
      "\"pga_v\":%u,\"pga_i\":%u,\"channels\":[\"V1\",\"V2\",\"V3\",\"VPE\",\"I1\",\"I2\",\"I3\",\"IN\"]",
      kProtocol, i.firmware, (double)i.fs, (double)i.fNominal, (double)i.uDin, wiringName(i.wiring),
      (unsigned)i.pgaV, (unsigned)i.pgaI);
  return o.end();
}

size_t window(const pq::Window &w, float fs, char *out, size_t capacity) {
  Out o{out, capacity, 0, capacity > 0};
  o.f("{\"type\":\"pq_window\",\"seq\":%lu,\"start\":%llu,\"n\":%u,\"dur\":%.7g,\"cycles\":%u,\"flags\":%u,"
      "\"hz\":%.7g",
      (unsigned long)w.seq, (unsigned long long)w.start, (unsigned)w.n, (double)(w.length / fs), (unsigned)w.cycles,
      (unsigned)w.flags, (double)w.freq);
  common(o, w);
  // Fundamentais (RMS, fase absoluta na janela): V1 V2 V3 VPE I1 I2 I3 IN.
  o.f(",\"fund\":[");
  for (unsigned c = 0; c < pq::kCh; ++c) {
    o.f("%s[%.6g,%.6g]", c ? "," : "", (double)w.fund[c].re, (double)w.fund[c].im);
  }
  o.f("]");
  return o.end();
}

size_t wave(const pq::Window &w, const float *rows, uint32_t n, float fs, char *out, size_t capacity) {
  uint32_t m = (uint32_t)lroundf(2 * fs / (w.freq > 1 ? w.freq : 60));  // 2 ciclos
  if (m > n) m = n;
  const uint32_t step = (m + kWavePoints - 1) / kWavePoints;
  const uint32_t points = (m + step - 1) / step;
  float peak[pq::kCh] = {0};
  for (uint32_t i = 0; i < m; i += step) {
    for (unsigned c = 0; c < pq::kCh; ++c) {
      const float a = fabsf(rows[(size_t)i * pq::kCh + c]);
      if (a > peak[c]) peak[c] = a;
    }
  }
  float scale[pq::kCh];
  for (unsigned c = 0; c < pq::kCh; ++c) scale[c] = peak[c] > 0 ? peak[c] / 32767.0f : 1e-9f;
  Out o{out, capacity, 0, capacity > 0};
  o.f("{\"type\":\"pq_wave\",\"seq\":%lu,\"start\":%llu,\"fs\":%.7g,\"n\":%lu", (unsigned long)w.seq,
      (unsigned long long)w.start, (double)(fs / step), (unsigned long)points);
  o.arr("scale", scale, pq::kCh);
  o.f(",\"data\":\"");
  Base64 b64{o, {0, 0, 0}};
  for (uint32_t i = 0; i < m; i += step) {
    for (unsigned c = 0; c < pq::kCh; ++c) {
      const long v = lroundf(rows[(size_t)i * pq::kCh + c] / scale[c]);
      const int16_t q = (int16_t)(v > 32767 ? 32767 : v < -32767 ? -32767 : v);
      b64.byte((uint8_t)(q & 0xFF));  // int16 LE, amostra a amostra (8 canais intercalados)
      b64.byte((uint8_t)((uint16_t)q >> 8));
    }
  }
  b64.finish();
  o.f("\"");
  return o.end();
}

bool parseCommand(const char *line, Command &out) {
  out = Command{};
  const char *cmd = strstr(line, "\"cmd\"");
  if (!cmd) return false;
  cmd = strchr(cmd + 5, ':');
  if (!cmd) return false;
  while (*++cmd == ' ') {
  }
  if (strncmp(cmd, "\"info\"", 6) == 0) {
    out.cmd = Cmd::Info;
    return true;
  }
  if (strncmp(cmd, "\"wave\"", 6) == 0) {
    const char *every = strstr(line, "\"every\"");
    if (!every || !(every = strchr(every + 7, ':'))) return false;
    const long v = strtol(every + 1, nullptr, 10);
    if (v < 0 || v > 1000) return false;
    out.cmd = Cmd::Wave;
    out.every = (int32_t)v;
    return true;
  }
  return false;
}

size_t aggregate(const pq::Aggregate &a, char *out, size_t capacity) {
  Out o{out, capacity, 0, capacity > 0};
  o.f("{\"type\":\"pq_agg\",\"level\":\"%s\",\"start\":%llu,\"samples\":%lu,\"count\":%u,\"flags\":%u",
      levelName(a.level), (unsigned long long)a.start, (unsigned long)a.samples, (unsigned)a.count,
      (unsigned)a.flags);
  common(o, a);
  // Harmônicas 1..50 (RMS) de V1..V3 e I1..I3.
  o.f(",\"h_v\":[");
  for (unsigned k = 0; k < 3; ++k) {
    o.f("%s[", k ? "," : "");
    for (unsigned h = 1; h <= pq::kMaxH; ++h) o.f("%s%.5g", h > 1 ? "," : "", (double)a.harm[k][h]);
    o.f("]");
  }
  o.f("],\"h_i\":[");
  for (unsigned k = 0; k < 3; ++k) {
    o.f("%s[", k ? "," : "");
    for (unsigned h = 1; h <= pq::kMaxH; ++h) o.f("%s%.5g", h > 1 ? "," : "", (double)a.harm[pq::I1 + k][h]);
    o.f("]");
  }
  o.f("]");
  return o.end();
}

size_t event(const pq::Event &e, float fs, char *out, size_t capacity) {
  static const char *names[] = {"dip", "swell", "interruption"};
  Out o{out, capacity, 0, capacity > 0};
  o.f("{\"type\":\"pq_event\",\"kind\":\"%s\",\"channel\":%u,\"start\":%llu,\"duration_ms\":%.1f,\"extreme_pct\":%.4g",
      names[(int)e.type], (unsigned)e.channel, (unsigned long long)e.start, e.duration * 1000.0 / fs,
      (double)e.extremePct);
  return o.end();
}

size_t frequency(const pq::Frequency &f, char *out, size_t capacity) {
  Out o{out, capacity, 0, capacity > 0};
  o.f("{\"type\":\"pq_freq\",\"start\":%llu,\"hz\":%.7g,\"cycles\":%u,\"flags\":%u", (unsigned long long)f.start,
      (double)f.hz, (unsigned)f.cycles, (unsigned)f.flags);
  return o.end();
}

}  // namespace pqjson
