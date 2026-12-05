#pragma once
// Leitura e gravação da identificação dos sensores de corrente (placa 02 rev B).
//
//   ESP32-S3 ──I2C──┬── DS2484 (0x18, mestre 1-Wire) ── OW_IO ── TMUX1108 D
//                   └── PCA9536 (0x41): IO0..IO2 = A0..A2, IO3 = EN do TMUX1108
//   TMUX1108 S1..S4 ── pino 3 do conector M8 de I1, I2, I3, IN ── DS28E07 no plugue
//
// Um sensor por conector: a ROM vem do Read ROM (0x33) e cada acesso à memória usa o
// Skip ROM (0xCC). O registro (128 bytes, sensor_id.h) ocupa a memória toda do DS28E07.
//
// Sem dependência do Arduino: a placa entrega um I2c (no ESP, o Wire; no PC, o
// simulador de tests/analyzer/acq_check.cpp). Valores do datasheet marcados [conferir].
#include <stddef.h>
#include <stdint.h>

#include "sensor_id.h"

namespace sensor {

class I2c {
 public:
  virtual ~I2c() = default;
  // Endereço de 7 bits. false = sem ACK ou falha do barramento.
  virtual bool write(uint8_t addr, const uint8_t *data, size_t n) = 0;
  virtual bool read(uint8_t addr, uint8_t *data, size_t n) = 0;
  virtual void waitUs(uint32_t us) = 0;
};

constexpr unsigned kPorts = 4;          // I1, I2, I3, IN (canais 4..7 do núcleo)
constexpr uint8_t kDs2484 = 0x18;
constexpr uint8_t kPca9536 = 0x41;
constexpr uint8_t kFamily = 0x2D;       // DS28E07 (a mesma família do DS2431) [conferir]
constexpr uint32_t kProgUs = 12000;     // tPROG do DS28E07 ≤ 10 ms, com folga [conferir]

enum class State : uint8_t {
  Empty,       // sem pulso de presença: nada ligado, ou sensor sem EEPROM
  Short,       // 1-Wire em curto (pino ID no GND, plugue úmido ou danificado)
  Foreign,     // algo responde, mas a ROM não confere ou não é um DS28E07
  Invalid,     // DS28E07 com registro que não serve (why diz por quê)
  Identified,  // registro válido
  BusError     // o DS2484 ou o PCA9536 não respondem
};
const char *stateName(State s);

struct Port {
  State state = State::Empty;
  uint64_t rom = 0;     // ROM de 64 bits (família no byte baixo, CRC no alto); 0 sem sensor
  const char *why = nullptr;  // Invalid/Foreign/BusError: motivo (ASCII curto)
  uint32_t crc = 0;     // CRC-32 do registro (bytes 124..127): muda quando é regravado
  Record record{};      // só com Identified
};

class Link {
 public:
  explicit Link(I2c &bus) : bus_(bus) {}
  // Reinicia o DS2484 (pull-up ativo) e põe o PCA9536 com o multiplexador desligado.
  bool begin();
  // Lê o conector (0..3). Se a ROM for a mesma de prev e prev tiver o registro lido,
  // não lê a memória de novo (~10 ms em vez de ~100 ms).
  Port probe(unsigned port, const Port &prev);
  // Grava o registro na EEPROM do sensor do conector, de 8 em 8 bytes, e confere
  // lendo de volta. rom: a ROM esperada (0 = qualquer). nullptr = ok; senão o motivo.
  const char *write(unsigned port, uint64_t rom, const uint8_t raw[kSize]);

 private:
  bool select(unsigned port);
  void release();
  bool command(const uint8_t *cmd, size_t n);
  bool wait(uint8_t &status);
  bool reset(bool &presence, bool &shorted);
  bool writeByte(uint8_t v);
  bool readByte(uint8_t &v);
  bool readRom(uint64_t &rom, const char *&why);
  bool readMemory(uint8_t addr, uint8_t *out, size_t n);
  const char *writeRow(uint8_t addr, const uint8_t data[8]);
  I2c &bus_;
};

// Varredura periódica: um conector por chamada de step() (a cada 500 ms, cada conector
// é lido a cada 2 s). Um sensor novo só vale depois de aparecer em duas leituras
// seguidas (contato intermitente do plugue); a saída vale na hora.
class Scanner {
 public:
  explicit Scanner(Link &link) : link_(link) {}
  // Conector que mudou nesta chamada (0..3), ou -1.
  int step();
  // Lê de novo um conector já na próxima chamada (depois de gravar o registro).
  void invalidate(unsigned port);
  const Port &port(unsigned k) const { return ports_[k]; }

 private:
  Link &link_;
  Port ports_[kPorts];
  Port seen_[kPorts];  // última leitura, ainda não confirmada
  unsigned next_ = 0;
};

uint8_t crc8(const uint8_t *data, size_t n);              // CRC da ROM do 1-Wire
uint16_t crc16(const uint8_t *data, size_t n, uint16_t crc = 0);  // CRC-16 do 1-Wire (não invertido)

}  // namespace sensor
