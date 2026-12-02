#pragma once
// Núcleo portátil do PRISMA ANALYZER: transforma amostras simultâneas dos dois
// ADS131M04 nos quadros v2 que o app já entende (docs/protocolo.md):
//   - resumo 0x02 por janela de ciclos inteiros (firmware/include/prisma_meter.h);
//   - rajada 0x01 de 6 canais logo depois de uma janela, a cada N janelas;
//   - respostas 0x11 aos comandos INFO e RAJADA.
// Também acumula os canais extras (PE–N e IN), que o protocolo v2 não carrega, e
// os publica numa linha JSON de estado.
//
// Duas tarefas: o PRODUTOR (aquisição, a cada amostra) chama sample(); o
// CONSUMIDOR (laço principal) chama poll() e receive(). Elas só trocam dados por
// filas de uma posição de escrita e uma de leitura, com std::atomic.
// Instância única (estado estático), sem alocação dinâmica.
#include <stddef.h>
#include <stdint.h>

namespace analyzer {

constexpr unsigned kChannels = 6;      // va vb vc ia ib ic (ordem do protocolo v2)
constexpr unsigned kExtra = 2;         // PE–N (ADC de tensão CH3) e IN (ADC de corrente CH3)
constexpr uint16_t kMaxBurst = 4096;   // limite do protocolo v2

struct Config {
  uint32_t fsMilliHz = 8000000;  // taxa de amostragem (mHz)
  uint16_t burstSamples = 4096;  // 2..4096
  uint8_t burstEvery = 1;        // uma rajada a cada N janelas (0 = sem rajadas)
  uint8_t firmwareRev = 1;
};

// Flags de amostra (bits 0-2 do resumo e da rajada: "timeout ADC1..3" no app).
constexpr uint8_t kFlagAdcI = 0x01;   // CRC errado no ADC de corrente
constexpr uint8_t kFlagAdcV = 0x02;   // CRC errado ou dado não pronto no ADC de tensão
constexpr uint8_t kFlagMissed = 0x04;  // a aquisição perdeu pelo menos um DRDY

typedef void (*PutByte)(unsigned char value);

// Configura e zera tudo. Chamar com a aquisição parada.
void begin(const Config &config);

// PRODUTOR. x: 6 canais em binário deslocado (0x8000 = zero); extra: PE–N e IN.
void sample(const uint16_t x[kChannels], const uint16_t extra[kExtra], uint8_t flags);

// CONSUMIDOR. Envia os resumos e rajadas prontos; devolve quantos quadros saíram.
size_t poll(PutByte put);
// CONSUMIDOR. Um byte vindo do host (USB ou TCP); responde aos comandos completos.
void receive(uint8_t value, PutByte put);
// CONSUMIDOR. Linha JSON de estado (ASCII, termina em \r\n) com contadores e o
// RMS AC dos canais extras da última janela. Devolve o tamanho ou 0 se não couber.
size_t statusLine(char *out, size_t capacity, uint32_t uptimeS);

struct Stats {
  uint32_t windows;         // janelas fechadas
  uint32_t windowsDropped;  // janelas perdidas (fila cheia)
  uint32_t burstsSent;
  uint32_t burstsSkipped;   // rajada pedida sem buffer livre
  uint32_t samples;
  uint16_t commandErrors;
  uint8_t burstEvery;
};
Stats stats();

}  // namespace analyzer
