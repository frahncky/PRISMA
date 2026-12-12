#pragma once
// Autoteste contínuo da placa 02 rev B (canais 4–7 de cada ADS131M08), a partir dos
// blocos de diagnóstico da aquisição (acq::DiagBlock). Ver placa_principal/LEIAME.md, "Autoteste contínuo".
//
//   canal 4  REF: ADR4525 (2,5 V) ÷ 3 = 0,833 V  → deriva da referência interna e do ganho
//   canal 5  NTC 10 kΩ (B 3435) para o terra, 47 kΩ a partir do mesmo ADR4525 → °C
//   canais 6, 7  em curto → offset e ruído do ADC
//
// O NTC é lido em razão com a referência do mesmo bloco (V_NTC / (3 · V_REF)): a
// temperatura não depende da deriva do ADC nem do ADR4525. A referência passa por um
// filtro de minutos antes de virar g = r_cal / ref (só registrado: a correção entra
// depois de validada em bancada). Sem Arduino: testado no PC (acq_check selftest).
#include <math.h>
#include <stdint.h>

#include "analyzer_acq.h"

namespace selftest {

constexpr unsigned kSides = 2;            // 0 = tensão (isolado), 1 = corrente
constexpr float kRefNominal = 2.5f / 3;   // V no pino
constexpr float kRefTauS = 120;           // filtro da referência
constexpr float kFastTauS = 10;           // temperatura, offset e ruído
constexpr float kNtcR25 = 10000, kNtcB = 3435, kNtcTop = 47000;

struct Side {
  bool valid = false;        // já recebeu um bloco bom
  float ref = NAN;           // V no pino, filtrado (kRefTauS); NAN = referência fora da faixa
  float refBlock = NAN;      // V no pino, último bloco
  float temp = NAN;          // °C (filtrado); NAN = NTC aberto ou em curto
  float offsetUv[2] = {NAN, NAN};  // canais 6 e 7: média (µV no pino)
  float noiseUv[2] = {NAN, NAN};   // desvio padrão (µV RMS no pino)
};

class SelfTest {
 public:
  // Um bloco; blockS: duração do bloco em segundos (kDiagBlock / fs).
  void add(const acq::DiagBlock &b, float blockS);
  const Side &side(unsigned k) const { return side_[k]; }
  // g = r_cal / ref do lado k; NAN sem referência ou sem r_cal.
  float gain(unsigned k, float rCal) const;
  uint32_t blocks() const { return blocks_; }
  uint32_t badSamples() const { return bad_; }

 private:
  Side side_[kSides];
  uint32_t blocks_ = 0, bad_ = 0;
};

// Temperatura do NTC pela razão V_NTC / V_REF_ADR4525 (0..1); NAN fora de −40..150 °C.
float ntcCelsius(float ratio);

}  // namespace selftest
