// Firmware de rede do ESP32-C6 da CrowPanel Advance 7" (ESP-IDF 5.5).
//
// Uma tarefa só (appTask) chama a lógica (components/c6_core): ela lê o SDIO, entrega os quadros e,
// a cada segundo, o estado da rede. Os eventos do Wi-Fi, do MQTT e do SNTP chegam em outras
// tarefas e só mexem em atômicos, que a appTask lê; assim nenhum callback trava esperando a lógica.
// A transmissão para o P4 tem tarefa própria, porque sdio_slave_transmit espera o P4 ler.
#include <sys/time.h>

#include <atomic>
#include <cassert>
#include <cstdio>
#include <cstring>

#include "c6_app.h"
#include "c6_link.h"
#include "driver/sdio_slave.h"
#include "esp_crt_bundle.h"
#include "esp_event.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_mac.h"
#include "esp_netif.h"
#include "esp_netif_sntp.h"
#include "esp_ota_ops.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/task.h"
#include "mqtt_client.h"
#include "nvs.h"
#include "nvs_flash.h"

namespace {

const char *TAG = "c6";

// ------------------------------------------------------------------ SDIO (o C6 é o escravo)

constexpr size_t kRxBufSize = 2048;  // múltiplo de 4
constexpr int kRxBufs = 8;           // 16 KB: uma linha de 8 KB do S3 cabe com folga
constexpr int kTxDepth = 16;

struct TxFrame {
  uint8_t *data;
  size_t len;
};

QueueHandle_t txQueue;
std::atomic<uint32_t> txDrop{0};

void txTask(void *) {
  TxFrame f;
  for (;;) {
    if (xQueueReceive(txQueue, &f, portMAX_DELAY) != pdTRUE) continue;
    if (sdio_slave_transmit(f.data, f.len) != ESP_OK) txDrop.fetch_add(1);  // espera o P4 ler
    heap_caps_free(f.data);
  }
}

void sdioStart() {
  sdio_slave_config_t c = {};
#if CONFIG_C6_SDIO_TIMING_NSEND_PSAMPLE
  c.timing = SDIO_SLAVE_TIMING_NSEND_PSAMPLE;
#elif CONFIG_C6_SDIO_TIMING_PSEND_NSAMPLE
  c.timing = SDIO_SLAVE_TIMING_PSEND_NSAMPLE;
#elif CONFIG_C6_SDIO_TIMING_NSEND_NSAMPLE
  c.timing = SDIO_SLAVE_TIMING_NSEND_NSAMPLE;
#else
  c.timing = SDIO_SLAVE_TIMING_PSEND_PSAMPLE;
#endif
  c.sending_mode = SDIO_SLAVE_SEND_STREAM;  // os quadros se delimitam sozinhos
  c.send_queue_size = 4;
  c.recv_buffer_size = kRxBufSize;
#if CONFIG_C6_SDIO_INTERNAL_PULLUP
  c.flags = SDIO_SLAVE_FLAG_INTERNAL_PULLUP;  // só para bancada: a CrowPanel tem pull-ups na placa
#endif
  ESP_ERROR_CHECK(sdio_slave_initialize(&c));
  for (int i = 0; i < kRxBufs; ++i) {
    auto *b = static_cast<uint8_t *>(heap_caps_aligned_alloc(4, kRxBufSize, MALLOC_CAP_DMA));
    assert(b);
    sdio_slave_buf_handle_t h = sdio_slave_recv_register_buf(b);
    assert(h);
    ESP_ERROR_CHECK(sdio_slave_recv_load_buf(h));
  }
  sdio_slave_set_host_intena(SDIO_SLAVE_HOSTINT_SEND_NEW_PACKET);
  ESP_ERROR_CHECK(sdio_slave_start());
  txQueue = xQueueCreate(kTxDepth, sizeof(TxFrame));
  xTaskCreate(txTask, "c6_tx", 3072, nullptr, 5, nullptr);
}

// ------------------------------------------------------------------ Wi-Fi

std::atomic<int> wifiState{static_cast<int>(c6::Wifi::Off)};
std::atomic<uint32_t> wifiIp{0};
std::atomic<bool> wifiRetry{false};
bool wifiStarted = false;
uint32_t wifiBackoffMs = 1000, wifiLastTryMs = 0;

void onWifi(void *, esp_event_base_t base, int32_t id, void *data) {
  if (base == WIFI_EVENT && id == WIFI_EVENT_STA_START) {
    wifiState = static_cast<int>(c6::Wifi::Connecting);
    esp_wifi_connect();
  } else if (base == WIFI_EVENT && id == WIFI_EVENT_STA_DISCONNECTED) {
    wifiIp = 0;
    if (wifiState.load() != static_cast<int>(c6::Wifi::Off)) {
      wifiState = static_cast<int>(c6::Wifi::Connecting);
      wifiRetry = true;  // a appTask tenta de novo, com espera crescente
    }
  } else if (base == IP_EVENT && id == IP_EVENT_STA_GOT_IP) {
    wifiIp = static_cast<ip_event_got_ip_t *>(data)->ip_info.ip.addr;
    wifiState = static_cast<int>(c6::Wifi::Up);
  }
}

// ------------------------------------------------------------------ MQTT

esp_mqtt_client_handle_t mqtt = nullptr;
c6::Config mqttCfg;  // cópia: o cliente guarda ponteiros para o URI, a CA e as credenciais
char mqttId[24], mqttOnline[64];
std::atomic<bool> mqttUp{false};
std::atomic<uint32_t> mqttGen{0};  // sobe a cada MQTT_EVENT_CONNECTED
uint32_t mqttSeenGen = 0;

void onMqtt(void *, esp_event_base_t, int32_t id, void *) {
  if (id == MQTT_EVENT_CONNECTED) {
    mqttUp = true;
    mqttGen.fetch_add(1);
  } else if (id == MQTT_EVENT_DISCONNECTED) {
    mqttUp = false;
  }
}

// ------------------------------------------------------------------ NTP

char ntpServer[sizeof c6::Config::ntp];  // o lwIP guarda o ponteiro, não uma cópia
bool ntpOn = false;
std::atomic<uint32_t> ntpGen{0};  // sobe a cada acerto do relógio (a cada hora)
uint32_t ntpSeenGen = 0;

void onNtp(struct timeval *) { ntpGen.fetch_add(1); }

// ------------------------------------------------------------------ NVS

void terminate(c6::Config &c) {  // um blob estragado não deixa texto sem fim
  c.ssid[sizeof c.ssid - 1] = c.pass[sizeof c.pass - 1] = c.mqttUri[sizeof c.mqttUri - 1] = '\0';
  c.mqttUser[sizeof c.mqttUser - 1] = c.mqttPass[sizeof c.mqttPass - 1] = c.mqttCa[sizeof c.mqttCa - 1] = '\0';
  c.ntp[sizeof c.ntp - 1] = c.prefix[sizeof c.prefix - 1] = '\0';
}

bool loadConfig(c6::Config &c) {
  nvs_handle_t h;
  if (nvs_open("c6", NVS_READONLY, &h) != ESP_OK) return false;
  size_t n = sizeof c;
  const esp_err_t e = nvs_get_blob(h, "cfg", &c, &n);
  nvs_close(h);
  if (e != ESP_OK || n != sizeof c || c.layout != c6::Config().layout) {
    c = c6::Config();
    return false;
  }
  terminate(c);
  return true;
}

// Sem configuração gravada: a de bancada do menuconfig (vazia no produto).
void benchConfig(c6::Config &c) {
  std::snprintf(c.ssid, sizeof c.ssid, "%s", CONFIG_C6_BENCH_SSID);
  std::snprintf(c.pass, sizeof c.pass, "%s", CONFIG_C6_BENCH_PASS);
  std::snprintf(c.mqttUri, sizeof c.mqttUri, "%s", CONFIG_C6_BENCH_MQTT_URI);
  std::snprintf(c.mqttUser, sizeof c.mqttUser, "%s", CONFIG_C6_BENCH_MQTT_USER);
  std::snprintf(c.mqttPass, sizeof c.mqttPass, "%s", CONFIG_C6_BENCH_MQTT_PASS);
}

// ------------------------------------------------------------------ plataforma

class EspPlatform : public c6::Platform {
 public:
  uint32_t nowMs() override { return static_cast<uint32_t>(esp_timer_get_time() / 1000); }

  uint64_t unixMs() override {
    if (ntpGen.load() == 0) return 0;
    timeval tv;
    gettimeofday(&tv, nullptr);
    return static_cast<uint64_t>(tv.tv_sec) * 1000u + static_cast<uint64_t>(tv.tv_usec / 1000);
  }

  const char *mac() override {
    if (!mac_[0]) {
      uint8_t m[6] = {};
      if (esp_efuse_mac_get_default(m) == ESP_OK)
        std::snprintf(mac_, sizeof mac_, "%02X%02X%02X%02X%02X%02X", m[0], m[1], m[2], m[3], m[4], m[5]);
    }
    return mac_;
  }

  void send(uint8_t type, uint16_t seq, const char *json, size_t len) override {
    const size_t cap = (C6L_HEADER + len + C6L_TRAILER + 3) & ~static_cast<size_t>(3);
    auto *b = static_cast<uint8_t *>(heap_caps_aligned_alloc(4, cap, MALLOC_CAP_DMA));
    if (!b) {
      txDrop.fetch_add(1);
      return;
    }
    const TxFrame f{b, c6l_encode(type, seq, json, len, b, cap)};
    if (!f.len || xQueueSend(txQueue, &f, 0) != pdTRUE) {  // P4 sem ler: descarta, não trava a lógica
      heap_caps_free(b);
      txDrop.fetch_add(1);
    }
  }

  bool save(const c6::Config &c) override {
    nvs_handle_t h;
    if (nvs_open("c6", NVS_READWRITE, &h) != ESP_OK) return false;
    const bool ok = nvs_set_blob(h, "cfg", &c, sizeof c) == ESP_OK && nvs_commit(h) == ESP_OK;
    nvs_close(h);
    return ok;
  }

  void startWifi(const c6::Config &c) override {
    if (wifiStarted) {
      wifiState = static_cast<int>(c6::Wifi::Off);  // a queda que o stop provoca não pede nova tentativa
      esp_wifi_stop();
      wifiStarted = false;
    }
    wifiIp = 0;
    wifiRetry = false;
    wifiBackoffMs = 1000;
    if (!c.ssid[0]) return;  // sem rede configurada: rádio desligado
    wifi_config_t w;
    std::memset(&w, 0, sizeof w);  // união: o = {} só garante o primeiro membro
    std::memcpy(w.sta.ssid, c.ssid, std::strlen(c.ssid));  // até 32 bytes, sem o zero
    std::memcpy(w.sta.password, c.pass, std::strlen(c.pass));
    w.sta.threshold.authmode = c.pass[0] ? WIFI_AUTH_WPA2_PSK : WIFI_AUTH_OPEN;  // WPA2 ou WPA3
    w.sta.sae_pwe_h2e = WPA3_SAE_PWE_BOTH;
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    ESP_ERROR_CHECK(esp_wifi_set_config(WIFI_IF_STA, &w));
    wifiState = static_cast<int>(c6::Wifi::Connecting);
    ESP_ERROR_CHECK(esp_wifi_start());
    wifiStarted = true;
  }

  void startNtp(const char *server) override {
    if (ntpOn) esp_netif_sntp_deinit();
    std::snprintf(ntpServer, sizeof ntpServer, "%s", server);
    esp_sntp_config_t c = ESP_NETIF_SNTP_DEFAULT_CONFIG(ntpServer);
    c.sync_cb = onNtp;
    ntpOn = esp_netif_sntp_init(&c) == ESP_OK;
  }

  void startMqtt(const c6::Config &c, const char *clientId, const char *onlineTopic) override {
    stopMqtt();
    mqttCfg = c;
    std::snprintf(mqttId, sizeof mqttId, "%s", clientId);
    std::snprintf(mqttOnline, sizeof mqttOnline, "%s", onlineTopic);
    esp_mqtt_client_config_t m = {};
    m.broker.address.uri = mqttCfg.mqttUri;
    if (mqttCfg.mqttCa[0]) m.broker.verification.certificate = mqttCfg.mqttCa;
    else m.broker.verification.crt_bundle_attach = esp_crt_bundle_attach;  // CAs públicas (mqtts://)
    m.credentials.client_id = mqttId;
    if (mqttCfg.mqttUser[0]) m.credentials.username = mqttCfg.mqttUser;
    if (mqttCfg.mqttPass[0]) m.credentials.authentication.password = mqttCfg.mqttPass;
    m.session.last_will.topic = mqttOnline;  // "0" retido quando o C6 some
    m.session.last_will.msg = "0";
    m.session.last_will.msg_len = 1;
    m.session.last_will.qos = 1;
    m.session.last_will.retain = 1;
    m.session.keepalive = 30;
    m.buffer.out_size = C6L_MAX_PAYLOAD + 256;  // a maior linha do S3 cabe num pacote
    m.outbox.limit = mqttCfg.outboxKb * 1024u;
    mqtt = esp_mqtt_client_init(&m);
    if (!mqtt) return;
    esp_mqtt_client_register_event(mqtt, MQTT_EVENT_ANY, onMqtt, nullptr);
    if (esp_mqtt_client_start(mqtt) != ESP_OK) stopMqtt();
  }

  void stopMqtt() override {
    if (!mqtt) return;
    esp_mqtt_client_destroy(mqtt);  // espera a tarefa do cliente acabar: nenhum evento depois disto
    mqtt = nullptr;
    mqttUp = false;
    mqttSeenGen = mqttGen.load();  // uma conexão do cliente velho não vale para o novo
  }

  bool publish(const char *topic, const char *payload, size_t len, int qos, bool retain) override {
    // store=true também no QoS 0: sem ele o esp-mqtt não guarda e a mensagem não sai
    return mqtt && esp_mqtt_client_enqueue(mqtt, topic, payload, static_cast<int>(len), qos, retain, true) >= 0;
  }

  void reboot() override {
    for (int i = 0; i < 10 && uxQueueMessagesWaiting(txQueue); ++i) vTaskDelay(pdMS_TO_TICKS(50));  // o ACK sai
    esp_restart();
  }

 private:
  char mac_[13] = "";
};

EspPlatform platform;
c6l_decoder_t decoder;  // 8,5 KB: fora da pilha
c6::App *app = nullptr;

void onFrame(void *, uint8_t type, uint16_t seq, const uint8_t *payload, size_t len) {
  app->onFrame(type, seq, payload, len);
}

c6::NetState netState() {
  c6::NetState s;
  s.wifi = static_cast<c6::Wifi>(wifiState.load());
  if (s.wifi == c6::Wifi::Up) {
    wifi_ap_record_t ap;
    if (esp_wifi_sta_get_ap_info(&ap) == ESP_OK) s.rssi = ap.rssi;
    esp_ip4_addr_t ip;
    ip.addr = wifiIp.load();
    std::snprintf(s.ip, sizeof s.ip, IPSTR, IP2STR(&ip));
  }
  s.ntp = ntpGen.load() != 0;
  s.heap = esp_get_free_heap_size();
  s.linkCrcErr = decoder.crc_err;
  s.linkHdrErr = decoder.hdr_err;
  s.txDrop = txDrop.load();
  return s;
}

void appTask(void *) {
  // Imagem nova (OTA) ainda não confirmada: confirma no primeiro quadro válido do P4; sem ele no
  // prazo, reinicia e o carregador volta para a imagem anterior.
  esp_ota_img_states_t ota = ESP_OTA_IMG_UNDEFINED;
  bool pending = esp_ota_get_state_partition(esp_ota_get_running_partition(), &ota) == ESP_OK &&
                 ota == ESP_OTA_IMG_PENDING_VERIFY;
  app->start();
  uint32_t lastTick = 0;
  for (;;) {
    sdio_slave_buf_handle_t h;
    const esp_err_t e = sdio_slave_recv_packet(&h, pdMS_TO_TICKS(20));
    if (e == ESP_OK || e == ESP_ERR_NOT_FINISHED) {  // um pacote pode ocupar vários buffers
      size_t len = 0;
      const uint8_t *data = sdio_slave_recv_get_buf(h, &len);
      c6l_decoder_feed(&decoder, data, len, onFrame, nullptr);
      sdio_slave_recv_load_buf(h);
    }

    const uint32_t g = mqttGen.load();
    if (g != mqttSeenGen) {
      mqttSeenGen = g;
      app->onMqtt(true);
    } else if (!mqttUp.load()) {
      app->onMqtt(false);  // a lógica só conta a primeira
    }
    const uint32_t t = ntpGen.load();
    if (t != ntpSeenGen) {
      ntpSeenGen = t;
      app->onTime(platform.unixMs());
    }

    const uint32_t now = platform.nowMs();
    if (wifiRetry.load() && now - wifiLastTryMs >= wifiBackoffMs) {
      wifiRetry = false;
      wifiLastTryMs = now;
      esp_wifi_connect();
      wifiBackoffMs = wifiBackoffMs < 60000 ? wifiBackoffMs * 2 : 60000;
    }
    if (wifiState.load() == static_cast<int>(c6::Wifi::Up)) wifiBackoffMs = 1000;

    if (pending && app->p4Seen()) {
      esp_ota_mark_app_valid_cancel_rollback();
      pending = false;
      ESP_LOGI(TAG, "imagem confirmada");
    } else if (pending && now >= CONFIG_C6_CONFIRM_TIMEOUT_S * 1000u) {
      ESP_LOGE(TAG, "P4 calado: volta para a imagem anterior");
      esp_restart();
    }

    if (now - lastTick >= 1000) {
      lastTick = now;
      app->tick(netState());
    }
  }
}

}  // namespace

extern "C" void app_main(void) {
  esp_err_t e = nvs_flash_init();
  if (e == ESP_ERR_NVS_NO_FREE_PAGES || e == ESP_ERR_NVS_NEW_VERSION_FOUND) {
    ESP_ERROR_CHECK(nvs_flash_erase());
    e = nvs_flash_init();
  }
  ESP_ERROR_CHECK(e);

  static c6::Config cfg;  // 4,7 KB: fora da pilha
  if (!loadConfig(cfg)) benchConfig(cfg);

  ESP_ERROR_CHECK(esp_netif_init());
  ESP_ERROR_CHECK(esp_event_loop_create_default());
  esp_netif_create_default_wifi_sta();
  wifi_init_config_t wc = WIFI_INIT_CONFIG_DEFAULT();
  ESP_ERROR_CHECK(esp_wifi_init(&wc));
  ESP_ERROR_CHECK(esp_wifi_set_storage(WIFI_STORAGE_RAM));  // a configuração é nossa, na NVS "c6"
  ESP_ERROR_CHECK(esp_event_handler_register(WIFI_EVENT, ESP_EVENT_ANY_ID, onWifi, nullptr));
  ESP_ERROR_CHECK(esp_event_handler_register(IP_EVENT, IP_EVENT_STA_GOT_IP, onWifi, nullptr));

  c6l_decoder_init(&decoder);
  sdioStart();
  app = new c6::App(platform, cfg);  // ~25 KB (retidas e configurações): no heap
  ESP_LOGI(TAG, "PRISMA rede C6 %s, MAC %s", c6::kFirmware, platform.mac());
  xTaskCreate(appTask, "c6_app", 8192, nullptr, 4, nullptr);
}
