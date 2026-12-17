// Ensaio no PC do firmware de rede do C6 (firmware/rede_esp32c6): enlace SDIO com o P4, leitor de
// JSON e a lógica (roteamento MQTT, retidas, configuração, comandos, estado), com uma plataforma
// simulada no lugar do ESP-IDF. Rodado por tests/test_rede_c6.py.
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>
#include <string>
#include <vector>

#include "c6_app.h"
#include "c6_link.h"
#include "json_flat.h"

static int failures = 0;
#define CHECK(c)                                                       \
  do {                                                                 \
    if (!(c)) {                                                        \
      std::fprintf(stderr, "%s:%d: falhou: %s\n", __FILE__, __LINE__, #c); \
      ++failures;                                                      \
    }                                                                  \
  } while (0)

// ---------------------------------------------------------------- enlace

struct Got {
  uint8_t type;
  uint16_t seq;
  std::string payload;
};

static void collect(void *ctx, uint8_t type, uint16_t seq, const uint8_t *p, size_t n) {
  static_cast<std::vector<Got> *>(ctx)->push_back({type, seq, std::string(reinterpret_cast<const char *>(p), n)});
}

static std::vector<uint8_t> frame(uint8_t type, uint16_t seq, const std::string &payload) {
  std::vector<uint8_t> f(C6L_MAX_FRAME);
  const size_t n = c6l_encode(type, seq, payload.data(), payload.size(), f.data(), f.size());
  f.resize(n);
  return f;
}

static void link_tests() {
  const int f0 = failures;
  CHECK(c6l_crc32(0, "123456789", 9) == 0xCBF43926u);  // valor de conferência do CRC-32/ISO-HDLC
  CHECK(c6l_crc32(c6l_crc32(0, "1234", 4), "56789", 5) == 0xCBF43926u);
  CHECK(c6l_crc32(0, "", 0) == 0);

  const std::string line = "{\"type\":\"pq_freq\",\"seq\":7,\"f\":60.002}";
  const auto f = frame(C6L_LINE, 0x1234, line);
  CHECK(f.size() == C6L_HEADER + line.size() + C6L_TRAILER);
  CHECK(f[0] == 'P' && f[1] == 'L' && f[2] == C6L_VERSION && f[3] == C6L_LINE && f[4] == 0x34 && f[5] == 0x12);

  {  // um byte por vez
    c6l_decoder_t d;
    c6l_decoder_init(&d);
    std::vector<Got> got;
    for (uint8_t b : f) c6l_decoder_feed(&d, &b, 1, collect, &got);
    CHECK(got.size() == 1 && got[0].type == C6L_LINE && got[0].seq == 0x1234 && got[0].payload == line);
    CHECK(d.have == 0);
  }
  {  // lixo antes, quadro com CRC errado, quadro bom: só o bom sai e o ruim é contado
    c6l_decoder_t d;
    c6l_decoder_init(&d);
    std::vector<Got> got;
    std::vector<uint8_t> s = {0x00, 'P', 0x13, 0xFF, 'x'};
    auto bad = frame(C6L_LINE, 1, line);
    bad[C6L_HEADER + 3] ^= 0x20;
    s.insert(s.end(), bad.begin(), bad.end());
    const auto good = frame(C6L_HELLO, 2, "{\"type\":\"p4_hello\"}");
    s.insert(s.end(), good.begin(), good.end());
    c6l_decoder_feed(&d, s.data(), s.size(), collect, &got);
    CHECK(got.size() == 1 && got[0].type == C6L_HELLO && got[0].seq == 2);
    CHECK(d.crc_err == 1 && d.skipped > 0);
  }
  {  // versão errada e carga grande demais no cabeçalho
    c6l_decoder_t d;
    c6l_decoder_init(&d);
    std::vector<Got> got;
    auto v = frame(C6L_LINE, 3, line);
    v[2] = 9;
    std::vector<uint8_t> big = {'P', 'L', C6L_VERSION, C6L_LINE, 0, 0, 0xFF, 0xFF};
    auto good = frame(C6L_LINE, 4, line);
    std::vector<uint8_t> s = v;
    s.insert(s.end(), big.begin(), big.end());
    s.insert(s.end(), good.begin(), good.end());
    c6l_decoder_feed(&d, s.data(), s.size(), collect, &got);
    CHECK(got.size() == 1 && got[0].seq == 4);
    CHECK(d.hdr_err == 2);
  }
  {  // carga máxima passa; uma a mais não é montada; buffer de saída pequeno também não
    std::string max(C6L_MAX_PAYLOAD, 'a');
    auto m = frame(C6L_LINE, 5, max);
    CHECK(m.size() == C6L_MAX_FRAME);
    c6l_decoder_t d;
    c6l_decoder_init(&d);
    std::vector<Got> got;
    c6l_decoder_feed(&d, m.data(), m.size(), collect, &got);
    CHECK(got.size() == 1 && got[0].payload.size() == C6L_MAX_PAYLOAD);
    std::vector<uint8_t> out(C6L_MAX_FRAME + 16);
    CHECK(c6l_encode(C6L_LINE, 0, std::string(C6L_MAX_PAYLOAD + 1, 'a').data(), C6L_MAX_PAYLOAD + 1, out.data(),
                     out.size()) == 0);
    CHECK(c6l_encode(C6L_LINE, 0, line.data(), line.size(), out.data(), line.size() + 11) == 0);
    CHECK(c6l_encode(C6L_ACK, 0, nullptr, 0, out.data(), 12) == 12);  // carga vazia vale
  }
  {  // quadro cortado no meio, depois quadros bons: o enlace se recupera
    c6l_decoder_t d;
    c6l_decoder_init(&d);
    std::vector<Got> got;
    const std::string info = "{\"type\":\"pq_info\",\"device\":\"PRISMA-ANALYZER\",\"serial\":\"A1B2C3D4E5F6\"}";
    auto cut = frame(C6L_LINE, 6, info);
    cut.resize(cut.size() / 2);
    std::vector<uint8_t> s = cut;
    for (uint16_t k = 7; k < 7 + 40; ++k) {
      auto g = frame(C6L_LINE, k, info);
      s.insert(s.end(), g.begin(), g.end());
    }
    c6l_decoder_feed(&d, s.data(), s.size(), collect, &got);
    CHECK(got.size() >= 39 && got.back().seq == 46);
    CHECK(d.crc_err + d.hdr_err >= 1);
  }
  {  // pedaços de tamanho aleatório e ruído aleatório: nada quebra e todos os quadros bons saem
    std::mt19937 rng(42);
    std::vector<uint8_t> s;
    int sent = 0;
    for (int k = 0; k < 300; ++k) {
      if (k % 7 == 3) {
        for (int i = 0; i < 20; ++i) s.push_back(static_cast<uint8_t>(rng()));
      }
      std::string p(rng() % 600, 'x');
      for (char &c : p) c = static_cast<char>('a' + rng() % 26);
      auto g = frame(C6L_LINE, static_cast<uint16_t>(k), p);
      s.insert(s.end(), g.begin(), g.end());
      ++sent;
    }
    c6l_decoder_t d;
    c6l_decoder_init(&d);
    std::vector<Got> got;
    for (size_t i = 0; i < s.size();) {
      const size_t n = std::min(s.size() - i, static_cast<size_t>(1 + rng() % 700));
      c6l_decoder_feed(&d, s.data() + i, n, collect, &got);
      i += n;
    }
    CHECK(static_cast<int>(got.size()) == sent);
    std::vector<uint8_t> noise(200000);
    for (auto &b : noise) b = static_cast<uint8_t>(rng() % 4 ? rng() : (rng() % 2 ? 'P' : 'L'));
    c6l_decoder_feed(&d, noise.data(), noise.size(), collect, &got);
    auto tail = frame(C6L_HELLO, 999, "{}");
    std::vector<uint8_t> flush(C6L_MAX_FRAME, 0);  // um quadro "longo" falso pode esperar bytes
    c6l_decoder_feed(&d, flush.data(), flush.size(), collect, &got);
    c6l_decoder_feed(&d, tail.data(), tail.size(), collect, &got);
    CHECK(!got.empty() && got.back().seq == 999);
  }
  std::printf("enlace: %s\n", failures == f0 ? "OK" : "FALHOU");
}

// ---------------------------------------------------------------- JSON

static void json_tests() {
  const int f0 = failures;
  using c6::Json;
  const char *doc = "{ \"a\" : \"x\\\"y\\\\z\\n\" , \"n\":-12.5e1,\"t\":true,\"f\":false,\"z\":null,"
                    "\"obj\":{\"a\":\"dentro\",\"l\":[1,{\"b\":\"}\"}]},\"u\":\"\\u00e9\\ud83d\\ude00\",\"a2\":\"\"}";
  const Json j(doc, std::strlen(doc));
  CHECK(j.valid());
  char s[32];
  CHECK(j.str("a", s, sizeof s) && std::strcmp(s, "x\"y\\z\n") == 0);
  CHECK(j.str("u", s, sizeof s) && std::strcmp(s, "\xC3\xA9\xF0\x9F\x98\x80") == 0);
  CHECK(j.str("a2", s, sizeof s) && s[0] == '\0');
  CHECK(!j.str("a", s, 4));    // não cabe
  CHECK(!j.str("n", s, sizeof s));  // não é texto
  CHECK(!j.str("b", s, sizeof s));  // só dentro de "obj": não é de primeiro nível
  double v = 0;
  CHECK(j.num("n", v) && v == -125.0);
  CHECK(!j.num("t", v));
  bool b = false;
  CHECK(j.boolean("t", b) && b && j.boolean("f", b) && !b);
  CHECK(!j.boolean("z", b));
  CHECK(j.has("z") && j.has("obj") && !j.has("l"));

  const char *bad[] = {"", "{", "{\"a\"}", "{\"a\":}", "{\"a\":1,}", "{\"a\":1} x", "[1]", "{\"a\":\"\x01\"}",
                       "{\"a\":tru}", "{\"a\":1 \"b\":2}", "{\"a\":\"\\u12\"}"};
  for (const char *x : bad) {
    const Json k(x, std::strlen(x));
    char t[8];
    CHECK(!k.valid() || !k.str("a", t, sizeof t));
  }
  CHECK(Json("{}", 2).valid() && Json(" {\"a\":1}\r\n", 10).valid());

  char q[64];
  CHECK(c6::jsonQuote("a\"b\\c\n\x01", q, sizeof q) > 0 && std::strcmp(q, "\"a\\\"b\\\\c\\n\\u0001\"") == 0);
  CHECK(c6::jsonQuote("abcdef", q, 7) == 0);
  CHECK(c6::jsonQuote("", q, 3) == 2 && std::strcmp(q, "\"\"") == 0);

  std::mt19937 rng(7);  // texto aleatório: nada quebra
  for (int k = 0; k < 20000; ++k) {
    std::string r(rng() % 40, ' ');
    for (char &c : r) c = "{}[]\":,\\u0aetrfn1-. "[rng() % 21];
    const Json z(r.data(), r.size());
    char t[16];
    double d;
    bool bb;
    (void)z.valid();
    (void)z.str("a", t, sizeof t);
    (void)z.num("a", d);
    (void)z.boolean("a", bb);
  }
  std::printf("json: %s\n", failures == f0 ? "OK" : "FALHOU");
}

// ---------------------------------------------------------------- lógica

struct Pub {
  std::string topic, payload;
  int qos;
  bool retain;
};

struct Fake : c6::Platform {
  uint32_t now = 0;
  uint64_t unix = 0;
  std::vector<Got> sent;  // quadros para o P4, já passados pelo codificador e pelo decodificador
  std::vector<Pub> pubs;
  bool publishOk = true;
  int saves = 0, wifiStarts = 0, ntpStarts = 0, mqttStarts = 0, mqttStops = 0, reboots = 0;
  bool saveOk = true;
  c6::Config saved, mqttCfg;
  std::string clientId, online, ntpServer;
  const c6::App *app = nullptr;  // para ver a configuração da lógica no momento em que o MQTT para
  std::string uriAtStop;
  c6l_decoder_t dec;
  Fake() { c6l_decoder_init(&dec); }

  uint32_t nowMs() override { return now; }
  uint64_t unixMs() override { return unix; }
  const char *mac() override { return "40A1B2C3D4E5"; }
  void send(uint8_t type, uint16_t seq, const char *json, size_t len) override {
    std::vector<uint8_t> f(C6L_MAX_FRAME);
    const size_t n = c6l_encode(type, seq, json, len, f.data(), f.size());
    CHECK(n > 0);
    CHECK(c6::Json(json, len).valid());  // todo quadro do C6 é um objeto JSON válido
    c6l_decoder_feed(&dec, f.data(), n, collect, &sent);
  }
  bool save(const c6::Config &c) override {
    ++saves;
    if (saveOk) saved = c;
    return saveOk;
  }
  void startWifi(const c6::Config &) override { ++wifiStarts; }
  void startNtp(const char *server) override {
    ++ntpStarts;
    ntpServer = server;
  }
  void startMqtt(const c6::Config &c, const char *id, const char *on) override {
    ++mqttStarts;
    mqttCfg = c;
    clientId = id;
    online = on;
  }
  void stopMqtt() override {
    ++mqttStops;
    if (app) uriAtStop = app->config().mqttUri;
  }
  bool publish(const char *topic, const char *payload, size_t len, int qos, bool retain) override {
    if (!publishOk) return false;
    pubs.push_back({topic, std::string(payload, len), qos, retain});
    return true;
  }
  void reboot() override { ++reboots; }

  const Got *last(uint8_t type) const {
    for (size_t i = sent.size(); i-- > 0;)
      if (sent[i].type == type) return &sent[i];
    return nullptr;
  }
  size_t count(uint8_t type) const {
    size_t n = 0;
    for (const Got &g : sent) n += g.type == type;
    return n;
  }
};

static std::string field(const std::string &json, const char *key) {
  char v[256];
  return c6::Json(json.data(), json.size()).str(key, v, sizeof v) ? v : "<ausente>";
}

static double number(const std::string &json, const char *key) {
  double v = -1e9;
  c6::Json(json.data(), json.size()).num(key, v);
  return v;
}

static bool flag(const std::string &json, const char *key) {
  bool v = false;
  return c6::Json(json.data(), json.size()).boolean(key, v) && v;
}

static void feed(c6::App &app, uint8_t type, uint16_t seq, const std::string &s) {
  app.onFrame(type, seq, reinterpret_cast<const uint8_t *>(s.data()), s.size());
}

static const std::string INFO =
    "{\"type\":\"pq_info\",\"device\":\"PRISMA-ANALYZER\",\"protocol\":1,\"serial\":\"A1B2C3D4E5F6\",\"clock\":\"ntp\"}";
static const std::string CONFIG = "{\"type\":\"pq_config\",\"udin\":127,\"wiring\":\"4w\"}";
static const std::string AGG = "{\"type\":\"pq_agg\",\"level\":\"10min\",\"seq\":3,\"v\":[127.1,127.0,126.9]}";
static const std::string FREQ = "{\"type\":\"pq_freq\",\"seq\":9,\"f\":59.998}";

static c6::Config baseConfig() {
  c6::Config c;
  std::snprintf(c.ssid, sizeof c.ssid, "%s", "oficina");
  std::snprintf(c.pass, sizeof c.pass, "%s", "segredo123");
  std::snprintf(c.mqttUri, sizeof c.mqttUri, "%s", "mqtts://broker.exemplo:8883");
  return c;
}

static void app_tests() {
  const int f0 = failures;
  Fake p;
  c6::App app(p, baseConfig());
  p.app = &app;
  app.start();
  CHECK(p.wifiStarts == 1 && p.ntpStarts == 1 && p.ntpServer == "pool.ntp.org");
  CHECK(p.count(C6L_INFO) == 1);
  const Got *info = p.last(C6L_INFO);
  CHECK(info && field(info->payload, "type") == "c6_info" && field(info->payload, "serial").empty());
  CHECK(info && field(info->payload, "mac") == "40A1B2C3D4E5" && flag(info->payload, "pass_set"));
  CHECK(info && info->payload.find("segredo123") == std::string::npos);  // a senha não volta ao P4
  CHECK(!app.p4Seen());

  // Antes do pq_info não há série: nada sai e o MQTT não parte.
  feed(app, C6L_LINE, 1, AGG);
  CHECK(app.counters().noSerial == 1 && p.mqttStarts == 0 && p.pubs.empty());
  CHECK(app.p4Seen());  // qualquer quadro válido do P4 confirma o enlace

  // pq_info: série, MQTT parte, info guardada (o broker ainda não conectou).
  feed(app, C6L_LINE, 2, INFO + "\r\n");
  CHECK(std::strcmp(app.serial(), "A1B2C3D4E5F6") == 0);
  CHECK(p.mqttStarts == 1 && p.clientId == "prisma-A1B2C3D4E5F6" && p.online == "prisma/A1B2C3D4E5F6/online");
  CHECK(p.pubs.empty());
  CHECK(field(p.last(C6L_INFO)->payload, "serial") == "A1B2C3D4E5F6");
  feed(app, C6L_LINE, 3, CONFIG);
  feed(app, C6L_LINE, 4, FREQ);  // QoS 0 com o broker fora: descartada
  CHECK(app.counters().drop == 1 && p.pubs.empty());
  feed(app, C6L_LINE, 5, AGG);   // QoS 1 com o broker fora: vai para a fila do cliente
  CHECK(p.pubs.size() == 1 && p.pubs[0].topic == "prisma/A1B2C3D4E5F6/agg/10min" && p.pubs[0].qos == 1);

  // Conectou: presença, depois as retidas guardadas.
  p.pubs.clear();
  app.onMqtt(true);
  CHECK(p.pubs.size() == 3);
  CHECK(p.pubs[0].topic == "prisma/A1B2C3D4E5F6/online" && p.pubs[0].payload == "1" && p.pubs[0].retain);
  CHECK(p.pubs[1].topic == "prisma/A1B2C3D4E5F6/info" && p.pubs[1].payload == INFO && p.pubs[1].retain &&
        p.pubs[1].qos == 1);
  CHECK(p.pubs[2].topic == "prisma/A1B2C3D4E5F6/config" && p.pubs[2].payload == CONFIG);
  CHECK(number(p.last(C6L_STATUS)->payload, "mqtt") == 2);

  // Conectado: linhas com o sufixo de CRC da UART e CR LF saem limpas; pq_wave não sai.
  p.pubs.clear();
  char crc[16];
  std::snprintf(crc, sizeof crc, "\t%08X\r\n", c6l_crc32(0, FREQ.data(), FREQ.size()));
  feed(app, C6L_LINE, 6, FREQ + crc);
  feed(app, C6L_LINE, 7, "{\"type\":\"pq_wave\",\"seq\":1}");
  feed(app, C6L_LINE, 8, "{\"type\":\"pq_window\",\"seq\":1}");  // desligado por padrão
  feed(app, C6L_LINE, 9, "{\"type\":\"pq_sensor\",\"port\":2,\"kind\":\"ct\"}");
  CHECK(p.pubs.size() == 2);
  CHECK(p.pubs[0].topic == "prisma/A1B2C3D4E5F6/freq" && p.pubs[0].payload == FREQ && p.pubs[0].qos == 0);
  CHECK(p.pubs[1].topic == "prisma/A1B2C3D4E5F6/sensor/2" && p.pubs[1].retain);

  // status do S3: no máximo 1 por slow_s (60 s).
  p.pubs.clear();
  feed(app, C6L_LINE, 10, "{\"type\":\"status\",\"uptime\":1}");
  p.now += 1000;
  feed(app, C6L_LINE, 11, "{\"type\":\"status\",\"uptime\":2}");
  p.now += 60000;
  feed(app, C6L_LINE, 12, "{\"type\":\"status\",\"uptime\":62}");
  CHECK(p.pubs.size() == 2);

  // Caiu e voltou: as retidas (info, config, sensor/2) de novo, a mais nova de cada.
  app.onMqtt(false);
  CHECK(number(p.last(C6L_STATUS)->payload, "mqtt") == 1);
  const std::string config2 = "{\"type\":\"pq_config\",\"udin\":220,\"wiring\":\"4w\"}";
  p.pubs.clear();
  feed(app, C6L_LINE, 13, config2);
  CHECK(p.pubs.empty());
  app.onMqtt(true);
  CHECK(p.pubs.size() == 4 && p.pubs[2].payload == config2 && p.pubs[3].topic == "prisma/A1B2C3D4E5F6/sensor/2");
  p.pubs.clear();
  app.onMqtt(true);  // reconectou sem a queda ter sido vista: sessão nova, tudo de novo
  CHECK(p.pubs.size() == 4);
  app.onMqtt(false);
  const size_t st0 = p.count(C6L_STATUS);
  app.onMqtt(false);  // a mesma queda de novo: nada
  CHECK(p.count(C6L_STATUS) == st0);
  app.onMqtt(true);

  // Fila do cliente cheia: conta como descarte.
  p.publishOk = false;
  const uint32_t drop0 = app.counters().drop;
  feed(app, C6L_LINE, 14, AGG);
  CHECK(app.counters().drop == drop0 + 1);
  p.publishOk = true;

  // Retida grande demais para guardar: publicada agora, contada em no_cache.
  std::string huge = "{\"type\":\"pq_config\",\"pad\":\"" + std::string(c6::App::kRetainedMax, 'x') + "\"}";
  p.pubs.clear();
  feed(app, C6L_LINE, 15, huge);
  CHECK(app.counters().noCache == 1 && p.pubs.size() == 1);

  // HELLO do P4: info, estado e hora (com NTP).
  p.unix = 1797379200123ull;
  const size_t infos = p.count(C6L_INFO), status = p.count(C6L_STATUS);
  feed(app, C6L_HELLO, 0, "{\"type\":\"p4_hello\",\"fw\":\"0.3.0\",\"link\":1}");
  CHECK(p.count(C6L_INFO) == infos + 1 && p.count(C6L_STATUS) == status + 1);
  const Got *t = p.last(C6L_TIME);
  CHECK(t && field(t->payload, "src") == "ntp" && t->payload.find("\"unix_ms\":1797379200123") != std::string::npos);
  app.onTime(1797379260000ull);
  CHECK(p.last(C6L_TIME)->payload.find("1797379260000") != std::string::npos);

  // Estado: a cada 10 s e na hora em que algo muda.
  c6::NetState s;
  s.wifi = c6::Wifi::Up;
  s.rssi = -61;
  std::snprintf(s.ip, sizeof s.ip, "%s", "192.168.1.20");
  s.ntp = true;
  size_t n0 = p.count(C6L_STATUS);
  app.tick(s);  // wifi mudou desde o último estado
  CHECK(p.count(C6L_STATUS) == n0 + 1);
  const Got *st = p.last(C6L_STATUS);
  CHECK(number(st->payload, "wifi") == 2 && number(st->payload, "rssi") == -61 && field(st->payload, "ip") == "192.168.1.20");
  CHECK(flag(st->payload, "ntp") && number(st->payload, "sent") == app.counters().sent);
  p.now += 3000;
  app.tick(s);
  CHECK(p.count(C6L_STATUS) == n0 + 1);
  p.now += 7000;
  app.tick(s);
  CHECK(p.count(C6L_STATUS) == n0 + 2);
  s.wifi = c6::Wifi::Connecting;
  app.tick(s);
  CHECK(p.count(C6L_STATUS) == n0 + 3);

  // Configuração: recusas não mudam nada.
  const int saves0 = p.saves;
  struct Bad {
    const char *json, *err;
  } bads[] = {
      {"{\"prefix\":\"a/b\"}", "prefix"},
      {"{\"prefix\":\"\"}", "prefix"},
      {"{\"pass\":\"curta\"}", "pass"},
      {"{\"outbox_kb\":1000}", "outbox_kb"},
      {"{\"slow_s\":2.5}", "slow_s"},
      {"{\"slow_s\":\"60\"}", "slow_s"},
      {"{\"windows\":1}", "windows"},
      {"{\"mqtt_uri\":\"http://x\"}", "mqtt_uri"},
      {"{\"mqtt_ca\":\"abc\"}", "mqtt_ca"},
      {"{\"ssid\":\"123456789012345678901234567890123\"}", "ssid"},  // 33 bytes: não cabe
      {"{\"ssid\":\"x\"", "json"},
  };
  for (const Bad &b : bads) {
    feed(app, C6L_CONFIG, 50, b.json);
    const Got *a = p.last(C6L_ACK);
    CHECK(a && !flag(a->payload, "ok") && field(a->payload, "err") == b.err && number(a->payload, "ref") == 50);
  }
  CHECK(p.saves == saves0 && std::strcmp(app.config().prefix, "prisma") == 0);

  // Falha da NVS: recusado, nada muda.
  p.saveOk = false;
  feed(app, C6L_CONFIG, 51, "{\"ntp\":\"a.ntp.br\"}");
  CHECK(field(p.last(C6L_ACK)->payload, "err") == "nvs" && std::strcmp(app.config().ntp, "pool.ntp.org") == 0);
  p.saveOk = true;

  // Só o roteamento: liga pq_window sem reiniciar Wi-Fi nem MQTT.
  const int wifi0 = p.wifiStarts, mqttS0 = p.mqttStarts;
  feed(app, C6L_CONFIG, 52, "{\"windows\":true,\"campo_novo\":[1,2]}");
  CHECK(flag(p.last(C6L_ACK)->payload, "ok") && p.saved.windows && app.config().windows);
  CHECK(p.wifiStarts == wifi0 && p.mqttStarts == mqttS0);
  CHECK(flag(p.last(C6L_INFO)->payload, "windows"));
  p.pubs.clear();
  feed(app, C6L_LINE, 16, "{\"type\":\"pq_window\",\"seq\":2}");
  CHECK(p.pubs.size() == 1 && p.pubs[0].topic == "prisma/A1B2C3D4E5F6/window");

  // Broker e prefixo: o cliente para antes de a configuração mudar e parte com a nova.
  const int stops0 = p.mqttStops;
  feed(app, C6L_CONFIG, 53,
       "{\"mqtt_uri\":\"mqtts://outro:8883\",\"mqtt_user\":\"u\",\"mqtt_pass\":\"p\\u00e1ss\",\"prefix\":\"lab\"}");
  CHECK(flag(p.last(C6L_ACK)->payload, "ok"));
  CHECK(p.mqttStops == stops0 + 1 && p.mqttStarts == mqttS0 + 1);
  CHECK(p.uriAtStop == "mqtts://broker.exemplo:8883");  // parou antes de a configuração mudar
  CHECK(std::strcmp(p.mqttCfg.mqttUri, "mqtts://outro:8883") == 0 && std::strcmp(p.mqttCfg.mqttPass, "p\xC3\xA1ss") == 0);
  CHECK(p.online == "lab/A1B2C3D4E5F6/online" && p.wifiStarts == wifi0);
  const Got *ci = p.last(C6L_INFO);
  CHECK(field(ci->payload, "prefix") == "lab" && flag(ci->payload, "mqtt_pass_set"));
  CHECK(ci->payload.find("p\xC3\xA1ss") == std::string::npos && ci->payload.find("p\\u00e1ss") == std::string::npos);
  p.pubs.clear();
  app.onMqtt(true);
  CHECK(!p.pubs.empty() && p.pubs[0].topic == "lab/A1B2C3D4E5F6/online");

  // Wi-Fi novo: reinicia o Wi-Fi e o NTP.
  const int ntp0 = p.ntpStarts;
  feed(app, C6L_CONFIG, 54, "{\"ssid\":\"casa\",\"pass\":\"\"}");
  CHECK(flag(p.last(C6L_ACK)->payload, "ok") && p.wifiStarts == wifi0 + 1 && p.ntpStarts == ntp0 + 1);
  CHECK(!flag(p.last(C6L_INFO)->payload, "pass_set"));

  // Sem broker: o cliente para e nada mais é publicado nem contado como descarte.
  feed(app, C6L_CONFIG, 55, "{\"mqtt_uri\":\"\"}");
  CHECK(flag(p.last(C6L_ACK)->payload, "ok") && p.mqttStops == stops0 + 2);
  p.pubs.clear();
  const uint32_t d1 = app.counters().drop;
  feed(app, C6L_LINE, 17, FREQ);
  CHECK(p.pubs.empty() && app.counters().drop == d1);

  // Outro S3 (outra série): retidas antigas esquecidas.
  feed(app, C6L_CONFIG, 56, "{\"mqtt_uri\":\"mqtt://lan:1883\"}");
  app.onMqtt(true);
  const std::string info2 = "{\"type\":\"pq_info\",\"serial\":\"0011223344AA\"}";
  feed(app, C6L_LINE, 18, info2);
  CHECK(std::strcmp(app.serial(), "0011223344AA") == 0 && p.online == "lab/0011223344AA/online");
  p.pubs.clear();
  app.onMqtt(true);
  CHECK(p.pubs.size() == 2 && p.pubs[1].payload == info2);
  feed(app, C6L_LINE, 19, "{\"type\":\"pq_info\",\"serial\":\"nao-serve\"}");  // série inválida: ignorada
  CHECK(std::strcmp(app.serial(), "0011223344AA") == 0);

  // Pior caso do c6_info: textos no limite, todos com escape (\u0001 vira 6 bytes, aspas 2).
  {
    std::string ssid, user, ntp, uri = "mqtt://";
    for (int i = 0; i < 32; ++i) ssid += "\\u0001";
    for (int i = 0; i < 64; ++i) user += "\\u0002";
    for (int i = 0; i < 64; ++i) ntp += "\\\"";
    while (uri.size() < 159) uri += "\\\\";
    const size_t before = p.count(C6L_INFO);
    feed(app, C6L_CONFIG, 57,
         "{\"ssid\":\"" + ssid + "\",\"mqtt_user\":\"" + user + "\",\"ntp\":\"" + ntp + "\",\"mqtt_uri\":\"" + uri + "\"}");
    CHECK(flag(p.last(C6L_ACK)->payload, "ok"));
    CHECK(p.count(C6L_INFO) == before + 1);
    CHECK(std::strlen(app.config().ssid) == 32 && std::strlen(app.config().ntp) == 64);
  }

  // Comandos.
  feed(app, C6L_CMD, 60, "{\"cmd\":\"status\"}");
  CHECK(flag(p.last(C6L_ACK)->payload, "ok") && number(p.last(C6L_ACK)->payload, "ref") == 60);
  feed(app, C6L_CMD, 61, "{\"cmd\":\"formatar\"}");
  CHECK(field(p.last(C6L_ACK)->payload, "err") == "cmd");
  CHECK(p.reboots == 0);
  feed(app, C6L_CMD, 62, "{\"cmd\":\"reboot\"}");
  CHECK(p.reboots == 1 && number(p.last(C6L_ACK)->payload, "ref") == 62);

  // Tipo desconhecido; a sequência dos quadros do C6 sobe de 1 em 1.
  feed(app, 0x7E, 63, "{}");
  CHECK(app.counters().badFrame == 1);
  for (size_t i = 1; i < p.sent.size(); ++i) CHECK(p.sent[i].seq == static_cast<uint16_t>(p.sent[i - 1].seq + 1));
  CHECK(p.dec.crc_err == 0 && p.dec.hdr_err == 0);

  CHECK(c6::validSerial("A1B2C3D4E5F6") && !c6::validSerial("a1b2c3d4e5f6") && !c6::validSerial("A1B2C3D4E5F"));
  std::printf("app: %s\n", failures == f0 ? "OK" : "FALHOU");
}

static void defaults_tests() {
  const int f0 = failures;
  Fake p;
  c6::App app(p, c6::Config());  // aparelho novo, sem Wi-Fi configurado
  app.start();
  CHECK(p.wifiStarts == 1 && p.ntpStarts == 0);  // sem SSID, sem NTP (startWifi desliga o rádio)
  feed(app, C6L_LINE, 1, INFO);
  CHECK(p.mqttStarts == 0);  // sem broker
  std::printf("padrao: %s\n", failures == f0 ? "OK" : "FALHOU");
}

int main() {
  link_tests();
  json_tests();
  app_tests();
  defaults_tests();
  if (failures) {
    std::fprintf(stderr, "%d falhas\n", failures);
    return 1;
  }
  std::printf("C6: OK\n");
  return 0;
}
