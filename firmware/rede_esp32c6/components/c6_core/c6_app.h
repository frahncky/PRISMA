#pragma once
// Lógica do firmware de rede do C6, sem ESP-IDF: testada no PC (tests/rede_c6/c6_check.cpp).
//
//   S3 --UART--> P4 --SDIO, quadros C6L_LINE--> C6 --Wi-Fi--> broker MQTT/TLS
//                 ^--- C6L_STATUS, C6L_TIME, C6L_ACK ---'      SNTP
//
// - As linhas do S3 vão para <prefixo>/<série>/<tópico> pelo mesmo roteador do S3
//   (firmware/analyzer_esp32s3/lib/iot). A série vem do "serial" do pq_info: sem ela, nada sai.
// - As mensagens retidas (info, config, sensor/N) ficam guardadas e vão de novo a cada conexão,
//   porque o C6 não pode pedir ao S3 que as repita.
// - O C6 só publica: não assina nenhum tópico, então nada pela rede muda a medição.
// - A configuração (Wi-Fi, broker, NTP) chega do P4 em C6L_CONFIG e fica na NVS do C6. Senhas
//   não voltam ao P4: o estado diz só se estão definidas.
#include <cstddef>
#include <cstdint>

#include "c6_link.h"
#include "mqtt_route.h"

namespace c6 {

constexpr const char *kFirmware = "0.1.0";

struct Config {
  uint32_t layout = 1;  // versão do blob gravado na NVS
  char ssid[33] = "";
  char pass[65] = "";
  char mqttUri[160] = "";
  char mqttUser[65] = "";
  char mqttPass[129] = "";
  char mqttCa[4096] = "";  // PEM da CA do broker; vazio: as CAs públicas do ESP-IDF
  char ntp[65] = "pool.ntp.org";
  char prefix[33] = "prisma";
  bool windows = false;    // publicar pq_window (5 por segundo)
  bool agg3s = false;      // publicar pq_agg de 3 s
  uint32_t slowS = 60;     // status e pq_selftest: no máximo 1 a cada slowS
  uint32_t outboxKb = 64;  // fila do cliente MQTT enquanto a rede cai
};

enum class Wifi : uint8_t { Off = 0, Connecting = 1, Up = 2 };
enum class Mqtt : uint8_t { Off = 0, Down = 1, Up = 2 };

struct NetState {
  Wifi wifi = Wifi::Off;
  int rssi = 0;
  char ip[16] = "";
  bool ntp = false;
  uint32_t heap = 0;
  uint32_t linkCrcErr = 0, linkHdrErr = 0;  // do decodificador do enlace
  uint32_t txDrop = 0;                      // quadros para o P4 descartados (fila cheia)
};

// O que o firmware oferece à lógica (ESP-IDF no aparelho, um simulado no PC).
class Platform {
 public:
  virtual ~Platform() = default;
  virtual uint32_t nowMs() = 0;   // relógio monotônico
  virtual uint64_t unixMs() = 0;  // hora UTC em ms; 0 sem NTP
  virtual const char *mac() = 0;  // MAC de fábrica do C6, 12 hex
  virtual void send(uint8_t type, uint16_t seq, const char *json, size_t len) = 0;  // quadro para o P4
  virtual bool save(const Config &c) = 0;
  virtual void startWifi(const Config &c) = 0;  // sem SSID: desliga o Wi-Fi
  virtual void startNtp(const char *server) = 0;
  virtual void startMqtt(const Config &c, const char *clientId, const char *onlineTopic) = 0;
  virtual void stopMqtt() = 0;
  // Põe uma cópia na fila do cliente MQTT; false se não coube.
  virtual bool publish(const char *topic, const char *payload, size_t len, int qos, bool retain) = 0;
  virtual void reboot() = 0;  // chamado depois do ACK
};

struct Counters {
  uint32_t sent = 0;      // mensagens postas na fila do MQTT
  uint32_t drop = 0;      // descartadas: sem broker, rede caída (QoS 0) ou fila cheia
  uint32_t noSerial = 0;  // linhas antes do primeiro pq_info
  uint32_t noCache = 0;   // retidas grandes demais para guardar
  uint32_t badFrame = 0;  // tipo desconhecido ou JSON inválido
};

class App {
 public:
  App(Platform &p, const Config &saved);
  void start();  // liga Wi-Fi e NTP com a configuração gravada e manda c6_info
  void onFrame(uint8_t type, uint16_t seq, const uint8_t *payload, size_t len);
  void onMqtt(bool up);           // true a cada MQTT_EVENT_CONNECTED; false na queda
  void onTime(uint64_t unixMs);  // o SNTP acertou o relógio
  void tick(const NetState &s);  // a cada segundo, mais ou menos

  const Config &config() const { return cfg_; }
  const char *serial() const { return serial_; }
  const Counters &counters() const { return n_; }
  bool p4Seen() const { return p4Seen_; }  // chegou um quadro válido do P4: o enlace funciona

  static constexpr uint32_t kStatusPeriodMs = 10000;
  static constexpr size_t kRetainedMax = 2048;

 private:
  void sendJson(uint8_t type, const char *json, size_t len);
  void sendInfo();
  void sendStatus();
  void sendTime(uint64_t unixMs);
  void ack(uint16_t ref, const char *err);
  void line(const char *s, size_t n);
  void configure(uint16_t seq, const char *s, size_t n);
  void command(uint16_t seq, const char *s, size_t n);
  void restartMqtt();
  void cache(const char *suffix, const char *s, size_t n);
  void publishRetained();

  Platform &p_;
  Config cfg_, pending_;  // pending_: a configuração em exame (grande demais para a pilha)
  iot::Router router_;
  Counters n_;
  char serial_[13] = "";
  uint16_t seq_ = 0;
  char online_[64] = "";
  bool mqttStarted_ = false, mqttUp_ = false, p4Seen_ = false;
  NetState last_;
  bool statusSent_ = false, sentNtp_ = false;
  Wifi sentWifi_ = Wifi::Off;
  Mqtt sentMqtt_ = Mqtt::Off;
  uint32_t lastStatusMs_ = 0;
  struct Retained {
    char suffix[24];
    size_t len;
    char data[kRetainedMax];
  } ret_[6] = {};
  char out_[2048];  // o c6_info no pior caso (textos longos, todos escapados) tem ~1,8 KB
};

// Série válida: 12 dígitos hex maiúsculos (o MAC de fábrica do S3).
bool validSerial(const char *s);

}  // namespace c6
