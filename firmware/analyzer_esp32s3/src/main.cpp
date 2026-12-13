/* PRISMA ANALYZER — firmware do ESP32-S3 (placa principal).
 *
 *   ADS131M04 corrente (U4) ──SPI──────────────┐
 *   ADS131M04 tensão (U1) ─ isoladores ─ SPI ──┤ ESP32-S3 ──USB CDC ou UART0 / TCP 3333──> host
 *   X1 8,192 MHz e ~SYNC comuns aos dois ADCs: amostragem simultânea.
 *
 * Três tarefas:
 *   - aquisição (núcleo 1, prioridade máxima): a cada ~DRDY do ADC de corrente lê os
 *     dois quadros de 24 bits, confere CRC e sincronismo e põe a amostra na fila;
 *   - processamento (núcleo 0): tira da fila, converte para volts e alimenta o
 *     núcleo de medição classe S (lib/pq_core). Os resultados viram linhas JSON
 *     (lib/analyzer_acq/pq_json) num stream buffer;
 *   - laço do Arduino (núcleo 1): manda as linhas e o estado pela USB (UART0 na rev C) e pela rede,
 *     atende os comandos do host e acerta o relógio (host ou NTP).
 *
 * A calibração fica na flash (NVS, lib/analyzer_acq/analyzer_cal). Comandos que
 * mudam o aparelho (calibração, relógio) só valem pela USB (na rev C, pela UART do Pi):
 * exigem acesso físico.
 *
 * Rev A (ADS131M04, quadro de 6 palavras): SCLK, MOSI e ~SYNC são comuns; cada ADC
 * tem seu ~CS e seu MISO (a saída do isolador nunca fica em alta impedância): o MISO
 * do periférico é trocado pela matriz de GPIO antes de cada leitura.
 * Rev B (ANALYZER_REV_B=1, ADS131M08, quadro de 10 palavras): um SPI por ADC (SPI2 =
 * corrente, SPI3 = tensão), lidos ao mesmo tempo; os canais 4–7 de cada ADC (referência,
 * NTC, curtos) vão em blocos de 0,1 s para o autoteste (lib/analyzer_acq/selftest),
 * fora da fila principal. Sem validação em bancada: ver README.md.
 * Rev C (ANALYZER_REV_C=1): a medição da rev B, com o ESP32-S3-WROOM-1 soldado na placa 02,
 * que encaixa no Raspberry Pi 5 como HAT. O host é o Pi, pela UART0 (GPIO43/44); o IO21 lê
 * a falha do isoPower. Sem a placa 01 (arquivada): sem RTC nem carregador, e a hora vem do
 * Pi (o RTC dele), pelo comando de relógio, como já vinha da USB.
 * Rev F (ANALYZER_REV_F=1): a medição da rev B na placa principal, atrás da CrowPanel P4
 * (hardware/analyzer/placa_principal/REV_F.md). Dois caminhos confiáveis: a USB nativa (PC) e a
 * UART0 (GPIO43/44, 921600) até o P4 da CrowPanel, a interface do aparelho. Na mesma placa:
 * DS3231 (RTC), BQ25895 (carregador, limite de entrada pelo CC da USB-C nos IO9/IO10) e a
 * falha do isoPower no IO21.
 */
#include <Arduino.h>
#include <ESPmDNS.h>
#include <Preferences.h>
#include <WiFi.h>
#include <Wire.h>
#include <sys/time.h>

#include <atomic>

#include "driver/gpio.h"
#include "driver/spi_master.h"
#include "esp_heap_caps.h"
#include "esp_mac.h"
#include "esp_sntp.h"
#include "esp_rom_gpio.h"
#include "esp_system.h"
#include "esp_task_wdt.h"
#include "freertos/stream_buffer.h"
#include "soc/spi_periph.h"

#include "ads131m.h"
#include "analyzer_acq.h"
#include "bq25895.h"
#include "button.h"
#include "hmi_link.h"
#include "analyzer_cal.h"
#include "pq_core.h"
#include "pq_json.h"
#include "rtc_ds3231.h"
#include "selftest.h"
#include "mqtt_route.h"
#include "sensor_link.h"

#if __has_include("secrets.h")
#include "secrets.h"
#endif

// ---------- pinos (J10 da placa principal) ----------
#ifndef ANALYZER_PIN_SCLK
#define ANALYZER_PIN_SCLK 4
#endif
#ifndef ANALYZER_PIN_MOSI
#define ANALYZER_PIN_MOSI 5
#endif
#ifndef ANALYZER_PIN_MISO_I
#define ANALYZER_PIN_MISO_I 6
#endif
#ifndef ANALYZER_PIN_MISO_V
#define ANALYZER_PIN_MISO_V 7
#endif
#ifndef ANALYZER_PIN_CS_I
#define ANALYZER_PIN_CS_I 15
#endif
#ifndef ANALYZER_PIN_CS_V
#define ANALYZER_PIN_CS_V 16
#endif
#ifndef ANALYZER_PIN_DRDY_I
#define ANALYZER_PIN_DRDY_I 17
#endif
#ifndef ANALYZER_PIN_SYNC
#define ANALYZER_PIN_SYNC 8
#endif

// ---------- placa de medição ----------
// 0 = rev A (2 × ADS131M04, um SPI); 1 = rev B (2 × ADS131M08, dois SPI, autoteste e
// identificação dos sensores).
#ifndef ANALYZER_REV_B
#define ANALYZER_REV_B 0
#endif
#define ANALYZER_ADC_CHANNELS (ANALYZER_REV_B ? 8 : 4)
// 1 = rev C: a medição da rev B com o ESP32-S3 soldado na placa 02, encaixada no Pi 5.
#ifndef ANALYZER_REV_C
#define ANALYZER_REV_C 0
#endif
#if ANALYZER_REV_C && !ANALYZER_REV_B
#error "ANALYZER_REV_C pede ANALYZER_REV_B=1 (a medição é a mesma da rev B)"
#endif
// 1 = rev F: a medição da rev B na placa principal, atrás da CrowPanel P4, com RTC e carregador.
#ifndef ANALYZER_REV_F
#define ANALYZER_REV_F 0
#endif
#if ANALYZER_REV_F && (!ANALYZER_REV_B || ANALYZER_REV_C)
#error "ANALYZER_REV_F pede ANALYZER_REV_B=1 e ANALYZER_REV_C=0 (ambiente analyzer_revf)"
#endif
#if ANALYZER_REV_F && !ARDUINO_USB_CDC_ON_BOOT
#error "Rev F: o PC fica na USB nativa e a HMI na UART0; compile com ARDUINO_USB_CDC_ON_BOOT=1"
#endif
// UART0 (GPIO43/44) até a CrowPanel na rev F: mesmas linhas e comandos da USB, cada linha com
// TAB + CRC-32 no fim (lib/analyzer_acq/hmi_link), nos dois sentidos. A UART0 também solta as
// mensagens do ROM na partida: sem CRC, a HMI as descarta.
#ifndef ANALYZER_HMI_UART
#define ANALYZER_HMI_UART ANALYZER_REV_F
#endif
#ifndef ANALYZER_HMI_BAUD
#define ANALYZER_HMI_BAUD 921600
#endif
#define ANALYZER_PIN_HMI_TX 43  // TXD0: solto (entrada) com a tela desligada
// Ligação com o host. Rev A/B: USB CDC (o baud não conta). Rev C: UART0 do ESP32-S3 (GPIO43/44)
// até a UART0 do Pi (GPIO14/15, /dev/ttyAMA0). A saída tem ~18 KB/s em média, com pq_wave de
// ~6 KB, e 115200 baud (11,5 KB/s) não dá conta; 921600 dá 92 KB/s.
#ifndef ANALYZER_HOST_BAUD
#define ANALYZER_HOST_BAUD (ANALYZER_REV_C ? 921600 : 115200)
#endif
#if ANALYZER_REV_C && ARDUINO_USB_CDC_ON_BOOT
#error "Rev C: o host é a UART0; compile com ARDUINO_USB_CDC_ON_BOOT=0 (ambiente analyzer_revc)"
#endif
// EN/FLT do ISOW7741 (pull-up de 10 kΩ na placa): nível baixo = falha do isoPower, e o ADC de
// tensão fica sem alimentação. Só entrada: em saída baixa o GPIO desligaria o conversor.
// -1 = não ligado (rev A e B).
#ifndef ANALYZER_PIN_ISO_FLT
#define ANALYZER_PIN_ISO_FLT ((ANALYZER_REV_C || ANALYZER_REV_F) ? 21 : -1)
#endif
// Rev B: o SPI do ADC de tensão tem SCLK e MOSI próprios (J10 pinos 4 e 6). Mapa completo
// da rev B no README (seção Pinos).
#ifndef ANALYZER_PIN_SCLK_V
#define ANALYZER_PIN_SCLK_V 12
#endif
#ifndef ANALYZER_PIN_MOSI_V
#define ANALYZER_PIN_MOSI_V 11
#endif

// ---------- aquisição ----------
#ifndef ANALYZER_OSR
#define ANALYZER_OSR 256  // 16 kSPS com 8,192 MHz (512 = 8 kSPS se a leitura não couber em 62,5 µs)
#endif
#ifndef ANALYZER_CLKIN_HZ
#define ANALYZER_CLKIN_HZ 8192000
#endif
// Ganho nominal do PGA (sem calibração gravada). Com calibração, vale o ganho dela,
// que se troca pelo comando "set" (faixa de medição), sem parar a leitura.
#ifndef ANALYZER_PGA_V
#define ANALYZER_PGA_V 1  // tensões: o divisor de 944:1 já cabe em ±1,2 V
#endif
#ifndef ANALYZER_PGA_I
#define ANALYZER_PGA_I 1  // correntes: TC = 1; Rogowski = 8..128 conforme a bobina
#endif
#ifndef ANALYZER_SPI_HZ_I
#define ANALYZER_SPI_HZ_I 16000000
#endif
#ifndef ANALYZER_SPI_HZ_V
#define ANALYZER_SPI_HZ_V 8000000  // passa pelos isoladores (ADuM1400C/ADuM5402C, 90 Mbps)
#endif
#ifndef ANALYZER_ISO_DELAY_NS
#define ANALYZER_ISO_DELAY_NS 150  // atraso SCLK -> isolador -> ADC -> isolador -> MISO
#endif

// ---------- medição: valores nominais, usados enquanto não houver calibração gravada ----------
#ifndef ANALYZER_F_NOMINAL
#define ANALYZER_F_NOMINAL 60
#endif
#ifndef ANALYZER_UDIN
#define ANALYZER_UDIN 127  // fase–neutro (mono, 4 fios) ou fase–fase (3 fios)
#endif
#ifndef ANALYZER_WIRING
#define ANALYZER_WIRING 4  // 1 = monofásico, 3 = trifásico 3 fios, 4 = trifásico 4 fios
#endif
#ifndef ANALYZER_V_SCALE
#define ANALYZER_V_SCALE 943.857f  // divisor (1,98 MΩ + 2,10 kΩ) / 2,10 kΩ
#endif
#ifndef ANALYZER_I_SCALE
#define ANALYZER_I_SCALE 148.148f  // TC 100 A:50 mA, carga 27 Ω, ÷2 → 6,75 mV/A
#endif
#ifndef ANALYZER_I_DELAY_US
#define ANALYZER_I_DELAY_US 0.0f  // atraso de fase do sensor de corrente (calibração)
#endif

#ifndef ANALYZER_FIRMWARE
#define ANALYZER_FIRMWARE "0.20.0"
#endif

// ---------- watchdog ----------
// Aquisição, processamento e o laço principal se apresentam ao watchdog de tarefas do
// ESP-IDF. Se um deles ficar parado mais que isso, o aparelho reinicia, e a linha de
// estado traz "reset":5 até a próxima partida. 0 = sem watchdog.
#ifndef ANALYZER_WDT_MS
#define ANALYZER_WDT_MS 8000
#endif

// ---------- identificação dos sensores de corrente (placa 02 rev B) ----------
// DS2484 + PCA9536 + TMUX1108 no I2C do J10 (pinos 14 e 15). A rev A não tem: 0.
#ifndef ANALYZER_SENSOR_ID
#define ANALYZER_SENSOR_ID ANALYZER_REV_B
#endif
#ifndef ANALYZER_PIN_SDA
#define ANALYZER_PIN_SDA 1  // J10-14 e J5-2 (ver o mapa da rev B no README)
#endif
#ifndef ANALYZER_PIN_SCL
#define ANALYZER_PIN_SCL 2
#endif

// ---------- RTC com bateria (placa principal rev F) ----------
// DS3231SN no I2C (0x68), o mesmo barramento do BQ25895 e da identificação dos sensores
// (pinos ANALYZER_PIN_SDA/_SCL). Sem RTC na placa: 0.
#ifndef ANALYZER_RTC
#define ANALYZER_RTC ANALYZER_REV_F
#endif
// ---------- carregador e bateria (placa principal rev F) ----------
// BQ25895 no I2C (0x6A): ICHG, IINLIM pelo CC da USB-C, watchdog do chip e leitura da
// bateria na linha de estado (lib/analyzer_acq/bq25895). Sem carregador na placa: 0.
#ifndef ANALYZER_CHARGER
#define ANALYZER_CHARGER ANALYZER_REV_F
#endif
#ifndef ANALYZER_ICHG_MA
#define ANALYZER_ICHG_MA 960  // trilhas de 0,3 mm da rev F; 1S2P de 18650 aguentaria mais
#endif
#ifndef ANALYZER_IINLIM_MAX_MA
#define ANALYZER_IINLIM_MAX_MA 1500  // idem, até a placa ganhar áreas de cobre de potência
#endif
// CC1 e CC2 da USB-C (ADC1, 10 kΩ em série, Rd de 5,1 kΩ na placa): a fonte anuncia a
// corrente pelo Rp. -1 = sem leitura: IINLIM de 500 mA.
#ifndef ANALYZER_PIN_CC1
#define ANALYZER_PIN_CC1 (ANALYZER_REV_F ? 9 : -1)
#endif
#ifndef ANALYZER_PIN_CC2
#define ANALYZER_PIN_CC2 (ANALYZER_REV_F ? 10 : -1)
#endif
// INT do BQ25895 (dreno aberto, 10 kΩ na placa): pulso baixo de 256 µs a cada mudança de
// estado ou falha; o ESP lê o chip sem esperar o passo de 2 s. -1 = só o passo.
#ifndef ANALYZER_PIN_CHG_INT
#define ANALYZER_PIN_CHG_INT (ANALYZER_REV_F ? 13 : -1)
#endif
// Botão liga/desliga (pelo BAT54W do QON; 10 kΩ ao 3,3 V; baixo = apertado). Toque longo
// (3 s): modo de transporte, só na bateria. Toque curto: religa a tela, cancela o
// desligamento ou vai à HMI como evento. -1 = sem botão.
#ifndef ANALYZER_PIN_BTN
#define ANALYZER_PIN_BTN (ANALYZER_REV_F ? 48 : -1)
#endif
// HMI_EN: boost e chave dos 5 V da CrowPanel. Pull-up de 100 kΩ na placa: a tela liga sem
// firmware no S3. Baixo desliga a CrowPanel sem parar a medição. -1 = sem chave.
#ifndef ANALYZER_PIN_HMI_EN
#define ANALYZER_PIN_HMI_EN (ANALYZER_REV_F ? 14 : -1)
#endif
#define ANALYZER_I2C (ANALYZER_SENSOR_ID || ANALYZER_RTC || ANALYZER_CHARGER)
#if ANALYZER_REV_C && (ANALYZER_RTC || ANALYZER_CHARGER)
#error "Rev C não tem RTC nem carregador: a hora vem do Pi e a bateria é do UPS"
#endif

// ---------- rede (opcional, com include/secrets.h) ----------
#ifndef PRISMA_TCP_PORT
#define PRISMA_TCP_PORT 3333
#endif
#ifndef PRISMA_HOSTNAME
#define PRISMA_HOSTNAME "prisma"
#endif
#ifndef PRISMA_NTP_SERVER
#define PRISMA_NTP_SERVER "pool.ntp.org"
#endif
#if defined(PRISMA_WIFI_SSID) && defined(PRISMA_WIFI_PASSWORD)
#define ANALYZER_WIFI 1
#else
#define ANALYZER_WIFI 0
#endif
// MQTT (opcional): com PRISMA_MQTT_URI no secrets.h o aparelho publica as medições em
// <PRISMA_MQTT_PREFIX>/<série>/... (lib/iot/mqtt_route.h). Só publica: não assina nada.
#if ANALYZER_WIFI && defined(PRISMA_MQTT_URI)
#define ANALYZER_MQTT 1
#else
#define ANALYZER_MQTT 0
#endif
#ifndef PRISMA_MQTT_PREFIX
#define PRISMA_MQTT_PREFIX "prisma"
#endif
#ifndef PRISMA_MQTT_WINDOWS
#define PRISMA_MQTT_WINDOWS 0  // pq_window, 5 por segundo
#endif
#ifndef PRISMA_MQTT_AGG3S
#define PRISMA_MQTT_AGG3S 0  // pq_agg de 3 s, com harmônicas (~4 KB cada)
#endif
#ifndef PRISMA_MQTT_SLOW_S
#define PRISMA_MQTT_SLOW_S 60  // status e pq_selftest
#endif
#ifndef PRISMA_MQTT_OUTBOX_KB
#define PRISMA_MQTT_OUTBOX_KB 64  // fila do cliente enquanto a rede cai
#endif
#if ANALYZER_MQTT
#include "esp_crt_bundle.h"
#include "mqtt_client.h"
#endif

namespace {

constexpr ads131m::Osr osrCode() {
  return ANALYZER_OSR == 128    ? ads131m::Osr::k128
         : ANALYZER_OSR == 256  ? ads131m::Osr::k256
         : ANALYZER_OSR == 1024 ? ads131m::Osr::k1024
                                : ads131m::Osr::k512;
}
static_assert(ANALYZER_OSR == 128 || ANALYZER_OSR == 256 || ANALYZER_OSR == 512 || ANALYZER_OSR == 1024,
              "ANALYZER_OSR deve ser 128, 256, 512 ou 1024");

constexpr unsigned kAdcChannels = ANALYZER_ADC_CHANNELS;
constexpr unsigned kFrameWordsHw = ads131m::frameWords(kAdcChannels);
constexpr size_t kFrame24 = kFrameWordsHw * 3;  // 18 bytes (rev A) ou 30 (rev B)
constexpr bool kRevB = ANALYZER_REV_B != 0;

spi_device_handle_t devI = nullptr, devV = nullptr;
uint32_t spiHzI = 0, spiHzV = 0;
TaskHandle_t acqTask = nullptr, procTask = nullptr;

// Aquisição → processamento.
acq::Ring<acq::Raw> ring;
acq::Counters acqCounters{};  // escrito só pela aquisição
std::atomic<uint32_t> missed{0}, drdyTimeouts{0}, acqMaxUs{0}, ringOverflow{0};
uint16_t adcIdI = 0, adcIdV = 0;
bool adcOk = false, psram = false, memoryOk = false;
std::atomic<uint32_t> acqCount{0};  // amostras postas na fila (= numeração do núcleo, módulo 2^32)
std::atomic<uint32_t> targetPga{0};  // ganhos pedidos (acq::packPga); a aquisição os aplica
acq::PgaSwitch pgaSwitch;            // só a tarefa de aquisição usa
// Autoteste (rev B): a aquisição soma os canais 4–7, o laço converte os blocos.
acq::DiagAcc diagAcc;                // só a tarefa de aquisição usa
acq::Ring<acq::DiagBlock> diagRing;
acq::DiagBlock diagMem[16];
selftest::SelfTest selfTest;         // só o laço usa

// Calibração: `settings` é do laço (comandos); o processamento recebe uma cópia.
cal::Settings settings;
bool settingsSaved = false;  // em uso = gravado na flash
Preferences prefs;
uint32_t bootCount = 0;  // partidas contadas na NVS: "boot" do pq_info
pq::Config baseCfg;  // fs, OSR, filtro: fixos desde a partida
portMUX_TYPE handoff = portMUX_INITIALIZER_UNLOCKED;
pq::Config appliedCfg;  // calibração aplicada (settings + sensores identificados + temperatura)
cal::Effect effect;     // canais com sensor ausente ou trocado
pq::Config pendingCfg;
std::atomic<bool> settingsPending{false};

// Relógio: hora UTC (ms) numa amostra contada por acqCount.
enum ClockSource : uint8_t { kClockNone, kClockHost, kClockNtp, kClockRtc };
std::atomic<uint8_t> clockSource{kClockNone};
struct ClockMark {
  int64_t unixMs;
  uint32_t count;
};
ClockMark pendingClock{}, lastClock{};
std::atomic<bool> clockPending{false}, ntpSynced{false};
bool rtcSyncWanted = false;  // NTP ou PC acertaram a hora: regravar o RTC na próxima virada
uint32_t externalSyncMs = 0;  // millis() do último acerto pelo NTP ou pelo PC
bool clockValid = false;  // só a tarefa de processamento lê e escreve

// Processamento → saída.
StreamBufferHandle_t outStream = nullptr;
std::atomic<uint32_t> procMaxUs{0}, outDropLines{0}, windows{0}, flaggedWindows{0};
std::atomic<int32_t> waveEvery{0};  // forma de onda a cada N janelas (comando "wave")
pq::Engine engine;
float fs = 16000;

// ---------- SPI dos dois ADCs ----------

// MISO do SPI2: a matriz de GPIO liga o pino escolhido ao sinal de entrada (rev A).
inline void routeMiso(int pin) { esp_rom_gpio_connect_in_signal(pin, spi_periph_signal[SPI2_HOST].spiq_in, false); }

void transfer(spi_device_handle_t dev, int misoPin, const uint8_t *tx, uint8_t *rx, size_t bytes) {
  spi_transaction_t t = {};
  t.length = bytes * 8;
  t.tx_buffer = tx;
  t.rx_buffer = rx;
  const bool shared = !kRevB && misoPin != ANALYZER_PIN_MISO_I;
  if (shared) routeMiso(misoPin);
  spi_device_polling_transmit(dev, &t);
  if (shared) routeMiso(ANALYZER_PIN_MISO_I);
}

// Os dois quadros de leitura: em sequência no SPI comum (rev A) ou ao mesmo tempo nos
// dois SPI (rev B: 2 × 240 bits em série não cabem nos 62,5 µs de uma amostra).
void readBoth(const uint8_t *txI, uint8_t *rxI, const uint8_t *txV, uint8_t *rxV) {
  if (!kRevB) {
    transfer(devI, ANALYZER_PIN_MISO_I, txI, rxI, kFrame24);
    transfer(devV, ANALYZER_PIN_MISO_V, txV, rxV, kFrame24);
    return;
  }
  spi_transaction_t ti = {}, tv = {};
  ti.length = tv.length = kFrame24 * 8;
  ti.tx_buffer = txI;
  ti.rx_buffer = rxI;
  tv.tx_buffer = txV;
  tv.rx_buffer = rxV;
  spi_device_polling_start(devI, &ti, portMAX_DELAY);
  spi_device_polling_start(devV, &tv, portMAX_DELAY);
  spi_device_polling_end(devI, portMAX_DELAY);
  spi_device_polling_end(devV, portMAX_DELAY);
}

// Um quadro de comando (palavras de 24 bits); devolve a resposta ao comando anterior.
uint16_t command(spi_device_handle_t dev, int misoPin, const uint16_t *words, size_t nWords) {
  uint8_t tx[kFrame24] = {}, rx[kFrame24] = {};
  const size_t bytes = ads131m::buildFrame(3, words, nWords, kFrameWordsHw, tx, sizeof tx);
  transfer(dev, misoPin, tx, rx, bytes);
  return static_cast<uint16_t>((rx[0] << 8) | rx[1]);
}

void pulseSync(uint32_t lowUs) {
  digitalWrite(ANALYZER_PIN_SYNC, LOW);
  delayMicroseconds(lowUs);
  digitalWrite(ANALYZER_PIN_SYNC, HIGH);
}

// Configura um ADC já resetado; devolve o registrador ID (0x24xx no M04, 0x28xx no M08).
uint16_t configureAdc(spi_device_handle_t dev, int misoPin, const uint8_t *pga) {
  using namespace ads131m;
  const unsigned gains[kChannels] = {pga[0], pga[1], pga[2], pga[3]};
  const uint16_t mode[] = {wreg(kRegMode, 1), kMode24};
  const uint16_t clock[] = {wreg(kRegClock, 1), clockReg(static_cast<uint8_t>(drdyAll(kAdcChannels)), osrCode())};
  const uint16_t gain[] = {wreg(kRegGain, 1), gainReg(gains)};
  const uint16_t gain2[] = {wreg(kRegGain2, 1), 0};  // canais 4–7 (autoteste) no ganho 1
  const uint16_t id[] = {rreg(kRegId, 1)};
  const uint16_t null[] = {kNull};
  command(dev, misoPin, mode, 2);
  command(dev, misoPin, clock, 2);
  command(dev, misoPin, gain, 2);
  if (kRevB) command(dev, misoPin, gain2, 2);
  command(dev, misoPin, id, 1);
  return command(dev, misoPin, null, 1);
}

// Acrescenta o ADC ao barramento na maior frequência que o driver aceitar (com o
// atraso dos isoladores, o limite pode ficar abaixo do pedido).
bool addDevice(spi_host_device_t host, int csPin, uint32_t hz, int inputDelayNs, spi_device_handle_t *dev,
               uint32_t *actual) {
  for (; hz >= 1000000; hz /= 2) {
    spi_device_interface_config_t cfg = {};
    cfg.mode = 1;  // CPOL = 0, CPHA = 1
    cfg.queue_size = 1;
    cfg.clock_speed_hz = static_cast<int>(hz);
    cfg.spics_io_num = csPin;
    cfg.input_delay_ns = inputDelayNs;
    if (spi_bus_add_device(host, &cfg, dev) == ESP_OK) {
      *actual = hz;
      return true;
    }
  }
  return false;
}

bool initAdcs() {
  spi_bus_config_t bus = {};
  bus.mosi_io_num = ANALYZER_PIN_MOSI;
  bus.miso_io_num = ANALYZER_PIN_MISO_I;
  bus.sclk_io_num = ANALYZER_PIN_SCLK;
  bus.quadwp_io_num = -1;
  bus.quadhd_io_num = -1;
  bus.max_transfer_sz = 64;
  bus.flags = SPICOMMON_BUSFLAG_MASTER | SPICOMMON_BUSFLAG_GPIO_PINS;  // pela matriz: o MISO pode trocar
  if (spi_bus_initialize(SPI2_HOST, &bus, SPI_DMA_DISABLED) != ESP_OK) return false;
  if (!addDevice(SPI2_HOST, ANALYZER_PIN_CS_I, ANALYZER_SPI_HZ_I, 0, &devI, &spiHzI)) return false;
  if (kRevB) {  // o ADC de tensão no SPI3, com SCLK, MOSI e MISO próprios
    spi_bus_config_t busV = bus;
    busV.mosi_io_num = ANALYZER_PIN_MOSI_V;
    busV.miso_io_num = ANALYZER_PIN_MISO_V;
    busV.sclk_io_num = ANALYZER_PIN_SCLK_V;
    if (spi_bus_initialize(SPI3_HOST, &busV, SPI_DMA_DISABLED) != ESP_OK) return false;
    if (!addDevice(SPI3_HOST, ANALYZER_PIN_CS_V, ANALYZER_SPI_HZ_V, ANALYZER_ISO_DELAY_NS, &devV, &spiHzV))
      return false;
  } else {
    if (!addDevice(SPI2_HOST, ANALYZER_PIN_CS_V, ANALYZER_SPI_HZ_V, ANALYZER_ISO_DELAY_NS, &devV, &spiHzV))
      return false;
    gpio_reset_pin(static_cast<gpio_num_t>(ANALYZER_PIN_MISO_V));
    gpio_set_direction(static_cast<gpio_num_t>(ANALYZER_PIN_MISO_V), GPIO_MODE_INPUT);
    routeMiso(ANALYZER_PIN_MISO_I);
  }

  // ~SYNC/~RESET baixo por mais de 2048 ciclos de CLKIN (250 µs) reseta os dois ADCs.
  pulseSync(2000);
  delay(5);
  adcIdI = configureAdc(devI, ANALYZER_PIN_MISO_I, settings.pga + pq::I1);
  adcIdV = configureAdc(devV, ANALYZER_PIN_MISO_V, settings.pga);
  pgaSwitch.begin(acq::packPga(settings.pga));
  targetPga.store(pgaSwitch.active());
  // Pulso curto (> 1 ciclo de CLKIN, < 250 µs): realinha os filtros dos dois ADCs
  // no mesmo instante e limpa as FIFOs. Daqui em diante amostram juntos.
  pulseSync(2);
  return (adcIdI >> 8) == ads131m::idOf(kAdcChannels) && (adcIdV >> 8) == ads131m::idOf(kAdcChannels);
}

// ---------- tarefas ----------

// Tarefas que não conseguiram se inscrever no watchdog: com alguma, "wdt" sai 0.
std::atomic<uint32_t> wdtJoinFailures{0};

// Inscreve a tarefa que chama no watchdog e o alimenta no máximo uma vez por segundo
// (ou a cada ¼ do tempo, se ele for menor): esp_task_wdt_reset() a cada amostra
// (16 kSPS) gastaria o tempo da leitura.
class WatchdogFeed {
 public:
  void join() {
#if ANALYZER_WDT_MS
    const esp_err_t err = esp_task_wdt_add(nullptr);
    joined_ = err == ESP_OK || err == ESP_ERR_INVALID_ARG;  // INVALID_ARG: já inscrita
    if (!joined_) wdtJoinFailures.fetch_add(1);
#endif
  }
  void feed() {
#if ANALYZER_WDT_MS
    constexpr uint32_t kEveryMs = ANALYZER_WDT_MS / 4 < 1000 ? ANALYZER_WDT_MS / 4 : 1000;
    const uint32_t now = millis();
    if (joined_ && now - last_ >= kEveryMs) {
      last_ = now;
      esp_task_wdt_reset();
    }
#endif
  }

 private:
  bool joined_ = false;
  uint32_t last_ = 0;
};

WatchdogFeed loopWdt;
bool watchdogOk = false;

// O Arduino-ESP32 já inicia o watchdog de tarefas (5 s, com reinício) vigiando só a
// tarefa ociosa do núcleo 0. Aqui o tempo passa a ser ANALYZER_WDT_MS e a ociosa sai
// da lista (idle_core_mask 0): o processamento ocupa o núcleo 0 por muito tempo sem
// que isso seja travamento. Quem é vigiado são as três tarefas do aparelho. Com
// ANALYZER_WDT_MS 0, a ociosa também sai e nada fica vigiado.
bool startWatchdog() {
  static_assert(ANALYZER_WDT_MS == 0 || ANALYZER_WDT_MS >= 100, "ANALYZER_WDT_MS: 0 ou pelo menos 100 ms");
  const esp_task_wdt_config_t c = {ANALYZER_WDT_MS ? ANALYZER_WDT_MS : 5000, 0, ANALYZER_WDT_MS != 0};
  esp_err_t err = esp_task_wdt_reconfigure(&c);
#if ANALYZER_WDT_MS
  if (err == ESP_ERR_INVALID_STATE) err = esp_task_wdt_init(&c);  // ainda não iniciado
  return err == ESP_OK;
#else
  (void)err;  // não iniciado (INVALID_STATE) também serve: nada vigiado
  return false;
#endif
}

// Motivo da última partida, para a linha de estado (número: o grupo "adc" só leva números).
// 1 ligado, 2 pino EN, 3 software, 4 pânico, 5 watchdog, 6 sono, 7 queda de tensão, 8 USB, 0 outro.
int resetReason() {
  switch (esp_reset_reason()) {
    case ESP_RST_POWERON: return 1;
    case ESP_RST_EXT: return 2;
    case ESP_RST_SW: return 3;
    case ESP_RST_PANIC: return 4;
    case ESP_RST_INT_WDT:
    case ESP_RST_TASK_WDT:
    case ESP_RST_WDT: return 5;
    case ESP_RST_DEEPSLEEP: return 6;
    case ESP_RST_BROWNOUT: return 7;
    case ESP_RST_USB: return 8;
    default: return 0;
  }
}

void IRAM_ATTR onDrdy() {
  BaseType_t woken = pdFALSE;
  vTaskNotifyGiveFromISR(acqTask, &woken);
  if (woken) portYIELD_FROM_ISR();
}

void acquisition(void *) {
  static uint8_t txI[kFrame24], txV[kFrame24], rxI[kFrame24], rxV[kFrame24];
  WatchdogFeed wdt;
  wdt.join();
  for (;;) {
    wdt.feed();  // também sem ~DRDY: o ADC parado aparece em drdy_timeouts, não em reinícios
    const uint32_t pending = ulTaskNotifyTake(pdTRUE, pdMS_TO_TICKS(20));
    if (!pending) {  // sem ~DRDY: clock, alimentação ou cabo
      ++drdyTimeouts;
      continue;
    }
    const uint32_t start = micros();
    if (pending > 1) missed.fetch_add(pending - 1, std::memory_order_relaxed);
    // Quadro de leitura: NULL, ou WREG GAIN quando a faixa muda (sem parar a leitura).
    pgaSwitch.prepare(targetPga.load(std::memory_order_relaxed), txI, txV, kFrame24);
    readBoth(txI, rxI, txV, rxV);
    ads131m::Frame fi, fv;
    ads131m::parseFrame(rxI, 3, fi, kAdcChannels);
    ads131m::parseFrame(rxV, 3, fv, kAdcChannels);
    acq::Raw raw;
    acq::combine(fi, fv, pending > 1, raw, acqCounters, pgaSwitch.awaitingV());
    pgaSwitch.finish(fi, fv, raw, acqCounters);
    if (kRevB) {
      static acq::DiagBlock block;
      if (diagAcc.add(fv, fi, raw.flags, block)) diagRing.push(block);  // cheia: o laço atrasou, perde o bloco
    }
    if (ring.push(raw)) acqCount.fetch_add(1, std::memory_order_release);
    else ++ringOverflow;  // o processamento atrasou: a janela sai marcada
    const uint32_t busy = micros() - start;
    if (busy > acqMaxUs.load(std::memory_order_relaxed)) acqMaxUs.store(busy, std::memory_order_relaxed);
  }
}

// Resultados do núcleo → linhas JSON no stream buffer (uma linha inteira ou nada).
class Output : public pq::Listener {
 public:
  void onSamples(const pq::Window &w, const float *rows, uint32_t n) override {
    const int32_t every = waveEvery.load(std::memory_order_relaxed);
    if (every > 0 && w.seq % static_cast<uint32_t>(every) == 0) send(pqjson::wave(w, rows, n, fs, line_, sizeof line_));
  }
  void onWindow(const pq::Window &w) override {
    ++windows;
    if (w.flags) ++flaggedWindows;
    send(pqjson::window(w, fs, line_, sizeof line_, utc(w.start)));
  }
  void onAggregate(const pq::Aggregate &a) override { send(pqjson::aggregate(a, line_, sizeof line_, utc(a.start))); }
  void onEvent(const pq::Event &e) override { send(pqjson::event(e, fs, line_, sizeof line_, utc(e.start))); }
  void onFrequency(const pq::Frequency &f) override { send(pqjson::frequency(f, line_, sizeof line_, utc(f.start))); }

 private:
  static double utc(uint64_t sample) { return clockValid ? engine.utcMs(sample) : -1; }
  void send(size_t n) {
    if (!n || xStreamBufferSpacesAvailable(outStream) < n) {
      ++outDropLines;
      return;
    }
    xStreamBufferSend(outStream, line_, n, 0);
  }
  char line_[pqjson::kMaxLine];
};
Output output;

// Calibração e relógio novos, vindos do laço (entre duas amostras).
void takeHandoff() {
  if (settingsPending.load(std::memory_order_acquire)) {
    pq::Config c;
    portENTER_CRITICAL(&handoff);
    c = pendingCfg;
    settingsPending.store(false, std::memory_order_relaxed);
    portEXIT_CRITICAL(&handoff);
    engine.reconfigure(c);
  }
  if (clockPending.load(std::memory_order_acquire)) {
    ClockMark m;
    portENTER_CRITICAL(&handoff);
    m = pendingClock;
    clockPending.store(false, std::memory_order_relaxed);
    portEXIT_CRITICAL(&handoff);
    // Índice (64 bits) da amostra contada em m.count: perto do que o núcleo já viu.
    const uint64_t total = engine.samples();
    const int64_t index = static_cast<int64_t>(total) + static_cast<int32_t>(m.count - static_cast<uint32_t>(total));
    engine.setClock(m.unixMs - llround(static_cast<double>(index) * 1000.0 / fs));
    clockValid = true;
  }
}

void processing(void *) {
  acq::Raw raw;
  float volts[pq::kCh];
  uint32_t lostSeen = 0;
  WatchdogFeed wdt;
  wdt.join();
  for (;;) {
    wdt.feed();
    takeHandoff();
    bool any = false;
    while (ring.pop(raw)) {
      any = true;
      wdt.feed();  // fila sempre cheia é atraso (ring_overflow), não travamento
      // Amostras perdidas na fila: a janela em curso sai marcada.
      const uint32_t lost = ringOverflow.load(std::memory_order_relaxed);
      if (lost != lostSeen) {
        lostSeen = lost;
        raw.flags |= pq::kFlagAdc;
      }
      acq::toVolts(raw, volts);
      const uint32_t t0 = micros();
      engine.push(volts, raw.flags);
      const uint32_t dt = micros() - t0;
      if (dt > procMaxUs.load(std::memory_order_relaxed)) procMaxUs.store(dt, std::memory_order_relaxed);
    }
    if (!any) vTaskDelay(1);
  }
}

// ---------- saída: USB CDC e um cliente TCP ----------
uint32_t usbDropBytes = 0, tcpDropBytes = 0;
#if ANALYZER_HMI_UART
uint32_t hmiDropBytes = 0, hmiCrcErrors = 0;

void hmiWrite(const uint8_t *data, size_t n, void *) { Serial0.write(data, n); }

void beginHmiUart() {
  Serial0.setTxBufferSize(16384);
  Serial0.setRxBufferSize(1024);
  Serial0.begin(ANALYZER_HMI_BAUD);  // UART0, GPIO44 (RX) e GPIO43 (TX), até a CrowPanel
}
#endif
[[maybe_unused]] bool hmiOn = true;  // HMI_EN: com a tela desligada a UART0 para

#if ANALYZER_WIFI
WiFiServer tcpServer(PRISMA_TCP_PORT);
WiFiClient tcpClient;
bool netStarted = false;
#endif

// MAC de fábrica (eFuse): o número de série do relatório de calibração e dos tópicos MQTT.
const char *deviceSerial() {
  static char serial[13] = "";
  if (!serial[0]) {
    uint8_t mac[6] = {};
    if (esp_efuse_mac_get_default(mac) == ESP_OK)
      snprintf(serial, sizeof serial, "%02X%02X%02X%02X%02X%02X", mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);
  }
  return serial;
}

#if ANALYZER_MQTT
esp_mqtt_client_handle_t mqttClient = nullptr;
std::atomic<bool> mqttConnected{false}, mqttResend{false};
iot::Router mqttRouter([] {
  iot::Options o;
  o.windows = PRISMA_MQTT_WINDOWS != 0;
  o.agg3s = PRISMA_MQTT_AGG3S != 0;
  o.slowPeriodMs = PRISMA_MQTT_SLOW_S * 1000u;
  return o;
}());
uint32_t mqttSent = 0, mqttDrop = 0;
char mqttOnline[64];

void onMqtt(void *, esp_event_base_t, int32_t id, void *) {
  if (id == MQTT_EVENT_CONNECTED) {
    esp_mqtt_client_enqueue(mqttClient, mqttOnline, "1", 1, 1, 1, true);
    mqttConnected.store(true);
    mqttResend.store(true);  // o loop manda info, config e sensores de novo (retidos)
  } else if (id == MQTT_EVENT_DISCONNECTED) {
    mqttConnected.store(false);
  }
}

void startMqtt() {
  iot::topic(PRISMA_MQTT_PREFIX, deviceSerial(), "online", mqttOnline, sizeof mqttOnline);
  static char clientId[24];
  snprintf(clientId, sizeof clientId, "prisma-%s", deviceSerial());
  esp_mqtt_client_config_t c = {};
  c.broker.address.uri = PRISMA_MQTT_URI;
#ifdef PRISMA_MQTT_CA
  c.broker.verification.certificate = PRISMA_MQTT_CA;
#else
  c.broker.verification.crt_bundle_attach = esp_crt_bundle_attach;  // CAs públicas (mqtts://)
#endif
  c.credentials.client_id = clientId;
#ifdef PRISMA_MQTT_USER
  c.credentials.username = PRISMA_MQTT_USER;
#endif
#ifdef PRISMA_MQTT_PASSWORD
  c.credentials.authentication.password = PRISMA_MQTT_PASSWORD;
#endif
  c.session.last_will.topic = mqttOnline;  // "0" retido quando o aparelho some
  c.session.last_will.msg = "0";
  c.session.last_will.msg_len = 1;
  c.session.last_will.qos = 1;
  c.session.last_will.retain = 1;
  c.session.keepalive = 30;
  c.buffer.out_size = pqjson::kMaxLine + 256;  // a maior linha cabe num pacote
  c.outbox.limit = PRISMA_MQTT_OUTBOX_KB * 1024u;
  c.task.priority = 2;  // abaixo do processamento
  mqttClient = esp_mqtt_client_init(&c);
  if (!mqttClient) return;
  esp_mqtt_client_register_event(mqttClient, MQTT_EVENT_ANY, onMqtt, nullptr);
  if (esp_mqtt_client_start(mqttClient) != ESP_OK) {
    esp_mqtt_client_destroy(mqttClient);
    mqttClient = nullptr;
  }
}

// As linhas de um bloco vão para a fila do cliente (cópia); quem manda é a tarefa do esp-mqtt.
// Rede caída: QoS 0 é descartada aqui; QoS 1 espera na fila (até PRISMA_MQTT_OUTBOX_KB).
void publishMqtt(const uint8_t *data, size_t len) {
  if (!mqttClient) return;
  const bool up = mqttConnected.load();
  iot::forEachLine(data, len, [up](const char *line, size_t n) {
    iot::Route r;
    if (!mqttRouter.route(line, n, millis(), r)) return;
    char topic[96];
    if (!iot::topic(PRISMA_MQTT_PREFIX, deviceSerial(), r.suffix, topic, sizeof topic)) return;
    if (!up && r.qos == 0) {
      ++mqttDrop;
      return;
    }
    // store=true também no QoS 0: sem ele o esp-mqtt não guarda e a mensagem não sai
    const int id = esp_mqtt_client_enqueue(mqttClient, topic, line, static_cast<int>(iot::payloadLen(line, n)),
                                           r.qos, r.retain, true);
    if (id < 0) ++mqttDrop;
    else ++mqttSent;
  });
}
#endif

void writeOut(const uint8_t *data, size_t len) {
  if (Serial) {
    if (Serial.availableForWrite() >= static_cast<int>(len)) Serial.write(data, len);
    else usbDropBytes += len;  // host sem ler: a linha incompleta é descartada pelo parser
  }
#if ANALYZER_HMI_UART
  const size_t framed = hmilink::framedSize(data, len);
  if (hmiOn) {  // tela desligada: a UART está parada
    if (Serial0.availableForWrite() >= static_cast<int>(framed)) hmilink::frame(data, len, hmiWrite, nullptr);
    else hmiDropBytes += framed;  // UART cheia: nada sai, para não cortar uma linha
  }
#endif
#if ANALYZER_WIFI
  if (tcpClient && tcpClient.connected()) {
    const size_t sent = tcpClient.write(data, len);
    if (sent < len) {  // cliente lento: derruba e deixa reconectar
      tcpDropBytes += len - sent;
      tcpClient.stop();
    }
  }
#endif
#if ANALYZER_MQTT
  publishMqtt(data, len);
#endif
}

void sendInfo() {
  static char line[640];
  static const char *clocks[] = {"none", "host", "ntp", "rtc"};
  pqjson::Info i{ANALYZER_FIRMWARE, fs, settings.fNominal, settings.uDin, cal::wiringOf(settings.wiring),
                 settings.pga[pq::V1], settings.pga[pq::I1]};
  i.clock = clocks[clockSource.load() % 4];
  i.calibrated = settingsSaved && settings.id[0] && cal::gainsMatch(settings) && cal::sensorsMatch(settings) &&
                 !effect.missing && !effect.changed;
  i.pga = settings.pga;
  i.calId = settings.id;
  i.serial = deviceSerial();
  i.boot = bootCount;
  const size_t n = pqjson::info(i, line, sizeof line);
  if (n) writeOut(reinterpret_cast<uint8_t *>(line), n);
}

void sendConfig() {
  static char line[1536];
  const size_t n = pqjson::config(settings, settingsSaved, line, sizeof line, &appliedCfg, effect);
  if (n) writeOut(reinterpret_cast<uint8_t *>(line), n);
}

void sendAck(pqjson::Cmd cmd, const char *error) {
  char line[160];
  const size_t n = pqjson::ack(pqjson::cmdName(cmd), error, line, sizeof line);
  if (n) writeOut(reinterpret_cast<uint8_t *>(line), n);
}

void postSettings();

// ---------- I2C (identificação dos sensores, RTC) ----------
#if ANALYZER_I2C
class WireBus : public i2c::Bus {
 public:
  bool write(uint8_t addr, const uint8_t *data, size_t n) override {
    Wire.beginTransmission(addr);
    Wire.write(data, n);
    return Wire.endTransmission() == 0;
  }
  bool read(uint8_t addr, uint8_t *data, size_t n) override {
    if (Wire.requestFrom(addr, n) != n) return false;
    for (size_t i = 0; i < n; ++i) data[i] = static_cast<uint8_t>(Wire.read());
    return true;
  }
  void waitUs(uint32_t us) override {
    if (us >= 1000) vTaskDelay(pdMS_TO_TICKS((us + 999) / 1000));  // tPROG: não segura o núcleo
    else delayMicroseconds(us);
  }
};
WireBus wireBus;
#endif

// ---------- identificação dos sensores ----------
#if ANALYZER_SENSOR_ID
sensor::Link sensorLink(wireBus);
sensor::Scanner sensorScan(sensorLink);
bool sensorBusReady = false;
uint32_t lastSensorStep = 0;

void sendSensor(unsigned port) {
  char line[512];
  const size_t n = pqjson::sensorPort(port, sensorScan.port(port), line, sizeof line);
  if (n) writeOut(reinterpret_cast<uint8_t *>(line), n);
}

// Um conector a cada 500 ms (cada um a cada 2 s); manda pq_sensor quando muda.
void serviceSensors() {
  if (millis() - lastSensorStep < 500) return;
  lastSensorStep = millis();
  if (!sensorBusReady) sensorBusReady = sensorLink.begin();  // de novo se o DS2484 reiniciou
  const int k = sensorBusReady ? sensorScan.step() : -1;
  if (k < 0) return;
  if (sensorScan.port(k).state == sensor::State::BusError) sensorBusReady = false;
  sendSensor(k);
  const cal::Effect before = effect;
  postSettings();  // a escala de um canal pelo sensor muda com o sensor
  sendConfig();
  if (effect != before || cal::fromSensor(settings, pq::I1 + k)) sendInfo();
}

#else
void serviceSensors() {}
#endif

// Sensores identificados, temperatura (NTC) e referência de agora (rev B).
cal::Live live() {
  cal::Live l;
#if ANALYZER_SENSOR_ID
  l.ports = &sensorScan.port(0);  // os kPorts conectores, em sequência
#endif
  for (unsigned k = 0; k < selftest::kSides; ++k) {
    l.temp[k] = selfTest.side(k).temp;
    const float ref = selfTest.side(k).ref;
    l.ref[k] = isfinite(ref) ? ref : 0;
  }
  return l;
}

// Autoteste (rev B): converte os blocos da aquisição; com coeficiente térmico do
// divisor, reaplica a calibração quando a temperatura das tensões anda 0,1 °C.
float appliedTemp = NAN;
void serviceSelfTest() {
  if (!kRevB) return;
  acq::DiagBlock b;
  while (diagRing.pop(b)) selfTest.add(b, static_cast<float>(acq::kDiagBlock / fs));
  const float t = selfTest.side(0).temp;
  if (settings.divTcPpm != 0 && isfinite(t) && !(fabsf(t - appliedTemp) < 0.1f)) postSettings();
}

void sendSelfTest() {
  char line[512];
  const size_t n = pqjson::selfTest(selfTest, settings, line, sizeof line);
  if (n) writeOut(reinterpret_cast<uint8_t *>(line), n);
}

void postSettings() {
  targetPga.store(acq::packPga(settings.pga), std::memory_order_relaxed);  // a aquisição troca a faixa
  appliedCfg = baseCfg;
  const cal::Live now = live();
  appliedTemp = now.temp[0];
  effect = cal::apply(settings, now, appliedCfg);
  portENTER_CRITICAL(&handoff);
  pendingCfg = appliedCfg;
  settingsPending.store(true, std::memory_order_release);
  portEXIT_CRITICAL(&handoff);
}

void postClock(int64_t unixMs, ClockSource source) {
  const ClockMark m{unixMs, acqCount.load(std::memory_order_acquire)};
  portENTER_CRITICAL(&handoff);
  pendingClock = m;
  clockPending.store(true, std::memory_order_release);
  portEXIT_CRITICAL(&handoff);
  lastClock = m;
  clockSource.store(source);
}

// Hora UTC agora (ms), pela última marca do relógio; 0 sem relógio.
int64_t nowUtcMs() {
  if (clockSource.load() == kClockNone) return 0;
  const uint32_t elapsed = acqCount.load(std::memory_order_acquire) - lastClock.count;
  return lastClock.unixMs + llround(elapsed * 1000.0 / fs);
}

// ---------- RTC ----------
// Partida: sem NTP e sem PC, a hora vem do RTC (lida na virada do segundo). NTP ou PC
// acertam: o RTC é regravado na virada, se estiver perdido ou mais de 50 ms fora. A
// cada 10 min o RTC é lido de novo: com a hora vinda dele, corrige a deriva do cristal
// do ADC (X1); com NTP ou PC, mede a deriva dele (rtc_offset_ms na linha de estado).
#if ANALYZER_RTC
enum RtcState : uint8_t { kRtcAbsent, kRtcLost, kRtcOk };
uint8_t rtcState = kRtcAbsent;
constexpr uint32_t kRtcCheckMs = 600000, kRtcRetryMs = 60000;
constexpr uint32_t kExternalStaleMs = 2 * 3600000u;  // NTP ou PC calados por 2 h: a hora volta ao RTC
constexpr int64_t kRtcRewriteMs = 50;
rtc::Ds3231 rtcChip(wireBus);
rtc::TickCatcher rtcTick;
uint32_t rtcLastCheck = 0, rtcLastTry = 0;
bool rtcOffsetKnown = false, rtcChecked = false;
int64_t rtcOffsetMs = 0;
float rtcTemp = NAN;

void serviceRtc() {
  const uint32_t now = millis();
  if (rtcState == kRtcAbsent) {
    if (rtcChecked && now - rtcLastTry < kRtcRetryMs) return;
    rtcChecked = true;
    rtcLastTry = now;
    if (!rtcChip.begin()) return;
    int64_t s;
    bool valid = false;
    rtcState = rtcChip.read(s, valid) && valid ? kRtcOk : kRtcLost;
    if (rtcState == kRtcOk) rtcTick.start(now);  // hora da partida
    return;
  }
  // Regravar na virada do segundo do relógio atual (NTP ou PC).
  const uint8_t src = clockSource.load();
  if (rtcSyncWanted && (src == kClockHost || src == kClockNtp) &&
      (rtcState != kRtcOk || !rtcOffsetKnown || llabs(rtcOffsetMs) > kRtcRewriteMs)) {
    const int64_t t = nowUtcMs();
    if (t % 1000 >= 995) {
      const int64_t next = t / 1000 + 1;
      const uint32_t spin = millis();
      while (nowUtcMs() / 1000 < next && millis() - spin < 20) {
      }
      if (nowUtcMs() / 1000 >= next && rtcChip.write(next)) {
        rtcState = kRtcOk;
        rtcOffsetKnown = true;
        rtcOffsetMs = 0;
        rtcSyncWanted = false;
        rtcLastCheck = now;
      }
    }
  } else if (rtcSyncWanted) {
    rtcSyncWanted = false;  // o RTC já está dentro de 50 ms
  }
  if (rtcState == kRtcOk && !rtcTick.active() && now - rtcLastCheck >= kRtcCheckMs) rtcTick.start(now);
  if (!rtcTick.active()) return;
  uint8_t sec;
  if (!rtcChip.seconds(sec)) {
    rtcTick.stop();
    rtcState = kRtcAbsent;
    return;
  }
  if (rtcTick.feed(now, sec)) {
    const int64_t clockAtTick = nowUtcMs();
    int64_t s;
    bool valid = false;
    rtcLastCheck = now;
    if (!rtcChip.read(s, valid) || !valid) {
      rtcState = kRtcLost;
      return;
    }
    rtcChip.temperature(rtcTemp);
    const int64_t rtcMs = s * 1000;
    const bool stale = (src == kClockHost || src == kClockNtp) && now - externalSyncMs > kExternalStaleMs;
    if (src == kClockNone || src == kClockRtc || stale) {
      postClock(rtcMs, kClockRtc);  // passo < 1 s só corrige a hora (deriva do X1)
      rtcOffsetKnown = false;
      if (src != kClockRtc) sendInfo();
    } else {
      rtcOffsetMs = rtcMs - clockAtTick;
      rtcOffsetKnown = true;
    }
  } else if (rtcTick.timedOut(now)) {
    rtcTick.stop();
    rtcState = kRtcLost;  // o oscilador não anda
    rtcLastCheck = now;
  }
}
#else
void serviceRtc() {}
#endif

// ---------- carregador ----------
#if ANALYZER_CHARGER
bq::Setup chargerSetup() {
  bq::Setup s;
  s.ichgMa = ANALYZER_ICHG_MA;
  s.iinlimMaxMa = ANALYZER_IINLIM_MAX_MA;
  return s;
}
bq::Charger charger(wireBus, chargerSetup());
#if ANALYZER_PIN_CHG_INT >= 0
std::atomic<bool> chargerInt{false};
uint32_t chargerInts = 0;
void IRAM_ATTR onChargerInt() { chargerInt.store(true, std::memory_order_relaxed); }
#endif
void serviceCharger() {
#if ANALYZER_PIN_CHG_INT >= 0
  if (chargerInt.exchange(false, std::memory_order_relaxed)) {
    ++chargerInts;
    charger.wake();
  }
#endif
#if ANALYZER_PIN_CC1 >= 0 && ANALYZER_PIN_CC2 >= 0
  // CC a cada 500 ms (a fonte só muda o Rp ao plugar); o carregador usa no passo seguinte.
  static uint32_t lastCc = 0;
  if (millis() - lastCc >= 500) {
    lastCc = millis();
    const uint32_t cc1 = analogReadMilliVolts(ANALYZER_PIN_CC1), cc2 = analogReadMilliVolts(ANALYZER_PIN_CC2);
    charger.setSourceMa(bq::typecSourceMa(static_cast<uint16_t>(cc1), static_cast<uint16_t>(cc2)));
  }
#endif
  charger.service(millis());
}
#else
void serviceCharger() {}
#endif

// Campos do carregador na linha de estado (chg, bat_*: ver docs/analyzer/protocolo.md).
const char *chargerText() {
  static char text[320];
#if ANALYZER_CHARGER
  size_t n = charger.statusFields(text, sizeof text);
#if ANALYZER_PIN_CHG_INT >= 0
  if (n) snprintf(text + n, sizeof text - n, ",\"chg_int\":%lu", static_cast<unsigned long>(chargerInts));
#endif
  (void)n;
#else
  text[0] = 0;
#endif
  return text;
}

// ---------- liga/desliga e tela (rev F) ----------
[[maybe_unused]] void sendPower(const char *event, const char *why, int inS = -1, int on = -1) {
  char line[160];
  const size_t n = pqjson::power(event, why, inS, on, line, sizeof line);
  if (n) writeOut(reinterpret_cast<uint8_t *>(line), n);
}

// Modo de transporte: o pack desliga em 10 s (a HMI fecha os arquivos). nullptr = aceito.
const char *requestOff() {
#if ANALYZER_CHARGER
  switch (charger.ship(millis())) {
    case bq::Ship::Ok:
      sendPower("off", nullptr, static_cast<int>(bq::kShipDelayMs / 1000));
      return nullptr;
    case bq::Ship::OnInput: return "fonte USB ligada";
    case bq::Ship::NoChip: return "carregador nao responde";
    default: return "falha no I2C do carregador";
  }
#else
  return "sem carregador nesta placa";
#endif
}

const char *cancelOff(const char *why) {
#if ANALYZER_CHARGER
  if (!charger.shipPending()) return nullptr;
  if (!charger.cancelShip()) return "falha no I2C do carregador";
  sendPower("cancel", why);
#else
  (void)why;
#endif
  return nullptr;
}

// Liga e desliga a CrowPanel (HMI_EN). Desligada, o TX fica solto: a UART não alimenta o
// P4 pelos diodos de proteção. Ligada de novo, o P4 parte do zero e pede o info.
const char *setHmi(bool on) {
#if ANALYZER_PIN_HMI_EN >= 0
  if (on == hmiOn) return nullptr;
  hmiOn = on;
  if (on) {
    pinMode(ANALYZER_PIN_HMI_EN, INPUT);  // o pull-up da placa liga, como sem firmware
#if ANALYZER_HMI_UART
    beginHmiUart();
#endif
  } else {
#if ANALYZER_HMI_UART
    Serial0.end();
    pinMode(ANALYZER_PIN_HMI_TX, INPUT);
#endif
    pinMode(ANALYZER_PIN_HMI_EN, OUTPUT);
    digitalWrite(ANALYZER_PIN_HMI_EN, LOW);
  }
  sendPower("hmi", nullptr, -1, on ? 1 : 0);
  return nullptr;
#else
  return on ? nullptr : "sem chave da tela nesta placa";
#endif
}

#if ANALYZER_PIN_BTN >= 0
btn::Button powerButton;

bool offPending() {
#if ANALYZER_CHARGER
  return charger.shipPending();
#else
  return false;
#endif
}
#endif

void servicePower() {
#if ANALYZER_PIN_BTN >= 0
  switch (powerButton.feed(digitalRead(ANALYZER_PIN_BTN) == LOW, millis())) {
    case btn::Press::Long:
      if (const char *why = requestOff()) sendPower("refused", why);
      break;
    case btn::Press::Short:
      if (offPending()) {
        if (const char *why = cancelOff("botao")) sendPower("refused", why);
      } else if (!hmiOn) {
        setHmi(true);
      } else {
        sendPower("button", nullptr);
      }
      break;
    default: break;
  }
#endif
#if ANALYZER_CHARGER
  switch (charger.takeShipCancel()) {
    case bq::ShipCancel::Input: sendPower("cancel", "fonte USB ligada"); break;
    case bq::ShipCancel::Timeout: sendPower("cancel", "o pack nao desligou"); break;
    default: break;
  }
#endif
}

bool saveSettings(const char *id) {
  cal::Settings s = settings;
  if (id && id[0]) cal::setId(s, id);
  s.whenMs = nowUtcMs();
  cal::stamp(s, live());  // ROM dos sensores, temperatura e referência de agora
  cal::seal(s);
  if (prefs.putBytes("cal", &s, sizeof s) != sizeof s) return false;
  cal::Settings back;
  if (prefs.getBytes("cal", &back, sizeof back) != sizeof back || memcmp(&back, &s, sizeof s) != 0) return false;
  settings = s;
  settingsSaved = true;
  return true;
}

void loadSettings() {
  settings = cal::defaults(ANALYZER_F_NOMINAL, ANALYZER_UDIN, ANALYZER_WIRING, ANALYZER_V_SCALE, ANALYZER_I_SCALE,
                           ANALYZER_I_DELAY_US, ANALYZER_PGA_V, ANALYZER_PGA_I);
  settingsSaved = false;
  if (!prefs.begin("analyzer", false)) return;
  // v3, ou a v2 do firmware 0.4–0.6 convertida (fica v3 na flash no próximo save).
  static uint8_t blob[sizeof(cal::Settings)];
  const size_t len = prefs.getBytesLength("cal");
  cal::Settings stored;
  if (len && len <= sizeof blob && prefs.getBytes("cal", blob, len) == len && cal::load(blob, len, stored)) {
    settings = stored;
    settingsSaved = true;
  }
}

// Gravação do registro na EEPROM do sensor: os 4 sensor_data montam o registro, o
// sensor_write confere e grava (≈ 1 s com o laço parado: a saída pode perder linhas,
// contadas em out_drop_lines). A varredura relê o conector e manda o pq_sensor novo.
pqjson::SensorUpload sensorUpload;
void handleSensorUpload(const pqjson::Command &cmd) {
#if ANALYZER_SENSOR_ID
  if (cmd.cmd == pqjson::Cmd::SensorData) {
    sensorUpload.add(cmd);
    sendAck(cmd.cmd, nullptr);
    return;
  }
  const char *why = sensorUpload.ready();
  if (!why && !sensorBusReady) why = "DS2484 nao responde";
  if (!why) why = sensorLink.write(static_cast<unsigned>(cmd.port), cmd.rom, sensorUpload.raw());
  sensorUpload.clear();
  sensorScan.invalidate(static_cast<unsigned>(cmd.port));
  sendAck(cmd.cmd, why);
#else
  sendAck(cmd.cmd, "sem identificacao de sensor nesta placa");
#endif
}

// Um comando do host. usb: veio pela USB (acesso físico).
void handle(const pqjson::Command &cmd, bool usb) {
  using pqjson::Cmd;
  switch (cmd.cmd) {
    case Cmd::Info: sendInfo(); return;
    case Cmd::Wave: waveEvery.store(cmd.every, std::memory_order_relaxed); return;
    case Cmd::Config: sendConfig(); return;
    case Cmd::Sensors:
#if ANALYZER_SENSOR_ID
      for (unsigned k = 0; k < sensor::kPorts; ++k) sendSensor(k);
#else
      sendAck(cmd.cmd, "sem identificacao de sensor nesta placa");
#endif
      return;
    default: break;
  }
  if (!usb) {
    sendAck(cmd.cmd, "so pela USB");
    return;
  }
  switch (cmd.cmd) {
    case Cmd::Set: {
      const char *error = pqjson::applySet(cmd, settings);
      sendAck(cmd.cmd, error);
      if (error) return;
      settingsSaved = false;
      postSettings();
      break;
    }
    case Cmd::Defaults:
      settings = cal::defaults(ANALYZER_F_NOMINAL, ANALYZER_UDIN, ANALYZER_WIRING, ANALYZER_V_SCALE, ANALYZER_I_SCALE,
                               ANALYZER_I_DELAY_US, ANALYZER_PGA_V, ANALYZER_PGA_I);
      settingsSaved = false;
      sendAck(cmd.cmd, nullptr);
      postSettings();
      break;
    case Cmd::Save:
      sendAck(cmd.cmd, saveSettings(cmd.id) ? nullptr : "falha ao gravar na flash");
      break;
    case Cmd::SensorData:
    case Cmd::SensorWrite:
      handleSensorUpload(cmd);
      return;
    case Cmd::Power: {
      const char *why = cmd.flag ? requestOff() : cancelOff("comando");
      sendAck(cmd.cmd, why);
      return;
    }
    case Cmd::Hmi:
      sendAck(cmd.cmd, setHmi(cmd.flag == 1));
      return;
    case Cmd::Time:
      if (clockSource.load() == kClockNtp) {
        sendAck(cmd.cmd, "relogio pelo NTP");
        return;
      }
      postClock(cmd.unixMs, kClockHost);
      rtcSyncWanted = true;
      externalSyncMs = millis();
      sendAck(cmd.cmd, nullptr);
      sendInfo();
      return;
    default:
      return;
  }
  sendConfig();
  sendInfo();
}

// Comandos do host: uma linha JSON por comando, pela USB, pela UART da HMI (rev F) ou pelo TCP.
// usb = caminho com acesso físico (USB e HMI): só ele muda calibração e relógio.
// crc = linha com TAB + CRC-32 (UART da HMI): sem ele, ou errado, a linha é descartada.
struct LineIn {
  bool usb;
  bool crc;
  char buf[128 + hmilink::kSuffix];
  size_t len = 0;
  void feed(int c) {
    if (c == 0x0A || c == 0x0D) {
      if (len && crc && hmilink::verify(buf, len) != hmilink::Check::Ok) {
#if ANALYZER_HMI_UART
        ++hmiCrcErrors;
#endif
        len = 0;
      }
      if (len) {
        buf[len] = 0;
        pqjson::Command cmd;
        if (pqjson::parseCommand(buf, cmd)) handle(cmd, usb);
      }
      len = 0;
    } else if (len < sizeof buf - 1) {
      buf[len++] = static_cast<char>(c);
    } else {
      len = 0;  // linha longa demais: descarta
    }
  }
};
LineIn usbIn{true, false};
#if ANALYZER_HMI_UART
LineIn hmiIn{true, true};
#endif
#if ANALYZER_WIFI
LineIn tcpIn{false, false};
#endif
void serviceNetwork() {
#if ANALYZER_WIFI
  if (WiFi.status() != WL_CONNECTED) return;
  if (!netStarted) {
    tcpServer.begin();
    tcpServer.setNoDelay(true);
    if (MDNS.begin(PRISMA_HOSTNAME)) MDNS.addService("prisma", "tcp", PRISMA_TCP_PORT);
    sntp_set_time_sync_notification_cb([](struct timeval *) { ntpSynced.store(true); });
    configTime(0, 0, PRISMA_NTP_SERVER);  // UTC; o SNTP ressincroniza sozinho (1 h)
#if ANALYZER_MQTT
    startMqtt();  // reconecta sozinho daqui em diante
#endif
    netStarted = true;
  }
  if (ntpSynced.exchange(false)) {
    struct timeval tv;
    gettimeofday(&tv, nullptr);
    postClock(static_cast<int64_t>(tv.tv_sec) * 1000 + tv.tv_usec / 1000, kClockNtp);
    rtcSyncWanted = true;
    externalSyncMs = millis();
    sendInfo();
  }
  WiFiClient incoming = tcpServer.accept();
  if (incoming) {  // um cliente por vez: o novo substitui o anterior
    if (tcpClient) tcpClient.stop();
    tcpClient = incoming;
    tcpClient.setNoDelay(true);
  }
  for (int budget = 256; budget-- && tcpClient && tcpClient.available();) tcpIn.feed(tcpClient.read());
#endif
}

// Campos do RTC na linha de estado: rtc (0 sem RTC, 1 hora perdida, 2 ok), deriva
// medida contra o NTP ou o PC e temperatura do DS3231.
// Falha do isoPower (rev C): iso_ok = nível de agora (1 normal, 0 falha) e iso_faults =
// quantas vezes entrou em falha desde a partida. Lido a cada volta do laço (~1 ms); conta
// só depois de 2 leituras baixas seguidas.
#if ANALYZER_PIN_ISO_FLT >= 0
bool isoOk = true;
uint32_t isoFaults = 0;

void serviceIso() {
  static uint8_t low = 0;
  low = digitalRead(ANALYZER_PIN_ISO_FLT) == HIGH ? 0 : (low < 2 ? low + 1 : 2);
  const bool ok = low < 2;
  if (isoOk && !ok) ++isoFaults;
  isoOk = ok;
}

const char *isoText() {
  static char text[48];
  snprintf(text, sizeof text, ",\"iso_ok\":%d,\"iso_faults\":%lu", isoOk ? 1 : 0,
           static_cast<unsigned long>(isoFaults));
  return text;
}
#else
void serviceIso() {}
const char *isoText() { return ""; }
#endif

// UART da HMI (rev F): bytes que não couberam (a HMI parou de ler ou a saída passou de 92 KB/s)
// e comandos descartados por CRC ausente ou errado.
const char *hmiText() {
  static char text[64];
#if ANALYZER_HMI_UART
  snprintf(text, sizeof text, ",\"hmi_drop_bytes\":%lu,\"hmi_crc_err\":%lu", static_cast<unsigned long>(hmiDropBytes),
           static_cast<unsigned long>(hmiCrcErrors));
#else
  text[0] = 0;
#endif
  return text;
}

const char *rtcText() {
  static char text[96];
#if ANALYZER_RTC
  int n = snprintf(text, sizeof text, ",\"rtc\":%u", static_cast<unsigned>(rtcState));
  if (rtcOffsetKnown && n > 0)
    n += snprintf(text + n, sizeof text - n, ",\"rtc_offset_ms\":%lld", static_cast<long long>(rtcOffsetMs));
  if (isfinite(rtcTemp) && n > 0) snprintf(text + n, sizeof text - n, ",\"rtc_temp\":%.2f", rtcTemp);
#else
  text[0] = 0;
#endif
  return text;
}

// Campos do MQTT na linha de estado: mqtt (0 sem cliente, 1 desconectado, 2 conectado),
// mensagens postas na fila e descartadas (rede caída ou fila cheia).
const char *mqttText() {
  static char text[80];
#if ANALYZER_MQTT
  snprintf(text, sizeof text, ",\"mqtt\":%d,\"mqtt_sent\":%lu,\"mqtt_drop\":%lu",
           !mqttClient ? 0 : mqttConnected.load() ? 2 : 1, static_cast<unsigned long>(mqttSent),
           static_cast<unsigned long>(mqttDrop));
#else
  text[0] = 0;
#endif
  return text;
}

void sendStatus() {
  char line[1408];  // pior caso (contadores no máximo, RTC, MQTT, carregador, isoPower e HMI): ~1150
  const uint32_t acqMax = acqMaxUs.exchange(0), procMax = procMaxUs.exchange(0);
  const int n = snprintf(
      line, sizeof line,
      "{\"type\":\"status\",\"source\":\"PRISMA-ANALYZER\",\"message\":\"%s\",\"uptime_s\":%lu,\"fs\":%.0f,"
      "\"adc\":{\"adc_id_i\":%u,\"adc_id_v\":%u,\"spi_hz_i\":%lu,\"spi_hz_v\":%lu,\"crc_err_i\":%lu,"
      "\"crc_err_v\":%lu,\"v_not_ready\":%lu,\"overrange\":%lu,\"drdy_missed\":%lu,\"drdy_timeouts\":%lu,\"gain_err\":%lu,"
      "\"acq_max_us\":%lu,\"ring\":%lu,\"ring_high\":%lu,\"ring_overflow\":%lu,\"proc_max_us\":%lu,"
      "\"windows\":%lu,\"flagged_windows\":%lu,\"synced\":%d,\"psram\":%d,\"out_drop_lines\":%lu,"
      "\"usb_drop_bytes\":%lu,\"tcp_drop_bytes\":%lu,\"heap_free\":%lu,\"reset\":%d,\"wdt\":%d%s%s%s%s%s}}\r\n",
      !memoryOk ? "MEMORIA INSUFICIENTE" : adcOk ? "ADC OK" : "ADC NAO RESPONDE",
      static_cast<unsigned long>(millis() / 1000u), static_cast<double>(fs),
      adcIdI, adcIdV, static_cast<unsigned long>(spiHzI), static_cast<unsigned long>(spiHzV),
      static_cast<unsigned long>(acqCounters.crcI), static_cast<unsigned long>(acqCounters.crcV),
      static_cast<unsigned long>(acqCounters.notReadyV), static_cast<unsigned long>(acqCounters.overrange),
      static_cast<unsigned long>(missed.load()), static_cast<unsigned long>(drdyTimeouts.load()),
      static_cast<unsigned long>(acqCounters.gainErr),
      static_cast<unsigned long>(acqMax), static_cast<unsigned long>(ring.capacity()),
      static_cast<unsigned long>(ring.highWater()), static_cast<unsigned long>(ringOverflow.load()),
      static_cast<unsigned long>(procMax), static_cast<unsigned long>(windows.load()),
      static_cast<unsigned long>(flaggedWindows.load()), engine.synced() ? 1 : 0, psram ? 1 : 0,
      static_cast<unsigned long>(outDropLines.load()),
      static_cast<unsigned long>(usbDropBytes), static_cast<unsigned long>(tcpDropBytes),
      static_cast<unsigned long>(heap_caps_get_free_size(MALLOC_CAP_INTERNAL)), resetReason(),
      watchdogOk && !wdtJoinFailures.load() ? 1 : 0,
      rtcText(), mqttText(), chargerText(), isoText(), hmiText());
  if (n > 0 && static_cast<size_t>(n) < sizeof line) writeOut(reinterpret_cast<uint8_t *>(line), n);
}

void *allocate(size_t bytes) {
  void *p = heap_caps_malloc(bytes, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
  if (p) {
    psram = true;
    return p;
  }
  return heap_caps_malloc(bytes, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
}



uint32_t lastStatus = 0;

}  // namespace

void setup() {
  Serial.setTxBufferSize(16384);
  Serial.setRxBufferSize(1024);
  Serial.begin(ANALYZER_HOST_BAUD);  // rev C: UART0 nos GPIO43/44 (usb_drop_bytes conta os dela)
#if ANALYZER_HMI_UART
  beginHmiUart();
#endif
#if ANALYZER_PIN_HMI_EN >= 0
  pinMode(ANALYZER_PIN_HMI_EN, INPUT);  // tela ligada pelo pull-up da placa
#endif
#if ANALYZER_PIN_BTN >= 0
  pinMode(ANALYZER_PIN_BTN, INPUT);  // o pull-up é o da placa
#endif
#if ANALYZER_PIN_CC1 >= 0 && ANALYZER_PIN_CC2 >= 0
  analogSetPinAttenuation(ANALYZER_PIN_CC1, ADC_11db);  // até ~3,1 V; o CC vai até 2,04 V
  analogSetPinAttenuation(ANALYZER_PIN_CC2, ADC_11db);
#endif
#if ANALYZER_PIN_ISO_FLT >= 0
  pinMode(ANALYZER_PIN_ISO_FLT, INPUT);  // o pull-up é o da placa
#endif
  pinMode(ANALYZER_PIN_SYNC, OUTPUT);
  digitalWrite(ANALYZER_PIN_SYNC, HIGH);
  pinMode(ANALYZER_PIN_DRDY_I, INPUT_PULLUP);

  {
    Preferences boot;  // contador de partidas: a HMI distingue o reinício do S3 de uma linha perdida
    if (boot.begin("boot", false)) {
      bootCount = boot.getUInt("n", 0) + 1;
      if (!bootCount) bootCount = 1;  // 0 quer dizer "sem contador" no pq_info
      boot.putUInt("n", bootCount);
      boot.end();
    }
  }
  fs = ads131m::dataRateMilliHz(osrCode(), ANALYZER_CLKIN_HZ) / 1000.0f;
  baseCfg.fs = fs;
  baseCfg.osr = ANALYZER_OSR;
  loadSettings();  // calibração gravada, ou os valores nominais
  pq::Config cfg = baseCfg;
  effect = cal::apply(settings, live(), cfg);  // os sensores entram na varredura, ~4 s depois
  appliedCfg = cfg;
  // Buffer da janela (154 KB) e fila (≥ 0,5 s com PSRAM): na PSRAM se houver.
  float *window = static_cast<float *>(allocate(pq::kMaxWindow * pq::kCh * sizeof(float)));
  const uint32_t ringSize = psram ? 8192 : 1024;
  acq::Raw *ringMem = static_cast<acq::Raw *>(allocate(ringSize * sizeof(acq::Raw)));
  const bool ready = window && ringMem && ring.begin(ringMem, ringSize) &&
                     engine.begin(cfg, window, pq::kMaxWindow, &output);
  outStream = xStreamBufferCreate(psram ? 32768 : 16384, 1);
  memoryOk = ready && outStream && diagRing.begin(diagMem, sizeof diagMem / sizeof diagMem[0]);

  adcOk = memoryOk && initAdcs();
  watchdogOk = startWatchdog();
  loopWdt.join();  // setup() roda na tarefa do loop()
  if (memoryOk) {
    xTaskCreatePinnedToCore(processing, "processamento", 16384, nullptr, 5, &procTask, 0);
    xTaskCreatePinnedToCore(acquisition, "aquisicao", 4096, nullptr, configMAX_PRIORITIES - 1, &acqTask, 1);
    attachInterrupt(digitalPinToInterrupt(ANALYZER_PIN_DRDY_I), onDrdy, FALLING);
  }
#if ANALYZER_CHARGER && ANALYZER_PIN_CHG_INT >= 0
  pinMode(ANALYZER_PIN_CHG_INT, INPUT);  // o pull-up é o da placa
  attachInterrupt(digitalPinToInterrupt(ANALYZER_PIN_CHG_INT), onChargerInt, FALLING);
#endif

#if ANALYZER_WIFI
  WiFi.mode(WIFI_STA);  // sem AP aberto
  WiFi.setHostname(PRISMA_HOSTNAME);
  WiFi.setAutoReconnect(true);
  WiFi.begin(PRISMA_WIFI_SSID, PRISMA_WIFI_PASSWORD);
#endif
#if ANALYZER_I2C
  Wire.begin(ANALYZER_PIN_SDA, ANALYZER_PIN_SCL, 100000);
#endif
#if ANALYZER_SENSOR_ID
  sensorBusReady = sensorLink.begin();
#endif
  sendInfo();
  sendStatus();
}

void loop() {
  loopWdt.feed();
  for (int budget = 256; budget-- && Serial.available();) usbIn.feed(Serial.read());
#if ANALYZER_HMI_UART
  for (int budget = 256; budget-- && Serial0.available();) hmiIn.feed(Serial0.read());
#endif
  serviceNetwork();
  serviceSensors();
  serviceSelfTest();
  serviceRtc();
  servicePower();
  serviceCharger();
  serviceIso();
#if ANALYZER_MQTT
  if (mqttResend.exchange(false)) {  // conectou (ou reconectou): os retidos de novo
    sendInfo();
    sendConfig();
#if ANALYZER_SENSOR_ID
    for (unsigned k = 0; k < sensor::kPorts; ++k) sendSensor(k);
#endif
  }
#endif
  // Só linhas inteiras saem daqui, para a linha de estado nunca cair no meio de outra.
  static uint8_t pending[pqjson::kMaxLine + 2048];
  static size_t have = 0;
  for (int budget = 8; budget-- && outStream;) {
    const size_t n = xStreamBufferReceive(outStream, pending + have, sizeof pending - have, 0);
    if (!n) break;
    have += n;
    size_t cut = have;
    while (cut && pending[cut - 1] != 0x0A) --cut;  // até o último fim de linha
    if (!cut && have == sizeof pending) cut = have;  // não acontece: linhas < kMaxLine
    if (cut) {
      writeOut(pending, cut);
      memmove(pending, pending + cut, have - cut);
      have -= cut;
    }
  }
  if (millis() - lastStatus >= 5000) {
    lastStatus = millis();
    sendStatus();
    if (kRevB) sendSelfTest();
  }
  vTaskDelay(1);
}
