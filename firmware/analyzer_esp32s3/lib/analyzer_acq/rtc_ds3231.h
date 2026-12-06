#pragma once
// RTC com bateria da placa 01 (rev B): DS3231SN no I2C do J5 (0x68), cristal
// compensado em temperatura (±2 ppm de 0 a 40 °C [conferir]) e CR2032 no VBAT.
//
// O DS3231 não tem fração de segundo, mas escrever o registrador de segundos zera a
// contagem: gravando na virada do segundo e lendo na virada (TickCatcher, que vê o
// registro de segundos mudar), a hora passa com erro de ~1 ms. A hora fica em UTC.
// Sem Arduino: testado no PC contra um DS3231 simulado (acq_check rtc).
#include <stdint.h>

#include "i2c_bus.h"

namespace rtc {

constexpr uint8_t kDs3231 = 0x68;
constexpr uint32_t kTickTimeoutMs = 1500;  // sem virada nesse tempo: oscilador parado

struct Fields {
  int year, month, day, hour, minute, second;
};
int64_t toUnix(const Fields &f);   // UTC, s desde 1970
Fields fromUnix(int64_t unixS);

class Ds3231 {
 public:
  explicit Ds3231(i2c::Bus &bus) : bus_(bus) {}
  // Confere se responde e configura: sem alarmes, sem onda quadrada, 32 kHz desligado.
  // Não mexe na marca de oscilador parado (OSF): ela diz se a hora vale.
  bool begin();
  // Hora atual (segundos inteiros). valid = false se o oscilador parou (bateria ausente
  // ou fraca, OSF) ou os registradores não fazem sentido.
  bool read(int64_t &unixS, bool &valid);
  // Só o registrador de segundos (BCD), para pegar a virada.
  bool seconds(uint8_t &reg);
  // Grava a hora (chamar na virada do segundo: a contagem recomeça) e limpa OSF.
  bool write(int64_t unixS);
  // Temperatura do sensor interno (°C, passo de 0,25).
  bool temperature(float &celsius);

 private:
  bool readRegs(uint8_t first, uint8_t *out, uint8_t n);
  bool writeReg(uint8_t reg, uint8_t value);
  i2c::Bus &bus_;
};

// Pega a virada do segundo lendo o registrador de segundos a cada passada do laço.
class TickCatcher {
 public:
  void start(uint32_t nowMs);
  bool active() const { return active_; }
  // Um registro de segundos lido em nowMs. true na virada: a hora do RTC é
  // segundos inteiros exatamente em tickMs() (com o erro do intervalo entre leituras).
  bool feed(uint32_t nowMs, uint8_t secondsReg);
  bool timedOut(uint32_t nowMs) const { return active_ && nowMs - startMs_ > kTickTimeoutMs; }
  uint32_t tickMs() const { return tickMs_; }
  void stop() { active_ = false; }

 private:
  bool active_ = false, have_ = false;
  uint8_t last_ = 0;
  uint32_t startMs_ = 0, tickMs_ = 0;
};

}  // namespace rtc
