#pragma once
// Carregador da placa 01: BQ25798 no I2C do J5 (0x6B), bateria 1S2P de 18650.
//
// Sem host o chip carrega com os padrões (1 A, 4,2 V pelo PROG). O ESP32-S3:
//   - programa ICHG (2,5 A para o 1S2P, AUTONOMIA.md) e liga a leitura de IBAT na
//     descarga (EN_IBAT) e o ADC contínuo;
//   - renova o watchdog do BQ25798 (40 s) a cada passo. Se o ESP travar, o watchdog
//     expira e o chip volta aos padrões seguros; se os registradores voltaram ao
//     padrão (watchdog expirado ou chip reiniciado), o Charger reprograma e conta;
//   - ajusta IINDPM conforme a entrada presente: 3,3 A no jack (VAC1, prioritário),
//     3 A no USB-C sem PD (VAC2), e o menor dos dois com as duas presentes (o chip
//     pode trocar de caminho numa falha). A detecção BC1.2 do chip troca o IINDPM ao
//     plugar: o passo seguinte o corrige;
//   - lê VBAT, IBAT, VSYS, VBUS, TS e a temperatura do chip, e estima a carga.
//
// Registradores de 16 bits: byte mais significativo no endereço menor [conferir no
// datasheet SLUSE22 na bancada]. Sem Arduino: testado no PC contra um BQ25798
// simulado (acq_check charger).
#include <stddef.h>
#include <stdint.h>

#include "i2c_bus.h"

namespace bq {

constexpr uint8_t kAddr = 0x6B;
constexpr uint8_t kPartNumber = 3;       // REG48 PN[5:3] = 011: BQ25798 [conferir]
constexpr uint32_t kStepMs = 2000;       // leitura e renovação do watchdog
constexpr uint32_t kRetryMs = 60000;     // sem resposta: tenta de novo
constexpr float kPackOhm = 0.06f;        // 1S2P + BMS + XT30 + F2: queda por ampere [estimado]
constexpr float kGaugeTauS = 30.0f;      // filtro da carga: picos do Raspberry não fazem pular

// Registradores usados (BQ25798, SLUSE22).
enum Reg : uint8_t {
  kRegIchg = 0x03,      // 16 bits, ICHG[8:0] × 10 mA
  kRegIindpm = 0x06,    // 16 bits, IINDPM[8:0] × 10 mA
  kRegCtrl1 = 0x10,     // WD_RST (bit 3), WATCHDOG[2:0]
  kRegCtrl5 = 0x14,     // EN_IBAT (bit 5)
  kRegStat0 = 0x1B,     // 0x1B..0x21: status 0–4 e falhas 0–1
  kRegAdcCtrl = 0x2E,   // ADC_EN (bit 7), contínuo, 15 bits
  kRegIbusAdc = 0x31,   // 0x31..0x42: IBUS IBAT VBUS VAC1 VAC2 VBAT VSYS TS TDIE
  kRegPartInfo = 0x48,
};
constexpr uint8_t kWdRst = 0x08, kWatchdog40s = 0x05, kEnIbat = 0x20, kAdcOn = 0x80;

enum class Input : uint8_t { None = 0, Jack = 1, Usb = 2 };
// Temperatura do pack pelo NTC no TS (janela JEITA de 0–60 °C da placa 01).
enum class Ts : uint8_t { Normal = 0, Cold = 1, Cool = 2, Warm = 3, Hot = 4 };

struct Setup {
  uint16_t ichgMa = 2500;
  uint16_t iindpmJackMa = 3300;
  uint16_t iindpmUsbMa = 3000;
};

struct Reading {
  Input input = Input::None;     // com as duas presentes, Jack (porta 1, prioritária na partida)
  bool bothInputs = false;       // jack e USB-C presentes: o chip pode estar em qualquer um
  bool powerGood = false;
  bool battery = false;          // VBAT_PRESENT
  bool watchdogExpired = false;  // WD_STAT
  uint8_t charge = 0;            // CHG_STAT: 0 sem carga, 1 trickle, 2 pré, 3 CC, 4 CV, 6 top-off, 7 completa
  Ts ts = Ts::Normal;
  uint16_t fault = 0;            // FAULT0 << 8 | FAULT1
  int16_t ibusMa = 0, ibatMa = 0;  // IBAT > 0 carregando, < 0 descarregando
  uint16_t vbusMv = 0, vbatMv = 0, vsysMv = 0;
  float dieC = 0;
};

class Bq25798 {
 public:
  explicit Bq25798(i2c::Bus &bus) : bus_(bus) {}
  bool identify(uint8_t &revision);   // false: não responde ou não é BQ25798
  bool configure(const Setup &s);     // ICHG, watchdog de 40 s, EN_IBAT, ADC contínuo
  bool configured(const Setup &s, bool &same);  // os registradores ainda são os do configure?
  bool kick();                        // WD_RST
  bool read(Reading &r);
  bool inputLimit(uint16_t &ma);
  bool setInputLimit(uint16_t ma);

 private:
  bool readRegs(uint8_t first, uint8_t *out, uint8_t n);
  bool writeRegs(uint8_t first, const uint8_t *data, uint8_t n);
  bool write16(uint8_t reg, uint16_t v);
  bool update(uint8_t reg, uint8_t mask, uint8_t bits);
  i2c::Bus &bus_;
};

// Carga (%) pela tensão de circuito aberto de uma célula Li-ion NMC a 25 °C
// (curva típica de 18650 de 3,5 Ah [conferir com a célula escolhida]).
float socFromOcv(float mv);

// Estimativa da carga: VBAT corrigido pela queda no pack (IBAT × kPackOhm), filtrada.
// Carga completa (CHG_STAT 7) = 100 %. É estimativa: sem contador de coulombs.
class Gauge {
 public:
  float feed(float vbatMv, float ibatMa, float dtS, bool full);
  void reset() { have_ = false; }

 private:
  bool have_ = false;
  float pct_ = 0;
};

// Política do ESP: partida, renovação do watchdog, IINDPM por entrada e leitura.
class Charger {
 public:
  Charger(i2c::Bus &bus, const Setup &s) : chip_(bus), setup_(s) {}
  void service(uint32_t nowMs);
  bool present() const { return present_; }
  const Reading &reading() const { return reading_; }
  float percent() const { return pct_; }   // < 0 sem bateria
  uint32_t restores() const { return restores_; }  // reprogramado depois de voltar ao padrão
  // Campos da linha de estado (começam com vírgula), ver docs/analyzer/protocolo.md.
  size_t statusFields(char *out, size_t size) const;

 private:
  Bq25798 chip_;
  Setup setup_;
  Gauge gauge_;
  Reading reading_;
  bool present_ = false, tried_ = false;
  uint32_t lastTry_ = 0, lastStep_ = 0, restores_ = 0;
  float pct_ = -1;
};

}  // namespace bq
