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
//   acq_check link HEX
//       simula o I2C da placa rev B (DS2484, PCA9536, TMUX1108 e um DS28E07 por
//       conector) e passa o driver sensor_link por varredura, troca de sensor,
//       gravação do registro HEX, curto, falhas e memória protegida. Imprime as
//       linhas pq_sensor depois da gravação e "ok link".
//   acq_check calv3 HEX
//       calibração v3: conversão da v2, canal de corrente pelo sensor (registro HEX
//       em I2), sensor ausente ou trocado, correção térmica do divisor. Imprime o
//       pq_config final e "ok calv3 <bytes>".
//   acq_check cal LINHA...
//       aplica cada comando à calibração como o firmware (set, save, defaults,
//       config) e imprime as linhas pq_ack e pq_config; save fecha o CRC e confere.
#include <math.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include <cmath>
#include <deque>
#include <map>
#include <random>
#include <string>

#include "ads131m.h"
#include "analyzer_acq.h"
#include "analyzer_cal.h"
#include "bq25895.h"
#include "button.h"
#include "hmi_link.h"
#include "pq_core.h"
#include "pq_json.h"
#include "sensor_id.h"
#include "rtc_ds3231.h"
#include "selftest.h"
#include "sensor_link.h"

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
    pqjson::Info info{"teste", static_cast<float>(fs), 60, 127, pq::Wiring::ThreePhase4W, 1, (uint8_t)pgaI};
    info.serial = "A1B2C3D4E5F6";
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

// ---------- identificação do sensor: DS2484 + PCA9536 + TMUX1108 + DS28E07 simulados ----------

namespace {

struct SimEeprom {
  bool present = true, shorted = false, protect = false;
  uint8_t rom[8] = {};
  uint8_t mem[sensor::kSize];
  uint8_t scratch[8] = {}, ta1 = 0, ta2 = 0, es = 0;
  SimEeprom(uint64_t serial, uint8_t family = sensor::kFamily) {
    memset(mem, 0xFF, sizeof mem);
    rom[0] = family;
    for (int k = 1; k < 7; ++k) rom[k] = (uint8_t)(serial >> (8 * (k - 1)));
    rom[7] = sensor::crc8(rom, 7);
  }
  uint64_t id() const {
    uint64_t v = 0;
    for (int k = 7; k >= 0; --k) v = v << 8 | rom[k];
    return v;
  }
};

// O barramento I2C da placa rev B, em nível de byte do 1-Wire.
class SimBus : public sensor::I2c {
 public:
  SimEeprom *plug[sensor::kPorts] = {};
  bool ds2484 = true, pca = true;
  uint8_t pcaOut = 0xFF, pcaCfg = 0xFF;  // na partida: tudo entrada (EN no pull-down)
  uint64_t clockUs = 0;
  unsigned owReads = 0, enabledAfterProbe = 0;

  bool write(uint8_t addr, const uint8_t *d, size_t n) override {
    if (addr == sensor::kPca9536) {
      if (!pca || n != 2) return false;
      if (d[0] == 0x01) pcaOut = d[1];
      if (d[0] == 0x03) pcaCfg = d[1];
      return true;
    }
    if (addr != sensor::kDs2484 || !ds2484 || !n) return false;
    switch (d[0]) {
      case 0xF0: status_ = 0x10; cfg_ = 0; pointer_ = 0xF0; return n == 1;
      case 0xD2:
        if (n != 2 || ((d[1] >> 4) ^ 0x0F) != (d[1] & 0x0F)) return false;
        cfg_ = d[1] & 0x0F;
        status_ &= ~0x10;
        pointer_ = 0xC3;
        return true;
      case 0xE1: pointer_ = d[1]; return n == 2;
      case 0xB4: owReset(); busy_ = 2; pointer_ = 0xF0; return n == 1;
      case 0xA5: owWrite(d[1]); busy_ = 1; pointer_ = 0xF0; return n == 2;
      case 0x96: data_ = owRead(); busy_ = 1; pointer_ = 0xF0; return n == 1;
    }
    return false;
  }
  bool read(uint8_t addr, uint8_t *d, size_t n) override {
    if (addr != sensor::kDs2484 || !ds2484 || n != 1) return false;
    if (pointer_ == 0xF0) d[0] = (uint8_t)(status_ | (busy_ ? (--busy_, 0x01) : 0));
    else if (pointer_ == 0xC3) d[0] = cfg_;
    else d[0] = data_;
    return true;
  }
  void waitUs(uint32_t us) override { clockUs += us; }
  bool enabled() const { return !(pcaCfg & 0x08) && (pcaOut & 0x08); }

 private:
  uint8_t status_ = 0x10, cfg_ = 0, data_ = 0, pointer_ = 0xF0, busy_ = 0;
  enum class Ow { Idle, Rom, Func, Args } ow_ = Ow::Idle;
  SimEeprom *dev_ = nullptr;
  uint8_t fn_ = 0, args_[16] = {}, nArgs_ = 0, need_ = 0;
  std::deque<uint8_t> out_;
  uint64_t copyAt_ = 0;
  bool copying_ = false;

  SimEeprom *selected() {
    if (!enabled()) return nullptr;
    const unsigned a = (pcaCfg & 0x07) ? 0 : (pcaOut & 0x07);
    return a < sensor::kPorts ? plug[a] : nullptr;
  }
  void owReset() {
    dev_ = selected();
    out_.clear();
    copying_ = false;
    status_ &= ~0x06;
    if (dev_ && dev_->shorted) status_ |= 0x04;
    else if (dev_ && dev_->present) status_ |= 0x02;
    else dev_ = nullptr;
    ow_ = dev_ && !dev_->shorted ? Ow::Rom : Ow::Idle;
  }
  void owWrite(uint8_t v) {
    if (!dev_) return;
    if (ow_ == Ow::Rom) {
      if (v == 0x33) out_.assign(dev_->rom, dev_->rom + 8);
      ow_ = (v == 0x33 || v == 0xCC) ? Ow::Func : Ow::Idle;
    } else if (ow_ == Ow::Func) {
      fn_ = v;
      nArgs_ = 0;
      need_ = v == 0xF0 ? 2 : v == 0x0F ? 10 : v == 0x55 ? 3 : 0;
      ow_ = need_ ? Ow::Args : Ow::Idle;
      if (v == 0xAA) {
        uint8_t f[12] = {0xAA, dev_->ta1, dev_->ta2, dev_->es};
        memcpy(f + 4, dev_->scratch, 8);
        const uint16_t c = (uint16_t)~sensor::crc16(f, 12);
        out_.assign(f + 1, f + 12);
        out_.push_back((uint8_t)c);
        out_.push_back((uint8_t)(c >> 8));
      }
    } else if (ow_ == Ow::Args) {
      args_[nArgs_++] = v;
      if (nArgs_ < need_) return;
      ow_ = Ow::Idle;
      if (fn_ == 0xF0) {
        for (unsigned a = args_[0] | args_[1] << 8; a < sensor::kSize; ++a) out_.push_back(dev_->mem[a]);
      } else if (fn_ == 0x0F) {
        dev_->ta1 = args_[0];
        dev_->ta2 = args_[1];
        memcpy(dev_->scratch, args_ + 2, 8);
        dev_->es = 0x07;
        uint8_t f[11] = {0x0F};
        memcpy(f + 1, args_, 10);
        const uint16_t c = (uint16_t)~sensor::crc16(f, 11);
        out_ = {(uint8_t)c, (uint8_t)(c >> 8)};
      } else if (fn_ == 0x55) {
        if (args_[0] == dev_->ta1 && args_[1] == dev_->ta2 && args_[2] == dev_->es && !dev_->protect &&
            dev_->ta1 + 8 <= (int)sensor::kSize) {
          memcpy(dev_->mem + dev_->ta1, dev_->scratch, 8);
          dev_->es |= 0x80;
          copying_ = true;
          copyAt_ = clockUs;
        }
      }
    }
  }
  uint8_t owRead() {
    ++owReads;
    if (!dev_) return 0xFF;
    if (copying_) return clockUs - copyAt_ >= 10000 ? 0xAA : 0xFF;  // ocupado até tPROG
    if (out_.empty()) return 0xFF;
    const uint8_t v = out_.front();
    out_.pop_front();
    return v;
  }
};

// Roda n passos da varredura; devolve os conectores que mudaram, na ordem.
std::string scan(sensor::Scanner &s, SimBus &bus, int n) {
  std::string changed;
  for (int i = 0; i < n; ++i) {
    const int k = s.step();
    if (k >= 0) changed += (char)('0' + k);
    if (bus.enabled()) ++bus.enabledAfterProbe;
  }
  return changed;
}

}  // namespace

// acq_check link HEX: o registro HEX (gravado pelo app) é gravado e lido pelo driver.
int link(int argc, char **argv) {
  using sensor::State;
  uint8_t raw[sensor::kSize];
  const char *hex = argc > 2 ? argv[2] : "";
  if (strlen(hex) != 2 * sensor::kSize) return fprintf(stderr, "registro: 256 digitos hex\n"), 2;
  for (size_t i = 0; i < sensor::kSize; ++i) {
    unsigned v;
    sscanf(hex + 2 * i, "%2x", &v);
    raw[i] = (uint8_t)v;
  }
  SimBus bus;
  SimEeprom a(0x1001), blank(0x1003), other(0x1004), foreign(0x2001, 0x28);
  SimEeprom shorted(0x1002);
  shorted.shorted = true;
  memcpy(a.mem, raw, sizeof raw);
  bus.plug[0] = &a;
  bus.plug[2] = &shorted;
  bus.plug[3] = &blank;

  sensor::Link link(bus);
  expect(!bus.enabled(), "multiplexador desligado na partida");
  expect(link.begin(), "begin");
  expect(bus.pcaCfg == 0xF0 && !bus.enabled(), "PCA9536: saídas com EN = 0");
  sensor::Scanner scanner(link);

  // 1ª volta: só o curto vale na hora; 2ª volta confirma os sensores.
  expect(scan(scanner, bus, 4) == "2", "curto acusado na hora");
  expect(scanner.port(2).state == State::Short, "estado curto");
  expect(scan(scanner, bus, 4) == "03", "sensores confirmados na 2a leitura");
  const sensor::Port &p0 = scanner.port(0);
  sensor::Record r;
  expect(sensor::parse(raw, r) == nullptr, "registro do app");
  expect(p0.state == State::Identified && p0.rom == a.id() && strcmp(p0.record.model, r.model) == 0 &&
             p0.record.ratio == r.ratio && p0.record.nPoints == r.nPoints,
         "conector 0 identificado com o registro");
  expect(scanner.port(1).state == State::Empty, "conector 1 vazio");
  expect(scanner.port(3).state == State::Invalid && strcmp(scanner.port(3).why, "sem registro PRISMA") == 0,
         "EEPROM em branco");
  expect(bus.enabledAfterProbe == 0, "multiplexador desligado depois de cada leitura");

  // O mesmo sensor: só a ROM (8 leituras de byte), sem reler a memória.
  bus.owReads = 0;
  expect(scan(scanner, bus, 1) == "", "sem mudança");
  expect(bus.owReads == 8, "só a ROM na releitura");

  // Gravar a EEPROM em branco pelo driver.
  const char *why = link.write(3, other.id(), raw);
  expect(why && strcmp(why, "outro sensor no conector") == 0, "recusa outro sensor");
  uint8_t bad[sensor::kSize];
  memcpy(bad, raw, sizeof bad);
  bad[10] ^= 1;
  why = link.write(3, 0, bad);
  expect(why && strcmp(why, "CRC nao confere") == 0, "recusa registro inválido");
  expect(blank.mem[0] == 0xFF, "nada gravado ainda");
  const uint64_t before = bus.clockUs;
  why = link.write(3, blank.id(), raw);
  expect(why == nullptr, why ? why : "gravação");
  expect(memcmp(blank.mem, raw, sizeof raw) == 0, "EEPROM igual ao registro");
  expect(bus.clockUs - before >= 16 * 10000, "espera tPROG em cada uma das 16 linhas");
  expect(!bus.enabled(), "multiplexador desligado depois de gravar");
  scanner.invalidate(3);
  expect(scan(scanner, bus, 1) == "", "regravado: espera confirmar");
  expect(scan(scanner, bus, 4) == "3", "regravado: identificado");
  expect(scanner.port(3).state == State::Identified && scanner.port(3).rom == blank.id(), "conector 3 identificado");
  std::string lines;  // pq_sensor dos 4 conectores neste ponto
  for (unsigned k = 0; k < sensor::kPorts; ++k) {
    char line[512];
    lines.append(line, pqjson::sensorPort(k, scanner.port(k), line, sizeof line));
  }

  // Pelos comandos USB, como o main.cpp: 4 sensor_data + sensor_write com a ROM do pq_sensor.
  {
    SimEeprom fresh(0x1006);
    bus.plug[1] = &fresh;
    pqjson::SensorUpload up;
    pqjson::Command c;
    char line[160], rom[17];
    snprintf(rom, sizeof rom, "%016llX", (unsigned long long)fresh.id());
    snprintf(line, sizeof line, "{\"cmd\":\"sensor_write\",\"port\":1,\"rom\":\"%s\"}", rom);
    expect(pqjson::parseCommand(line, c) && c.cmd == pqjson::Cmd::SensorWrite && c.port == 1 && c.rom == fresh.id(),
           "sensor_write lido");
    const pqjson::Command write = c;
    expect(up.ready() && strcmp(up.ready(), "registro incompleto (sensor_data)") == 0, "sem dados");
    size_t longest = 0;
    for (unsigned off = 0; off < sensor::kSize; off += 32) {
      int n = snprintf(line, sizeof line, "{\"cmd\":\"sensor_data\",\"off\":%u,\"hex\":\"", off);
      for (unsigned i = 0; i < 32; ++i) n += snprintf(line + n, sizeof line - n, "%02x", raw[off + i]);
      snprintf(line + n, sizeof line - n, "\"}");
      longest = strlen(line) > longest ? strlen(line) : longest;
      expect(pqjson::parseCommand(line, c) && c.cmd == pqjson::Cmd::SensorData && c.off == off, "sensor_data lido");
      up.add(c);
      if (off == 64) expect(up.ready() != nullptr, "3 de 4 pedaços: incompleto");
    }
    expect(longest <= 127, "sensor_data cabe numa linha de comando");
    expect(up.ready() == nullptr, "registro montado");
    expect(memcmp(up.raw(), raw, sizeof raw) == 0, "igual ao registro");
    up.add(c);  // repetir o último pedaço não muda nada
    expect(up.ready() == nullptr, "pedaço repetido");
    expect(link.write((unsigned)write.port, write.rom, up.raw()) == nullptr && memcmp(fresh.mem, raw, sizeof raw) == 0,
           "gravado pelos comandos");
    pqjson::Command restart = c;
    restart.off = 0;
    up.add(restart);  // off 0 recomeça
    expect(up.ready() && strncmp(up.ready(), "registro incompleto", 19) == 0, "off 0 recomeça a montagem");
    restart.off = 32;
    restart.data[0] ^= 1;
    up.add(restart);
    restart.off = 64;
    up.add(restart);
    restart.off = 96;
    up.add(restart);
    expect(up.ready() && strcmp(up.ready(), "sem registro PRISMA") == 0, "registro montado inválido");
    static const char *const bad[] = {
        "{\"cmd\":\"sensor_data\",\"off\":16,\"hex\":\"00\"}",
        "{\"cmd\":\"sensor_data\",\"off\":128,\"hex\":\"00\"}",
        "{\"cmd\":\"sensor_data\",\"off\":0,\"hex\":\"0011\"}",
        "{\"cmd\":\"sensor_data\",\"off\":0,\"hex\":\"zz00000000000000000000000000000000000000000000000000000000000000\"}",
        "{\"cmd\":\"sensor_write\",\"port\":4,\"rom\":\"F20000000010032D\"}",
        "{\"cmd\":\"sensor_write\",\"port\":0,\"rom\":\"0000000000000000\"}",
        "{\"cmd\":\"sensor_write\",\"port\":0,\"rom\":\"F2000000001032D\"}",
        "{\"cmd\":\"sensor_write\",\"port\":0}",
    };
    for (const char *b : bad) expect(!pqjson::parseCommand(b, c), b);
    bus.plug[1] = nullptr;
  }

  // Memória protegida: a cópia não confirma.
  SimEeprom locked(0x1005);
  locked.protect = true;
  bus.plug[1] = &locked;
  why = link.write(1, 0, raw);
  expect(why && strncmp(why, "copia nao confirmada", 20) == 0, "memória protegida");
  bus.plug[1] = nullptr;

  // Troca de sensor no conector 0: sai na hora, entra depois de duas leituras.
  a.present = false;
  expect(scan(scanner, bus, 4) == "0", "sensor retirado vale na hora");
  expect(scanner.port(0).state == State::Empty, "conector 0 vazio");
  bus.plug[0] = &other;
  memcpy(other.mem, raw, sizeof raw);
  expect(scan(scanner, bus, 4) == "", "sensor novo: primeira leitura");
  expect(scan(scanner, bus, 4) == "0", "sensor novo confirmado");
  expect(scanner.port(0).rom == other.id(), "ROM do sensor novo");

  // Outro tipo de 1-Wire e ROM corrompida.
  bus.plug[2] = &foreign;
  scan(scanner, bus, 8);
  expect(scanner.port(2).state == State::Foreign && strcmp(scanner.port(2).why, "nao e DS28E07") == 0,
         "família errada");
  foreign.rom[0] = sensor::kFamily;  // CRC deixa de conferir
  scan(scanner, bus, 8);
  expect(strcmp(scanner.port(2).why, "CRC da ROM nao confere") == 0, "CRC da ROM");

  // DS2484 fora: falha do barramento vale na hora.
  bus.ds2484 = false;
  expect(scan(scanner, bus, 4) == "0123", "falha do barramento");
  expect(scanner.port(0).state == State::BusError, "estado de falha");
  bus.ds2484 = true;

  expect(sensor::crc8((const uint8_t *)"\x02\x1C\xB8\x01\x00\x00\x00", 7) == 0xA2, "CRC-8 do 1-Wire");
  expect(sensor::crc16((const uint8_t *)"123456789", 9) == 0xBB3D, "CRC-16 do 1-Wire");
  if (failures) return 1;
  fputs(lines.c_str(), stdout);
  printf("ok link\n");
  return 0;
}

// acq_check calv3 HEX: calibração v3 com o sensor do registro HEX (Rogowski do app) em I2.
int calV3(int argc, char **argv) {
  using sensor::State;
  uint8_t raw[sensor::kSize];
  const char *hex = argc > 2 ? argv[2] : "";
  if (strlen(hex) != 2 * sensor::kSize) return fprintf(stderr, "registro: 256 digitos hex\n"), 2;
  for (size_t i = 0; i < sensor::kSize; ++i) {
    unsigned v;
    sscanf(hex + 2 * i, "%2x", &v);
    raw[i] = (uint8_t)v;
  }
  const auto near = [](double a, double b, double rel) { return fabs(a - b) <= rel * fabs(b); };

  // 1. A v2 gravada pelo firmware 0.4–0.6 é convertida sem perder nada.
  cal::v2::Settings old;
  memset(static_cast<void *>(&old), 0, sizeof old);
  old.version = 2;
  old.wiring = 4;
  old.sensor = 0x22;  // I2 Rogowski, medida assim
  old.fNominal = 60;
  old.uDin = 127;
  for (unsigned c = 0; c < pq::kCh; ++c) {
    old.ch[c] = {c < pq::I1 ? 951.5f + c : 150.0f + c, 0.001f * c, 0.5f * c};
    old.pga[c] = old.calPga[c] = c == pq::I2 ? 16 : 1;
  }
  old.whenMs = 1733300000000LL;
  strcpy(old.id, "CERT-V2");
  old.crc = cal::crc32(&old, offsetof(cal::v2::Settings, crc));
  cal::Settings s;
  expect(cal::load(&old, sizeof old, s), "v2 convertida");
  expect(s.version == 3 && cal::intact(s), "v3 selada");
  expect(memcmp(s.ch, old.ch, sizeof s.ch) == 0 && s.sensor == 0x22 && s.pga[pq::I2] == 16 &&
             s.whenMs == old.whenMs && strcmp(s.id, "CERT-V2") == 0,
         "valores da v2 mantidos");
  expect(s.fromSensor == 0 && std::isnan(s.tCal[0]) && s.calRom[1] == 0 && s.divTcPpm == 0, "campos novos vazios");
  old.crc ^= 1;
  cal::Settings untouched = s;
  expect(!cal::load(&old, sizeof old, untouched) && memcmp(&untouched, &s, sizeof s) == 0, "v2 com CRC errado");
  expect(!cal::load(&s, sizeof s - 4, untouched), "tamanho desconhecido");
  cal::Settings back;
  expect(cal::load(&s, sizeof s, back) && memcmp(&back, &s, sizeof s) == 0, "v3 relida");

  // 2. Sensores no lugar: I2 com o registro; I1 com um TC sem registro válido.
  sensor::Port ports[sensor::kPorts];
  ports[1].state = State::Identified;
  ports[1].rom = 0x5A0000000000102DULL;
  expect(sensor::parse(raw, ports[1].record) == nullptr, "registro");
  ports[0].state = State::Invalid;
  ports[0].rom = 0x110000000000202DULL;
  cal::Live live;
  live.ports = ports;

  // I2 pelo sensor: escala = constante da bobina × ganho da entrada; atraso somado.
  cal::Settings t = cal::defaults(50, 230, 4, 951.5f, 148.148f, 0);
  pqjson::Command cmd;
  expect(pqjson::parseCommand("{\"cmd\":\"set\",\"ch\":5,\"from_sensor\":1}", cmd) &&
             pqjson::applySet(cmd, t) == nullptr,
         "from_sensor 1");
  expect(t.ch[pq::I2].scale == 1 && t.ch[pq::I2].delayUs == 0, "escala vira ganho da entrada");
  expect(pqjson::parseCommand("{\"cmd\":\"set\",\"ch\":5,\"scale\":1.009,\"delay_us\":2}", cmd) &&
             pqjson::applySet(cmd, t) == nullptr,
         "ganho da entrada calibrado");
  pq::Config cfg;
  cal::Effect fx = cal::apply(t, live, cfg);
  const sensor::Channel sc = sensor::channel(ports[1].record, 50, 1.009f);
  expect(near(cfg.cal[pq::I2].scale, sc.scale, 1e-6) && near(sc.scale, 1.009 / (ports[1].record.ratio * 50), 1e-6),
         "escala pelo sensor");
  expect(near(cfg.cal[pq::I2].delayUs, 2 + ports[1].record.delayUs, 1e-6), "atraso somado");
  // Faixa: 3000 A de i_max cabem com ganho 1 (≈ 10 kA de fundo de escala), não com 16 (≈ 630 A).
  expect(fx.overrange == 0, "i_max dentro da faixa com ganho 1");
  {
    cal::Settings g = t;
    g.pga[pq::I2] = 16;
    pq::Config cg;
    const cal::Effect fg = cal::apply(g, live, cg);
    expect(fg.overrange == (1u << pq::I2) && fg != fx, "i_max acima da faixa com ganho 16");
    expect(cal::rangeRms(g, pq::I2, &cg) < ports[1].record.iMax, "faixa menor que o i_max");
  }
  {
    const sensor::Record &r = ports[1].record;
    const pq::Linearity &l = cfg.lin[pq::I2];
    bool ok = r.nPoints > 0 && l.n == r.nPoints;
    for (unsigned k = 0; ok && k < l.n; ++k)
      ok = near(l.level[k], r.points[k].pctIn / 100 * r.iNom, 1e-6) &&
           near(l.gain[k], 1 / (1 + r.points[k].ratioErr), 1e-7) && near(l.delayUs[k], r.points[k].delayUs, 1e-6);
    expect(ok, "pontos do sensor viram a curva do canal");
    float g, d;
    const float i = r.iNom * 0.06f;  // entre 5 % e 20 %
    pq::linearityAt(l, i, g, d);
    expect(near(g, sensor::ratioCorrection(r, i), 2e-6), "curva = correção de razão do registro");
    expect(cfg.lin[pq::I1].n == 0 && cfg.lin[pq::V1].n == 0, "sem curva fora do canal pelo sensor");
  }
  expect(cfg.integrate == (1u << pq::I2), "Rogowski pela EEPROM integra");
  expect(fx.missing == 0 && fx.changed == 0, "sem problema");
  expect(cal::sensorsMatch(t), "tipo do canal pelo sensor não conta");
  expect(pqjson::parseCommand("{\"cmd\":\"set\",\"ch\":5,\"rogowski\":0}", cmd) &&
             strcmp(pqjson::applySet(cmd, t), "tipo de sensor vem da EEPROM") == 0,
         "rogowski recusado no canal pelo sensor");
  expect(pqjson::parseCommand("{\"cmd\":\"set\",\"ch\":5,\"scale\":148}", cmd) &&
             strcmp(pqjson::applySet(cmd, t), "ganho da entrada fora de 0.5..4 V/V") == 0,
         "escala em A/V recusada no canal pelo sensor");

  // Sem o sensor: o canal mede 0 e é acusado.
  ports[1].state = State::Empty;
  fx = cal::apply(t, live, cfg);
  expect(fx.missing == (1u << pq::I2) && cfg.cal[pq::I2].scale == 0 && cfg.integrate == 0 &&
             cfg.lin[pq::I2].n == 0,
         "sensor ausente");
  ports[1].state = State::Identified;

  // I1 pelo sistema, gravada com um sensor: outro no lugar é acusado.
  cal::stamp(t, live);
  expect(t.calRom[0] == 0 && t.calRom[1] == ports[1].rom, "ROM na gravação (só identificados)");
  t.calRom[0] = 0x770000000000302DULL;  // calibrada com outro sensor em I1
  fx = cal::apply(t, live, cfg);
  expect(fx.changed == (1u << pq::I1) && near(cfg.cal[pq::I1].scale, 148.148, 1e-6), "sensor trocado em I1");
  expect(cal::apply(t, cal::Live{}, cfg).changed == 0, "sem identificação na placa: nada a comparar");

  // Temperatura: coeficiente do divisor nas tensões.
  expect(pqjson::parseCommand("{\"cmd\":\"set\",\"div_tc\":-35}", cmd) && pqjson::applySet(cmd, t) == nullptr,
         "div_tc");
  live.temp[0] = 45;
  cal::stamp(t, live);  // gravada a 45 °C?
  expect(t.tCal[0] == 45 && std::isnan(t.tCal[1]), "temperatura na gravação");
  expect(t.calRom[0] == 0, "stamp regrava as ROMs");
  t.tCal[0] = 25;
  t.calRom[0] = 0x770000000000302DULL;
  cal::apply(t, live, cfg);
  expect(near(cfg.cal[pq::V1].scale, 951.5 * (1 - 35e-6 * 20), 1e-7) && near(cfg.cal[pq::I1].scale, 148.148, 1e-7),
         "correção térmica só nas tensões");
  // Gravar a 45 °C não muda o que se mede: o fator vai para a escala.
  const float before = cfg.cal[pq::V1].scale;
  cal::Settings u = t;
  cal::stamp(u, live);
  cal::apply(u, live, cfg);
  expect(near(cfg.cal[pq::V1].scale, before, 1e-7) && u.tCal[0] == 45, "gravar em outra temperatura");
  live.temp[0] = NAN;
  cal::apply(t, live, cfg);
  expect(cfg.cal[pq::V1].scale == 951.5f, "sem temperatura, sem correção");

  // Volta ao sistema: exige a escala.
  expect(pqjson::parseCommand("{\"cmd\":\"set\",\"ch\":5,\"from_sensor\":0}", cmd) &&
             strcmp(pqjson::applySet(cmd, t), "from_sensor 0 exige scale") == 0,
         "from_sensor 0 sem scale");
  cal::seal(t);
  expect(cal::intact(t), "v3 com campos novos selada");

  // pq_config com a calibração aplicada.
  ports[1].state = State::Empty;
  fx = cal::apply(t, live, cfg);
  static char line[2048];
  const size_t n = pqjson::config(t, true, line, sizeof line, &cfg, fx);
  expect(n > 0, "pq_config cabe");
  if (failures) return 1;
  fwrite(line, 1, n, stdout);
  printf("ok calv3 %zu\n", n);
  return 0;
}

// acq_check upload [LINHA...]: os comandos de gravação do app, tratados como no main.cpp,
// num conector com um DS28E07 em branco (ROM fixa). Sem linhas: imprime a ROM.
int upload(int argc, char **argv) {
  SimBus bus;
  SimEeprom blank(0x1007);
  for (auto &p : bus.plug) p = nullptr;
  sensor::Link link(bus);
  if (!link.begin()) return fprintf(stderr, "begin\n"), 2;
  if (argc <= 2) {
    printf("rom %016llX\n", (unsigned long long)blank.id());
    return 0;
  }
  pqjson::SensorUpload up;
  for (int i = 2; i < argc; ++i) {
    pqjson::Command c;
    if (!pqjson::parseCommand(argv[i], c)) {
      printf("recusado %d\n", i - 2);
      continue;
    }
    if (c.cmd == pqjson::Cmd::SensorData) {
      up.add(c);
      continue;
    }
    if (c.cmd != pqjson::Cmd::SensorWrite) continue;
    bus.plug[c.port] = &blank;
    const char *why = up.ready();
    if (!why) why = link.write((unsigned)c.port, c.rom, up.raw());
    up.clear();
    printf("write %d %s\n", c.port, why ? why : "ok");
  }
  for (size_t i = 0; i < sensor::kSize; ++i) printf("%02x", blank.mem[i]);
  printf("\n");
  return 0;
}

// Quadro de resposta de 24 bits do ADS131M08: STATUS, 8 canais, CRC (10 palavras).
void adcFrame8(uint16_t status, const int32_t data[8], uint8_t out[30]) {
  memset(out, 0, 30);
  out[0] = static_cast<uint8_t>(status >> 8);
  out[1] = static_cast<uint8_t>(status & 0xFF);
  for (int ch = 0; ch < 8; ++ch) {
    const uint32_t v = static_cast<uint32_t>(data[ch]) & 0xFFFFFFu;
    uint8_t *p = out + 3 * (1 + ch);
    p[0] = static_cast<uint8_t>(v >> 16);
    p[1] = static_cast<uint8_t>(v >> 8);
    p[2] = static_cast<uint8_t>(v);
  }
  const uint16_t crc = ads131m::crc16(out, 27);
  out[27] = static_cast<uint8_t>(crc >> 8);
  out[28] = static_cast<uint8_t>(crc & 0xFF);
}

// acq_check selftest [t_v t_i ref_v ref_i noise_uv]: quadros de 10 palavras dos dois
// ADS131M08 com os canais 4–7 conhecidos (referência, NTC na temperatura dada, curtos
// com ruído), pelo mesmo caminho do firmware: parseFrame → combine → DiagAcc → SelfTest.
int selfTestMode(int argc, char **argv) {
  using namespace ads131m;
  const double tV = argc > 2 ? atof(argv[2]) : 35, tI = argc > 3 ? atof(argv[3]) : 25;
  const double refV = argc > 4 ? atof(argv[4]) : 2.5 / 3, refI = argc > 5 ? atof(argv[5]) : 2.5 / 3;
  const double noiseUv = argc > 6 ? atof(argv[6]) : 3;
  const double lsb = 1.2 / 8388608.0;
  // Quadro, CRC e DRDY de 8 canais.
  {
    int32_t d[8] = {1, -2, 3, -4, 100000, -100000, 7, -8};
    uint8_t in[30];
    adcFrame8(0x05FF, d, in);
    Frame f;
    expect(parseFrame(in, 3, f, 8) && f.crcOk && f.channels == 8 && f.data[4] == 100000 && f.data[7] == -8,
           "quadro de 10 palavras com CRC certo");
    in[24] ^= 1;
    expect(parseFrame(in, 3, f, 8) && !f.crcOk, "CRC do quadro de 10 palavras");
    expect(!parseFrame(in, 3, f, 6), "só 4 ou 8 canais");
    expect(frameWords(8) == 10 && idOf(8) == 0x28 && resetAck(8) == 0xFF28 && drdyAll(8) == 0xFF, "constantes M08");
    expect(clockReg(0xFF, Osr::k256) == 0xFF06, "CLOCK com 8 canais");
    Frame fv, fi;
    adcFrame8(0x05FF, d, in);
    parseFrame(in, 3, fv, 8);
    parseFrame(in, 3, fi, 8);
    acq::Raw raw;
    acq::Counters cnt{};
    acq::combine(fi, fv, false, raw, cnt);
    expect(raw.flags == 0 && raw.code[0] == 1 && raw.code[3] == -4 && raw.code[4] == 1 && raw.code[7] == -4,
           "os canais 0–3 de cada ADC vão para a amostra");
    adcFrame8(0x057F, d, in);  // DRDY7 = 0
    parseFrame(in, 3, fv, 8);
    acq::combine(fi, fv, false, raw, cnt);
    expect(raw.flags == pq::kFlagAdc && cnt.notReadyV == 1, "DRDY de 8 canais");
    // Troca de ganho com quadro de 10 palavras: WREG GAIN1 e o resto em zero.
    acq::PgaSwitch sw;
    const uint8_t g1[8] = {1, 1, 1, 1, 1, 1, 1, 1}, g8[8] = {1, 1, 1, 1, 8, 8, 8, 8};
    sw.begin(acq::packPga(g1));
    uint8_t ti[30], tv[30];
    sw.prepare(acq::packPga(g8), ti, tv, 30);
    expect(ti[0] == 0x62 && ti[1] == 0x00 && ti[3] == 0x33 && ti[4] == 0x33 && ti[29] == 0 && tv[0] == 0,
           "WREG GAIN no quadro de 10 palavras");
  }
  // Os dois lados: REF (canal 4), NTC (5), curtos (6, 7) com ruído gaussiano e offset.
  auto ntcVolts = [](double t, double ref) {
    const double r = 10000 * exp(3435 * (1 / (t + 273.15) - 1 / 298.15));
    return 3 * ref * r / (r + 47000);  // ADR4525 = 3 × canal 4
  };
  std::mt19937 rng(7);
  std::normal_distribution<double> gauss(0, 1);
  acq::DiagAcc acc;
  selftest::SelfTest st;
  const int32_t base[8] = {0};
  const long total = 16000 * 3;
  for (long k = 0; k < total; ++k) {
    int32_t dv[8], di[8];
    memcpy(dv, base, sizeof dv);
    memcpy(di, base, sizeof di);
    dv[4] = (int32_t)lround(refV / lsb);
    di[4] = (int32_t)lround(refI / lsb);
    dv[5] = (int32_t)lround(ntcVolts(tV, refV) / lsb);
    di[5] = (int32_t)lround(ntcVolts(tI, refI) / lsb);
    dv[6] = (int32_t)lround((20e-6 + noiseUv * 1e-6 * gauss(rng)) / lsb);
    dv[7] = (int32_t)lround((-5e-6 + noiseUv * 1e-6 * gauss(rng)) / lsb);
    di[6] = (int32_t)lround((noiseUv * 2e-6 * gauss(rng)) / lsb);
    di[7] = (int32_t)lround((noiseUv * 1e-6 * gauss(rng)) / lsb);
    uint8_t bv[30], bi[30];
    adcFrame8(0x05FF, dv, bv);
    adcFrame8(0x05FF, di, bi);
    if (k == 100) bv[20] ^= 1;  // uma amostra com CRC errado fica fora das somas
    ads131m::Frame fv, fi;
    parseFrame(bv, 3, fv, 8);
    parseFrame(bi, 3, fi, 8);
    acq::Raw raw;
    acq::Counters cnt{};
    acq::combine(fi, fv, false, raw, cnt);
    acq::DiagBlock b;
    if (acc.add(fv, fi, raw.flags, b)) st.add(b, acq::kDiagBlock / 16000.0f);
  }
  expect(st.blocks() == 30 && st.badSamples() == 1, "30 blocos de 0,1 s, uma amostra descartada");
  char line[512];
  cal::Settings s = cal::defaults(60, 127, 4, 943.9f, 148.1f, 0);
  s.rCal[0] = 0.8335f;
  s.rCal[1] = 0;
  fwrite(line, 1, pqjson::selfTest(st, s, line, sizeof line), stdout);
  if (failures) return 1;
  printf("ok selftest\n");
  return 0;
}

// DS3231 simulado no I2C: contagem de segundos com a fração zerada ao gravar os
// segundos (como no datasheet), OSF, temperatura e modo de 12 h.
class SimDs3231 : public i2c::Bus {
 public:
  bool present = true, running = true;
  uint64_t nowUs = 0;       // relógio da simulação
  int64_t base = 0;         // segundos UTC no instante writeUs
  uint64_t writeUs = 0;
  uint8_t control = 0x1C, status = 0x88;  // de fábrica: OSF e 32 kHz ligados
  uint8_t temp[2] = {0x19, 0x40};         // 25,25 °C
  bool hour12 = false;
  uint8_t badReg = 0xFF, badValue = 0;
  uint8_t pointer = 0;
  bool write(uint8_t addr, const uint8_t *data, size_t n) override {
    if (!present || addr != rtc::kDs3231 || !n) return false;
    pointer = data[0];
    if (n == 1) return true;
    if (pointer == 0x00 && n >= 8) {  // hora inteira: zera a fração
      rtc::Fields f{2000 + bcd(data[7]) + (data[6] & 0x80 ? 100 : 0), bcd(data[6] & 0x1F), bcd(data[5]),
                    bcd(data[3] & 0x3F), bcd(data[2]), bcd(data[1])};
      base = rtc::toUnix(f);
      writeUs = nowUs;
      weekday = data[4];
      return true;
    }
    for (size_t i = 1; i < n; ++i, ++pointer) {
      if (pointer == 0x0E) control = data[i];
      if (pointer == 0x0F) status = (uint8_t)((status & data[i] & 0x80) | (data[i] & 0x7F & ~0x04));
    }
    return true;
  }
  bool read(uint8_t addr, uint8_t *data, size_t n) override {
    if (!present || addr != rtc::kDs3231) return false;
    const rtc::Fields f = rtc::fromUnix(now());
    const uint8_t regs[19] = {to(f.second), to(f.minute), (uint8_t)(to(f.hour) | (hour12 ? 0x40 : 0)), weekday,
                              to(f.day), (uint8_t)(to(f.month) | (f.year >= 2100 ? 0x80 : 0)), to(f.year % 100),
                              0, 0, 0, 0, 0, 0, 0, control, status, 0, temp[0], temp[1]};
    for (size_t i = 0; i < n; ++i) {
      const uint8_t r = (uint8_t)(pointer + i);
      data[i] = r == badReg ? badValue : r < 19 ? regs[r] : 0;
    }
    return true;
  }
  void waitUs(uint32_t us) override { nowUs += us; }
  int64_t now() const { return running ? base + (int64_t)((nowUs - writeUs) / 1000000) : base; }

 private:
  uint8_t weekday = 1;
  static int bcd(uint8_t b) { return (b >> 4) * 10 + (b & 0x0F); }
  static uint8_t to(int v) { return (uint8_t)(((v / 10) << 4) | (v % 10)); }
};

// acq_check rtc: conversão de datas, leitura, gravação na virada e TickCatcher.
int rtcMode() {
  using rtc::Fields;
  const struct {
    Fields f;
    int64_t unix;
  } known[] = {{{1970, 1, 1, 0, 0, 0}, 0},
               {{2000, 1, 1, 0, 0, 0}, 946684800},
               {{2024, 2, 29, 12, 34, 56}, 1709210096},
               {{2026, 12, 6, 0, 0, 0}, 1796515200},
               {{2100, 3, 1, 0, 0, 0}, 4107542400LL},
               {{2199, 12, 31, 23, 59, 59}, 7258118399LL}};
  for (const auto &k : known) {
    const Fields g = rtc::fromUnix(k.unix);
    expect(rtc::toUnix(k.f) == k.unix && g.year == k.f.year && g.month == k.f.month && g.day == k.f.day &&
               g.hour == k.f.hour && g.minute == k.f.minute && g.second == k.f.second,
           "data conhecida");
  }
  bool round = true;
  for (int64_t s = 946684800; s < 7258118399LL; s += 86400 * 37 + 3613) round &= rtc::toUnix(rtc::fromUnix(s)) == s;
  expect(round, "ida e volta de 2000 a 2199");

  SimDs3231 sim;
  rtc::Ds3231 chip(sim);
  sim.present = false;
  expect(!chip.begin(), "sem DS3231: begin falha");
  sim.present = true;
  expect(chip.begin() && sim.control == 0x04 && sim.status == 0x80, "begin: sem alarmes, 32 kHz desligado, OSF mantido");
  int64_t s = 0;
  bool valid = true;
  expect(chip.read(s, valid) && !valid, "OSF: hora perdida (bateria)");

  // Gravar na virada: a contagem recomeça ali.
  sim.nowUs = 123456789;
  const int64_t t0 = 1796515200 + 3600 * 13 + 59;  // 2026-12-06 13:00:59
  expect(chip.write(t0) && sim.base == t0 && sim.writeUs == 123456789 && !(sim.status & 0x80), "gravação limpa OSF");
  expect(chip.read(s, valid) && valid && s == t0, "lida a hora gravada");
  sim.nowUs += 999000;
  expect(chip.read(s, valid) && s == t0, "999 ms depois: o mesmo segundo");
  sim.nowUs += 2000;
  expect(chip.read(s, valid) && s == t0 + 1, "a virada vem 1 s depois da gravação");

  // TickCatcher: leitura a cada 1 ms pega a virada com erro ≤ 1 ms.
  rtc::TickCatcher tick;
  uint32_t ms = 5000;
  sim.nowUs = sim.writeUs + 10 * 1000000ULL + 400000;  // 400 ms depois da 10ª virada
  tick.start(ms);
  uint64_t tickUs = 0;
  for (int k = 0; k < 2000 && tick.active(); ++k) {
    uint8_t reg;
    chip.seconds(reg);
    if (tick.feed(ms, reg)) tickUs = sim.nowUs;
    sim.nowUs += 1000;
    ++ms;
  }
  expect(!tick.active() && tick.tickMs() == 5600 && tickUs - (sim.writeUs + 11 * 1000000ULL) < 1000,
         "virada pega em 600 ms, com erro < 1 ms");
  expect(chip.read(s, valid) && s == t0 + 11, "hora na virada");

  // Oscilador parado: a virada não vem.
  sim.running = false;
  tick.start(ms);
  for (int k = 0; k < 1600; ++k) {
    uint8_t reg;
    chip.seconds(reg);
    tick.feed(ms, reg);
    ++ms;
  }
  expect(tick.active() && tick.timedOut(ms), "sem virada em 1,5 s: oscilador parado");
  sim.running = true;

  // Registradores sem sentido, modo de 12 h, século e temperatura.
  sim.hour12 = true;
  expect(chip.read(s, valid) && !valid, "modo de 12 h não vale");
  sim.hour12 = false;
  sim.badReg = 0x04;
  sim.badValue = 0x32;  // dia 32
  expect(chip.read(s, valid) && !valid, "dia 32 não vale");
  sim.badValue = 0x1A;  // BCD inválido
  expect(chip.read(s, valid) && !valid, "BCD inválido");
  sim.badReg = 0xFF;
  expect(chip.write(4107542400LL) && chip.read(s, valid) && valid && s == 4107542400LL, "século: 2100");
  float c = 0;
  sim.temp[0] = 0xFA;  // -6 + 0,25
  sim.temp[1] = 0x40;
  expect(chip.temperature(c) && c == -5.75f, "temperatura negativa");
  if (failures) return 1;
  printf("ok rtc\n");
  return 0;
}

// BQ25895 simulado no I2C: registradores de 8 bits, WD_RST, falhas que zeram na leitura,
// watchdog que devolve os padrões e falha do barramento.
class SimBq25895 : public i2c::Bus {
 public:
  bool present = true, failIchg = false;  // failIchg: só a escrita do ICHG falha
  uint8_t reg[0x15] = {};
  uint8_t pointer = 0;
  uint8_t faultNow = 0, faultLatched = 0, ntc = 0;  // REG0C: falhas (zeram na leitura) e NTC (ao vivo)
  int kicks = 0, iinlimWrites = 0;
  SimBq25895() {
    defaults();
    reg[0x09] = 0x44;  // TMR2X_EN, BATFET_RST_EN
  }
  void defaults() {  // padrões do chip
    reg[0x00] = 0x48;  // EN_ILIM, IINLIM 500 mA
    reg[0x02] = 0x3D;  // ICO, HVDCP, MAXC e AUTO_DPDM ligados; ADC parado
    reg[0x03] = 0x3A;  // CHG_CONFIG
    reg[0x04] = 0x20;  // ICHG 2048 mA
    reg[0x07] = 0x9D;  // WATCHDOG 40 s
    reg[0x14] = 0x39;  // PN 111, DEV_REV 1
  }
  void expire() {  // o watchdog do chip expirou: padrões e WATCHDOG_FAULT
    defaults();
    faultLatched |= 0x80;
  }
  void fault(uint8_t f) {
    faultNow = f;
    faultLatched |= f;
  }
  // Fonte e ADC (o que o chip mediria). chrg: CHRG_STAT; tsCode: TSPCT.
  void input(bool vbus, int chrg, bool dpm = false) {
    reg[0x0B] = (uint8_t)((vbus ? 0x60 : 0) | (chrg << 3) | (vbus ? 0x04 : 0));
    reg[0x13] = dpm ? 0x40 : 0;
  }
  void adc(int vbat, int vsys, int vbus, int ichg, int tsCode = 82) {
    reg[0x0E] = (uint8_t)((vbat - 2304) / 20);
    reg[0x0F] = (uint8_t)((vsys - 2304) / 20);
    reg[0x10] = (uint8_t)tsCode;
    reg[0x11] = vbus ? (uint8_t)(0x80 | (vbus - 2600) / 100) : 0;
    reg[0x12] = (uint8_t)(ichg / 50);
  }
  int iinlimMa() const { return 100 + 50 * (reg[0] & 0x3F); }
  bool write(uint8_t addr, const uint8_t *data, size_t n) override {
    if (!present || addr != bq::kAddr || !n || (failIchg && n > 1 && data[0] == 0x04)) return false;
    pointer = data[0];
    for (size_t i = 1; i < n; ++i, ++pointer) {
      if (pointer == 0x03 && (data[i] & 0x40)) {  // WD_RST: renova; o bit volta a 0
        ++kicks;
        reg[0x03] = (uint8_t)(data[i] & ~0x40);
        continue;
      }
      if (pointer == 0x00) ++iinlimWrites;
      if (pointer < 0x0B) reg[pointer] = data[i];  // 0x0B..0x14 só leitura
    }
    return true;
  }
  bool read(uint8_t addr, uint8_t *data, size_t n) override {
    if (!present || addr != bq::kAddr) return false;
    for (size_t i = 0; i < n; ++i) {
      const uint8_t p = (uint8_t)(pointer + i);
      if (p == 0x0C) {
        data[i] = (uint8_t)(faultLatched | ntc);
        faultLatched = faultNow;
      } else {
        data[i] = p < sizeof reg ? reg[p] : 0;
      }
    }
    return true;
  }
  void waitUs(uint32_t) override {}
};

// acq_check charger: partida, ICHG, IINLIM pelo CC, watchdog, leitura e estimativa.
// Imprime a linha de estado de cada cenário ("{...}") e "ok charger".
int chargerMode() {
  expect(bq::socFromOcv(2900) == 0 && bq::socFromOcv(3000) == 0 && bq::socFromOcv(4200) == 100 &&
             bq::socFromOcv(4300) == 100 && fabsf(bq::socFromOcv(3790) - 50) < 1e-3f &&
             fabsf(bq::socFromOcv(3770) - 45) < 1e-3f,
         "curva de tensão de circuito aberto");
  bool monotonic = true;
  for (int mv = 3000; mv < 4200; mv += 5) monotonic &= bq::socFromOcv((float)mv + 5) >= bq::socFromOcv((float)mv);
  expect(monotonic, "curva crescente");
  expect(bq::typecSourceMa(0, 0) == 0 && bq::typecSourceMa(190, 20) == 0 && bq::typecSourceMa(420, 0) == 500 &&
             bq::typecSourceMa(650, 0) == 500 && bq::typecSourceMa(10, 670) == 1500 &&
             bq::typecSourceMa(0, 900) == 1500 && bq::typecSourceMa(1220, 0) == 1500 &&
             bq::typecSourceMa(1240, 0) == 3000 && bq::typecSourceMa(1650, 30) == 3000,
         "corrente anunciada pelo CC");

  auto show = [](const bq::Charger &c) {
    char f[320];
    const size_t n = c.statusFields(f, sizeof f);
    expect(n > 0 && f[0] == ',', "campos da linha de estado");
    printf("{%s}\n", f + 1);
  };

  SimBq25895 sim;
  bq::Setup setup;  // 960 mA; entrada até 1,5 A
  bq::Charger c(sim, setup);
  uint32_t now = 1000;

  // Sem resposta: chg 0, tenta de novo só depois de kRetryMs.
  sim.present = false;
  c.service(now);
  expect(!c.present(), "sem BQ25895");
  show(c);
  sim.present = true;
  sim.faultLatched = 0x80;  // o watchdog expirou antes da partida do ESP
  sim.input(false, 0);      // na bateria, 3,704 V
  sim.adc(3704, 3684, 0, 0, 127);  // sem fonte o TS não vale: saturado não quer dizer sem pack
  c.service(now += 1000);
  expect(!c.present(), "espera kRetryMs para tentar de novo");
  c.service(now += bq::kRetryMs);
  expect(c.present() && (sim.reg[0x04] & 0x7F) == 15 && (sim.reg[0x02] & 0x4D) == 0x40 &&
             (sim.reg[0x07] & 0x30) == 0x10 && (sim.reg[0x02] & 0x10),
         "configura ICHG 960 mA, ADC contínuo, sem BC1.2, watchdog 40 s; ICO fica");
  expect(sim.kicks == 1 && c.restores() == 0, "renova o watchdog; a falha de antes da partida não conta");

  // Outro chip no endereço (BQ25890, PN 011): recusa.
  {
    SimBq25895 other;
    other.reg[0x14] = 0x19;
    bq::Charger o(other, setup);
    o.service(0);
    expect(!o.present() && other.reg[0x04] == 0x20, "outro número de peça: não configura");
  }

  // Na bateria, 3,704 V: descarga estimada de 6 W / 3,704 V = 1620 mA;
  // VOCV = 3704 + 1620 × 0,06 = 3801 → 51,9 %.
  c.service(now += bq::kStepMs);
  expect(c.reading().battery && c.reading().input == bq::Input::None && c.reading().ts == bq::Ts::Normal &&
             fabsf(c.percent() - 51.87f) < 0.1f,
         "na bateria: estimativa compensada pela descarga estimada");
  expect(sim.kicks == 2 && sim.iinlimWrites == 0, "renova o watchdog a cada passo; sem fonte não mexe no IINLIM");
  c.service(now += 500);
  expect(sim.kicks == 2, "passo de kStepMs");
  show(c);

  // USB-C que anuncia 3 A: IINLIM fica em 1,5 A (trilhas da rev F); carregando em 950 mA.
  c.setSourceMa(3000);
  sim.input(true, 2);
  sim.adc(3904, 3924, 5000, 950);
  c.service(now += bq::kStepMs);
  expect(c.reading().input == bq::Input::Usb && sim.iinlimMa() == 1500 && (sim.reg[0] & 0x40) &&
             c.reading().charge == 3 && c.reading().ichgMa == 950 && c.reading().ts == bq::Ts::Normal,
         "USB-C de 3 A: IINLIM 1,5 A, EN_ILIM mantido");
  const int writes = sim.iinlimWrites;
  c.service(now += bq::kStepMs);
  expect(sim.iinlimWrites == writes, "IINLIM certo: não regrava");
  show(c);

  // Fonte de 500 mA (USB padrão) e fonte sem Rp no CC: 500 mA. Fonte no limite: in_dpm.
  c.setSourceMa(500);
  c.service(now += bq::kStepMs);
  expect(sim.iinlimMa() == 500, "USB padrão: 500 mA");
  c.setSourceMa(1500);
  c.service(now += bq::kStepMs);
  expect(sim.iinlimMa() == 1500, "Type-C 1,5 A");
  c.setSourceMa(0);
  sim.input(true, 2, true);
  c.service(now += bq::kStepMs);
  expect(sim.iinlimMa() == 500 && c.reading().inputLimited, "sem Rp: 500 mA; no limite");
  c.setSourceMa(3000);
  sim.input(true, 2);

  // Watchdog do chip expirou (ESP parado): padrões de volta, reprogramado e contado.
  sim.expire();
  c.service(now += bq::kStepMs);
  expect(c.restores() == 1 && (sim.reg[0x04] & 0x7F) == 15 && (sim.reg[0x02] & 0x4D) == 0x40 &&
             sim.iinlimMa() == 1500,
         "watchdog expirado: reprogramado, IINLIM de volta");
  c.service(now += bq::kStepMs);
  expect(c.restores() == 1, "uma vez só");

  // Voltou ao padrão e a escrita falha: chg 0 (o app avisa) e nova tentativa.
  sim.expire();
  sim.failIchg = true;
  c.service(now += bq::kStepMs);
  expect(!c.present() && c.restores() == 1, "não reprogramou: chg 0");
  sim.failIchg = false;
  c.service(now += bq::kRetryMs);
  expect(c.present() && (sim.reg[0x04] & 0x7F) == 15 && c.restores() == 1, "reprogramado na nova tentativa");

  // Carga completa: 100 % (filtrado a partir do valor anterior).
  sim.input(true, 3);
  sim.adc(4184, 4204, 5000, 0);
  for (int k = 0; k < 120; ++k) c.service(now += bq::kStepMs);
  expect(c.percent() > 99.9f && c.reading().charge == 7, "carga completa = 100 %");

  // NTC quente e sobretensão na bateria: a falha some da leitura, mas fica kFaultHoldMs.
  sim.ntc = 6;
  sim.fault(0x08);
  c.service(now += bq::kStepMs);
  sim.faultNow = sim.faultLatched = 0;  // a falha passou antes da leitura seguinte
  expect(c.reading().ts == bq::Ts::Hot && c.reading().fault == 0x08, "TS quente e falha");
  show(c);
  c.service(now += bq::kStepMs);
  expect(c.reading().fault == 0x08, "falha guardada");
  for (int k = 0; k < 4; ++k) c.service(now += bq::kStepMs);
  expect(c.reading().fault == 0, "falha some depois de kFaultHoldMs");
  sim.ntc = 5;
  c.service(now += bq::kStepMs);
  expect(c.reading().ts == bq::Ts::Cold, "TS frio");
  sim.ntc = 0;

  // NTC aberto com fonte: sem pack (o BMS desligou ou o pack saiu com o NTC).
  sim.adc(4184, 4204, 5000, 0, 127);
  c.service(now += bq::kStepMs);
  expect(!c.reading().battery && c.reading().ts == bq::Ts::Open && c.percent() < 0, "sem bateria: sem estimativa");
  show(c);

  // Barramento caiu: chg 0 até a próxima tentativa.
  sim.present = false;
  c.service(now += bq::kStepMs);
  expect(!c.present(), "barramento caído");
  sim.present = true;
  c.service(now += bq::kStepMs);
  expect(!c.present(), "espera para tentar de novo");
  c.service(now += bq::kRetryMs);
  expect(c.present(), "volta");

  char tiny[8];
  expect(c.statusFields(tiny, sizeof tiny) == 0 && tiny[0] == 0, "buffer pequeno: nada");

  // INT: lê antes do passo, no máximo a cada kWakeMinMs.
  c.service(now += bq::kStepMs);
  int kicks = sim.kicks;
  c.service(now += 50);
  expect(sim.kicks == kicks, "sem INT: espera o passo");
  c.wake();
  c.service(now += 20);
  expect(sim.kicks == kicks, "INT logo depois da leitura: espera kWakeMinMs");
  c.service(now += bq::kWakeMinMs);
  expect(sim.kicks == kicks + 1, "INT: lê já");
  c.service(now += bq::kWakeMinMs);
  expect(sim.kicks == kicks + 1, "um INT, uma leitura");

  // Modo de transporte: com fonte, recusado (o aparelho seguiria ligado pela USB).
  sim.adc(3904, 3924, 5000, 500);
  sim.input(true, 2);
  expect(c.ship(now) == bq::Ship::OnInput && !(sim.reg[0x09] & 0x20) && !c.shipPending(), "com fonte: recusa");
  // Na bateria: BATFET_DIS com o atraso; o resto do REG09 fica.
  sim.input(false, 0);
  sim.adc(3704, 3684, 0, 0);
  expect(c.ship(now) == bq::Ship::Ok && sim.reg[0x09] == 0x6C && c.shipPending(), "na bateria: BATFET_DIS e BATFET_DLY");
  expect(c.shipLeftMs(now + 3000) == 7000 && c.shipLeftMs(now + bq::kShipDelayMs + 1) == 0, "tempo até desligar");
  {
    char f[320];
    expect(c.statusFields(f, sizeof f) && strstr(f, ",\"chg_ship\":1"), "chg_ship na linha de estado");
  }
  expect(c.cancelShip() && !(sim.reg[0x09] & 0x20) && !c.shipPending() && c.cancelShip(), "toque curto: religa");
  // Fonte plugada no atraso: o chip religa o BATFET; o bit volta a 0 e o service avisa uma vez.
  expect(c.ship(now) == bq::Ship::Ok, "de novo");
  sim.input(true, 2);
  sim.adc(3904, 3924, 5000, 500);
  c.service(now += bq::kStepMs);
  expect(!c.shipPending() && !(sim.reg[0x09] & 0x20) && c.takeShipCancel() == bq::ShipCancel::Input &&
             c.takeShipCancel() == bq::ShipCancel::None,
         "fonte plugada: desfeito");
  // Na bateria e ainda ligado depois de kShipGiveUpMs: o pack não desligou.
  sim.input(false, 0);
  sim.adc(3704, 3684, 0, 0);
  expect(c.ship(now) == bq::Ship::Ok, "na bateria outra vez");
  for (uint32_t t = 0; t + bq::kStepMs < bq::kShipGiveUpMs; t += bq::kStepMs) c.service(now += bq::kStepMs);
  expect(c.shipPending() && c.takeShipCancel() == bq::ShipCancel::None, "ainda no atraso");
  c.service(now += 2 * bq::kStepMs);
  expect(!c.shipPending() && !(sim.reg[0x09] & 0x20) && c.takeShipCancel() == bq::ShipCancel::Timeout,
         "não desligou: religa e avisa");
  {
    SimBq25895 off;
    off.present = false;
    bq::Charger o(off, setup);
    o.service(0);
    expect(o.ship(0) == bq::Ship::NoChip, "sem chip: recusa");
  }
  if (failures) return 1;
  printf("ok charger\n");
  return 0;
}

// acq_check button: botão liga/desliga da rev F (lib/analyzer_acq/button), filtro de
// repique, toque curto e longo, e o toque que ligou o aparelho (apertado na partida).
// Imprime as linhas pq_power e "ok button".
int buttonMode() {
  using btn::Press;
  {
    btn::Button b;  // apertado na partida: é o toque que tirou o BQ25895 do modo de transporte
    uint32_t t = 500;
    bool any = false;
    any |= b.feed(true, t) != Press::None;
    for (; t < 500 + 2 * btn::kLongMs; t += 10) any |= b.feed(true, t) != Press::None;
    for (int k = 0; k < 10; ++k, t += 10) any |= b.feed(false, t) != Press::None;
    expect(!any && !b.down(), "o toque da partida não conta");
    Press p = Press::None;
    for (int k = 0; k < 10; ++k, t += 10)
      if (const Press q = b.feed(true, t); q != Press::None) p = q;
    expect(p == Press::None && b.down(), "apertado depois da partida");
    for (int k = 0; k < 10; ++k, t += 10)
      if (const Press q = b.feed(false, t); q != Press::None) p = q;
    expect(p == Press::Short, "depois de solto, o toque curto conta");
  }
  {
    btn::Button b;
    uint32_t t = 0;
    b.feed(false, t);
    int shorts = 0, longs = 0;
    auto run = [&](bool down, uint32_t ms) {
      for (uint32_t e = t + ms; t < e; ++t) {
        const Press q = b.feed(down, t);
        shorts += q == Press::Short;
        longs += q == Press::Long;
      }
    };
    run(true, btn::kDebounceMs - 10);  // repique
    run(false, 100);
    expect(!shorts && !longs && !b.down(), "repique curto não conta");
    run(true, 200);
    run(false, 100);
    expect(shorts == 1 && !longs, "toque curto ao soltar");
    run(true, btn::kLongMs);  // contado desde o começo do toque, não do fim do filtro
    expect(shorts == 1 && longs == 0, "ainda não é longo");
    run(true, 5);
    expect(longs == 1, "longo sem esperar soltar");
    run(true, 5000);
    run(false, 100);
    expect(shorts == 1 && longs == 1, "um longo por toque, sem curto ao soltar");
    // Repique ao soltar: um toque só.
    run(true, 200);
    run(false, 5);
    run(true, 5);
    run(false, 100);
    expect(shorts == 2 && longs == 1, "repique ao soltar: um toque");
  }

  char line[160];
  expect(pqjson::power("off", nullptr, 10, -1, line, sizeof line) > 0, "pq_power off");
  printf("%s", line);
  expect(pqjson::power("refused", "fonte USB ligada", -1, -1, line, sizeof line) > 0, "pq_power refused");
  printf("%s", line);
  expect(pqjson::power("hmi", nullptr, -1, 0, line, sizeof line) > 0, "pq_power hmi");
  printf("%s", line);
  expect(pqjson::power("off", nullptr, 10, -1, line, 20) == 0, "buffer pequeno");

  pqjson::Command c;
  expect(pqjson::parseCommand("{\"cmd\":\"power\",\"off\":1}", c) && c.cmd == pqjson::Cmd::Power && c.flag == 1,
         "power off 1");
  expect(pqjson::parseCommand("{\"cmd\":\"power\",\"off\":0}", c) && c.flag == 0, "power off 0");
  expect(pqjson::parseCommand("{\"cmd\":\"hmi\",\"on\":0}", c) && c.cmd == pqjson::Cmd::Hmi && c.flag == 0, "hmi on 0");
  expect(!pqjson::parseCommand("{\"cmd\":\"power\"}", c) && !pqjson::parseCommand("{\"cmd\":\"power\",\"off\":2}", c) &&
             !pqjson::parseCommand("{\"cmd\":\"hmi\",\"on\":\"1\"}", c) &&
             !pqjson::parseCommand("{\"cmd\":\"hmi\",\"off\":1}", c),
         "power e hmi malformados");
  if (failures) return 1;
  printf("ok button\n");
  return 0;
}

// acq_check hmilink: CRC-32 e enquadramento da UART com a HMI (lib/analyzer_acq/hmi_link) e o
// campo boot do pq_info. Imprime as linhas enquadradas (para o teste em Python) e "ok hmilink".
int hmiLinkMode() {
  expect(hmilink::crc32("123456789", 9) == 0xCBF43926u && hmilink::crc32("", 0) == 0, "CRC-32 padrão");
  char tail[hmilink::kSuffix];
  hmilink::suffix("123456789", 9, tail);
  expect(memcmp(tail, "\tCBF43926", hmilink::kSuffix) == 0, "sufixo TAB + 8 hex maiúsculos");

  // Duas linhas (uma com CR LF, outra só com LF) e uma vazia.
  const char data[] = "{\"a\":1}\r\n\r\n{\"b\":2}\n";
  const uint8_t *bytes = reinterpret_cast<const uint8_t *>(data);
  std::string out;
  hmilink::frame(bytes, sizeof data - 1,
                 [](const uint8_t *d, size_t n, void *ctx) { static_cast<std::string *>(ctx)->append((const char *)d, n); },
                 &out);
  expect(hmilink::framedSize(bytes, sizeof data - 1) == out.size() && out.size() == 2 * (7 + 9 + 2),
         "tamanho enquadrado");
  fputs(out.c_str(), stdout);

  // Volta: cada linha confere e perde o sufixo.
  size_t pos = 0, lines = 0;
  while (pos < out.size()) {
    size_t eol = out.find("\r\n", pos);
    std::string line = out.substr(pos, eol - pos);
    size_t n = line.size();
    expect(hmilink::verify(line.data(), n) == hmilink::Check::Ok && n == 7 && line[0] == '{', "volta");
    pos = eol + 2;
    ++lines;
  }
  expect(lines == 2, "duas linhas");

  auto check = [](const char *s) {
    size_t n = strlen(s);
    return hmilink::verify(s, n);
  };
  expect(check("ESP-ROM:esp32s3-20210327") == hmilink::Check::Missing, "mensagem do ROM: sem sufixo");
  expect(check("{\"cmd\":\"info\"}") == hmilink::Check::Missing, "sem sufixo");
  expect(check("\tCBF4392") == hmilink::Check::Missing, "curta demais");
  expect(check("123456789\tcbf43926") == hmilink::Check::Ok, "hex minúsculo aceito");
  expect(check("123456788\tCBF43926") == hmilink::Check::Bad, "um byte trocado");
  expect(check("123456789\tCBF4392G") == hmilink::Check::Bad, "hex inválido");
  expect(check("123456789\tCBF43927") == hmilink::Check::Bad, "CRC errado");

  // boot no pq_info: sai com o contador, não sai com 0.
  pqjson::Info info{"0.18.0", 16000, 60, 127, pq::Wiring::ThreePhase4W, 1, 1};
  char line[640];
  info.boot = 7;
  expect(pqjson::info(info, line, sizeof line) && strstr(line, ",\"boot\":7}"), "boot no pq_info");
  info.boot = 0;
  expect(pqjson::info(info, line, sizeof line) && !strstr(line, "boot"), "sem contador: sem boot");
  if (failures) return 1;
  printf("ok hmilink\n");
  return 0;
}

int main(int argc, char **argv) {
  if (argc >= 2 && strcmp(argv[1], "hmilink") == 0) return hmiLinkMode();
  if (argc >= 2 && strcmp(argv[1], "button") == 0) return buttonMode();
  if (argc >= 2 && strcmp(argv[1], "charger") == 0) return chargerMode();
  if (argc >= 2 && strcmp(argv[1], "rtc") == 0) return rtcMode();
  if (argc >= 2 && strcmp(argv[1], "selftest") == 0) return selfTestMode(argc, argv);
  if (argc >= 2 && strcmp(argv[1], "upload") == 0) return upload(argc, argv);
  if (argc >= 2 && strcmp(argv[1], "link") == 0) return link(argc, argv);
  if (argc >= 2 && strcmp(argv[1], "calv3") == 0) return calV3(argc, argv);
  if (argc >= 2 && strcmp(argv[1], "sensor") == 0) return sensorRecord(argc, argv);
  if (argc >= 2 && strcmp(argv[1], "cal") == 0) return calibration(argc, argv);
  if (argc >= 2 && strcmp(argv[1], "unit") == 0) return unit();
  if (argc >= 2 && strcmp(argv[1], "cmd") == 0) return cmd(argc, argv);
  if (argc >= 2 && strcmp(argv[1], "chain") == 0) return chain(argc, argv);
  fprintf(stderr, "uso: acq_check unit | chain chave=valor...\n");
  return 2;
}
