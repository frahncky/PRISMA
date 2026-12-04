#pragma once
// Aquisição do PRISMA ANALYZER, portátil (compila no ESP32-S3 e no PC):
//   - combine(): junta os quadros de 24 bits dos dois ADS131M04 numa amostra de 8
//     canais (V1 V2 V3 VPE do ADC de tensão, I1 I2 I3 IN do de corrente) e marca
//     CRC errado, ADC de tensão fora de sincronismo, DRDY perdido e fundo de escala;
//   - toVolts(): contagens → volts no pino do ADC, pelo ganho do PGA de cada canal;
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

struct Raw {
  int32_t code[pq::kCh];  // V1 V2 V3 VPE I1 I2 I3 IN, 24 bits com sinal
  uint8_t flags;          // pq::kFlagAdc, pq::kFlagOverrange
};

struct Counters {
  uint32_t crcI, crcV, notReadyV, overrange;
};

// fv: ADC de tensão (U1, isolado); fi: ADC de corrente (U4). missed: a tarefa
// perdeu pelo menos um DRDY antes deste quadro.
void combine(const ads131m::Frame &fi, const ads131m::Frame &fv, bool missed, Raw &out, Counters &counters);

// gains: ganho do PGA de cada canal (1, 2, 4 ... 128).
void toVolts(const Raw &raw, const uint8_t gains[pq::kCh], float volts[pq::kCh]);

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
