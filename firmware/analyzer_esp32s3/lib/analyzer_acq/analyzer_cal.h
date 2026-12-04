#pragma once
// Calibração e configuração de medição do PRISMA ANALYZER, guardadas no aparelho.
//
// O firmware grava um Settings inteiro na flash (NVS do ESP32-S3) e o confere na
// partida: versão, CRC-32 e limites. Se algo não bate, o aparelho mede com os
// valores nominais e avisa que não está calibrado (pq_info, pq_config).
//
// O tipo de sensor das correntes também fica aqui (sensor): TC (sinal proporcional
// à corrente) ou bobina de Rogowski (o núcleo integra). Como no PGA, guarda-se o tipo
// em uso e o tipo com que a escala foi medida: a escala de uma bobina (A por volt na
// frequência nominal) não vale para um TC.
//
// O ganho do PGA de cada canal também fica aqui (faixa de medição). A conversão para
// volts no pino desfaz o ganho nominal, mas o erro de ganho do ADS131M04 muda com o
// PGA: por isso cada canal guarda o ganho em que a escala foi medida (calPga), e o
// aparelho avisa quando o ganho em uso é outro.
#include <stddef.h>
#include <stdint.h>

#include "pq_core.h"

namespace cal {

constexpr uint16_t kVersion = 2;
constexpr size_t kIdLen = 24;  // identificação com até 23 caracteres

struct Settings {
  uint16_t version;
  uint8_t wiring;  // 1 = monofásico, 3 = trifásico 3 fios, 4 = trifásico 4 fios
  uint8_t sensor;  // bits 0-3: I1..IN é Rogowski agora; bits 4-7: era Rogowski quando a escala foi medida
  float fNominal;  // 50 ou 60 Hz
  float uDin;      // tensão declarada (fase–N; fase–fase em 3 fios)
  pq::ChannelCal ch[pq::kCh];
  uint8_t pga[pq::kCh];     // ganho do PGA em uso (1, 2, 4 ... 128)
  uint8_t calPga[pq::kCh];  // ganho com que a escala de cada canal foi medida
  int64_t whenMs;   // hora UTC da gravação (0 = relógio desconhecido)
  char id[kIdLen];  // certificado ou padrão usado, ASCII imprimível
  uint32_t crc;     // CRC-32 de tudo o que vem antes
};

// Valores nominais (sem calibração).
Settings defaults(float fNominal, float uDin, uint8_t wiring, float vScale, float iScale, float iDelayUs,
                  uint8_t pgaV = 1, uint8_t pgaI = 1);
// A escala de todos os canais foi medida no ganho em uso.
bool gainsMatch(const Settings &s);
// Canal (0..7) é bobina de Rogowski em uso / quando a escala foi medida.
bool rogowski(const Settings &s, unsigned ch);
bool calRogowski(const Settings &s, unsigned ch);
void setRogowski(Settings &s, unsigned ch, bool on);
// A escala de todos os canais foi medida com o tipo de sensor em uso.
bool sensorsMatch(const Settings &s);
// Fundo de escala do canal em valor eficaz de seno (V ou A), com o ganho em uso.
float rangeRms(const Settings &s, unsigned ch);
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
