// Bancada simulada do núcleo de medição (firmware/analyzer_esp32s3/lib/pq_core).
//
// Gera os 8 canais como o ADS131M04 os entregaria: sinal físico conhecido →
// atraso do canal → filtro RC da entrada → sinc3 do ADC → escala e offset da
// calibração → quantização de 24 bits. Passa pelo núcleo e imprime cada resultado
// como uma linha JSON; tests/test_pq_core.py confere contra os valores conhecidos.
//
// Parâmetros chave=valor (padrões entre parênteses):
//   fs (16000)  fnom (60)  f (60)  sec (2)  vrms (127)  irms (50)  phi (30, graus, I atrasada)
//   vh / ih: harmônicas "ordem:percentual,..." (tensão / corrente)
//   delay (0, µs, atraso real das correntes)  caldelay (= delay, atraso informado à calibração)
//   unb (0, % a mais na amplitude de V2)  dip "início_s:duração_s:residual_%" (só em V1)
//   intr "início_s:duração_s" (todas as tensões a zero)  swell "início_s:duração_s:%" (V1..V3)
//   epoch (0, ms)  wiring (4w | 3w | 1p)  osr (256)  rc (7958)  noise (0, V rms no pino)
//   comp (1; 0 = o núcleo não corrige a resposta do filtro)
//   rog (0; 1 = correntes vêm de bobina de Rogowski: v ∝ di/dt, o núcleo integra)  hp (0.5, Hz, passa-altas)
//   clock "t_s:epoch_ms" (acerta o relógio no instante t)  recal "t_s:fator" (multiplica as escalas
//   informadas à calibração no instante t)  renom "t_s:fnom" (troca a frequência nominal no instante t)
//   sens "erro:atraso_us" (erro de razão e atraso a mais do sensor de corrente nesta corrente)
//   lin "A:erro:atraso_us/..." (curva de nível informada ao núcleo nas correntes I1..I3; ganho 1/(1+erro))
//   linv (0; 1 = põe a curva também em V1: o núcleo tem de recusar)
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include <map>
#include <random>
#include <string>
#include <vector>

#include "pq_core.h"

namespace {

constexpr double kPi = 3.14159265358979323846;
std::map<std::string, std::string> args;

double num(const char *key, double fallback) {
  auto it = args.find(key);
  return it == args.end() ? fallback : atof(it->second.c_str());
}
std::string str(const char *key, const char *fallback) {
  auto it = args.find(key);
  return it == args.end() ? fallback : it->second;
}
std::vector<std::pair<int, double>> harmonics(const char *key) {
  std::vector<std::pair<int, double>> out;
  std::string s = str(key, "");
  size_t pos = 0;
  while (pos < s.size()) {
    size_t comma = s.find(',', pos);
    std::string item = s.substr(pos, comma == std::string::npos ? std::string::npos : comma - pos);
    size_t colon = item.find(':');
    if (colon != std::string::npos) out.push_back({atoi(item.c_str()), atof(item.c_str() + colon + 1)});
    if (comma == std::string::npos) break;
    pos = comma + 1;
  }
  return out;
}
std::vector<double> triple(const char *key) {
  std::vector<double> out;
  std::string s = str(key, "");
  if (s.empty()) return out;
  const char *p = s.c_str();
  while (*p) {
    out.push_back(strtod(p, (char **)&p));
    if (*p == ':') ++p;
    else break;
  }
  return out;
}

void arr(const char *name, const float *v, unsigned n) {
  printf("\"%s\":[", name);
  for (unsigned i = 0; i < n; ++i) printf("%s%.9g", i ? "," : "", v[i]);
  printf("]");
}

class Print : public pq::Listener {
 public:
  void onWindow(const pq::Window &w) override {
    printf("{\"t\":\"w\",\"seq\":%u,\"start\":%llu,\"n\":%u,\"length\":%.9g,\"cycles\":%u,\"flags\":%u,\"freq\":%.9g,", w.seq,
           (unsigned long long)w.start, w.n, w.length, w.cycles, w.flags, w.freq);
    arr("rms", w.rms, pq::kCh);
    printf(",");
    arr("dc", w.dc, pq::kCh);
    printf(",");
    arr("ll", w.rmsLL, 3);
    printf(",");
    arr("thd", w.thd, pq::kCh);
    printf(",");
    arr("p", w.p, 3);
    printf(",");
    arr("q1", w.q1, 3);
    printf(",");
    arr("s", w.s, 3);
    printf(",\"u2\":%.9g,\"u0\":%.9g,\"harm\":[", w.u2, w.u0);
    for (unsigned c = 0; c < pq::kCh; ++c) {
      printf("%s[", c ? "," : "");
      for (unsigned h = 0; h <= pq::kMaxH; ++h) printf("%s%.9g", h ? "," : "", w.harm[c][h]);
      printf("]");
    }
    printf("],\"fund\":[");
    for (unsigned c = 0; c < pq::kCh; ++c) printf("%s[%.9g,%.9g]", c ? "," : "", w.fund[c].re, w.fund[c].im);
    printf("]}\n");
  }
  void onEvent(const pq::Event &e) override {
    static const char *names[] = {"dip", "swell", "interruption"};
    printf("{\"t\":\"e\",\"type\":\"%s\",\"channel\":%u,\"start\":%llu,\"duration\":%u,\"extreme\":%.9g}\n",
           names[(int)e.type], e.channel, (unsigned long long)e.start, e.duration, e.extremePct);
  }
  void onFrequency(const pq::Frequency &f) override {
    printf("{\"t\":\"f\",\"start\":%llu,\"hz\":%.9g,\"cycles\":%u,\"flags\":%u}\n", (unsigned long long)f.start, f.hz,
           f.cycles, f.flags);
  }
  void onAggregate(const pq::Aggregate &a) override {
    printf("{\"t\":\"a\",\"level\":%d,\"start\":%llu,\"samples\":%u,\"count\":%u,\"flags\":%u,", (int)a.level,
           (unsigned long long)a.start, a.samples, a.count, a.flags);
    arr("rms", a.rms, pq::kCh);
    printf(",");
    arr("thd", a.thd, pq::kCh);
    printf(",");
    arr("p", a.p, 3);
    printf(",\"u2\":%.9g}\n", a.u2);
  }
};

struct Component {
  double rms, freq, phase;  // phase em radianos (no instante 0)
};

}  // namespace

int main(int argc, char **argv) {
  for (int i = 1; i < argc; ++i) {
    const char *eq = strchr(argv[i], '=');
    if (eq) args[std::string((const char *)argv[i], eq)] = eq + 1;
  }
  pq::Config cfg;
  cfg.fs = (float)num("fs", 16000);
  cfg.fNominal = (float)num("fnom", 60);
  cfg.osr = (uint16_t)num("osr", 256);
  cfg.rcFc = (float)num("rc", 7958);
  cfg.epochMsAtSample0 = (int64_t)num("epoch", 0);
  const bool rog = num("rog", 0) != 0;
  if (rog) cfg.integrate = 0xF0;
  cfg.integHpHz = (float)num("hp", 0.5);
  const std::string wiring = str("wiring", "4w");
  cfg.wiring = wiring == "3w" ? pq::Wiring::ThreePhase3W : wiring == "1p" ? pq::Wiring::OnePhase
                                                                           : pq::Wiring::ThreePhase4W;
  const double f = num("f", 60), seconds = num("sec", 2);
  const double vrms = num("vrms", 127), irms = num("irms", 50), phi = num("phi", 30) * kPi / 180;
  const auto sens = triple("sens");
  const double sensErr = sens.size() == 2 ? sens[0] : 0;
  const double delayUs = num("delay", 0) + (sens.size() == 2 ? sens[1] : 0);
  const double calDelayUs = num("caldelay", num("delay", 0));
  {
    pq::Linearity lin;
    std::string s = str("lin", "");
    size_t pos = 0;
    while (pos < s.size() && lin.n < pq::kLinPoints) {
      size_t slash = s.find('/', pos);
      args["_pt"] = s.substr(pos, slash == std::string::npos ? std::string::npos : slash - pos);
      const auto pt = triple("_pt");
      if (pt.size() == 3) {
        lin.level[lin.n] = (float)pt[0];
        lin.gain[lin.n] = (float)(1 / (1 + pt[1]));
        lin.delayUs[lin.n] = (float)pt[2];
        ++lin.n;
      }
      if (slash == std::string::npos) break;
      pos = slash + 1;
    }
    for (unsigned k = 0; k < 3; ++k) cfg.lin[pq::I1 + k] = lin;
    if (num("linv", 0) != 0) cfg.lin[pq::V1] = lin;
  }
  cfg.uDin = (float)num("udin", wiring == "3w" ? vrms * sqrt(3.0) : vrms);
  const double noise = num("noise", 0);
  const double vScale = 943.9, iScale = 148.1, vOffset = 0.001, iOffset = -0.0005;
  for (unsigned c = 0; c < pq::kCh; ++c) {
    const bool v = c < pq::I1;
    cfg.cal[c].scale = (float)(v ? vScale : iScale);
    cfg.cal[c].offset = (float)(v ? vOffset : iOffset);
    cfg.cal[c].delayUs = v ? 0 : (float)calDelayUs;
  }

  // Componentes de cada canal: fundamental + harmônicas (sequência positiva).
  const auto vh = harmonics("vh"), ih = harmonics("ih");
  const double unb = num("unb", 0) / 100;
  std::vector<Component> comp[pq::kCh];
  for (unsigned k = 0; k < 3; ++k) {
    const double shift = -2 * kPi / 3 * k;
    const double amp = k == 1 ? 1 + unb : 1;
    comp[k].push_back({vrms * amp, f, shift});
    for (auto &h : vh) comp[k].push_back({vrms * amp * h.second / 100, h.first * f, h.first * shift});
    const double isens = irms * (1 + sensErr);  // o sensor lê a mais nesta corrente
    comp[pq::I1 + k].push_back({isens, f, shift - phi});
    for (auto &h : ih) comp[pq::I1 + k].push_back({isens * h.second / 100, h.first * f, h.first * (shift - phi)});
  }

  // Modelo da entrada: RC (amplitude e fase) e sinc3 (amplitude; a fase linear é
  // comum a todos os canais) aplicados a cada componente, mais o atraso do canal.
  struct Model {
    double gain, phase;
  };
  auto model = [&](double fr, double delay, bool coil) {
    double g = 1, ph = -2 * kPi * fr * delay * 1e-6;
    if (coil) {  // bobina: M·di/dt, com M tal que o ganho é 1 na nominal
      g *= fr / cfg.fNominal;
      ph += kPi / 2;
    }
    if (cfg.rcFc > 0) {
      g /= sqrt(1 + pow(fr / cfg.rcFc, 2));
      ph -= atan(fr / cfg.rcFc);
    }
    if (cfg.osr) {
      const double a = kPi * fr / cfg.fs;
      g *= pow(sin(a) / (cfg.osr * sin(a / cfg.osr)), 3);
    }
    return Model{g, ph};
  };
  std::vector<Model> mod[pq::kCh];
  for (unsigned c = 0; c < pq::kCh; ++c)
    for (auto &x : comp[c]) mod[c].push_back(model(x.freq, c >= pq::I1 ? delayUs : 0, rog && c >= pq::I1));

  if (num("comp", 1) == 0) {  // o sinal passa pelo filtro, mas o núcleo não o corrige
    cfg.osr = 0;
    cfg.rcFc = 0;
  }
  const auto dip = triple("dip"), intr = triple("intr"), swell = triple("swell");
  const auto clock = triple("clock"), recal = triple("recal"), renom = triple("renom");
  const long clockAt = clock.size() == 2 ? lround(clock[0] * cfg.fs) : -1;
  const long recalAt = recal.size() == 2 ? lround(recal[0] * cfg.fs) : -1;
  const long renomAt = renom.size() == 2 ? lround(renom[0] * cfg.fs) : -1;
  pq::ChannelCal sim[pq::kCh];  // calibração verdadeira, usada para gerar o sinal
  memcpy(sim, cfg.cal, sizeof sim);
  std::mt19937 rng(1234);
  std::normal_distribution<double> gauss(0, 1);

  static float buffer[pq::kMaxWindow * pq::kCh];
  static pq::Engine engine;
  Print print;
  if (!engine.begin(cfg, buffer, pq::kMaxWindow, &print)) {
    fprintf(stderr, "configuracao invalida\n");
    return 1;
  }
  const long total = lround(seconds * cfg.fs);
  for (long i = 0; i < total; ++i) {
    const double t = i / (double)cfg.fs;
    if (i == clockAt) engine.setClock((int64_t)clock[1]);
    if (i == recalAt || i == renomAt) {
      pq::Config next = cfg;
      if (i == recalAt)
        for (unsigned c = 0; c < pq::kCh; ++c) next.cal[c].scale = (float)(cfg.cal[c].scale * recal[1]);
      if (i == renomAt) next.fNominal = (float)renom[1];
      if (!engine.reconfigure(next)) return 2;
    }
    float volts[pq::kCh];
    for (unsigned c = 0; c < pq::kCh; ++c) {
      double x = 0;
      for (size_t j = 0; j < comp[c].size(); ++j) {
        const Component &p = comp[c][j];
        x += sqrt(2.0) * p.rms * mod[c][j].gain * cos(2 * kPi * p.freq * t + p.phase + mod[c][j].phase);
      }
      if (c < pq::VPE) {
        if (dip.size() == 3 && c == pq::V1 && t >= dip[0] && t < dip[0] + dip[1]) x *= dip[2] / 100;
        if (swell.size() == 3 && t >= swell[0] && t < swell[0] + swell[1]) x *= swell[2] / 100;
        if (intr.size() == 2 && t >= intr[0] && t < intr[0] + intr[1]) x = 0;
      }
      double v = x / sim[c].scale + sim[c].offset + noise * gauss(rng);
      const double q = lround(v / 1.2 * 8388608.0);  // 24 bits, ±1,2 V
      volts[c] = (float)(q * 1.2 / 8388608.0);
    }
    engine.push(volts, 0);
  }
  const pq::Energy &e = engine.energy();
  printf("{\"t\":\"energy\",\"wh\":[%.9g,%.9g,%.9g],\"varh\":[%.9g,%.9g,%.9g],\"samples\":%llu}\n", e.whImport[0],
         e.whImport[1], e.whImport[2], e.varhInductive[0], e.varhInductive[1], e.varhInductive[2],
         (unsigned long long)engine.samples());
  return 0;
}
