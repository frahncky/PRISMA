#pragma once
// Calibração e configuração de medição do PRISMA ANALYZER, guardadas no aparelho.
//
// O firmware grava um Settings inteiro na flash (NVS do ESP32-S3) e o confere na
// partida: versão, CRC-32 e limites. Se algo não bate, o aparelho mede com os
// valores nominais e avisa que não está calibrado (pq_info, pq_config).
//
// A escala de cada canal não depende do PGA: a conversão para volts no pino já
// desfaz o ganho (acq::toVolts).
#include <stddef.h>
#include <stdint.h>

#include "pq_core.h"

namespace cal {

constexpr uint16_t kVersion = 1;
constexpr size_t kIdLen = 24;  // identificação com até 23 caracteres

struct Settings {
  uint16_t version;
  uint8_t wiring;  // 1 = monofásico, 3 = trifásico 3 fios, 4 = trifásico 4 fios
  uint8_t reserved;
  float fNominal;  // 50 ou 60 Hz
  float uDin;      // tensão declarada (fase–N; fase–fase em 3 fios)
  pq::ChannelCal ch[pq::kCh];
  int64_t whenMs;   // hora UTC da gravação (0 = relógio desconhecido)
  char id[kIdLen];  // certificado ou padrão usado, ASCII imprimível
  uint32_t crc;     // CRC-32 de tudo o que vem antes
};

// Valores nominais (sem calibração).
Settings defaults(float fNominal, float uDin, uint8_t wiring, float vScale, float iScale, float iDelayUs);
// nullptr se os valores fazem sentido; senão, o motivo (texto curto, ASCII).
const char *check(const Settings &s);
// Fecha a versão e o CRC antes de gravar.
void seal(Settings &s);
// Versão, CRC e limites conferem (o que foi lido da flash pode ser usado).
bool intact(const Settings &s);
// Copia para a configuração do núcleo (o resto de cfg fica como está).
void apply(const Settings &s, pq::Config &cfg);
pq::Wiring wiringOf(uint8_t wiring);
// Troca a identificação (cortada em kIdLen − 1 caracteres).
void setId(Settings &s, const char *id);
uint32_t crc32(const void *data, size_t len);

}  // namespace cal
