// Executável de teste do firmware do PRISMA ANALYZER (lib/ads131m + lib/analyzer_core),
// compilado no PC por tests/test_analyzer_firmware.py.
//
//   analyzer_check unit
//       confere palavras de comando, registradores e CRC; imprime "ok ...".
//   analyzer_check stream SEGUNDOS [corromper]
//       simula os dois ADS131M04 (quadros SPI de 16 bits com CRC) com tensões e
//       correntes senoidais a 60 Hz, passa tudo pelo driver e pelo núcleo e escreve
//       na saída padrão os bytes que o ESP32 mandaria ao app (quadros v2 + JSON).
//       Em 1,5 s manda INFO; em 2,5 s, RAJADA 0. Com "corromper", estraga o CRC de
//       um quadro do ADC de tensão em 0,5 s.
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

#include "ads131m.h"
#include "analyzer_core.h"

namespace {

int failures = 0;
void expect(bool ok, const char *what) {
  if (!ok) {
    fprintf(stderr, "FALHOU: %s\n", what);
    ++failures;
  }
}

void put(unsigned char value) { fputc(value, stdout); }

// Quadro de resposta como o ADS131M04 manda com palavra de 16 bits.
void adcFrame(uint16_t status, const int16_t data[4], uint8_t out[12]) {
  uint16_t words[5] = {status};
  for (int ch = 0; ch < 4; ++ch) words[1 + ch] = static_cast<uint16_t>(data[ch]);
  ads131m::buildFrame(2, words, 5, 6, out, 12);
  const uint16_t crc = ads131m::crc16(out, 10);
  out[10] = static_cast<uint8_t>(crc >> 8);
  out[11] = static_cast<uint8_t>(crc & 0xFF);
}

void sendCommand(uint8_t id, uint8_t code, const uint8_t *args, uint8_t nArgs) {
  uint8_t frame[32] = {0xA5, 0x5A, 0x10, static_cast<uint8_t>(2 + nArgs), 0, id, code};
  memcpy(frame + 7, args, nArgs);
  const size_t body = 7u + nArgs;
  const uint16_t crc = ads131m::crc16(frame + 2, body - 2);
  frame[body] = static_cast<uint8_t>(crc & 0xFF);
  frame[body + 1] = static_cast<uint8_t>(crc >> 8);
  for (size_t i = 0; i < body + 2; ++i) analyzer::receive(frame[i], put);
}

int unit() {
  using namespace ads131m;
  const uint8_t vector[] = {'1', '2', '3', '4', '5', '6', '7', '8', '9'};
  expect(crc16(vector, 9) == 0x29B1, "CRC-16/CCITT-FALSE de \"123456789\" = 0x29B1");
  expect(wreg(kRegMode, 1) == 0x6100, "WREG MODE = 0x6100");
  expect(wreg(kRegClock, 1) == 0x6180, "WREG CLOCK = 0x6180");
  expect(wreg(kRegGain, 1) == 0x6200, "WREG GAIN = 0x6200");
  expect(wregAck(kRegClock, 1) == 0x4180, "resposta ao WREG CLOCK = 0x4180");
  expect(rreg(kRegId, 1) == 0xA000, "RREG ID = 0xA000");
  expect(rreg(kRegStatus, 2) == 0xA081, "RREG STATUS, 2 registradores = 0xA081");
  expect(clockReg(0x0F, Osr::k1024) == 0x0F0E, "CLOCK padrão de fábrica = 0x0F0E");
  expect(clockReg(0x0F, Osr::k512) == 0x0F0A, "CLOCK 4 canais, OSR 512, HR = 0x0F0A");
  expect(clockReg(0x0F, Osr::k256) == 0x0F06, "CLOCK 4 canais, OSR 256, HR = 0x0F06");
  expect(dataRateMilliHz(Osr::k512, 8192000) == 8000000, "OSR 512 a 8,192 MHz = 8 kSPS");
  expect(dataRateMilliHz(Osr::k256, 8192000) == 16000000, "OSR 256 a 8,192 MHz = 16 kSPS");
  expect(gainCode(1) == 0 && gainCode(128) == 7 && gainCode(3) == -1, "códigos de ganho");
  const unsigned gains[4] = {1, 2, 32, 128};
  expect(gainReg(gains) == 0x7510, "GAIN com 1, 2, 32, 128 = 0x7510");

  // Quadro de 24 bits: o primeiro WREG MODE sai com palavras de 3 bytes.
  const uint16_t cmd[] = {wreg(kRegMode, 1), kMode16};
  uint8_t frame[18];
  expect(buildFrame(3, cmd, 2, 6, frame, sizeof frame) == 18, "quadro de 24 bits tem 18 bytes");
  expect(frame[0] == 0x61 && frame[1] == 0x00 && frame[2] == 0 && frame[3] == 0x00 && frame[4] == 0x10 &&
             frame[5] == 0,
         "palavras de 24 bits alinhadas pelo MSB");
  expect(buildFrame(2, cmd, 2, 6, frame, 11) == 0, "recusa quadro que não cabe");

  // Leitura de 24 bits com sinal e CRC.
  uint8_t in[18] = {0x05, 0x0F, 0x00, 0x7F, 0xFF, 0xFF, 0x80, 0x00, 0x00, 0xFF, 0xFF, 0xFF, 0x00, 0x00, 0x01};
  uint16_t crc = crc16(in, 15);
  in[15] = static_cast<uint8_t>(crc >> 8);
  in[16] = static_cast<uint8_t>(crc & 0xFF);
  Frame f;
  expect(parseFrame(in, 3, f) && f.crcOk, "quadro de 24 bits com CRC certo");
  expect(f.response == 0x050F, "resposta (STATUS)");
  expect(f.data[0] == 8388607 && f.data[1] == -8388608 && f.data[2] == -1 && f.data[3] == 1, "dados de 24 bits com sinal");
  expect(toOffsetBinary16(f.data[0], 3) == 0xFFFF && toOffsetBinary16(f.data[1], 3) == 0x0000 &&
             toOffsetBinary16(0, 2) == 0x8000 && toOffsetBinary16(-1, 2) == 0x7FFF,
         "binário deslocado de 16 bits");
  in[4] ^= 0x01;
  expect(parseFrame(in, 3, f) && !f.crcOk, "CRC errado é detectado");
  if (failures) return 1;
  printf("ok unit\n");
  return 0;
}

int stream(double seconds, bool corrupt) {
#ifdef _WIN32
  _setmode(_fileno(stdout), _O_BINARY);
#endif
  const double fs = 8000.0, f0 = 60.0, pi = 3.14159265358979323846;
  analyzer::Config cfg;
  cfg.fsMilliHz = ads131m::dataRateMilliHz(ads131m::Osr::k512, 8192000);
  cfg.burstSamples = 4096;
  cfg.burstEvery = 1;
  analyzer::begin(cfg);

  const long total = static_cast<long>(seconds * fs);
  char line[256];
  for (long k = 0; k < total; ++k) {
    const double angle = 2 * pi * f0 * k / fs;
    int16_t v[4], i[4];
    for (int p = 0; p < 3; ++p) {
      v[p] = static_cast<int16_t>(lround(10000 * sin(angle - p * 2 * pi / 3)));        // tensões
      i[p] = static_cast<int16_t>(lround(4000 * sin(angle - p * 2 * pi / 3 - 0.5)));   // correntes, φ = 0,5 rad
    }
    v[3] = static_cast<int16_t>(lround(300 * sin(angle)));      // PE–N
    i[3] = static_cast<int16_t>(lround(1000 * sin(3 * angle)));  // neutro com 3ª harmônica

    uint8_t frameI[12], frameV[12];
    adcFrame(0x050F, i, frameI);
    adcFrame(0x050F, v, frameV);
    if (corrupt && k == static_cast<long>(0.5 * fs)) frameV[3] ^= 0x40;

    ads131m::Frame fi, fv;
    ads131m::parseFrame(frameI, 2, fi);
    ads131m::parseFrame(frameV, 2, fv);
    uint8_t flags = 0;
    if (!fi.crcOk) flags |= analyzer::kFlagAdcI;
    if (!fv.crcOk || (fv.response & ads131m::kStatusDrdyMask) != 0x0F) flags |= analyzer::kFlagAdcV;
    uint16_t x[6], extra[2];
    for (int p = 0; p < 3; ++p) {
      x[p] = ads131m::toOffsetBinary16(fv.data[p], 2);
      x[3 + p] = ads131m::toOffsetBinary16(fi.data[p], 2);
    }
    extra[0] = ads131m::toOffsetBinary16(fv.data[3], 2);
    extra[1] = ads131m::toOffsetBinary16(fi.data[3], 2);
    analyzer::sample(x, extra, flags);

    if (k % 800 == 0) analyzer::poll(put);  // o consumidor roda a cada 100 ms
    if (k == static_cast<long>(1.5 * fs)) sendCommand(7, 0x01, nullptr, 0);
    if (k == static_cast<long>(2.5 * fs)) {
      const uint8_t zero = 0;
      sendCommand(8, 0x02, &zero, 1);
    }
    if (k > 0 && k % 8000 == 0) {
      const size_t n = analyzer::statusLine(line, sizeof line, static_cast<uint32_t>(k / 8000));
      fwrite(line, 1, n, stdout);
    }
  }
  analyzer::poll(put);
  fflush(stdout);
  return 0;
}

}  // namespace

int main(int argc, char **argv) {
  if (argc >= 2 && !strcmp(argv[1], "unit")) return unit();
  if (argc >= 3 && !strcmp(argv[1], "stream")) return stream(atof(argv[2]), argc >= 4 && !strcmp(argv[3], "corromper"));
  fprintf(stderr, "uso: analyzer_check unit | stream SEGUNDOS [corromper]\n");
  return 2;
}
