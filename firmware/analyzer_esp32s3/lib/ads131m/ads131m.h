#pragma once
// Driver portátil do ADS131M04 (TI SBAS890D) e do ADS131M08 (SBAS950): palavras de
// comando, registradores, montagem e leitura dos quadros SPI. Sem Arduino: compila no
// ESP32-S3 e no PC (tests/test_analyzer_firmware.py).
//
// Quadro SPI (canais + 2 palavras: 6 no M04, 10 no M08): o host manda comando,
// CRC/zero e zeros; o ADC devolve a resposta ao comando ANTERIOR, os canais e o CRC
// das palavras anteriores. Palavras de 16, 24 ou 32 bits, alinhadas pelo MSB (o
// padrão depois do reset é 24). Os registradores dos canais 0–3 são os mesmos nos dois.
#include <stddef.h>
#include <stdint.h>

namespace ads131m {

constexpr unsigned kChannels = 4;     // ADS131M04 (rev A); os canais 0–3 do M08 (medição)
constexpr unsigned kMaxChannels = 8;  // ADS131M08 (rev B)
constexpr unsigned kFrameWords = 6;   // resposta + 4 canais + CRC
constexpr unsigned frameWords(unsigned channels) { return channels + 2; }
constexpr unsigned kMaxFrameWords = kMaxChannels + 2;

// Comandos (Tabela 8-11).
constexpr uint16_t kNull = 0x0000;
constexpr uint16_t kReset = 0x0011;
constexpr uint16_t kStandby = 0x0022;
constexpr uint16_t kWakeup = 0x0033;
constexpr uint16_t kLock = 0x0555;
constexpr uint16_t kUnlock = 0x0655;
constexpr uint16_t kResetAck = 0xFF24;  // resposta ao RESET do ADS131M04 (M08: 0xFF28)
constexpr uint16_t resetAck(unsigned channels) { return static_cast<uint16_t>(0xFF20u | channels); }
// Byte alto do registrador ID: 0x24 (M04) ou 0x28 (M08).
constexpr uint8_t idOf(unsigned channels) { return static_cast<uint8_t>(0x20u | channels); }

// Registradores (Tabela 8-12).
constexpr uint8_t kRegId = 0x00;
constexpr uint8_t kRegStatus = 0x01;
constexpr uint8_t kRegMode = 0x02;
constexpr uint8_t kRegClock = 0x03;
constexpr uint8_t kRegGain = 0x04;   // GAIN1: canais 0–3
constexpr uint8_t kRegGain2 = 0x05;  // GAIN2: canais 4–7 (M08)
constexpr uint8_t kRegCfg = 0x06;
constexpr uint8_t kRegCh0Cfg = 0x09;  // CHn_CFG = 0x09 + 5n

// STATUS (resposta ao NULL).
constexpr uint16_t kStatusLock = 0x8000;
constexpr uint16_t kStatusResync = 0x4000;
constexpr uint16_t kStatusRegMap = 0x2000;
constexpr uint16_t kStatusCrcErr = 0x1000;
constexpr uint16_t kStatusReset = 0x0400;
constexpr uint16_t kStatusDrdyMask = 0x000F;  // DRDY3..DRDY0 (M04)
// DRDY de todos os canais ligados (M04: 0x000F; M08: 0x00FF).
constexpr uint16_t drdyAll(unsigned channels) { return static_cast<uint16_t>((1u << channels) - 1u); }

// OSR[2:0] do registrador CLOCK; taxa = fCLKIN / 2 / OSR (8,192 MHz -> 4..32 kSPS).
enum class Osr : uint8_t { k128 = 0, k256 = 1, k512 = 2, k1024 = 3, k2048 = 4, k4096 = 5, k8192 = 6, k16384 = 7 };
uint32_t osrValue(Osr osr);
// Taxa em mHz: 8,192 MHz / 2 / 256 = 16 000 Hz -> 16 000 000.
uint32_t dataRateMilliHz(Osr osr, uint32_t clkinHz);

// RREG/WREG de count registradores a partir de addr.
constexpr uint16_t rreg(uint8_t addr, uint8_t count) {
  return static_cast<uint16_t>(0xA000u | ((addr & 0x3Fu) << 7) | ((count - 1u) & 0x7Fu));
}
constexpr uint16_t wreg(uint8_t addr, uint8_t count) {
  return static_cast<uint16_t>(0x6000u | ((addr & 0x3Fu) << 7) | ((count - 1u) & 0x7Fu));
}
// Resposta esperada a um WREG: 010a aaaa ammm mmmm.
constexpr uint16_t wregAck(uint8_t addr, uint8_t count) {
  return static_cast<uint16_t>(0x4000u | ((addr & 0x3Fu) << 7) | ((count - 1u) & 0x7Fu));
}

// MODE: palavra de 24 bits (WLENGTH = 01), timeout da SPI ligado, CRC CCITT, DRDY
// em nível, bit RESET limpo. kMode16 entrega só os 16 bits mais significativos.
constexpr uint16_t kMode24 = 0x0110;
constexpr uint16_t kMode16 = 0x0010;
// CLOCK: canais da máscara (bit 0 = CH0; M08 até o bit 7), OSR e modo de alta resolução (PWR = 10b).
uint16_t clockReg(uint8_t channelMask, Osr osr);
// Código PGAGAIN para ganho 1, 2, 4 ... 128; -1 se o ganho não existe.
int gainCode(unsigned gain);
// GAIN1 com o ganho de cada canal (valores já validados por gainCode).
uint16_t gainReg(const unsigned gains[kChannels]);

// CRC-16 CCITT (poly 0x1021, semente 0xFFFF), o mesmo do protocolo PRISMA.
uint16_t crc16(const uint8_t *data, size_t length, uint16_t crc = 0xFFFF);

// Monta frameWords palavras de wordBytes (2, 3 ou 4) a partir de words (o resto
// é zero). Devolve os bytes escritos, ou 0 se não couber.
size_t buildFrame(uint8_t wordBytes, const uint16_t *words, size_t nWords, size_t frameWords, uint8_t *out,
                  size_t capacity);

struct Frame {
  uint16_t response = 0;              // resposta ao comando do quadro anterior (STATUS no NULL)
  int32_t data[kMaxChannels] = {};    // código com sinal: 16 bits (palavra de 16) ou 24 bits
  uint16_t crc = 0;                   // CRC recebido
  bool crcOk = false;
  uint8_t channels = kChannels;
};
// Lê um quadro de resposta de frameWords(channels) palavras (in tem esse número × wordBytes bytes).
bool parseFrame(const uint8_t *in, uint8_t wordBytes, Frame &out, unsigned channels = kChannels);

}  // namespace ads131m
