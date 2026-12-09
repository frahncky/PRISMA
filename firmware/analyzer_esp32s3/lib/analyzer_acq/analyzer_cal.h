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
//
// Versão 3 (placa 02 rev B, ver hardware/PRISMA ANALYZER/02_medição/LEIAME.md):
// - Corrente "pelo sensor" (fromSensor): a escala do canal vem da EEPROM do sensor
//   identificado no conector, e a calibração do aparelho guarda só a entrada: ch[].scale
//   é o ganho da entrada (V no conector por V no pino, ≈ 1) e ch[].delayUs o atraso da
//   entrada. Trocar o sensor não pede recalibração do aparelho.
// - Corrente "pelo sistema" (como na v2): a escala vale para o sensor com que foi
//   medida, e a ROM desse sensor fica gravada (calRom). Outro sensor no conector é
//   acusado (Effect::changed).
// - Temperatura e referência na gravação (tCal, rCal) e o coeficiente térmico do
//   divisor de tensão (divTcPpm), aplicado quando há leitura de temperatura.
// A v2 gravada na flash é convertida na partida (load), sem perder a calibração.
#include <math.h>
#include <stddef.h>
#include <stdint.h>

#include "pq_core.h"
#include "sensor_link.h"

namespace cal {

constexpr uint16_t kVersion = 3;
constexpr size_t kIdLen = 24;  // identificação com até 23 caracteres
constexpr unsigned kPorts = sensor::kPorts;

struct Settings {
  uint16_t version;
  uint8_t wiring;  // 1 = monofásico, 3 = trifásico 3 fios, 4 = trifásico 4 fios
  uint8_t sensor;  // bits 0-3: I1..IN é Rogowski agora; bits 4-7: era Rogowski quando a escala foi medida
  float fNominal;  // 50 ou 60 Hz
  float uDin;      // tensão declarada (fase–N; fase–fase em 3 fios)
  pq::ChannelCal ch[pq::kCh];
  uint8_t pga[pq::kCh];     // ganho do PGA em uso (1, 2, 4 ... 128)
  uint8_t calPga[pq::kCh];  // ganho com que a escala de cada canal foi medida
  uint8_t reserved0[4];     // sempre 0
  int64_t whenMs;   // hora UTC da gravação (0 = relógio desconhecido)
  char id[kIdLen];  // certificado ou padrão usado, ASCII imprimível
  // v3
  uint8_t fromSensor;      // bits 0-3: I1..IN pela EEPROM do sensor (ch[].scale = ganho da entrada, V/V)
  uint8_t reserved1[3];    // sempre 0
  float divTcPpm;          // variação da escala das tensões por °C (ppm/°C), pela temperatura do lado da tensão
  float tCal[2];           // °C dos NTCs (0 = tensão, 1 = corrente) na gravação; NAN = sem medida
  float rCal[2];           // referência lida (V no pino) na gravação, por ADC; 0 = sem medida
  uint64_t calRom[kPorts]; // ROM do sensor de cada conector na gravação; 0 = nenhum identificado
  uint32_t crc;     // CRC-32 de tudo o que vem antes
  uint32_t reserved2;      // sempre 0, fora do CRC
};
// Sem padding implícito: o CRC cobre os bytes da struct, e a cópia por atribuição (s = t)
// não é obrigada a copiar padding. Os campos reserved* ocupam esses bytes, com o mesmo
// leiaute de antes (224 bytes; whenMs em 128, crc em 216).
static_assert(sizeof(Settings) == 224 && offsetof(Settings, whenMs) == 128 && offsetof(Settings, divTcPpm) == 164 &&
                  offsetof(Settings, crc) == 216,
              "leiaute da calibração v3 gravada na flash");

// O que o aparelho mede agora e muda a calibração aplicada.
struct Live {
  const sensor::Port *ports = nullptr;  // kPorts conectores; nullptr = placa sem identificação (rev A)
  float temp[2] = {NAN, NAN};           // °C (0 = tensão, 1 = corrente); NAN = sem medida
  float ref[2] = {0, 0};                // referência lida (V no pino); 0 = sem medida
};

// Canais (bit c, 0..7) com problema na calibração aplicada.
struct Effect {
  uint8_t missing = 0;  // pelo sensor, mas sem sensor identificado: o canal mede 0
  uint8_t changed = 0;  // pelo sistema, com outro sensor (ou nenhum) no lugar do da calibração
  // Pelo sensor, com a corrente máxima declarada na EEPROM acima do fundo de escala do
  // canal (±1,2 V / PGA no ADC): o sensor satura o ADC antes do i_max. Ex.: TC de 1 V rms.
  uint8_t overrange = 0;
  bool operator==(const Effect &o) const {
    return missing == o.missing && changed == o.changed && overrange == o.overrange;
  }
  bool operator!=(const Effect &o) const { return !(*this == o); }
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
// A escala de todos os canais foi medida com o tipo de sensor em uso (canais pelo
// sensor ficam de fora: o tipo vem da EEPROM).
bool sensorsMatch(const Settings &s);
// Corrente (4..7) pela EEPROM do sensor.
bool fromSensor(const Settings &s, unsigned ch);
void setFromSensor(Settings &s, unsigned ch, bool on);
// Fundo de escala do canal em valor eficaz de seno (V ou A), com o ganho em uso.
// Com cfg: pela escala aplicada (a de um canal pelo sensor só existe com o sensor).
float rangeRms(const Settings &s, unsigned ch, const pq::Config *cfg = nullptr);
// nullptr se os valores fazem sentido; senão, o motivo (texto curto, ASCII).
const char *check(const Settings &s);
// Fecha a versão e o CRC antes de gravar.
void seal(Settings &s);
// Versão, CRC e limites conferem (o que foi lido da flash pode ser usado).
bool intact(const Settings &s);
// Lê o que veio da flash: v3, ou v2 convertida. false se nenhuma confere.
bool load(const void *data, size_t len, Settings &out);
// Na gravação: ROM dos sensores, temperatura e referência de agora.
void stamp(Settings &s, const Live &live);
// Calibração aplicada ao núcleo (o resto de cfg fica como está): sensores
// identificados, temperatura. Devolve os canais com problema.
Effect apply(const Settings &s, const Live &live, pq::Config &cfg);
inline Effect apply(const Settings &s, pq::Config &cfg) { return apply(s, Live{}, cfg); }
pq::Wiring wiringOf(uint8_t wiring);
// Troca a identificação (cortada em kIdLen − 1 caracteres).
void setId(Settings &s, const char *id);
uint32_t crc32(const void *data, size_t len);

// Formato da versão 2 (firmware 0.4–0.6), só para a conversão.
namespace v2 {
struct Settings {
  uint16_t version;
  uint8_t wiring, sensor;
  float fNominal, uDin;
  pq::ChannelCal ch[pq::kCh];
  uint8_t pga[pq::kCh], calPga[pq::kCh];
  int64_t whenMs;
  char id[kIdLen];
  uint32_t crc;
};
}  // namespace v2

}  // namespace cal
