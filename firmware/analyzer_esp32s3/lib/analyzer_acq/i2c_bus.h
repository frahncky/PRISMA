#pragma once
// Barramento I2C visto pelos drivers portáteis (sensor_link, rtc_ds3231): no ESP, o
// Wire; no PC, os simuladores de tests/analyzer/acq_check.cpp.
#include <stddef.h>
#include <stdint.h>

namespace i2c {

class Bus {
 public:
  virtual ~Bus() = default;
  // Endereço de 7 bits. false = sem ACK ou falha do barramento.
  virtual bool write(uint8_t addr, const uint8_t *data, size_t n) = 0;
  virtual bool read(uint8_t addr, uint8_t *data, size_t n) = 0;
  virtual void waitUs(uint32_t us) = 0;
};

}  // namespace i2c
