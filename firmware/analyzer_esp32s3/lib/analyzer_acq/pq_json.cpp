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

// Valor de uma chave ("chave": ...) numa linha JSON simples, sem aninhamento.
const char *valueOf(const char *line, const char *key) {
  char quoted[24];
  const int n = snprintf(quoted, sizeof quoted, "\"%s\"", key);
  if (n <= 0 || (size_t)n >= sizeof quoted) return nullptr;
  for (const char *p = strstr(line, quoted); p; p = strstr(p, quoted)) {
    p += n;
    while (*p == ' ') ++p;
    if (*p != ':') continue;  // o texto apareceu como valor, não como chave
    ++p;
    while (*p == ' ') ++p;
    return p;
  }
  return nullptr;
}

// Número (ponto decimal); NAN se a chave não veio; false se veio malformada.
bool number(const char *line, const char *key, double &out) {
  out = NAN;
  const char *p = valueOf(line, key);
  if (!p) return true;
  char *end = nullptr;
  out = strtod(p, &end);
  if (end == p || !isfinite(out)) return false;
  while (*end == ' ') ++end;
  return *end == ',' || *end == '}';
}

// Texto entre aspas, sem escapes; false se malformado ou longo demais.
bool text(const char *line, const char *key, char *out, size_t capacity, bool &present) {
  present = false;
  out[0] = 0;
  const char *p = valueOf(line, key);
  if (!p) return true;
  if (*p != '"') return false;
  ++p;
  size_t len = 0;
  while (*p && *p != '"') {
    if (*p == 0x5C || len + 1 >= capacity) return false;
    out[len++] = *p++;
  }
  out[len] = 0;
  present = *p == '"';
  return present;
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

void utc(Out &o, double utcMs) {
  if (utcMs >= 0) o.f(",\"utc\":%.0f", utcMs);
}

}  // namespace

size_t info(const Info &i, char *out, size_t capacity) {
  Out o{out, capacity, 0, capacity > 0};
  o.f("{\"type\":\"pq_info\",\"device\":\"PRISMA-ANALYZER\",\"protocol\":%u,\"firmware\":\"%s\","
      "\"method\":\"IEC 61000-4-30 classe S\",\"fs\":%.6g,\"f_nominal\":%.6g,\"udin\":%.6g,\"wiring\":\"%s\","
      "\"pga_v\":%u,\"pga_i\":%u,\"channels\":[\"V1\",\"V2\",\"V3\",\"VPE\",\"I1\",\"I2\",\"I3\",\"IN\"]",
      kProtocol, i.firmware, (double)i.fs, (double)i.fNominal, (double)i.uDin, wiringName(i.wiring),
      (unsigned)i.pgaV, (unsigned)i.pgaI);
  o.f(",\"clock\":\"%s\",\"calibrated\":%d,\"cal_id\":\"%s\"", i.clock, i.calibrated ? 1 : 0, i.calId);
  if (i.pga) {
    o.f(",\"pga\":[");
    for (unsigned c = 0; c < pq::kCh; ++c) o.f("%s%u", c ? "," : "", (unsigned)i.pga[c]);
    o.f("]");
  }
  if (i.serial && i.serial[0]) o.f(",\"serial\":\"%s\"", i.serial);
  if (i.boot) o.f(",\"boot\":%lu", (unsigned long)i.boot);
  return o.end();
}

size_t window(const pq::Window &w, float fs, char *out, size_t capacity, double utcMs) {
  Out o{out, capacity, 0, capacity > 0};
  o.f("{\"type\":\"pq_window\",\"seq\":%lu,\"start\":%llu,\"n\":%u,\"dur\":%.7g,\"cycles\":%u,\"flags\":%u,"
      "\"hz\":%.7g",
      (unsigned long)w.seq, (unsigned long long)w.start, (unsigned)w.n, (double)(w.length / fs), (unsigned)w.cycles,
      (unsigned)w.flags, (double)w.freq);
  utc(o, utcMs);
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

const char *cmdName(Cmd c) {
  switch (c) {
    case Cmd::Info: return "info";
    case Cmd::Wave: return "wave";
    case Cmd::Config: return "config";
    case Cmd::Set: return "set";
    case Cmd::Save: return "save";
    case Cmd::Defaults: return "defaults";
    case Cmd::Time: return "time";
    case Cmd::Sensors: return "sensors";
    case Cmd::SensorData: return "sensor_data";
    case Cmd::SensorWrite: return "sensor_write";
    case Cmd::Power: return "power";
    case Cmd::Hmi: return "hmi";
    default: return "";
  }
}

// Exatamente 2·n dígitos hex (maiúsculos ou minúsculos).
static bool fromHex(const char *s, uint8_t *out, size_t n) {
  if (strlen(s) != 2 * n) return false;
  for (size_t i = 0; i < 2 * n; ++i) {
    const char ch = s[i];
    const int d = ch >= '0' && ch <= '9' ? ch - '0' : ch >= 'a' && ch <= 'f' ? ch - 'a' + 10
                : ch >= 'A' && ch <= 'F' ? ch - 'A' + 10 : -1;
    if (d < 0) return false;
    out[i / 2] = (uint8_t)(i % 2 ? out[i / 2] | d : d << 4);
  }
  return true;
}

void SensorUpload::add(const Command &c) {
  if (c.cmd != Cmd::SensorData) return;
  if (c.off == 0) have_ = 0;
  memcpy(raw_ + c.off, c.data, Command::kChunk);
  have_ |= (uint8_t)(1u << (c.off / Command::kChunk));
}

const char *SensorUpload::ready() const {
  if (have_ != (1u << (sensor::kSize / Command::kChunk)) - 1) return "registro incompleto (sensor_data)";
  sensor::Record r;
  return sensor::parse(raw_, r);
}

bool parseCommand(const char *line, Command &out) {
  out = Command{};
  char name[16];
  bool present = false;
  if (!text(line, "cmd", name, sizeof name, present) || !present) return false;
  static const Cmd all[] = {Cmd::Info, Cmd::Wave,     Cmd::Config, Cmd::Set,
                            Cmd::Save, Cmd::Defaults, Cmd::Time,   Cmd::Sensors,
                            Cmd::SensorData, Cmd::SensorWrite, Cmd::Power, Cmd::Hmi};
  for (Cmd c : all)
    if (strcmp(name, cmdName(c)) == 0) out.cmd = c;
  double v;
  switch (out.cmd) {
    case Cmd::Info:
    case Cmd::Config:
    case Cmd::Defaults:
    case Cmd::Sensors:
      return true;
    case Cmd::Wave:
      if (!number(line, "every", v) || !(v >= 0 && v <= 1000) || v != floor(v)) break;
      out.every = (int32_t)v;
      return true;
    case Cmd::Time:
      if (!number(line, "unix_ms", v) || !(v >= 1e12 && v < 1e14) || v != floor(v)) break;
      out.unixMs = (int64_t)v;
      return true;
    case Cmd::Save:
      if (!text(line, "id", out.id, sizeof out.id, present)) break;
      return true;
    case Cmd::Power:
    case Cmd::Hmi:
      if (!number(line, out.cmd == Cmd::Power ? "off" : "on", v) || !(v == 0 || v == 1)) break;
      out.flag = (int8_t)v;
      return true;
    case Cmd::SensorData: {
      char hex[2 * Command::kChunk + 1];
      if (!number(line, "off", v) || !(v >= 0 && v < sensor::kSize) || v != floor(v) ||
          (unsigned)v % Command::kChunk)
        break;
      if (!text(line, "hex", hex, sizeof hex, present) || !present || !fromHex(hex, out.data, Command::kChunk)) break;
      out.off = (uint8_t)v;
      return true;
    }
    case Cmd::SensorWrite: {
      char rom[17];
      uint8_t b[8];
      if (!number(line, "port", v) || !(v >= 0 && v < sensor::kPorts) || v != floor(v)) break;
      if (!text(line, "rom", rom, sizeof rom, present) || !present || !fromHex(rom, b, 8)) break;
      out.port = (int8_t)v;
      for (int k = 0; k < 8; ++k) out.rom = out.rom << 8 | b[k];  // como a ROM sai no pq_sensor
      if (!out.rom) break;
      return true;
    }
    case Cmd::Set: {
      double scale, offset, delay, fNominal, uDin, pga, rog, fromSensor, divTc;
      if (!number(line, "ch", v) || !number(line, "scale", scale) || !number(line, "offset", offset) ||
          !number(line, "delay_us", delay) || !number(line, "f_nominal", fNominal) || !number(line, "udin", uDin) ||
          !number(line, "pga", pga) || !number(line, "rogowski", rog) || !number(line, "from_sensor", fromSensor) ||
          !number(line, "div_tc", divTc))
        break;
      if (!isnan(rog)) {
        if (rog != 0 && rog != 1) break;
        out.rogowski = (int8_t)rog;
      }
      if (!isnan(fromSensor)) {
        if (fromSensor != 0 && fromSensor != 1) break;
        out.fromSensor = (int8_t)fromSensor;
      }
      out.divTc = (float)divTc;
      if (!isnan(pga)) {
        if (!(pga >= 1 && pga <= 128) || pga != floor(pga)) break;
        out.pga = (uint8_t)pga;
      }
      if (!isnan(v)) {
        if (!(v >= 0 && v < pq::kCh) || v != floor(v)) break;
        out.ch = (int8_t)v;
      }
      out.scale = (float)scale;
      out.offset = (float)offset;
      out.delayUs = (float)delay;
      out.fNominal = (float)fNominal;
      out.uDin = (float)uDin;
      char wiring[4];
      if (!text(line, "wiring", wiring, sizeof wiring, present)) break;
      if (present) {
        out.wiring = strcmp(wiring, "1p") == 0 ? 1 : strcmp(wiring, "3w") == 0 ? 3 : strcmp(wiring, "4w") == 0 ? 4 : 0;
        if (!out.wiring) break;
      }
      return true;
    }
    default:
      break;
  }
  out = Command{};
  return false;
}

const char *applySet(const Command &c, cal::Settings &s) {
  if (c.cmd != Cmd::Set) return "nao e set";
  const bool channel =
      !isnan(c.scale) || !isnan(c.offset) || !isnan(c.delayUs) || c.pga || c.rogowski >= 0 || c.fromSensor >= 0;
  const bool measure = !isnan(c.fNominal) || !isnan(c.uDin) || c.wiring || !isnan(c.divTc);
  if (!channel && !measure) return "nada para mudar";
  if (channel && c.ch < 0) return "falta ch";
  if (c.rogowski >= 0 && c.ch < pq::I1) return "rogowski so nas correntes (ch 4..7)";
  if (c.fromSensor >= 0 && c.ch < pq::I1) return "from_sensor so nas correntes (ch 4..7)";
  if (c.fromSensor == 0 && isnan(c.scale)) return "from_sensor 0 exige scale";
  cal::Settings next = s;
  if (channel) {
    pq::ChannelCal &k = next.ch[c.ch];
    if (c.rogowski >= 0 && cal::fromSensor(next, c.ch) && c.fromSensor != 0) return "tipo de sensor vem da EEPROM";
    if (c.fromSensor >= 0 && c.fromSensor != (int8_t)cal::fromSensor(next, c.ch)) {
      // Troca de modo: a escala muda de significado (A/V do sistema <-> V/V da entrada).
      cal::setFromSensor(next, c.ch, c.fromSensor);
      if (c.fromSensor) {
        k.scale = 1;
        k.delayUs = 0;
      }
      next.calPga[c.ch] = next.pga[c.ch];
    }
    if (!isnan(c.scale)) k.scale = c.scale;
    if (!isnan(c.offset)) k.offset = c.offset;
    if (!isnan(c.delayUs)) k.delayUs = c.delayUs;
    if (c.pga) next.pga[c.ch] = c.pga;
    if (c.rogowski >= 0) cal::setRogowski(next, c.ch, c.rogowski);
    if (!isnan(c.scale)) {  // a escala nova vale para o ganho e o sensor em uso
      next.calPga[c.ch] = next.pga[c.ch];
      if (c.ch >= pq::I1) {
        const uint8_t bit = (uint8_t)(1u << (c.ch - pq::I1 + 4));
        next.sensor = cal::rogowski(next, c.ch) ? (uint8_t)(next.sensor | bit) : (uint8_t)(next.sensor & ~bit);
      }
    }
  }
  if (!isnan(c.fNominal)) next.fNominal = c.fNominal;
  if (!isnan(c.uDin)) next.uDin = c.uDin;
  if (c.wiring) next.wiring = c.wiring;
  if (!isnan(c.divTc)) next.divTcPpm = c.divTc;
  if (const char *why = cal::check(next)) return why;
  s = next;
  return nullptr;
}

size_t config(const cal::Settings &s, bool saved, char *out, size_t capacity, const pq::Config *applied,
              cal::Effect fx) {
  Out o{out, capacity, 0, capacity > 0};
  o.f("{\"type\":\"pq_config\",\"saved\":%d,\"cal_id\":\"%s\",\"cal_utc\":%lld,\"f_nominal\":%.6g,\"udin\":%.6g,"
      "\"wiring\":\"%s\"",
      saved ? 1 : 0, s.id, (long long)s.whenMs, (double)s.fNominal, (double)s.uDin,
      wiringName(cal::wiringOf(s.wiring)));
  float v[pq::kCh];
  for (unsigned c = 0; c < pq::kCh; ++c) v[c] = s.ch[c].scale;
  o.f(",\"scale\":[");
  for (unsigned c = 0; c < pq::kCh; ++c) o.f("%s%.9g", c ? "," : "", (double)v[c]);  // escala com 9 dígitos
  o.f("]");
  for (unsigned c = 0; c < pq::kCh; ++c) v[c] = s.ch[c].offset;
  o.arr("offset", v, pq::kCh);
  for (unsigned c = 0; c < pq::kCh; ++c) v[c] = s.ch[c].delayUs;
  o.arr("delay_us", v, pq::kCh);
  o.f(",\"pga\":[");
  for (unsigned c = 0; c < pq::kCh; ++c) o.f("%s%u", c ? "," : "", (unsigned)s.pga[c]);
  o.f("],\"cal_pga\":[");
  for (unsigned c = 0; c < pq::kCh; ++c) o.f("%s%u", c ? "," : "", (unsigned)s.calPga[c]);
  o.f("],\"rogowski\":[");
  for (unsigned c = 0; c < pq::kCh; ++c) o.f("%s%d", c ? "," : "", cal::rogowski(s, c) ? 1 : 0);
  o.f("],\"cal_rogowski\":[");
  for (unsigned c = 0; c < pq::kCh; ++c) o.f("%s%d", c ? "," : "", cal::calRogowski(s, c) ? 1 : 0);
  o.f("]");
  for (unsigned c = 0; c < pq::kCh; ++c) v[c] = cal::rangeRms(s, c, applied);
  o.arr("range", v, pq::kCh);
  o.f(",\"from_sensor\":[");
  for (unsigned c = 0; c < pq::kCh; ++c) o.f("%s%d", c ? "," : "", cal::fromSensor(s, c) ? 1 : 0);
  o.f("],\"sensor_missing\":[");
  for (unsigned c = 0; c < pq::kCh; ++c) o.f("%s%d", c ? "," : "", (fx.missing >> c) & 1);
  o.f("],\"sensor_changed\":[");
  for (unsigned c = 0; c < pq::kCh; ++c) o.f("%s%d", c ? "," : "", (fx.changed >> c) & 1);
  o.f("],\"sensor_overrange\":[");  // i_max do sensor acima do fundo de escala do canal
  for (unsigned c = 0; c < pq::kCh; ++c) o.f("%s%d", c ? "," : "", (fx.overrange >> c) & 1);
  o.f("],\"lin_points\":[");  // pontos da correção por corrente em uso (do sensor)
  for (unsigned c = 0; c < pq::kCh; ++c) o.f("%s%u", c ? "," : "", applied ? (unsigned)applied->lin[c].n : 0u);
  o.f("],\"cal_rom\":[");
  for (unsigned k = 0; k < cal::kPorts; ++k) {
    if (s.calRom[k]) o.f("%s\"%016llX\"", k ? "," : "", (unsigned long long)s.calRom[k]);
    else o.f("%s\"\"", k ? "," : "");
  }
  o.f("],\"div_tc\":%.6g,\"t_cal\":[", (double)s.divTcPpm);
  for (int k = 0; k < 2; ++k) {
    if (isnan(s.tCal[k])) o.f("%snull", k ? "," : "");
    else o.f("%s%.4g", k ? "," : "", (double)s.tCal[k]);
  }
  o.f("],\"r_cal\":[%.9g,%.9g]", (double)s.rCal[0], (double)s.rCal[1]);
  return o.end();
}

size_t selfTest(const selftest::SelfTest &t, const cal::Settings &s, char *out, size_t capacity) {
  Out o{out, capacity, 0, capacity > 0};
  // NAN vira null (sem medida).
  auto list = [&](const char *name, const float *v, unsigned n, const char *fmt) {
    o.f(",\"%s\":[", name);
    for (unsigned i = 0; i < n; ++i) {
      o.f("%s", i ? "," : "");
      if (isfinite(v[i])) o.f(fmt, (double)v[i]);
      else o.f("null");
    }
    o.f("]");
  };
  float temp[2], ref[2], g[2], offset[4], noise[4];
  for (unsigned k = 0; k < selftest::kSides; ++k) {
    const selftest::Side &side = t.side(k);
    temp[k] = side.temp;
    ref[k] = side.ref;
    g[k] = t.gain(k, s.rCal[k]);
    for (unsigned c = 0; c < 2; ++c) {
      offset[2 * k + c] = side.offsetUv[c];
      noise[2 * k + c] = side.noiseUv[c];
    }
  }
  o.f("{\"type\":\"pq_selftest\",\"blocks\":%lu,\"bad\":%lu", (unsigned long)t.blocks(),
      (unsigned long)t.badSamples());
  list("t", temp, 2, "%.2f");
  list("ref", ref, 2, "%.7f");
  list("g", g, 2, "%.6f");
  list("offset_uv", offset, 4, "%.2f");
  list("noise_uv", noise, 4, "%.2f");
  return o.end();
}

size_t ack(const char *cmd, const char *error, char *out, size_t capacity) {
  Out o{out, capacity, 0, capacity > 0};
  o.f("{\"type\":\"pq_ack\",\"cmd\":\"%s\",\"ok\":%d", cmd, error ? 0 : 1);
  if (error) o.f(",\"error\":\"%s\"", error);
  return o.end();
}

size_t power(const char *event, const char *why, int inS, int on, char *out, size_t capacity) {
  Out o{out, capacity, 0, capacity > 0};
  o.f("{\"type\":\"pq_power\",\"event\":\"%s\"", event);
  if (inS >= 0) o.f(",\"in_s\":%d", inS);
  if (on >= 0) o.f(",\"on\":%d", on);
  if (why) o.f(",\"why\":\"%s\"", why);
  return o.end();
}

size_t sensorPort(unsigned port, const sensor::Port &p, char *out, size_t capacity) {
  static const char *types[] = {"", "ct_voltage", "ct_current", "rogowski", "rogowski_integrated"};
  Out o{out, capacity, 0, capacity > 0};
  o.f("{\"type\":\"pq_sensor\",\"port\":%u,\"ch\":%u,\"state\":\"%s\"", port, (unsigned)pq::I1 + port,
      sensor::stateName(p.state));
  if (p.rom) o.f(",\"rom\":\"%016llX\"", (unsigned long long)p.rom);
  if (p.why) o.f(",\"why\":\"%s\"", p.why);
  if (p.state == sensor::State::Identified) {
    const sensor::Record &r = p.record;
    o.f(",\"sensor\":\"%s\",\"model\":\"%s\",\"cert\":\"%s\",\"cal_utc\":%lu,\"ratio\":%.9g,\"delay_us\":%.6g,"
        "\"f_ref\":%u,\"i_nom\":%.6g,\"i_max\":%.6g,\"class\":%.4g,\"pga\":%u,\"points\":%u",
        types[(unsigned)r.type % 5], r.model, r.cert, (unsigned long)r.calUtc, (double)r.ratio, (double)r.delayUs,
        r.fRef, (double)r.iNom, (double)r.iMax, (double)r.classPct, r.pga, r.nPoints);
  }
  return o.end();
}

size_t aggregate(const pq::Aggregate &a, char *out, size_t capacity, double utcMs) {
  Out o{out, capacity, 0, capacity > 0};
  o.f("{\"type\":\"pq_agg\",\"level\":\"%s\",\"start\":%llu,\"samples\":%lu,\"count\":%u,\"flags\":%u",
      levelName(a.level), (unsigned long long)a.start, (unsigned long)a.samples, (unsigned)a.count,
      (unsigned)a.flags);
  utc(o, utcMs);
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

size_t event(const pq::Event &e, float fs, char *out, size_t capacity, double utcMs) {
  static const char *names[] = {"dip", "swell", "interruption"};
  Out o{out, capacity, 0, capacity > 0};
  o.f("{\"type\":\"pq_event\",\"kind\":\"%s\",\"channel\":%u,\"start\":%llu,\"duration_ms\":%.1f,\"extreme_pct\":%.4g",
      names[(int)e.type], (unsigned)e.channel, (unsigned long long)e.start, e.duration * 1000.0 / fs,
      (double)e.extremePct);
  utc(o, utcMs);
  return o.end();
}

size_t frequency(const pq::Frequency &f, char *out, size_t capacity, double utcMs) {
  Out o{out, capacity, 0, capacity > 0};
  o.f("{\"type\":\"pq_freq\",\"start\":%llu,\"hz\":%.7g,\"cycles\":%u,\"flags\":%u", (unsigned long long)f.start,
      (double)f.hz, (unsigned)f.cycles, (unsigned)f.flags);
  utc(o, utcMs);
  return o.end();
}

}  // namespace pqjson
