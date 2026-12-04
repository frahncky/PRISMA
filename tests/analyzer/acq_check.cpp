// Cadeia de aquisição do PRISMA ANALYZER no PC (lib/ads131m + lib/analyzer_acq +
// lib/pq_core), compilada por tests/test_analyzer_firmware.py.
//
//   acq_check unit
//       comandos, registradores e CRC do ADS131M04; combine, toVolts e a fila.
//   acq_check chain chave=valor...
//       simula os dois ADS131M04 (quadros SPI de 24 bits com CRC) com tensões e
//       correntes senoidais, passa pelo mesmo caminho do firmware (parseFrame →
//       combine → Ring → toVolts → pq::Engine → pq_json) e imprime as linhas JSON.
//       sec (1.5)  vrms (127)  irms (50)  phi (30)  pga_i (1)  corrupt (s, estraga o
//       CRC do ADC de tensão nesse instante)  vpeak_fs (amplitude extra em V1, em
//       fração do fundo de escala, para testar a saturação)  wave (0; N = pq_wave a
//       cada N janelas)  epoch (−1; ms UTC da amostra 0: as linhas levam "utc")
//       switch_at (−1, s) switch_pga (1): nesse instante pede o ganho switch_pga nas
//       correntes; o ADC simulado obedece, suja 3 conversões e confirma (bad_ack=1: não confirma)
//   acq_check cmd LINHA...
//       passa cada linha por pqjson::parseCommand e imprime "ok cmd every".
//   acq_check sensor HEX [fnom board_gain irms]
//       decodifica o registro do sensor (256 dígitos hex), imprime o que o firmware
//       entendeu (JSON), a escala do canal e a correção na corrente irms, e o
//       registro recodificado pelo firmware ("raw").
//   acq_check cal LINHA...
//       aplica cada comando à calibração como o firmware (set, save, defaults,
//       config) e imprime as linhas pq_ack e pq_config; save fecha o CRC e confere.
#include <math.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include <map>
#include <string>

#include "ads131m.h"
#include "analyzer_acq.h"
#include "analyzer_cal.h"
#include "pq_core.h"
#include "pq_json.h"
#include "sensor_id.h"

namespace {

int failures = 0;
void expect(bool ok, const char *what) {
  if (!ok) {
    fprintf(stderr, "FALHOU: %s\n", what);
    ++failures;
  }
}

// Quadro de resposta de 24 bits como o ADS131M04 manda: STATUS, 4 canais, CRC.
void adcFrame(uint16_t status, const int32_t data[4], uint8_t out[18]) {
  memset(out, 0, 18);
  out[0] = static_cast<uint8_t>(status >> 8);
  out[1] = static_cast<uint8_t>(status & 0xFF);
  for (int ch = 0; ch < 4; ++ch) {
    const uint32_t v = static_cast<uint32_t>(data[ch]) & 0xFFFFFFu;
    uint8_t *p = out + 3 * (1 + ch);
    p[0] = static_cast<uint8_t>(v >> 16);
    p[1] = static_cast<uint8_t>(v >> 8);
    p[2] = static_cast<uint8_t>(v);
  }
  const uint16_t crc = ads131m::crc16(out, 15);
  out[15] = static_cast<uint8_t>(crc >> 8);
  out[16] = static_cast<uint8_t>(crc & 0xFF);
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
  expect(kMode24 == 0x0110, "MODE: 24 bits, timeout, CRC CCITT");
  expect(clockReg(0x0F, Osr::k1024) == 0x0F0E, "CLOCK padrão de fábrica = 0x0F0E");
  expect(clockReg(0x0F, Osr::k256) == 0x0F06, "CLOCK 4 canais, OSR 256, HR = 0x0F06");
  expect(dataRateMilliHz(Osr::k256, 8192000) == 16000000, "OSR 256 a 8,192 MHz = 16 kSPS");
  expect(gainCode(1) == 0 && gainCode(128) == 7 && gainCode(3) == -1, "códigos de ganho");
  const unsigned gains[4] = {1, 2, 32, 128};
  expect(gainReg(gains) == 0x7510, "GAIN com 1, 2, 32, 128 = 0x7510");

  const uint16_t cmd[] = {wreg(kRegMode, 1), kMode24};
  uint8_t frame[18];
  expect(buildFrame(3, cmd, 2, 6, frame, sizeof frame) == 18, "quadro de 24 bits tem 18 bytes");
  expect(frame[0] == 0x61 && frame[1] == 0x00 && frame[2] == 0 && frame[3] == 0x01 && frame[4] == 0x10 &&
             frame[5] == 0,
         "palavras de 24 bits alinhadas pelo MSB");

  const int32_t data[4] = {8388607, -8388608, -1, 1};
  uint8_t in[18];
  adcFrame(0x050F, data, in);
  Frame f;
  expect(parseFrame(in, 3, f) && f.crcOk, "quadro de 24 bits com CRC certo");
  expect(f.response == 0x050F, "resposta (STATUS)");
  expect(f.data[0] == 8388607 && f.data[1] == -8388608 && f.data[2] == -1 && f.data[3] == 1,
         "dados de 24 bits com sinal");
  in[4] ^= 0x01;
  expect(parseFrame(in, 3, f) && !f.crcOk, "CRC errado é detectado");

  // combine: ordem dos canais e marcas.
  const int32_t dv[4] = {100, 200, 300, 400}, di[4] = {-1, -2, -3, -4};
  uint8_t fvb[18], fib[18];
  adcFrame(0x050F, dv, fvb);
  adcFrame(0x050F, di, fib);
  Frame fv, fi;
  parseFrame(fvb, 3, fv);
  parseFrame(fib, 3, fi);
  acq::Raw raw;
  acq::Counters cnt{};
  acq::combine(fi, fv, false, raw, cnt);
  expect(raw.code[0] == 100 && raw.code[3] == 400 && raw.code[4] == -1 && raw.code[7] == -4 && raw.flags == 0,
         "V1..VPE do ADC de tensão, I1..IN do de corrente");
  adcFrame(0x0507, dv, fvb);  // DRDY3 = 0: o ADC de tensão não tinha dado novo
  parseFrame(fvb, 3, fv);
  acq::combine(fi, fv, false, raw, cnt);
  expect(raw.flags == pq::kFlagAdc && cnt.notReadyV == 1, "ADC de tensão fora de sincronismo é marcado");
  const int32_t big[4] = {acq::kOverrange, 0, 0, 0};
  adcFrame(0x050F, big, fvb);
  parseFrame(fvb, 3, fv);
  acq::combine(fi, fv, true, raw, cnt);
  expect(raw.flags == (pq::kFlagAdc | pq::kFlagOverrange) && cnt.overrange == 1, "fundo de escala e DRDY perdido");

  // toVolts: 2^23 contagens = 1,2 V / ganho.
  raw.code[0] = 4194304;
  raw.code[4] = -4194304;
  const uint8_t g[8] = {1, 1, 1, 1, 4, 4, 4, 4};
  float volts[8];
  acq::stampPga(raw, acq::packPga(g));
  acq::toVolts(raw, volts);
  expect(fabsf(volts[0] - 0.6f) < 1e-6f && fabsf(volts[4] + 0.15f) < 1e-6f, "contagens para volts com o PGA");
  const uint8_t mixed[8] = {1, 2, 4, 8, 16, 32, 64, 128}, wrong[8] = {1, 1, 1, 1, 3, 1, 1, 1};
  bool same = acq::packPga(mixed) != 0 && acq::packPga(wrong) == 0;
  for (unsigned c = 0; c < 8; ++c) same = same && acq::gainOf(acq::packPga(mixed), c) == mixed[c];
  expect(same, "ganhos empacotados por canal");

  // PgaSwitch: o WREG vai no quadro de leitura do ADC que muda, a resposta é conferida
  // e as amostras de assentamento saem marcadas.
  acq::PgaSwitch sw;
  sw.begin(acq::packPga(g));
  uint8_t ti[18], tv[18];
  const uint8_t g8[8] = {1, 1, 1, 1, 8, 8, 8, 8};
  sw.prepare(acq::packPga(g8), ti, tv, 18);
  const unsigned g8i[4] = {8, 8, 8, 8};
  const uint16_t wGain = wreg(kRegGain, 1), gGain = gainReg(g8i);
  expect(ti[0] == (wGain >> 8) && ti[1] == (wGain & 0xFF) && ti[3] == (gGain >> 8) && ti[4] == (gGain & 0xFF) &&
             tv[0] == 0 && tv[1] == 0,
         "WREG GAIN só no quadro do ADC de corrente");
  adcFrame(0x050F, dv, fvb);
  adcFrame(0x050F, di, fib);
  parseFrame(fvb, 3, fv);
  parseFrame(fib, 3, fi);
  acq::Counters c2{};
  acq::combine(fi, fv, false, raw, c2, sw.awaitingV());
  sw.finish(fi, fv, raw, c2);
  expect(raw.flags == 0 && acq::gainOf(raw, 4) == 4, "a amostra do quadro do WREG ainda é do ganho antigo");
  unsigned marked = 0;
  for (int k = 0; k < 6; ++k) {
    sw.prepare(acq::packPga(g8), ti, tv, 18);
    adcFrame(k == 0 ? wregAck(kRegGain, 1) : 0x050F, di, fib);
    parseFrame(fib, 3, fi);
    acq::combine(fi, fv, false, raw, c2, sw.awaitingV());
    sw.finish(fi, fv, raw, c2);
    marked += (raw.flags & pq::kFlagAdc) ? 1 : 0;
    expect(acq::gainOf(raw, 4) == 8 && ti[0] == 0, "depois do WREG: ganho novo, quadros NULL");
  }
  expect(marked == acq::kPgaSettle && c2.gainErr == 0, "só as amostras de assentamento são marcadas");
  sw.prepare(acq::packPga(g), ti, tv, 18);
  combine(fi, fv, false, raw, c2, sw.awaitingV());
  sw.finish(fi, fv, raw, c2);
  sw.prepare(acq::packPga(g), ti, tv, 18);
  adcFrame(0x050F, di, fib);  // o ADC respondeu STATUS em vez de confirmar o WREG
  parseFrame(fib, 3, fi);
  acq::combine(fi, fv, false, raw, c2, sw.awaitingV());
  sw.finish(fi, fv, raw, c2);
  expect(c2.gainErr == 1 && (raw.flags & pq::kFlagAdc), "WREG sem confirmação é contado e marcado");
  const uint8_t gv[8] = {2, 2, 2, 2, 4, 4, 4, 4};
  sw.begin(acq::packPga(g));
  sw.prepare(acq::packPga(gv), ti, tv, 18);
  expect(tv[0] == (wGain >> 8) && ti[0] == 0, "WREG GAIN só no quadro do ADC de tensão");
  sw.finish(fi, fv, raw, c2);
  sw.prepare(acq::packPga(gv), ti, tv, 18);
  adcFrame(wregAck(kRegGain, 1), dv, fvb);  // confirmação no lugar do STATUS: não é falta de DRDY
  parseFrame(fvb, 3, fv);
  acq::Counters c3{};
  acq::combine(fi, fv, false, raw, c3, sw.awaitingV());
  expect(c3.notReadyV == 0, "a confirmação do WREG não conta como ADC de tensão fora de sincronismo");

  // Fila: potência de 2, cheia, ordem e ocupação máxima.
  static int storage[8];
  acq::Ring<int> ring;
  expect(!ring.begin(storage, 6), "capacidade que não é potência de 2 é recusada");
  expect(ring.begin(storage, 8), "fila de 8");
  bool ok = true;
  for (int i = 0; i < 8; ++i) ok = ok && ring.push(i);
  expect(ok && !ring.push(99) && ring.highWater() == 8, "fila cheia recusa e registra a ocupação");
  int v = -1;
  ok = true;
  for (int i = 0; i < 8; ++i) ok = ok && ring.pop(v) && v == i;
  expect(ok && !ring.pop(v), "fila devolve na ordem e esvazia");
  for (int round = 0; round < 100; ++round) ok = ok && ring.push(round) && ring.pop(v) && v == round;
  expect(ok, "índices dão a volta");

  // Calibração guardada: CRC-32 padrão, selo, corrupção e limites.
  expect(cal::crc32("123456789", 9) == 0xCBF43926u, "CRC-32 de 123456789 = CBF43926");
  cal::Settings s = cal::defaults(60, 127, 4, 943.857f, 148.148f, 0);
  expect(cal::check(s) == nullptr && !cal::intact(s), "nominal é válido, mas sem selo");
  cal::seal(s);
  expect(cal::intact(s), "selado confere");
  cal::Settings bad = s;
  bad.ch[4].scale *= 1.0001f;
  expect(!cal::intact(bad), "um valor mudado na flash é recusado");
  bad = s;
  bad.version = cal::kVersion + 1;
  bad.crc = cal::crc32(&bad, offsetof(cal::Settings, crc));
  expect(!cal::intact(bad), "outra versão é recusada");
  bad = s;
  bad.ch[0].scale = -1;
  cal::seal(bad);
  expect(!cal::intact(bad) && cal::check(bad), "escala negativa é recusada mesmo com CRC certo");
  bad = s;
  bad.fNominal = 55;
  expect(cal::check(bad) != nullptr, "só 50 ou 60 Hz");
  pq::Config cfg;
  cal::apply(s, cfg);
  expect(cfg.cal[4].scale == 148.148f && cfg.fNominal == 60 && cfg.wiring == pq::Wiring::ThreePhase4W,
         "apply copia para o núcleo");

  if (failures) return 1;
  printf("ok unit\n");
  return 0;
}

class Print : public pq::Listener {
 public:
  Print(float fs, int waveEvery, double epochMs) : fs_(fs), waveEvery_(waveEvery), epochMs_(epochMs) {}
  void onSamples(const pq::Window &w, const float *rows, uint32_t n) override {
    if (waveEvery_ > 0 && w.seq % (uint32_t)waveEvery_ == 0) put(pqjson::wave(w, rows, n, fs_, line_, sizeof line_));
  }
  void onWindow(const pq::Window &w) override { put(pqjson::window(w, fs_, line_, sizeof line_, utc(w.start))); }
  void onAggregate(const pq::Aggregate &a) override {
    put(pqjson::aggregate(a, line_, sizeof line_, utc(a.start)));
  }
  void onEvent(const pq::Event &e) override { put(pqjson::event(e, fs_, line_, sizeof line_, utc(e.start))); }
  void onFrequency(const pq::Frequency &f) override {
    put(pqjson::frequency(f, line_, sizeof line_, utc(f.start)));
  }

 private:
  void put(size_t n) {
    if (!n) {
      fprintf(stderr, "linha JSON nao coube\n");
      exit(2);
    }
    fwrite(line_, 1, n, stdout);
  }
  double utc(uint64_t sample) const { return epochMs_ < 0 ? -1 : epochMs_ + sample * 1000.0 / fs_; }
  float fs_;
  int waveEvery_;
  double epochMs_;
  char line_[pqjson::kMaxLine];
};

int chain(int argc, char **argv) {
  std::map<std::string, double> arg = {{"sec", 1.5}, {"vrms", 127}, {"irms", 50},     {"phi", 30},
                                       {"pga_i", 1}, {"corrupt", -1}, {"vpeak_fs", 0}, {"wave", 0},
                                       {"epoch", -1}, {"switch_at", -1}, {"switch_pga", 1}, {"bad_ack", 0}};
  for (int i = 2; i < argc; ++i) {
    const char *eq = strchr(argv[i], '=');
    if (eq) arg[std::string((const char *)argv[i], eq)] = atof(eq + 1);
  }
  const double pi = 3.14159265358979323846, fs = 16000, f0 = 60;
  const double vScale = 943.857, iScale = 148.148, lsb = 1.2 / 8388608.0;
  const unsigned pgaI = static_cast<unsigned>(arg["pga_i"]);
  pq::Config cfg;
  cfg.fs = static_cast<float>(fs);
  cfg.osr = 0;  // o simulador não aplica o sinc3 nem o RC: o teste é da cadeia, não do filtro
  cfg.rcFc = 0;
  for (unsigned c = 0; c < pq::kCh; ++c) cfg.cal[c].scale = static_cast<float>(c < pq::I1 ? vScale : iScale);
  static float window[pq::kMaxWindow * pq::kCh];
  static pq::Engine engine;
  if (arg["epoch"] >= 0) cfg.epochMsAtSample0 = static_cast<int64_t>(arg["epoch"]);
  Print print(static_cast<float>(fs), static_cast<int>(arg["wave"]), arg["epoch"]);
  {
    char line[512];
    const pqjson::Info info{"teste", static_cast<float>(fs), 60, 127, pq::Wiring::ThreePhase4W, 1, (uint8_t)pgaI};
    fwrite(line, 1, pqjson::info(info, line, sizeof line), stdout);
  }
  if (!engine.begin(cfg, window, pq::kMaxWindow, &print)) return 1;
  static acq::Raw ringMem[64];
  acq::Ring<acq::Raw> ring;
  ring.begin(ringMem, 64);
  const uint8_t gains[8] = {1, 1, 1, 1, (uint8_t)pgaI, (uint8_t)pgaI, (uint8_t)pgaI, (uint8_t)pgaI};
  const uint8_t sp = static_cast<uint8_t>(arg["switch_pga"]);
  const uint8_t switched[8] = {1, 1, 1, 1, sp, sp, sp, sp};
  const long switchAt = lround(arg["switch_at"] * fs);
  acq::Counters cnt{};
  acq::PgaSwitch sw;
  sw.begin(acq::packPga(gains));
  // ADC de corrente simulado: obedece ao WREG GAIN no fim do quadro; as 3 conversões
  // seguintes misturam os dois ganhos (sinc3), e o quadro seguinte confirma o WREG.
  double adcGain = pgaI, oldGain = pgaI;
  int mixing = 0;
  uint16_t nextResponseI = 0x050F;
  uint8_t ti[18], tv[18];

  const long total = lround(arg["sec"] * fs), corruptAt = lround(arg["corrupt"] * fs);
  const double phi = arg["phi"] * pi / 180;
  for (long k = 0; k < total; ++k) {
    const double a = 2 * pi * f0 * k / fs;
    int32_t v[4], i[4];
    for (int p = 0; p < 3; ++p) {
      const double sh = -2 * pi / 3 * p;
      double vv = sqrt(2.0) * arg["vrms"] * cos(a + sh) / vScale;
      if (p == 0) vv += arg["vpeak_fs"] * 1.2 * cos(a);
      v[p] = static_cast<int32_t>(lround(vv / lsb));
      const double gNow = mixing ? (oldGain + adcGain) / 2 : adcGain;  // amostra suja no assentamento
      i[p] = static_cast<int32_t>(lround(sqrt(2.0) * arg["irms"] * cos(a + sh - phi) / iScale * gNow / lsb));
      for (int32_t *x : {&v[p], &i[p]}) {  // o ADC satura no fundo de escala
        if (*x > acq::kCodeMax) *x = acq::kCodeMax;
        if (*x < -acq::kCodeMax - 1) *x = -acq::kCodeMax - 1;
      }
    }
    v[3] = static_cast<int32_t>(lround(2.0 / vScale * cos(a) / lsb));  // PE–N: 2 V de pico
    i[3] = static_cast<int32_t>(lround(5.0 / iScale * (mixing ? (oldGain + adcGain) / 2 : adcGain) * cos(3 * a) /
                                       lsb));  // IN: 5 A de pico, 3ª
    if (mixing) --mixing;
    sw.prepare(k >= switchAt && switchAt >= 0 ? acq::packPga(switched) : acq::packPga(gains), ti, tv, 18);
    uint8_t fvb[18], fib[18];
    adcFrame(0x050F, v, fvb);
    adcFrame(nextResponseI, i, fib);
    nextResponseI = 0x050F;
    if (ti[0] == 0x62) {  // WREG GAIN: vale a partir da próxima conversão
      const uint16_t reg = static_cast<uint16_t>((ti[3] << 8) | ti[4]);
      oldGain = adcGain;
      adcGain = 1u << (reg & 7u);
      mixing = 3;
      nextResponseI = arg["bad_ack"] ? 0x050F : ads131m::wregAck(ads131m::kRegGain, 1);
    }
    if (k == corruptAt) fvb[5] ^= 0x40;
    ads131m::Frame fv, fi;
    ads131m::parseFrame(fvb, 3, fv);
    ads131m::parseFrame(fib, 3, fi);
    acq::Raw raw;
    acq::combine(fi, fv, false, raw, cnt, sw.awaitingV());
    sw.finish(fi, fv, raw, cnt);
    ring.push(raw);
    acq::Raw out;
    while (ring.pop(out)) {
      float volts[pq::kCh];
      acq::toVolts(out, volts);
      engine.push(volts, out.flags);
    }
  }
  printf("{\"type\":\"counters\",\"crc_v\":%u,\"crc_i\":%u,\"overrange\":%u,\"gain_err\":%u}\n", cnt.crcV, cnt.crcI,
         cnt.overrange, cnt.gainErr);
  return 0;
}

}  // namespace

// Uma linha de comando por argumento: imprime o que parseCommand entendeu.
int cmd(int argc, char **argv) {
  for (int i = 2; i < argc; ++i) {
    pqjson::Command c;
    const bool ok = pqjson::parseCommand(argv[i], c);
    printf("%d %d %ld%c", ok ? 1 : 0, (int)c.cmd, (long)c.every, 10);
  }
  return 0;
}

// Comandos de calibração como o firmware os trata (sem a flash).
int calibration(int argc, char **argv) {
  cal::Settings s = cal::defaults(60, 127, 4, 943.857f, 148.148f, 0);
  bool saved = false;
  static char line[2048];
  for (int i = 2; i < argc; ++i) {
    pqjson::Command c;
    if (!pqjson::parseCommand(argv[i], c)) {
      fwrite(line, 1, pqjson::ack("", "comando invalido", line, sizeof line), stdout);
      continue;
    }
    const char *error = nullptr;
    if (c.cmd == pqjson::Cmd::Set) {
      error = pqjson::applySet(c, s);
      if (!error) saved = false;
    } else if (c.cmd == pqjson::Cmd::Defaults) {
      s = cal::defaults(60, 127, 4, 943.857f, 148.148f, 0);
      saved = false;
    } else if (c.cmd == pqjson::Cmd::Save) {
      if (c.id[0]) cal::setId(s, c.id);
      s.whenMs = 1733300000000LL;
      cal::seal(s);
      saved = cal::intact(s);
      if (!saved) error = "selo nao confere";
    }
    if (c.cmd != pqjson::Cmd::Config)
      fwrite(line, 1, pqjson::ack(pqjson::cmdName(c.cmd), error, line, sizeof line), stdout);
    fwrite(line, 1, pqjson::config(s, saved, line, sizeof line), stdout);
  }
  return 0;
}

int sensorRecord(int argc, char **argv) {
  uint8_t raw[sensor::kSize] = {0};
  const char *hex = argc > 2 ? argv[2] : "";
  if (strlen(hex) != 2 * sensor::kSize) {
    printf("{\"error\":\"tamanho\"}\n");
    return 0;
  }
  for (size_t i = 0; i < sensor::kSize; ++i) {
    unsigned v;
    sscanf(hex + 2 * i, "%2x", &v);
    raw[i] = (uint8_t)v;
  }
  sensor::Record r;
  if (const char *why = sensor::parse(raw, r)) {
    printf("{\"error\":\"%s\"}\n", why);
    return 0;
  }
  const float fnom = argc > 3 ? (float)atof(argv[3]) : 60, board = argc > 4 ? (float)atof(argv[4]) : 1;
  const float irms = argc > 5 ? (float)atof(argv[5]) : 0;
  const sensor::Channel c = sensor::channel(r, fnom, board);
  printf("{\"type\":%u,\"pga\":%u,\"f_ref\":%u,\"ratio\":%.9g,\"delay_us\":%.9g,\"i_nom\":%.9g,\"i_max\":%.9g,"
         "\"class\":%.9g,\"model\":\"%s\",\"cal_utc\":%u,\"cert\":\"%s\",\"points\":[",
         (unsigned)r.type, r.pga, r.fRef, r.ratio, r.delayUs, r.iNom, r.iMax, r.classPct, r.model, (unsigned)r.calUtc,
         r.cert);
  for (unsigned k = 0; k < r.nPoints; ++k)
    printf("%s[%.9g,%.9g,%.9g]", k ? "," : "", r.points[k].pctIn, r.points[k].ratioErr, r.points[k].delayUs);
  printf("],\"scale\":%.9g,\"ch_delay\":%.9g,\"ch_pga\":%u,\"rogowski\":%d,\"corr\":%.9g,\"raw\":\"", c.scale,
         c.delayUs, c.pga, c.rogowski ? 1 : 0, sensor::ratioCorrection(r, irms));
  uint8_t back[sensor::kSize];
  if (sensor::encode(r, back))
    for (size_t i = 0; i < sensor::kSize; ++i) printf("%02x", back[i]);
  printf("\"}\n");
  return 0;
}

int main(int argc, char **argv) {
  if (argc >= 2 && strcmp(argv[1], "sensor") == 0) return sensorRecord(argc, argv);
  if (argc >= 2 && strcmp(argv[1], "cal") == 0) return calibration(argc, argv);
  if (argc >= 2 && strcmp(argv[1], "unit") == 0) return unit();
  if (argc >= 2 && strcmp(argv[1], "cmd") == 0) return cmd(argc, argv);
  if (argc >= 2 && strcmp(argv[1], "chain") == 0) return chain(argc, argv);
  fprintf(stderr, "uso: acq_check unit | chain chave=valor...\n");
  return 2;
}
