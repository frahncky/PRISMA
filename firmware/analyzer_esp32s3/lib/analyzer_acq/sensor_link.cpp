#include "sensor_link.h"

#include <string.h>

namespace sensor {

namespace {

// DS2484: comandos e bits do registrador de estado.
constexpr uint8_t kDeviceReset = 0xF0, kSetPointer = 0xE1, kWriteConfig = 0xD2, kOwReset = 0xB4,
                  kOwWrite = 0xA5, kOwRead = 0x96;
constexpr uint8_t kRegData = 0xE1;
constexpr uint8_t kBusy = 0x01, kPresence = 0x02, kShort = 0x04, kDeviceWasReset = 0x10;
constexpr uint8_t kApu = 0x01;  // pull-up ativo: o 1-Wire passa pelo TMUX1108 e pelo cabo

// PCA9536: registradores; IO0..IO2 = A0..A2, IO3 = EN.
constexpr uint8_t kPcaOutput = 0x01, kPcaConfig = 0x03, kMuxEn = 0x08;

// 1-Wire: ROM e memória do DS28E07.
constexpr uint8_t kReadRom = 0x33, kSkipRom = 0xCC, kReadMemory = 0xF0, kWriteScratch = 0x0F,
                  kReadScratch = 0xAA, kCopyScratch = 0x55;
constexpr uint8_t kEsFull = 0x07;  // E/S com os 8 bytes escritos, sem PF nem AA

constexpr const char *kNoDs2484 = "DS2484 nao responde";

}  // namespace

const char *stateName(State s) {
  switch (s) {
    case State::Empty: return "empty";
    case State::Short: return "short";
    case State::Foreign: return "foreign";
    case State::Invalid: return "invalid";
    case State::Identified: return "identified";
    case State::BusError: return "bus_error";
  }
  return "?";
}

uint8_t crc8(const uint8_t *data, size_t n) {
  uint8_t crc = 0;
  while (n--) {
    crc ^= *data++;
    for (int k = 0; k < 8; ++k) crc = (uint8_t)((crc >> 1) ^ (0x8C & (0u - (crc & 1u))));
  }
  return crc;
}

uint16_t crc16(const uint8_t *data, size_t n, uint16_t crc) {
  while (n--) {
    crc ^= *data++;
    for (int k = 0; k < 8; ++k) crc = (uint16_t)((crc >> 1) ^ (0xA001 & (0u - (crc & 1u))));
  }
  return crc;
}

// ---------- DS2484 ----------

bool Link::command(const uint8_t *cmd, size_t n) { return bus_.write(kDs2484, cmd, n); }

// Espera o fim da operação 1-Wire (o ponteiro de leitura fica no estado).
bool Link::wait(uint8_t &status) {
  for (int k = 0; k < 100; ++k) {
    if (!bus_.read(kDs2484, &status, 1)) return false;
    if (!(status & kBusy)) return true;
    bus_.waitUs(100);
  }
  return false;
}

bool Link::reset(bool &presence, bool &shorted) {
  uint8_t st;
  if (!command(&kOwReset, 1) || !wait(st)) return false;
  presence = st & kPresence;
  shorted = st & kShort;
  return true;
}

bool Link::writeByte(uint8_t v) {
  const uint8_t cmd[] = {kOwWrite, v};
  uint8_t st;
  return command(cmd, sizeof cmd) && wait(st);
}

bool Link::readByte(uint8_t &v) {
  static const uint8_t pointer[] = {kSetPointer, kRegData};
  uint8_t st;
  return command(&kOwRead, 1) && wait(st) && command(pointer, sizeof pointer) && bus_.read(kDs2484, &v, 1);
}

bool Link::begin() {
  uint8_t st = 0;
  if (!command(&kDeviceReset, 1) || !bus_.read(kDs2484, &st, 1) || !(st & kDeviceWasReset)) return false;
  // Configuração: nibble baixo = bits, nibble alto = o complemento (o DS2484 confere).
  const uint8_t cfg[] = {kWriteConfig, (uint8_t)(kApu | (~kApu & 0x0F) << 4)};
  uint8_t back = 0;
  if (!command(cfg, sizeof cfg) || !bus_.read(kDs2484, &back, 1) || back != kApu) return false;
  const uint8_t off[] = {kPcaOutput, 0x00}, outputs[] = {kPcaConfig, 0xF0};
  return bus_.write(kPca9536, off, sizeof off) && bus_.write(kPca9536, outputs, sizeof outputs);
}

bool Link::select(unsigned port) {
  const uint8_t out[] = {kPcaOutput, (uint8_t)(port | kMuxEn)};  // A2 = 0: só S1..S4
  if (port >= kPorts || !bus_.write(kPca9536, out, sizeof out)) return false;
  bus_.waitUs(10);
  return true;
}

void Link::release() {
  const uint8_t off[] = {kPcaOutput, 0x00};
  bus_.write(kPca9536, off, sizeof off);
}

// ---------- DS28E07 ----------

// Read ROM depois do reset com presença. false = falha do I2C; why = ROM recusada.
bool Link::readRom(uint64_t &rom, const char *&why) {
  uint8_t b[8];
  if (!writeByte(kReadRom)) return false;
  for (uint8_t &v : b)
    if (!readByte(v)) return false;
  rom = 0;
  for (int k = 7; k >= 0; --k) rom = rom << 8 | b[k];
  why = nullptr;
  if (crc8(b, 8) != 0 || b[0] == 0) why = "CRC da ROM nao confere";  // tudo zero passa no CRC
  else if (b[0] != kFamily) why = "nao e DS28E07";
  return true;
}

// Read Memory, já no nível de função de memória (depois do Read ROM ou Skip ROM).
bool Link::readMemory(uint8_t addr, uint8_t *out, size_t n) {
  if (!writeByte(kReadMemory) || !writeByte(addr) || !writeByte(0)) return false;
  for (size_t i = 0; i < n; ++i)
    if (!readByte(out[i])) return false;
  return true;
}

Port Link::probe(unsigned port, const Port &prev) {
  Port p;
  if (!select(port)) {
    p.state = State::BusError;
    p.why = "PCA9536 nao responde";
    return p;
  }
  bool presence = false, shorted = false;
  const char *why = nullptr;
  if (!reset(presence, shorted)) {
    p.state = State::BusError;
    p.why = kNoDs2484;
  } else if (shorted) {
    p.state = State::Short;
  } else if (!presence) {
    p.state = State::Empty;
  } else if (!readRom(p.rom, why)) {
    p = Port{State::BusError, 0, kNoDs2484};
  } else if (why) {
    p.state = State::Foreign;
    p.why = why;
  } else if (prev.state == State::Identified && prev.rom == p.rom) {
    p = prev;  // o mesmo sensor: o registro não muda sem passar por write()
  } else {
    uint8_t raw[kSize];
    if (!readMemory(0, raw, kSize)) {
      p = Port{State::BusError, 0, kNoDs2484};
    } else if ((p.why = parse(raw, p.record)) != nullptr) {
      p.state = State::Invalid;
    } else {
      p.state = State::Identified;
      p.crc = (uint32_t)raw[124] | (uint32_t)raw[125] << 8 | (uint32_t)raw[126] << 16 | (uint32_t)raw[127] << 24;
    }
  }
  release();
  return p;
}

// Uma linha de 8 bytes: escreve no scratchpad, confere, copia para a EEPROM.
const char *Link::writeRow(uint8_t addr, const uint8_t data[8]) {
  bool presence = false, shorted = false;
  uint8_t frame[13];  // comando, TA1, TA2, (E/S), 8 bytes
  uint8_t c[2];

  // Write Scratchpad: o DS28E07 devolve o CRC-16 invertido de comando + endereço + dados.
  if (!reset(presence, shorted)) return kNoDs2484;
  if (!presence) return "sensor saiu durante a gravacao";
  frame[0] = kWriteScratch;
  frame[1] = addr;
  frame[2] = 0;
  memcpy(frame + 3, data, 8);
  if (!writeByte(kSkipRom)) return kNoDs2484;
  for (int i = 0; i < 11; ++i)
    if (!writeByte(frame[i])) return kNoDs2484;
  if (!readByte(c[0]) || !readByte(c[1])) return kNoDs2484;
  if ((uint16_t)~(c[0] | c[1] << 8) != crc16(frame, 11)) return "CRC do scratchpad nao confere";

  // Read Scratchpad: endereço, E/S e dados têm que voltar iguais.
  if (!reset(presence, shorted) || !writeByte(kSkipRom) || !writeByte(kReadScratch)) return kNoDs2484;
  frame[0] = kReadScratch;
  for (int i = 1; i < 12; ++i)
    if (!readByte(frame[i])) return kNoDs2484;
  if (!readByte(c[0]) || !readByte(c[1])) return kNoDs2484;
  if ((uint16_t)~(c[0] | c[1] << 8) != crc16(frame, 12)) return "CRC do scratchpad nao confere";
  if (frame[1] != addr || frame[2] != 0 || frame[3] != kEsFull || memcmp(frame + 4, data, 8) != 0)
    return "scratchpad diferente do enviado";

  // Copy Scratchpad com a autorização (TA1, TA2, E/S); depois de tPROG o DS28E07 manda 1010...
  const uint8_t copy[] = {kSkipRom, kCopyScratch, addr, 0, kEsFull};
  if (!reset(presence, shorted)) return kNoDs2484;
  for (uint8_t v : copy)
    if (!writeByte(v)) return kNoDs2484;
  bus_.waitUs(kProgUs);
  uint8_t done = 0;
  if (!readByte(done)) return kNoDs2484;
  if (done != 0xAA && done != 0x55) return "copia nao confirmada (memoria protegida?)";
  return nullptr;
}

const char *Link::write(unsigned port, uint64_t rom, const uint8_t raw[kSize]) {
  Record check;
  if (const char *why = parse(raw, check)) return why;  // nunca grava um registro que não seria lido
  if (!select(port)) return "PCA9536 nao responde";
  const char *why = nullptr;
  bool presence = false, shorted = false;
  uint64_t found = 0;
  if (!reset(presence, shorted)) {
    why = kNoDs2484;
  } else if (shorted) {
    why = "1-Wire em curto";
  } else if (!presence) {
    why = "sem sensor no conector";
  } else if (!readRom(found, why)) {
    why = kNoDs2484;
  } else if (!why && rom && found != rom) {
    why = "outro sensor no conector";
  }
  for (uint8_t addr = 0; !why && addr < kSize; addr += 8) why = writeRow(addr, raw + addr);
  if (!why) {
    uint8_t back[kSize];
    if (!reset(presence, shorted) || !writeByte(kSkipRom) || !readMemory(0, back, kSize)) why = kNoDs2484;
    else if (memcmp(back, raw, kSize) != 0) why = "releitura diferente do gravado";
  }
  release();
  return why;
}

// ---------- varredura ----------

namespace {
bool same(const Port &a, const Port &b) { return a.state == b.state && a.rom == b.rom && a.crc == b.crc; }
bool gone(State s) { return s == State::Empty || s == State::Short || s == State::BusError; }
}  // namespace

int Scanner::step() {
  const unsigned k = next_;
  next_ = (next_ + 1) % kPorts;
  const Port before = seen_[k];
  seen_[k] = link_.probe(k, before);
  const Port &now = seen_[k];
  if (same(now, ports_[k])) return -1;
  // Saída vale na hora; um sensor novo, só se a leitura anterior já o mostrava.
  if (!gone(now.state) && !same(now, before)) return -1;
  ports_[k] = now;
  return (int)k;
}

void Scanner::invalidate(unsigned port) {
  if (port >= kPorts) return;
  seen_[port] = Port{};
  next_ = port;
}

}  // namespace sensor
