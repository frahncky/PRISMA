#pragma once
// Carregador da placa principal rev F: BQ25895 no I2C (0x6A), pack 1S2P de 18650 com BMS
// e NTC (J15) no TS. Ver hardware/analyzer/placa_principal/REV_F.md.
//
// Sem host o chip carrega com os padrões (ICHG 2 A, limite de entrada de 500 mA sem a
// detecção BC1.2, cujas linhas D+/D- ficam sem ligação na rev F). O ESP32-S3:
//   - programa ICHG (960 mA: a placa tem trilhas de 0,3 mm até ganhar áreas de cobre de
//     potência), liga o ADC contínuo e desliga a detecção BC1.2, HVDCP e MaxCharge;
//   - renova o watchdog do BQ25895 (40 s) a cada passo. Se o ESP travar, o watchdog
//     expira e o chip volta aos padrões; o Charger percebe (registradores no padrão ou
//     WATCHDOG_FAULT), reprograma e conta;
//   - ajusta IINLIM pela corrente que a fonte anuncia no CC da USB-C (lida no ADC do ESP,
//     typecSourceMa), limitada a kIinlimMax (1,5 A até as áreas de cobre);
//   - lê VBAT, VSYS, VBUS, a corrente de carga e o TS, e estima a carga;
//   - lê antes do passo quando o INT (IO13) avisa de mudança de estado ou falha (wake);
//   - desliga o pack no modo de transporte (BATFET_DIS, com o atraso de 10 s do BATFET_DLY
//     para a HMI fechar os arquivos), só na bateria: com a fonte o aparelho seguiria ligado.
//     O botão no QON (≥ tSHIPMODE, ~1 s) ou plugar a fonte religam [conferir na bancada].
//
// O BQ25895 não mede a corrente de descarga, não tem sensor de temperatura no chip nem
// bit de bateria presente. O pack é dado como ligado pelo NTC (TS aberto = sem pack) ou,
// sem fonte, porque o aparelho está ligado. Na descarga, a queda no pack é estimada pela
// potência típica do aparelho (Setup::loadMw).
//
// Mapa de registradores do datasheet SLUSC88 [conferir na bancada: PN, escalas e o TS em
// modo só bateria]. Sem Arduino: testado no PC contra um BQ25895 simulado (acq_check charger).
#include <stddef.h>
#include <stdint.h>

#include "i2c_bus.h"

namespace bq {

constexpr uint8_t kAddr = 0x6A;
constexpr uint8_t kPartNumber = 7;       // REG14 PN[5:3] = 111: BQ25895
constexpr uint32_t kStepMs = 2000;       // leitura e renovação do watchdog
constexpr uint32_t kRetryMs = 60000;     // sem resposta: tenta de novo
constexpr uint32_t kFaultHoldMs = 10000; // falha lida (o REG0C zera na leitura) fica visível
constexpr float kPackOhm = 0.06f;        // 1S2P + BMS + J14: queda por ampere [estimado]
constexpr float kGaugeTauS = 30.0f;      // filtro da carga: picos da tela não fazem pular
constexpr uint16_t kIinlimMax = 1500;    // trilhas de 0,3 mm da rev F (REV_F.md, pendências)
constexpr uint16_t kNoCcMa = 500;        // fonte sem Rp no CC (cabo antigo): USB padrão
constexpr uint8_t kTsOpenCode = 126;     // TSPCT saturado (~80 % do REGN): NTC aberto

// Registradores usados (BQ25895, SLUSC88). Todos de 8 bits.
enum Reg : uint8_t {
  kRegInput = 0x00,   // EN_HIZ (7), EN_ILIM (6), IINLIM[5:0] = 100 mA + 50 mA
  kRegCtrl2 = 0x02,   // CONV_RATE (6), HVDCP_EN (3), MAXC_EN (2), AUTO_DPDM_EN (0)
  kRegCtrl3 = 0x03,   // WD_RST (6), CHG_CONFIG (4)
  kRegIchg = 0x04,    // ICHG[6:0] × 64 mA
  kRegTimer = 0x07,   // WATCHDOG[5:4]: 01 = 40 s
  kRegCtrl9 = 0x09,   // BATFET_DIS (5), BATFET_DLY (3), BATFET_RST_EN (2)
  kRegStatus = 0x0B,  // 0x0B..0x14: estado, falhas, VINDPM, BATV, SYSV, TS, VBUS, ICHGR, IDPM, PN
  kRegFault = 0x0C,
  kRegPart = 0x14,
};
constexpr uint8_t kWdRst = 0x40, kConvRate = 0x40, kAutoDetect = 0x0D;  // HVDCP, MAXC, AUTO_DPDM
constexpr uint8_t kWatchdogMask = 0x30, kWatchdog40s = 0x10;
constexpr uint8_t kBatfetDis = 0x20, kBatfetDly = 0x08;
constexpr uint32_t kShipDelayMs = 10000;   // tSM_DLY com BATFET_DLY = 1 [conferir]
constexpr uint32_t kShipGiveUpMs = 20000;  // ainda ligado depois disso: religa o BATFET e avisa
constexpr uint32_t kWakeMinMs = 100;       // INT: leitura antecipada no máximo a cada 100 ms

enum class Input : uint8_t { None = 0, Usb = 1 };
// Pedido de desligamento (modo de transporte).
enum class Ship : uint8_t { Ok, NoChip, OnInput, Failed };
// Desligamento desfeito pelo service: fonte plugada no atraso, ou o pack não desligou.
enum class ShipCancel : uint8_t { None, Input, Timeout };
// NTC do pack (JEITA do BQ25895). Só vale com fonte: sem ela o chip não mede o TS.
enum class Ts : uint8_t { Normal = 0, Cold = 1, Cool = 2, Warm = 3, Hot = 4, Open = 5 };

struct Setup {
  uint16_t ichgMa = 960;          // 15 × 64 mA: abaixo de 1 A
  uint16_t iinlimMaxMa = kIinlimMax;
  uint16_t loadMw = 6000;         // consumo típico na bateria, com a tela [estimado: medir a CrowPanel]
};

struct Reading {
  Input input = Input::None;
  bool powerGood = false;
  bool battery = false;          // pack ligado (NTC presente, ou sem fonte e o aparelho ligado)
  bool watchdogExpired = false;  // WATCHDOG_FAULT
  bool inputLimited = false;     // VDPM ou IDPM: a fonte chegou ao limite; a bateria pode estar ajudando
  bool thermal = false;          // THERM_STAT: corrente reduzida pela temperatura do chip
  uint8_t charge = 0;            // como o BQ25798: 0 sem carga, 2 pré, 3 rápida, 7 completa
  Ts ts = Ts::Normal;
  uint8_t fault = 0;             // REG0C sem WATCHDOG_FAULT nem NTC_FAULT: BOOST (6), CHRG[5:4], BAT (3)
  uint16_t ichgMa = 0;           // corrente de carga medida (o chip não mede a descarga)
  uint16_t vbusMv = 0, vbatMv = 0, vsysMv = 0;
  uint16_t inputLimitMa = 0;     // IINLIM programado (0 sem fonte)
  float tsPct = 0;               // TS em % do REGN
};

// Corrente que a fonte anuncia pelo Rp no CC da USB-C, pela tensão sobre o Rd de 5,1 kΩ
// (o maior dos dois CC: o outro fica no Rd sozinho). 0 = sem Rp; 500 = USB padrão;
// 1500 e 3000 = Type-C 1,5 A e 3 A. Cortes no meio das faixas da especificação.
uint16_t typecSourceMa(uint16_t cc1Mv, uint16_t cc2Mv);

class Bq25895 {
 public:
  explicit Bq25895(i2c::Bus &bus) : bus_(bus) {}
  bool identify(uint8_t &revision);   // false: não responde ou não é BQ25895
  bool configure(const Setup &s);     // ICHG, watchdog de 40 s, ADC contínuo, sem BC1.2
  bool configured(const Setup &s, bool &same);  // os registradores ainda são os do configure?
  bool kick();                        // WD_RST
  bool clearFaults();                 // lê o REG0C (a leitura zera as falhas guardadas)
  bool read(Reading &r);
  bool inputLimit(uint16_t &ma);
  bool setInputLimit(uint16_t ma);
  bool setShip(bool off);             // BATFET_DIS com BATFET_DLY; false religa o BATFET

 private:
  bool readRegs(uint8_t first, uint8_t *out, uint8_t n);
  bool writeReg(uint8_t reg, uint8_t v);
  bool update(uint8_t reg, uint8_t mask, uint8_t bits);
  i2c::Bus &bus_;
};

// Carga (%) pela tensão de circuito aberto de uma célula Li-ion NMC a 25 °C
// (curva típica de 18650 de 3,5 Ah [conferir com a célula escolhida]).
float socFromOcv(float mv);

// Estimativa da carga: VBAT corrigido pela queda no pack (IBAT × kPackOhm), filtrada.
// Carga completa = 100 %. É estimativa: sem contador de coulombs.
class Gauge {
 public:
  float feed(float vbatMv, float ibatMa, float dtS, bool full);
  void reset() { have_ = false; }

 private:
  bool have_ = false;
  float pct_ = 0;
};

// Política do ESP: partida, renovação do watchdog, IINLIM pela fonte e leitura.
class Charger {
 public:
  Charger(i2c::Bus &bus, const Setup &s) : chip_(bus), setup_(s) {}
  void service(uint32_t nowMs);
  // Corrente anunciada no CC (typecSourceMa); vale no próximo passo.
  void setSourceMa(uint16_t ma) { sourceMa_ = ma; }
  uint16_t sourceMa() const { return sourceMa_; }
  // INT do chip: lê no próximo service (no máximo a cada kWakeMinMs).
  void wake() { wake_ = true; }
  // Desliga o pack em kShipDelayMs. Só na bateria (lê o chip agora).
  Ship ship(uint32_t nowMs);
  bool cancelShip();                  // religa o BATFET (toque curto ou comando)
  bool shipPending() const { return shipPending_; }
  uint32_t shipLeftMs(uint32_t nowMs) const;
  ShipCancel takeShipCancel();        // o service desfez o desligamento (uma vez)
  bool present() const { return present_; }
  const Reading &reading() const { return reading_; }
  float percent() const { return pct_; }   // < 0 sem bateria
  uint32_t restores() const { return restores_; }  // reprogramado depois de voltar ao padrão
  // Campos da linha de estado (começam com vírgula), ver docs/analyzer/protocolo.md.
  size_t statusFields(char *out, size_t size) const;

 private:
  uint16_t targetLimit() const;
  Bq25895 chip_;
  Setup setup_;
  Gauge gauge_;
  Reading reading_;
  bool present_ = false, tried_ = false, wake_ = false, shipPending_ = false;
  ShipCancel shipCancel_ = ShipCancel::None;
  uint32_t lastTry_ = 0, lastStep_ = 0, restores_ = 0, faultAt_ = 0, shipAt_ = 0;
  uint16_t sourceMa_ = 0;
  uint8_t faultHeld_ = 0;
  float pct_ = -1;
};

}  // namespace bq
