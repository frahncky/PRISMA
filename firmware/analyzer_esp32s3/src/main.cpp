/* PRISMA ANALYZER — firmware do ESP32-S3 (placa 02_medição, rev A).
 *
 *   ADS131M04 corrente (U4) ──SPI──┐
 *   ADS131M04 tensão (U1) ─ isoladores ─┤  ESP32-S3 ──USB CDC──> app PRISMA
 *                                       │          └─TCP 3333 (prisma.local)
 *   X1 8,192 MHz e ~SYNC comuns aos dois ADCs: amostragem simultânea.
 *
 * - Uma tarefa de aquisição (núcleo 1, prioridade máxima) acorda a cada ~DRDY do
 *   ADC de corrente, lê os dois ADCs (quadro de 6 palavras de 16 bits) e entrega
 *   as amostras ao núcleo portátil (lib/analyzer_core).
 * - O laço principal envia os resumos 0x02, as rajadas 0x01 e as respostas aos
 *   comandos, no mesmo protocolo v2 da DEMOEM (docs/protocolo.md): o app não muda.
 * - SCLK, MOSI e ~SYNC são comuns; cada ADC tem seu ~CS e seu MISO (a saída do
 *   isolador nunca fica em alta impedância). O MISO do periférico SPI é trocado
 *   pela matriz de GPIO antes de cada leitura.
 *
 * Os pinos abaixo são os do conector J10 ligados a um ESP32-S3 DevKitC-1; ajuste
 * pelos build_flags. Sem validação em bancada: ver README.md.
 */
#include <Arduino.h>
#include <atomic>
#include <ESPmDNS.h>
#include <WiFi.h>

#include "driver/gpio.h"
#include "driver/spi_master.h"
#include "esp_rom_gpio.h"
#include "soc/spi_periph.h"

#include "ads131m.h"
#include "analyzer_core.h"

#if __has_include("secrets.h")
#include "secrets.h"
#endif

// ---------- pinos (J10 da placa 02_medição) ----------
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

// ---------- aquisição ----------
#ifndef ANALYZER_OSR
#define ANALYZER_OSR 512  // 8 kSPS com 8,192 MHz; 256 = 16 kSPS (validar o tempo de leitura antes)
#endif
#ifndef ANALYZER_CLKIN_HZ
#define ANALYZER_CLKIN_HZ 8192000
#endif
#ifndef ANALYZER_PGA_V
#define ANALYZER_PGA_V 1  // tensões: divisor de 944:1 já cabe em ±1,2 V
#endif
#ifndef ANALYZER_PGA_I
#define ANALYZER_PGA_I 1  // correntes: TC = 1; Rogowski = 8..128 conforme a bobina
#endif
#ifndef ANALYZER_SPI_HZ_I
#define ANALYZER_SPI_HZ_I 8000000
#endif
#ifndef ANALYZER_SPI_HZ_V
#define ANALYZER_SPI_HZ_V 4000000  // passa por dois isoladores (ida e volta)
#endif
#ifndef ANALYZER_ISO_DELAY_NS
#define ANALYZER_ISO_DELAY_NS 150  // atraso SCLK -> isolador -> ADC -> isolador -> MISO
#endif
#ifndef ANALYZER_BURST_SAMPLES
#define ANALYZER_BURST_SAMPLES 4096
#endif

// ---------- rede (opcional, com include/secrets.h) ----------
#ifndef PRISMA_TCP_PORT
#define PRISMA_TCP_PORT 3333
#endif
#ifndef PRISMA_HOSTNAME
#define PRISMA_HOSTNAME "prisma"
#endif
#if defined(PRISMA_WIFI_SSID) && defined(PRISMA_WIFI_PASSWORD)
#define ANALYZER_WIFI 1
#else
#define ANALYZER_WIFI 0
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

constexpr size_t kFrame16 = ads131m::kFrameWords * 2;  // 12 bytes
constexpr size_t kFrame24 = ads131m::kFrameWords * 3;  // 18 bytes (só no primeiro quadro)

spi_device_handle_t devI = nullptr, devV = nullptr;
TaskHandle_t acqTask = nullptr;

// Diagnóstico da aquisição (escrito pela tarefa, lido no laço).
std::atomic<uint32_t> crcErrI{0}, crcErrV{0}, notReadyV{0}, missed{0}, drdyTimeouts{0}, acqMaxUs{0};
uint16_t adcIdI = 0, adcIdV = 0;
bool adcOk = false;

// MISO do SPI2: a matriz de GPIO liga o pino escolhido ao sinal de entrada.
inline void routeMiso(int pin) { esp_rom_gpio_connect_in_signal(pin, spi_periph_signal[SPI2_HOST].spiq_in, false); }

void transfer(spi_device_handle_t dev, int misoPin, const uint8_t *tx, uint8_t *rx, size_t bytes) {
  spi_transaction_t t = {};
  t.length = bytes * 8;
  t.tx_buffer = tx;
  t.rx_buffer = rx;
  if (misoPin != ANALYZER_PIN_MISO_I) routeMiso(misoPin);
  spi_device_polling_transmit(dev, &t);
  if (misoPin != ANALYZER_PIN_MISO_I) routeMiso(ANALYZER_PIN_MISO_I);
}

// Um quadro de comando em palavras de wordBytes; devolve a resposta ao comando anterior.
uint16_t command(spi_device_handle_t dev, int misoPin, uint8_t wordBytes, const uint16_t *words, size_t nWords) {
  uint8_t tx[kFrame24] = {}, rx[kFrame24] = {};
  const size_t bytes = ads131m::buildFrame(wordBytes, words, nWords, ads131m::kFrameWords, tx, sizeof tx);
  transfer(dev, misoPin, tx, rx, bytes);
  return static_cast<uint16_t>((rx[0] << 8) | rx[1]);
}

void pulseSync(uint32_t lowUs) {
  digitalWrite(ANALYZER_PIN_SYNC, LOW);
  delayMicroseconds(lowUs);
  digitalWrite(ANALYZER_PIN_SYNC, HIGH);
}

// Configura um ADC já resetado; devolve o registrador ID (0x24xx no ADS131M04).
uint16_t configureAdc(spi_device_handle_t dev, int misoPin, unsigned pga) {
  using namespace ads131m;
  const uint16_t mode[] = {wreg(kRegMode, 1), kMode16};
  command(dev, misoPin, 3, mode, 2);  // depois do reset as palavras têm 24 bits
  const unsigned gains[kChannels] = {pga, pga, pga, pga};
  const uint16_t clock[] = {wreg(kRegClock, 1), clockReg(0x0F, osrCode())};
  const uint16_t gain[] = {wreg(kRegGain, 1), gainReg(gains)};
  const uint16_t id[] = {rreg(kRegId, 1)};
  const uint16_t null[] = {kNull};
  command(dev, misoPin, 2, clock, 2);
  command(dev, misoPin, 2, gain, 2);
  command(dev, misoPin, 2, id, 1);
  return command(dev, misoPin, 2, null, 1);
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

  spi_device_interface_config_t dev = {};
  dev.mode = 1;  // CPOL = 0, CPHA = 1
  dev.queue_size = 1;
  dev.clock_speed_hz = ANALYZER_SPI_HZ_I;
  dev.spics_io_num = ANALYZER_PIN_CS_I;
  if (spi_bus_add_device(SPI2_HOST, &dev, &devI) != ESP_OK) return false;
  dev.clock_speed_hz = ANALYZER_SPI_HZ_V;
  dev.spics_io_num = ANALYZER_PIN_CS_V;
  dev.input_delay_ns = ANALYZER_ISO_DELAY_NS;
  if (spi_bus_add_device(SPI2_HOST, &dev, &devV) != ESP_OK) return false;

  gpio_reset_pin(static_cast<gpio_num_t>(ANALYZER_PIN_MISO_V));
  gpio_set_direction(static_cast<gpio_num_t>(ANALYZER_PIN_MISO_V), GPIO_MODE_INPUT);
  routeMiso(ANALYZER_PIN_MISO_I);

  // ~SYNC/~RESET baixo por mais de 2048 ciclos de CLKIN (250 µs) reseta os dois ADCs.
  pulseSync(2000);
  delay(5);
  adcIdI = configureAdc(devI, ANALYZER_PIN_MISO_I, ANALYZER_PGA_I);
  adcIdV = configureAdc(devV, ANALYZER_PIN_MISO_V, ANALYZER_PGA_V);
  // Pulso curto (> 1 ciclo de CLKIN, < 250 µs): realinha os filtros dos dois ADCs
  // no mesmo instante e limpa as FIFOs. Daqui em diante amostram juntos.
  pulseSync(2);
  return (adcIdI >> 8) == 0x24 && (adcIdV >> 8) == 0x24;
}

void IRAM_ATTR onDrdy() {
  BaseType_t woken = pdFALSE;
  vTaskNotifyGiveFromISR(acqTask, &woken);
  if (woken) portYIELD_FROM_ISR();
}

void acquisition(void *) {
  static const uint8_t zeros[kFrame16] = {};
  static uint8_t rxI[kFrame16], rxV[kFrame16];
  for (;;) {
    const uint32_t pending = ulTaskNotifyTake(pdTRUE, pdMS_TO_TICKS(20));
    if (!pending) {  // sem ~DRDY: clock, alimentação ou cabo
      ++drdyTimeouts;
      continue;
    }
    const uint32_t start = micros();
    uint8_t flags = 0;
    if (pending > 1) {
      flags |= analyzer::kFlagMissed;
      missed.fetch_add(pending - 1, std::memory_order_relaxed);
    }
    transfer(devI, ANALYZER_PIN_MISO_I, zeros, rxI, kFrame16);
    transfer(devV, ANALYZER_PIN_MISO_V, zeros, rxV, kFrame16);
    ads131m::Frame fi, fv;
    ads131m::parseFrame(rxI, 2, fi);
    ads131m::parseFrame(rxV, 2, fv);
    if (!fi.crcOk) {
      flags |= analyzer::kFlagAdcI;
      ++crcErrI;
    }
    if (!fv.crcOk) {
      flags |= analyzer::kFlagAdcV;
      ++crcErrV;
    } else if ((fv.response & ads131m::kStatusDrdyMask) != 0x0F) {
      flags |= analyzer::kFlagAdcV;  // o ADC de tensão não tinha dado novo: fora de sincronismo
      ++notReadyV;
    }
    uint16_t x[analyzer::kChannels], extra[analyzer::kExtra];
    for (unsigned p = 0; p < 3; ++p) {
      x[p] = ads131m::toOffsetBinary16(fv.data[p], 2);      // va vb vc = L1 L2 L3 (–N)
      x[3 + p] = ads131m::toOffsetBinary16(fi.data[p], 2);  // ia ib ic
    }
    extra[0] = ads131m::toOffsetBinary16(fv.data[3], 2);  // PE–N
    extra[1] = ads131m::toOffsetBinary16(fi.data[3], 2);  // IN
    analyzer::sample(x, extra, flags);
    const uint32_t busy = micros() - start;
    if (busy > acqMaxUs.load(std::memory_order_relaxed)) acqMaxUs.store(busy, std::memory_order_relaxed);
  }
}

// ---------- saída: USB CDC e um cliente TCP ----------
uint8_t out[2048];
size_t outLen = 0;
uint32_t usbDropBytes = 0, tcpDropBytes = 0;

#if ANALYZER_WIFI
WiFiServer tcpServer(PRISMA_TCP_PORT);
WiFiClient tcpClient;
bool netStarted = false;
#endif

void flushOut() {
  if (!outLen) return;
  if (Serial) {
    if (Serial.availableForWrite() >= static_cast<int>(outLen)) Serial.write(out, outLen);
    else usbDropBytes += outLen;  // o app descarta o quadro incompleto pelo CRC
  }
#if ANALYZER_WIFI
  if (tcpClient && tcpClient.connected()) {
    const size_t sent = tcpClient.write(out, outLen);
    if (sent < outLen) {  // cliente lento: derruba e deixa o app reconectar
      tcpDropBytes += outLen - sent;
      tcpClient.stop();
    }
  }
#endif
  outLen = 0;
}

void putByte(unsigned char value) {
  out[outLen++] = value;
  if (outLen == sizeof out) flushOut();
}

void putText(const char *text, size_t length) {
  for (size_t i = 0; i < length; ++i) putByte(static_cast<unsigned char>(text[i]));
}

void serviceNetwork() {
#if ANALYZER_WIFI
  if (WiFi.status() != WL_CONNECTED) return;
  if (!netStarted) {
    tcpServer.begin();
    tcpServer.setNoDelay(true);
    if (MDNS.begin(PRISMA_HOSTNAME)) MDNS.addService("prisma", "tcp", PRISMA_TCP_PORT);
    netStarted = true;
  }
  WiFiClient incoming = tcpServer.accept();
  if (incoming) {  // um cliente por vez: o novo substitui o anterior
    if (tcpClient) tcpClient.stop();
    tcpClient = incoming;
    tcpClient.setNoDelay(true);
  }
  for (int budget = 256; budget-- && tcpClient && tcpClient.available();) {
    analyzer::receive(static_cast<uint8_t>(tcpClient.read()), putByte);
  }
#endif
}

uint32_t lastStatus = 0;

void sendStatus() {
  char line[320];
  size_t n = analyzer::statusLine(line, sizeof line, millis() / 1000u);
  putText(line, n);
  const int m = snprintf(line, sizeof line,
                         "{\"type\":\"status\",\"source\":\"PRISMA-ANALYZER\",\"message\":\"%s\",\"adc\":{"
                         "\"adc_id_i\":%u,\"adc_id_v\":%u,\"crc_err_i\":%lu,\"crc_err_v\":%lu,\"v_not_ready\":%lu,"
                         "\"drdy_missed\":%lu,\"drdy_timeouts\":%lu,\"acq_max_us\":%lu,\"usb_drop_bytes\":%lu,"
                         "\"tcp_drop_bytes\":%lu}}\r\n",
                         adcOk ? "ADC OK" : "ADC NAO RESPONDE", adcIdI, adcIdV, static_cast<unsigned long>(crcErrI.load()),
                         static_cast<unsigned long>(crcErrV.load()), static_cast<unsigned long>(notReadyV.load()),
                         static_cast<unsigned long>(missed.load()), static_cast<unsigned long>(drdyTimeouts.load()),
                         static_cast<unsigned long>(acqMaxUs.load()), static_cast<unsigned long>(usbDropBytes),
                         static_cast<unsigned long>(tcpDropBytes));
  if (m > 0 && static_cast<size_t>(m) < sizeof line) putText(line, static_cast<size_t>(m));
}

}  // namespace

void setup() {
  Serial.setTxBufferSize(16384);  // uma rajada de 6 canais tem ~49 KB: sai em pedaços
  Serial.setRxBufferSize(1024);
  Serial.begin(115200);
  pinMode(ANALYZER_PIN_SYNC, OUTPUT);
  digitalWrite(ANALYZER_PIN_SYNC, HIGH);
  pinMode(ANALYZER_PIN_DRDY_I, INPUT_PULLUP);

  analyzer::Config cfg;
  cfg.fsMilliHz = ads131m::dataRateMilliHz(osrCode(), ANALYZER_CLKIN_HZ);
  cfg.burstSamples = ANALYZER_BURST_SAMPLES;
  cfg.burstEvery = 1;
  cfg.firmwareRev = 1;
  analyzer::begin(cfg);

  adcOk = initAdcs();
  xTaskCreatePinnedToCore(acquisition, "aquisicao", 4096, nullptr, configMAX_PRIORITIES - 1, &acqTask, 1);
  attachInterrupt(digitalPinToInterrupt(ANALYZER_PIN_DRDY_I), onDrdy, FALLING);

#if ANALYZER_WIFI
  WiFi.mode(WIFI_STA);  // sem AP aberto
  WiFi.setHostname(PRISMA_HOSTNAME);
  WiFi.setAutoReconnect(true);
  WiFi.begin(PRISMA_WIFI_SSID, PRISMA_WIFI_PASSWORD);
#endif
  sendStatus();
  flushOut();
}

void loop() {
  for (int budget = 256; budget-- && Serial.available();) {
    analyzer::receive(static_cast<uint8_t>(Serial.read()), putByte);
  }
  serviceNetwork();
  analyzer::poll(putByte);
  if (millis() - lastStatus >= 5000) {
    lastStatus = millis();
    sendStatus();
  }
  flushOut();
  vTaskDelay(1);
}
