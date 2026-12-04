#include "pq_json.h"

#include <stdarg.h>
#include <stdio.h>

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
  size_t end() {
    f("}\r\n");
    return ok ? len : 0;
  }
};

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

size_t window(const pq::Window &w, char *out, size_t capacity) {
  Out o{out, capacity, 0, capacity > 0};
  o.f("{\"type\":\"pq_window\",\"seq\":%lu,\"start\":%llu,\"n\":%u,\"flags\":%u,\"hz\":%.7g", (unsigned long)w.seq,
      (unsigned long long)w.start, (unsigned)w.n, (unsigned)w.flags, (double)w.freq);
  common(o, w);
  return o.end();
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
