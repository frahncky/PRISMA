#include "c6_app.h"

#include <cinttypes>
#include <cstdio>
#include <cstring>

#include "json_flat.h"

namespace c6 {
namespace {

// Monta um objeto JSON em out. Se não couber, ok() fica falso e nada deve ser enviado.
class Out {
 public:
  Out(char *b, size_t cap) : b_(b), cap_(cap) { raw("{"); }
  void str(const char *k, const char *v) {
    key(k);
    const size_t m = ok_ ? jsonQuote(v, b_ + n_, cap_ - n_) : 0;
    if (!m) ok_ = false;
    n_ += m;
  }
  void num(const char *k, long long v) {
    key(k);
    char t[24];
    std::snprintf(t, sizeof t, "%lld", v);
    raw(t);
  }
  void u64(const char *k, uint64_t v) {
    key(k);
    char t[24];
    std::snprintf(t, sizeof t, "%" PRIu64, v);
    raw(t);
  }
  void flag(const char *k, bool v) {
    key(k);
    raw(v ? "true" : "false");
  }
  size_t finish() {
    raw("}");
    return ok_ ? n_ : 0;
  }

 private:
  void raw(const char *s) {
    const size_t m = std::strlen(s);
    if (!ok_ || n_ + m >= cap_) {
      ok_ = false;
      return;
    }
    std::memcpy(b_ + n_, s, m + 1);
    n_ += m;
  }
  void key(const char *k) {
    if (first_) first_ = false;
    else raw(",");
    raw("\"");
    raw(k);
    raw("\":");
  }
  char *b_;
  size_t cap_, n_ = 0;
  bool ok_ = true, first_ = true;
};

iot::Options routerOptions(const Config &c) {
  iot::Options o;
  o.windows = c.windows;
  o.agg3s = c.agg3s;
  o.slowPeriodMs = c.slowS * 1000u;
  return o;
}

bool startsWith(const char *s, const char *p) { return std::strncmp(s, p, std::strlen(p)) == 0; }

// O tamanho sem o sufixo de CRC da UART ("\t" + 8 hex), se a linha vier com ele.
size_t withoutCrcSuffix(const char *s, size_t n) {
  if (n < 9 || s[n - 9] != '\t') return n;
  for (size_t i = n - 8; i < n; ++i) {
    const char c = s[i];
    if (!((c >= '0' && c <= '9') || (c >= 'A' && c <= 'F') || (c >= 'a' && c <= 'f'))) return n;
  }
  return n - 9;
}

}  // namespace

bool validSerial(const char *s) {
  size_t i = 0;
  for (; s[i]; ++i) {
    const char c = s[i];
    if (!((c >= '0' && c <= '9') || (c >= 'A' && c <= 'F'))) return false;
  }
  return i == 12;
}

App::App(Platform &p, const Config &saved) : p_(p), cfg_(saved), router_(routerOptions(saved)) {}

void App::start() {
  p_.startWifi(cfg_);
  if (cfg_.ssid[0] && cfg_.ntp[0]) p_.startNtp(cfg_.ntp);
  sendInfo();
}

void App::sendJson(uint8_t type, const char *json, size_t len) { p_.send(type, seq_++, json, len); }

void App::sendInfo() {
  Out o(out_, sizeof out_);
  o.str("type", "c6_info");
  o.str("fw", kFirmware);
  o.num("link", C6L_VERSION);
  o.str("mac", p_.mac());
  o.str("serial", serial_);
  o.str("ssid", cfg_.ssid);
  o.flag("pass_set", cfg_.pass[0] != '\0');
  o.str("mqtt_uri", cfg_.mqttUri);
  o.str("mqtt_user", cfg_.mqttUser);
  o.flag("mqtt_pass_set", cfg_.mqttPass[0] != '\0');
  o.flag("mqtt_ca_set", cfg_.mqttCa[0] != '\0');
  o.str("ntp", cfg_.ntp);
  o.str("prefix", cfg_.prefix);
  o.flag("windows", cfg_.windows);
  o.flag("agg3s", cfg_.agg3s);
  o.num("slow_s", cfg_.slowS);
  o.num("outbox_kb", cfg_.outboxKb);
  const size_t n = o.finish();
  if (n) sendJson(C6L_INFO, out_, n);
}

void App::sendStatus() {
  const Mqtt m = !mqttStarted_ ? Mqtt::Off : mqttUp_ ? Mqtt::Up : Mqtt::Down;
  Out o(out_, sizeof out_);
  o.str("type", "c6_status");
  o.num("wifi", static_cast<int>(last_.wifi));
  o.num("rssi", last_.rssi);
  o.str("ip", last_.ip);
  o.num("mqtt", static_cast<int>(m));
  o.flag("ntp", last_.ntp);
  o.num("sent", n_.sent);
  o.num("drop", n_.drop);
  o.num("no_serial", n_.noSerial);
  o.num("no_cache", n_.noCache);
  o.num("bad_frame", n_.badFrame);
  o.num("link_crc_err", last_.linkCrcErr);
  o.num("link_hdr_err", last_.linkHdrErr);
  o.num("tx_drop", last_.txDrop);
  o.num("heap", last_.heap);
  o.num("uptime_s", p_.nowMs() / 1000u);
  const size_t n = o.finish();
  if (n) sendJson(C6L_STATUS, out_, n);
  sentWifi_ = last_.wifi;
  sentMqtt_ = m;
  sentNtp_ = last_.ntp;
  lastStatusMs_ = p_.nowMs();
  statusSent_ = true;
}

void App::sendTime(uint64_t unixMs) {
  Out o(out_, sizeof out_);
  o.str("type", "c6_time");
  o.u64("unix_ms", unixMs);
  o.str("src", "ntp");
  const size_t n = o.finish();
  if (n) sendJson(C6L_TIME, out_, n);
}

void App::ack(uint16_t ref, const char *err) {
  Out o(out_, sizeof out_);
  o.str("type", "c6_ack");
  o.num("ref", ref);
  o.flag("ok", err == nullptr);
  if (err) o.str("err", err);
  const size_t n = o.finish();
  if (n) sendJson(C6L_ACK, out_, n);
}

void App::onFrame(uint8_t type, uint16_t seq, const uint8_t *payload, size_t len) {
  const char *s = reinterpret_cast<const char *>(payload);
  p4Seen_ = true;
  switch (type) {
    case C6L_HELLO:  // o P4 (re)começou: manda tudo o que ele precisa saber
      sendInfo();
      sendStatus();
      if (const uint64_t t = p_.unixMs()) sendTime(t);
      return;
    case C6L_LINE:
      line(s, len);
      return;
    case C6L_CONFIG:
      configure(seq, s, len);
      return;
    case C6L_CMD:
      command(seq, s, len);
      return;
    default:
      ++n_.badFrame;
  }
}

void App::line(const char *s, size_t n) {
  n = withoutCrcSuffix(s, iot::payloadLen(s, n));
  iot::Route r;
  if (!router_.route(s, n, p_.nowMs(), r)) return;
  if (std::strcmp(r.suffix, "info") == 0) {
    char serial[16];
    if (Json(s, n).str("serial", serial, sizeof serial) && validSerial(serial) && std::strcmp(serial, serial_) != 0) {
      std::memcpy(serial_, serial, sizeof serial_);
      for (Retained &k : ret_) k.len = 0;  // outro aparelho: o que estava guardado não vale
      restartMqtt();
      sendInfo();
    }
  }
  if (!serial_[0]) {
    ++n_.noSerial;
    return;
  }
  if (r.retain) cache(r.suffix, s, n);
  if (!mqttStarted_) return;  // sem broker configurado
  // Retidas com o broker fora: só guardadas, vão todas ao conectar (sem cópia dupla na fila).
  if (!mqttUp_ && (r.qos == 0 || r.retain)) {
    if (r.qos == 0) ++n_.drop;
    return;
  }
  char topic[96];
  if (!iot::topic(cfg_.prefix, serial_, r.suffix, topic, sizeof topic)) {
    ++n_.drop;
    return;
  }
  if (p_.publish(topic, s, n, r.qos, r.retain)) ++n_.sent;
  else ++n_.drop;
}

void App::cache(const char *suffix, const char *s, size_t n) {
  Retained *slot = nullptr;
  for (Retained &k : ret_) {
    if (k.len && std::strcmp(k.suffix, suffix) == 0) {
      slot = &k;
      break;
    }
    if (!k.len && !slot) slot = &k;
  }
  if (!slot || n > kRetainedMax || std::strlen(suffix) >= sizeof slot->suffix) {
    ++n_.noCache;
    return;
  }
  std::snprintf(slot->suffix, sizeof slot->suffix, "%s", suffix);
  std::memcpy(slot->data, s, n);
  slot->len = n;
}

void App::publishRetained() {
  for (const Retained &k : ret_) {
    if (!k.len) continue;
    char topic[96];
    if (iot::topic(cfg_.prefix, serial_, k.suffix, topic, sizeof topic) && p_.publish(topic, k.data, k.len, 1, true))
      ++n_.sent;
    else ++n_.drop;
  }
}

void App::restartMqtt() {
  if (mqttStarted_) p_.stopMqtt();
  mqttStarted_ = mqttUp_ = false;
  if (!cfg_.mqttUri[0] || !serial_[0]) return;
  char clientId[24];
  std::snprintf(clientId, sizeof clientId, "prisma-%s", serial_);
  if (!iot::topic(cfg_.prefix, serial_, "online", online_, sizeof online_)) return;
  p_.startMqtt(cfg_, clientId, online_);
  mqttStarted_ = true;
}

// up: cada conexão nova (sessão nova no broker), mesmo sem uma queda vista antes.
// !up: só a primeira chamada conta.
void App::onMqtt(bool up) {
  if (!mqttStarted_ || (!up && !mqttUp_)) return;
  mqttUp_ = up;
  if (up) {
    p_.publish(online_, "1", 1, 1, true);  // o LWT põe "0" quando o C6 some
    publishRetained();
  }
  sendStatus();
}

void App::onTime(uint64_t unixMs) { sendTime(unixMs); }

void App::tick(const NetState &s) {
  last_ = s;
  const Mqtt m = !mqttStarted_ ? Mqtt::Off : mqttUp_ ? Mqtt::Up : Mqtt::Down;
  const bool changed = s.wifi != sentWifi_ || m != sentMqtt_ || s.ntp != sentNtp_;
  if (!statusSent_ || changed || p_.nowMs() - lastStatusMs_ >= kStatusPeriodMs) sendStatus();
}

// {"ssid":"...","pass":"...","mqtt_uri":"mqtts://...","mqtt_user":"...","mqtt_pass":"...","mqtt_ca":"PEM",
//  "ntp":"pool.ntp.org","prefix":"prisma","windows":false,"agg3s":false,"slow_s":60,"outbox_kb":64}
// Só os campos presentes mudam. Um campo errado recusa o quadro inteiro (nada muda).
void App::configure(uint16_t seq, const char *s, size_t n) {
  const Json j(s, n);
  if (!j.valid()) return ack(seq, "json");
  Config &c = pending_;
  c = cfg_;
  struct Text {
    const char *key;
    char *dst;
    size_t cap;
  } texts[] = {
      {"ssid", c.ssid, sizeof c.ssid},          {"pass", c.pass, sizeof c.pass},
      {"mqtt_uri", c.mqttUri, sizeof c.mqttUri}, {"mqtt_user", c.mqttUser, sizeof c.mqttUser},
      {"mqtt_pass", c.mqttPass, sizeof c.mqttPass}, {"mqtt_ca", c.mqttCa, sizeof c.mqttCa},
      {"ntp", c.ntp, sizeof c.ntp},              {"prefix", c.prefix, sizeof c.prefix},
  };
  for (const Text &t : texts)
    if (j.has(t.key) && !j.str(t.key, t.dst, t.cap)) return ack(seq, t.key);
  struct Flag {
    const char *key;
    bool *dst;
  } flags[] = {{"windows", &c.windows}, {"agg3s", &c.agg3s}};
  for (const Flag &f : flags)
    if (j.has(f.key) && !j.boolean(f.key, *f.dst)) return ack(seq, f.key);
  struct Num {
    const char *key;
    uint32_t *dst;
    double lo, hi;
  } nums[] = {{"slow_s", &c.slowS, 1, 3600}, {"outbox_kb", &c.outboxKb, 4, 256}};
  for (const Num &k : nums) {
    double v;
    if (!j.has(k.key)) continue;
    if (!j.num(k.key, v) || v < k.lo || v > k.hi || v != static_cast<double>(static_cast<uint32_t>(v)))
      return ack(seq, k.key);
    *k.dst = static_cast<uint32_t>(v);
  }
  if (std::strlen(c.pass) > 0 && std::strlen(c.pass) < 8) return ack(seq, "pass");  // WPA2: 8 a 64
  if (c.mqttUri[0] && !startsWith(c.mqttUri, "mqtt://") && !startsWith(c.mqttUri, "mqtts://") &&
      !startsWith(c.mqttUri, "ws://") && !startsWith(c.mqttUri, "wss://"))
    return ack(seq, "mqtt_uri");
  if (c.mqttCa[0] && !startsWith(c.mqttCa, "-----BEGIN CERTIFICATE-----")) return ack(seq, "mqtt_ca");
  if (!c.prefix[0] || std::strpbrk(c.prefix, "/+#")) return ack(seq, "prefix");

  const bool wifi = std::strcmp(c.ssid, cfg_.ssid) || std::strcmp(c.pass, cfg_.pass);
  const bool ntp = std::strcmp(c.ntp, cfg_.ntp) != 0;
  const bool mqtt = std::strcmp(c.mqttUri, cfg_.mqttUri) || std::strcmp(c.mqttUser, cfg_.mqttUser) ||
                    std::strcmp(c.mqttPass, cfg_.mqttPass) || std::strcmp(c.mqttCa, cfg_.mqttCa) ||
                    std::strcmp(c.prefix, cfg_.prefix) || c.outboxKb != cfg_.outboxKb;
  const bool route = c.windows != cfg_.windows || c.agg3s != cfg_.agg3s || c.slowS != cfg_.slowS;
  if (!p_.save(c)) return ack(seq, "nvs");
  // O cliente MQTT para antes de a configuração mudar (ele guarda ponteiros para ela).
  if (mqtt && mqttStarted_) {
    p_.stopMqtt();
    mqttStarted_ = mqttUp_ = false;
  }
  cfg_ = c;
  if (wifi) p_.startWifi(cfg_);
  if ((wifi || ntp) && cfg_.ssid[0] && cfg_.ntp[0]) p_.startNtp(cfg_.ntp);
  if (route) router_ = iot::Router(routerOptions(cfg_));
  if (mqtt) restartMqtt();
  ack(seq, nullptr);
  sendInfo();
}

// {"cmd":"info"} | {"cmd":"status"} | {"cmd":"reboot"}
void App::command(uint16_t seq, const char *s, size_t n) {
  char cmd[16];
  if (!Json(s, n).valid() || !Json(s, n).str("cmd", cmd, sizeof cmd)) return ack(seq, "json");
  if (std::strcmp(cmd, "info") == 0) {
    ack(seq, nullptr);
    sendInfo();
  } else if (std::strcmp(cmd, "status") == 0) {
    ack(seq, nullptr);
    sendStatus();
  } else if (std::strcmp(cmd, "reboot") == 0) {
    ack(seq, nullptr);
    p_.reboot();
  } else {
    ack(seq, "cmd");
  }
}

}  // namespace c6
