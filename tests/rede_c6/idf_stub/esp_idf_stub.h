#pragma once
// ESP-IDF 5.5 falso, só para checar a sintaxe de firmware/rede_esp32c6/main/main.cpp no PC
// (tests/test_rede_c6.py cria um cabeçalho com o nome de cada um do ESP-IDF que inclui este).
// As declarações seguem os cabeçalhos da release/v5.5: sdio_slave.h e hal/sdio_slave_types.h,
// esp_netif_sntp.h, mqtt_client.h, esp_wifi_types_generic.h. Os valores numéricos não importam.
#include <stddef.h>
#include <stdint.h>
#include <stdbool.h>
#include <sys/time.h>
#ifdef __cplusplus
extern "C" {
#endif
typedef int esp_err_t;
#define ESP_OK 0
#define ESP_ERR_NOT_FINISHED 0x10C
#define ESP_ERR_NVS_NO_FREE_PAGES 0x110d
#define ESP_ERR_NVS_NEW_VERSION_FOUND 0x1110
#define ESP_ERROR_CHECK(x) ((void)(x))
#define BIT(n) (1UL << (n))
typedef uint32_t TickType_t;
typedef int BaseType_t;
typedef unsigned UBaseType_t;
#define pdTRUE 1
#define portMAX_DELAY 0xffffffffu
#define pdMS_TO_TICKS(ms) ((TickType_t)(ms))
typedef void *QueueHandle_t;
typedef void *TaskHandle_t;
QueueHandle_t xQueueCreate(UBaseType_t n, UBaseType_t size);
BaseType_t xQueueSend(QueueHandle_t q, const void *item, TickType_t wait);
BaseType_t xQueueReceive(QueueHandle_t q, void *item, TickType_t wait);
UBaseType_t uxQueueMessagesWaiting(QueueHandle_t q);
BaseType_t xTaskCreate(void (*fn)(void *), const char *name, uint32_t stack, void *arg, UBaseType_t prio, TaskHandle_t *h);
void vTaskDelay(TickType_t t);
// sdio_slave
typedef enum { SDIO_SLAVE_TIMING_PSEND_PSAMPLE = 0, SDIO_SLAVE_TIMING_NSEND_PSAMPLE, SDIO_SLAVE_TIMING_PSEND_NSAMPLE, SDIO_SLAVE_TIMING_NSEND_NSAMPLE } sdio_slave_timing_t;
typedef enum { SDIO_SLAVE_SEND_STREAM = 0, SDIO_SLAVE_SEND_PACKET = 1 } sdio_slave_sending_mode_t;
typedef enum { SDIO_SLAVE_HOSTINT_SEND_NEW_PACKET = BIT(23) } sdio_slave_hostint_t;
typedef void (*sdio_event_cb_t)(uint8_t event);
typedef struct { sdio_slave_timing_t timing; sdio_slave_sending_mode_t sending_mode; int send_queue_size; size_t recv_buffer_size; sdio_event_cb_t event_cb; uint32_t flags; } sdio_slave_config_t;
#define SDIO_SLAVE_FLAG_INTERNAL_PULLUP BIT(2)
typedef void *sdio_slave_buf_handle_t;
esp_err_t sdio_slave_initialize(sdio_slave_config_t *config);
sdio_slave_buf_handle_t sdio_slave_recv_register_buf(uint8_t *start);
esp_err_t sdio_slave_recv_load_buf(sdio_slave_buf_handle_t handle);
esp_err_t sdio_slave_recv_packet(sdio_slave_buf_handle_t *handle_ret, TickType_t wait);
uint8_t *sdio_slave_recv_get_buf(sdio_slave_buf_handle_t handle, size_t *len_o);
esp_err_t sdio_slave_transmit(uint8_t *addr, size_t len);
void sdio_slave_set_host_intena(sdio_slave_hostint_t mask);
esp_err_t sdio_slave_start(void);
// heap, log, sistema
#define MALLOC_CAP_DMA BIT(3)
void *heap_caps_aligned_alloc(size_t alignment, size_t size, uint32_t caps);
void heap_caps_free(void *p);
#define ESP_LOGI(tag, ...) ((void)(tag))
#define ESP_LOGE(tag, ...) ((void)(tag))
esp_err_t esp_efuse_mac_get_default(uint8_t *mac);
void esp_restart(void);
uint32_t esp_get_free_heap_size(void);
int64_t esp_timer_get_time(void);
// eventos e rede
typedef const char *esp_event_base_t;
extern esp_event_base_t WIFI_EVENT, IP_EVENT;
#define ESP_EVENT_ANY_ID (-1)
typedef void (*esp_event_handler_t)(void *arg, esp_event_base_t base, int32_t id, void *data);
esp_err_t esp_event_loop_create_default(void);
esp_err_t esp_event_handler_register(esp_event_base_t base, int32_t id, esp_event_handler_t h, void *arg);
typedef enum { WIFI_EVENT_STA_START = 2, WIFI_EVENT_STA_DISCONNECTED = 5 } wifi_event_t;
typedef enum { IP_EVENT_STA_GOT_IP = 0 } ip_event_t;
typedef struct { uint32_t addr; } esp_ip4_addr_t;
typedef struct { esp_ip4_addr_t ip, netmask, gw; } esp_netif_ip_info_t;
typedef struct { int if_index; void *esp_netif; esp_netif_ip_info_t ip_info; bool ip_changed; } ip_event_got_ip_t;
#define IPSTR "%d.%d.%d.%d"
#define esp_ip4_addr_get_byte(ipaddr, idx) (((const uint8_t *)(&(ipaddr)->addr))[idx])
#define IP2STR(ipaddr) esp_ip4_addr_get_byte(ipaddr, 0), esp_ip4_addr_get_byte(ipaddr, 1), esp_ip4_addr_get_byte(ipaddr, 2), esp_ip4_addr_get_byte(ipaddr, 3)
typedef struct esp_netif_obj esp_netif_t;
esp_err_t esp_netif_init(void);
esp_netif_t *esp_netif_create_default_wifi_sta(void);
typedef void (*esp_sntp_time_cb_t)(struct timeval *tv);
#define CONFIG_LWIP_SNTP_MAX_SERVERS 1
typedef struct esp_sntp_config { bool smooth_sync; bool server_from_dhcp; bool wait_for_sync; bool start; esp_sntp_time_cb_t sync_cb; bool renew_servers_after_new_IP; ip_event_t ip_event_to_renew; size_t index_of_first_server; size_t num_of_servers; const char *servers[CONFIG_LWIP_SNTP_MAX_SERVERS]; } esp_sntp_config_t;
#define ESP_NETIF_SNTP_DEFAULT_CONFIG_MULTIPLE(servers_in_list, list_of_servers) { .smooth_sync = false, .server_from_dhcp = false, .wait_for_sync = true, .start = true, .sync_cb = NULL, .renew_servers_after_new_IP = false, .ip_event_to_renew = IP_EVENT_STA_GOT_IP, .index_of_first_server = 0, .num_of_servers = (servers_in_list), .servers = list_of_servers, }
#define ESP_NETIF_SNTP_DEFAULT_CONFIG(server) ESP_NETIF_SNTP_DEFAULT_CONFIG_MULTIPLE(1, {server})
esp_err_t esp_netif_sntp_init(const esp_sntp_config_t *config);
void esp_netif_sntp_deinit(void);
// Wi-Fi
typedef enum { WIFI_AUTH_OPEN = 0, WIFI_AUTH_WPA2_PSK = 3 } wifi_auth_mode_t;
typedef enum { WPA3_SAE_PWE_UNSPECIFIED, WPA3_SAE_PWE_HUNT_AND_PECK, WPA3_SAE_PWE_HASH_TO_ELEMENT, WPA3_SAE_PWE_BOTH } wifi_sae_pwe_method_t;
typedef struct { int8_t rssi; wifi_auth_mode_t authmode; } wifi_scan_threshold_t;
typedef struct { uint8_t ssid[32]; uint8_t password[64]; wifi_scan_threshold_t threshold; wifi_sae_pwe_method_t sae_pwe_h2e; } wifi_sta_config_t;
typedef union { wifi_sta_config_t sta; } wifi_config_t;
typedef enum { WIFI_MODE_STA = 1 } wifi_mode_t;
typedef enum { WIFI_IF_STA = 0 } wifi_interface_t;
typedef enum { WIFI_STORAGE_FLASH, WIFI_STORAGE_RAM } wifi_storage_t;
typedef struct { int dummy; } wifi_init_config_t;
#define WIFI_INIT_CONFIG_DEFAULT() { 0 }
typedef struct { uint8_t bssid[6]; int8_t rssi; } wifi_ap_record_t;
esp_err_t esp_wifi_init(const wifi_init_config_t *c);
esp_err_t esp_wifi_set_storage(wifi_storage_t s);
esp_err_t esp_wifi_set_mode(wifi_mode_t m);
esp_err_t esp_wifi_set_config(wifi_interface_t i, wifi_config_t *c);
esp_err_t esp_wifi_start(void);
esp_err_t esp_wifi_stop(void);
esp_err_t esp_wifi_connect(void);
esp_err_t esp_wifi_sta_get_ap_info(wifi_ap_record_t *ap);
// MQTT
typedef struct esp_mqtt_client *esp_mqtt_client_handle_t;
typedef enum { MQTT_EVENT_ANY = -1, MQTT_EVENT_CONNECTED = 1, MQTT_EVENT_DISCONNECTED = 2 } esp_mqtt_event_id_t;
typedef struct {
  struct { struct { const char *uri; } address; struct { const char *certificate; size_t certificate_len; esp_err_t (*crt_bundle_attach)(void *conf); } verification; } broker;
  struct { const char *username; const char *client_id; struct { const char *password; } authentication; } credentials;
  struct { struct { const char *topic; const char *msg; int msg_len; int qos; int retain; } last_will; int keepalive; } session;
  struct { int size; int out_size; } buffer;
  struct { uint64_t limit; } outbox;
} esp_mqtt_client_config_t;
esp_mqtt_client_handle_t esp_mqtt_client_init(const esp_mqtt_client_config_t *config);
esp_err_t esp_mqtt_client_register_event(esp_mqtt_client_handle_t c, esp_mqtt_event_id_t e, esp_event_handler_t h, void *arg);
esp_err_t esp_mqtt_client_start(esp_mqtt_client_handle_t c);
esp_err_t esp_mqtt_client_destroy(esp_mqtt_client_handle_t c);
int esp_mqtt_client_enqueue(esp_mqtt_client_handle_t client, const char *topic, const char *data, int len, int qos, int retain, bool store);
esp_err_t esp_crt_bundle_attach(void *conf);
// NVS e OTA
typedef uint32_t nvs_handle_t;
typedef enum { NVS_READONLY, NVS_READWRITE } nvs_open_mode_t;
esp_err_t nvs_flash_init(void);
esp_err_t nvs_flash_erase(void);
esp_err_t nvs_open(const char *ns, nvs_open_mode_t m, nvs_handle_t *h);
esp_err_t nvs_get_blob(nvs_handle_t h, const char *k, void *v, size_t *len);
esp_err_t nvs_set_blob(nvs_handle_t h, const char *k, const void *v, size_t len);
esp_err_t nvs_commit(nvs_handle_t h);
void nvs_close(nvs_handle_t h);
typedef struct esp_partition_t esp_partition_t;
typedef enum { ESP_OTA_IMG_NEW = 0, ESP_OTA_IMG_PENDING_VERIFY = 1, ESP_OTA_IMG_VALID = 2, ESP_OTA_IMG_INVALID = 3, ESP_OTA_IMG_ABORTED = 4, ESP_OTA_IMG_UNDEFINED = -1 } esp_ota_img_states_t;
const esp_partition_t *esp_ota_get_running_partition(void);
esp_err_t esp_ota_get_state_partition(const esp_partition_t *p, esp_ota_img_states_t *s);
esp_err_t esp_ota_mark_app_valid_cancel_rollback(void);
// menuconfig
#define CONFIG_C6_BENCH_SSID ""
#define CONFIG_C6_BENCH_PASS ""
#define CONFIG_C6_BENCH_MQTT_URI ""
#define CONFIG_C6_BENCH_MQTT_USER ""
#define CONFIG_C6_BENCH_MQTT_PASS ""
#define CONFIG_C6_CONFIRM_TIMEOUT_S 120
#define CONFIG_C6_SDIO_TIMING_PSEND_PSAMPLE 1
#ifdef __cplusplus
}
#endif
