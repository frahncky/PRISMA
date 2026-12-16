#pragma once
// Aquisição do PRISMA ANALYZER, portátil (compila no ESP32-S3 e no PC):
//   - combine(): junta os quadros de 24 bits dos dois ADS131M04 numa amostra de 8
//     canais (V1 V2 V3 VPE do ADC de tensão, I1 I2 I3 IN do de corrente; VPE em curto
//     desde a rev H da placa, sem o borne do PE) e marca
//     CRC errado, ADC de tensão fora de sincronismo, DRDY perdido e fundo de escala;
//   - toVolts(): contagens → volts no pino do ADC, pelo ganho do PGA com que a
//     amostra foi convertida (carimbado nela);
//   - PgaSwitch: troca o ganho do PGA pelo próprio quadro de leitura (WREG GAIN no
//     lugar do NULL), confere a resposta e marca as amostras de assentamento;
//   - DiagAcc: com os ADS131M08 (rev B), soma os canais 4–7 de cada ADC (referência,
//     NTC e dois curtos) em blocos de kDiagBlock amostras, fora do anel principal;
//   - Ring: fila de um produtor (tarefa de aquisição) e um consumidor (tarefa de
//     processamento), sem trava, com a memória vinda de fora (PSRAM no ESP32-S3).
#include <stddef.h>
#include <stdint.h>

#include <atomic>

#include "ads131m.h"
#include "pq_core.h"

namespace acq {

constexpr float kFullScaleV = 1.2f;           // ±1,2 V com ganho 1 (referência interna)
constexpr int32_t kCodeMax = 0x7FFFFF;        // 24 bits com sinal
constexpr int32_t kOverrange = 8220835;       // 98 % do fundo de escala

constexpr uint8_t kPgaSettle = 4;              // amostras marcadas depois de trocar o ganho (sinc3 + 1)

struct Raw {
  int32_t code[pq::kCh];  // V1 V2 V3 VPE I1 I2 I3 IN, 24 bits com sinal
  uint8_t flags;          // pq::kFlagAdc, pq::kFlagOverrange
  uint8_t pga[3];         // código do ganho de cada canal (3 bits cada, ganho = 2^código); ver gainOf
};

struct Counters {
  uint32_t crcI, crcV, notReadyV, overrange, gainErr;
};

// Ganhos dos 8 canais (1, 2, 4 ... 128) num inteiro (bit 24 = válido); 0 se algum não existe.
uint32_t packPga(const uint8_t gains[pq::kCh]);
unsigned gainOf(uint32_t packed, unsigned ch);
unsigned gainOf(const Raw &raw, unsigned ch);
void stampPga(Raw &raw, uint32_t packed);

// fv: ADC de tensão (U1, isolado); fi: ADC de corrente (U4). missed: a tarefa
// perdeu pelo menos um DRDY antes deste quadro.
// ackV: o quadro anterior levou um WREG ao ADC de tensão, então a resposta deste é a
// confirmação dele, não o STATUS (PgaSwitch::awaitingV).
void combine(const ads131m::Frame &fi, const ads131m::Frame &fv, bool missed, Raw &out, Counters &counters,
             bool ackV = false);

// Volts no pino, desfazendo o ganho carimbado na amostra.
void toVolts(const Raw &raw, float volts[pq::kCh]);

// Troca de ganho sem parar a leitura. A cada DRDY:
//   prepare(alvo, txI, txV)  → quadros a mandar (zeros, ou WREG GAIN ao ADC que muda)
//   combine(..., awaitingV()) e finish(fi, fv, raw, counters)
// finish confere a resposta ao WREG do ciclo anterior (gainErr e kFlagAdc se não
// bate), carimba na amostra o ganho com que ela foi convertida e marca kFlagAdc nas
// kPgaSettle amostras seguintes a uma troca, enquanto o sinc3 assenta.
class PgaSwitch {
 public:
  void begin(uint32_t packed);  // ganhos já configurados nos ADCs
  // frameBytes: tamanho dos quadros (18 com palavras de 24 bits).
  void prepare(uint32_t target, uint8_t *txI, uint8_t *txV, size_t frameBytes);
  bool awaitingV() const { return awaitV_; }
  void finish(const ads131m::Frame &fi, const ads131m::Frame &fv, Raw &raw, Counters &counters);
  uint32_t active() const { return active_; }

 private:
  uint32_t active_ = 0, next_ = 0;
  bool sentV_ = false, sentI_ = false, awaitV_ = false, awaitI_ = false;
  uint8_t settle_ = 0;
};

// Bloco de diagnóstico: índice 0–3 = canais 4–7 do ADC de tensão (REF_V, NTC_V,
// curto, curto); 4–7 = os do ADC de corrente. Somas dos códigos de 24 bits (ganho 1).
constexpr unsigned kDiagPerAdc = 4;
constexpr unsigned kDiag = 2 * kDiagPerAdc;
constexpr uint32_t kDiagBlock = 1600;  // 0,1 s a 16 kSPS: a soma dos quadrados cabe em 64 bits
struct DiagBlock {
  uint32_t seq = 0;
  uint32_t n = 0;    // amostras somadas
  uint32_t bad = 0;  // amostras descartadas (marcadas)
  int64_t sum[kDiag] = {};
  uint64_t sum2[kDiag] = {};
};
class DiagAcc {
 public:
  // Uma amostra (os dois quadros de 10 palavras e as marcas da amostra). true quando
  // um bloco fechou (em out). Quadros de 4 canais (rev A) são ignorados.
  bool add(const ads131m::Frame &fv, const ads131m::Frame &fi, uint8_t flags, DiagBlock &out);

 private:
  DiagBlock cur_;
  uint32_t seq_ = 0;
};

template <typename T>
class Ring {
 public:
  // capacity tem de ser potência de 2.
  bool begin(T *storage, uint32_t capacity) {
    if (!storage || capacity < 2 || (capacity & (capacity - 1))) return false;
    buf_ = storage;
    mask_ = capacity - 1;
    head_.store(0, std::memory_order_relaxed);
    tail_.store(0, std::memory_order_relaxed);
    highWater_ = 0;
    return true;
  }
  // PRODUTOR. false se cheia (a amostra é perdida; quem chama conta).
  bool push(const T &value) {
    const uint32_t h = head_.load(std::memory_order_relaxed);
    const uint32_t used = h - tail_.load(std::memory_order_acquire);
    if (used > mask_) return false;
    buf_[h & mask_] = value;
    head_.store(h + 1, std::memory_order_release);
    if (used + 1 > highWater_) highWater_ = used + 1;
    return true;
  }
  // CONSUMIDOR.
  bool pop(T &value) {
    const uint32_t t = tail_.load(std::memory_order_relaxed);
    if (t == head_.load(std::memory_order_acquire)) return false;
    value = buf_[t & mask_];
    tail_.store(t + 1, std::memory_order_release);
    return true;
  }
  uint32_t capacity() const { return mask_ + 1; }
  uint32_t highWater() const { return highWater_; }  // maior ocupação vista (escrita pelo produtor)

 private:
  T *buf_ = nullptr;
  uint32_t mask_ = 0;
  std::atomic<uint32_t> head_{0}, tail_{0};
  volatile uint32_t highWater_ = 0;
};

}  // namespace acq
