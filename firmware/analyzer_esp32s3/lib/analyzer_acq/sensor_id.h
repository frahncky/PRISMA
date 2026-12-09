#pragma once
// Identificação do sensor de corrente: registro de 128 bytes gravado na EEPROM 1-Wire
// (DS28E07) do plugue do sensor. Formato: hardware/PRISMA ANALYZER/02_medição/LEIAME.md
// ("Identificação do sensor"). O app grava o mesmo formato (prisma.core.sensor_record).
//
// Aqui só o formato e as contas, sem hardware: ler a EEPROM (DS2484 + TMUX1108 +
// PCA9536 no I2C) fica no driver da placa rev B.
#include <stddef.h>
#include <stdint.h>

#include "pq_core.h"

namespace sensor {

constexpr size_t kSize = 128;
constexpr uint8_t kVersion = 1;
constexpr unsigned kPoints = 8;
constexpr size_t kTextLen = 16;

enum class Type : uint8_t {
  VoltageCt = 1,   // TC com saída em tensão (333 mV, 1 V): razão em A/V
  CurrentCt = 2,   // TC com saída em corrente, carga dentro do plugue: razão em A/V na carga
  Rogowski = 3,    // bobina passiva: razão em V/(A·Hz); o aparelho integra
  RogowskiInt = 4  // bobina com integrador próprio: razão em A/V
};

struct Point {
  float pctIn;      // corrente do ponto, % da nominal
  float ratioErr;   // erro de razão (fração: +0,001 = sensor lê 0,1 % a mais)
  float delayUs;    // atraso adicional do sensor nesse ponto (µs)
};

struct Record {
  Type type;
  uint8_t pga;        // ganho do PGA recomendado
  uint16_t fRef;      // frequência de referência da razão e da fase (50 ou 60 Hz)
  float ratio;        // ver Type
  float delayUs;      // atraso do sensor na fRef (positivo = sensor atrasa)
  float iNom, iMax;   // A rms
  float classPct;     // classe de exatidão (%)
  char model[kTextLen + 1];
  uint32_t calUtc;    // s UTC da calibração do sensor (0 = sem data)
  char cert[kTextLen + 1];
  Point points[kPoints];
  uint8_t nPoints;
};

// Valida e decodifica. nullptr se o registro serve; senão o motivo (ASCII curto).
const char *parse(const uint8_t raw[kSize], Record &out);
// Codifica (com o CRC). false se o registro não passaria em parse.
bool encode(const Record &r, uint8_t raw[kSize]);

// Escala e atraso nominais do canal a partir do sensor. boardGain: volts no conector
// por volt no pino do ADC (rev B: 1; rev A com o atenuador ÷2: 2). Com Rogowski, a
// escala fica em A por volt na frequência nominal, como o núcleo integra.
struct Channel {
  float scale, delayUs;
  uint8_t pga;
  bool rogowski;
};
Channel channel(const Record &r, float fNominal, float boardGain);

// Fator que multiplica a corrente medida para desfazer o erro de razão do sensor
// nessa corrente (interpolação linear entre os pontos; 1 sem pontos).
float ratioCorrection(const Record &r, float iRms);

// Os pontos como curva de nível do núcleo: corrente em A, ganho 1/(1+erro) e o atraso
// adicional de cada ponto. O núcleo interpola o ganho (aqui acima, o erro): a diferença
// é de segunda ordem no erro (< 1 ppm com erros de 1 %).
void linearity(const Record &r, pq::Linearity &out);

}  // namespace sensor
