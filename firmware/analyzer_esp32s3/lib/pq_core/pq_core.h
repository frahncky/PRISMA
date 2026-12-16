#pragma once
// Núcleo de medição do PRISMA ANALYZER pelo método da IEC 61000-4-30 classe S.
// Especificação e metas: docs/analyzer/especificacao-metrologica.md.
//
// Entrada: uma amostra simultânea dos 8 canais por chamada de push(), em volts no
// pino do ADC (o driver converte as contagens de 24 bits e o ganho do PGA). O
// núcleo aplica a calibração de cada canal e produz:
//   - Window: janela base de 10 ciclos (50 Hz) ou 12 ciclos (60 Hz), contígua,
//     sincronizada pelos cruzamentos por zero da tensão de referência: RMS, CC,
//     harmônicas (subgrupos da IEC 61000-4-7, 1ª a 50ª), THD, fasores, P, Q1, S,
//     desequilíbrio. Sem sincronismo (sem tensão), janelas de duração nominal.
//   - Event: afundamento, elevação e interrupção a partir de Urms(1/2) (RMS de um
//     ciclo, atualizado a cada meio ciclo), com a regra polifásica da norma.
//   - Frequency: frequência a cada 10 s do relógio (ciclos inteiros / duração).
//   - Aggregate: 150/180 ciclos, 10 min e 2 h (raiz da média dos quadrados), com
//     as marcas (flagging) das janelas que tiveram evento.
//   - Energia ativa e reativa por fase (importada e exportada).
//
// O ADC entrega sinc3 (ADS131M04) e há um filtro RC na entrada: as harmônicas são
// corrigidas pela resposta conhecida dos dois, e cada canal pelo seu atraso de
// fase (delayUs, da calibração). Um canal com curva de nível (Config::lin) é
// corrigido por janela: ganho e atraso pelo RMS da janela. As amostras entregues
// a onSamples não levam essa correção.
//
// Bobina de Rogowski (Config::integrate): o canal entrega v = M·di/dt. O núcleo
// integra (trapézio) com um passa-altas de integHpHz para não acumular offset,
// normalizado para ganho 1 na frequência nominal: a escala do canal fica em
// A por volt (RMS) na frequência nominal, como o fabricante declara a bobina. Nas
// raias, a resposta real do integrador é trocada pela ideal (fNominal/jf), exata
// por raia; a CC do canal integrado não é medida (sai 0 e não entra no RMS). Sem alocação dinâmica: o buffer da janela vem de
// fora (no ESP32-S3, PSRAM), as tabelas e acumuladores ficam na instância.
#include <stddef.h>
#include <stdint.h>

namespace pq {

constexpr unsigned kCh = 8;           // V1 V2 V3 VPE (rel. a N) e I1 I2 I3 IN
                                      // VPE: desde a rev H da placa não há borne do PE e o canal fica em
                                      // curto (lê só o offset); o nome fica pelo protocolo com a HMI e o app.
constexpr unsigned kPhases = 3;
constexpr unsigned kMaxH = 50;        // harmônica máxima
constexpr unsigned kMaxWindow = 4800; // 12 ciclos a 40 Hz com 16 kSPS

enum Channel : uint8_t { V1, V2, V3, VPE, I1, I2, I3, IN };
enum class Wiring : uint8_t { OnePhase, ThreePhase4W, ThreePhase3W };

// Marcas (flags) de janela, agregação e frequência.
constexpr uint8_t kFlagNoSync = 0x01;     // sem cruzamentos válidos: duração nominal
constexpr uint8_t kFlagEvent = 0x02;      // houve afundamento, elevação ou interrupção
constexpr uint8_t kFlagAdc = 0x04;        // o driver marcou alguma amostra (CRC, DRDY)
constexpr uint8_t kFlagOverrange = 0x08;  // o driver viu fundo de escala
constexpr uint8_t kFlagPartial = 0x10;    // intervalo de agregação incompleto

constexpr double kClockStepMs = 1000;  // ajuste de relógio acima disso é um salto

// Correção dependente do nível (erro de razão e de fase de um TC, que mudam com a
// corrente): a cada janela, o RMS do canal escolhe, por interpolação linear entre os
// pontos (constante fora deles), um ganho e um atraso adicional para a janela toda.
// O RMS usado é o já corrigido pela escala, sem esta correção (o erro de razão é
// pequeno e a curva é suave: a diferença não muda o ponto escolhido). Só nos canais
// de corrente (I1..IN): begin/reconfigure recusam uma curva num canal de tensão.
constexpr unsigned kLinPoints = 8;
struct Linearity {
  uint8_t n = 0;                 // pontos usados (0 = sem correção)
  float level[kLinPoints] = {};  // RMS do ponto (unidade física), em ordem crescente
  float gain[kLinPoints] = {};   // multiplica o canal nesse nível
  float delayUs[kLinPoints] = {};  // soma-se ao delayUs do canal nesse nível
};

struct ChannelCal {
  float scale = 1;    // unidade física (V ou A) por volt no pino do ADC
  float offset = 0;   // volts no pino que correspondem a zero
  float delayUs = 0;  // atraso do canal (sensor + entrada); positivo = canal atrasado
};  // gravado como está na calibração (cal::Settings): não mudar o leiaute

// Ganho e atraso adicional da curva no nível rms (1 e 0 sem pontos).
void linearityAt(const Linearity &l, float rms, float &gain, float &delayUs);

struct Config {
  float fs = 16000;        // amostras/s de cada canal
  uint16_t osr = 256;      // OSR do sinc3 do ADS131M04 (correção das harmônicas); 0 = sem
  float rcFc = 7958;       // polo do filtro RC da entrada (Hz); 0 = sem correção
  float fNominal = 60;     // 50 → janela de 10 ciclos; 60 → 12 ciclos
  float uDin = 127;        // tensão declarada: fase–N (mono, 4 fios) ou fase–fase (3 fios)
  Wiring wiring = Wiring::ThreePhase4W;
  float dipPct = 90, swellPct = 110, interruptPct = 5, hysteresisPct = 2;
  int64_t epochMsAtSample0 = 0;  // hora (ms UTC) da amostra 0: alinha 10 s, 10 min e 2 h
  uint8_t integrate = 0;         // bit c: canal c é bobina de Rogowski (integrado)
  float integHpHz = 0.5f;        // passa-altas do integrador (Hz)
  ChannelCal cal[kCh];
  Linearity lin[kCh];            // curva de nível por canal (só I1..IN)
};

struct Phasor {
  float re, im;  // valor eficaz (RMS) da componente
};

struct Window {
  uint32_t seq;
  uint64_t start;  // índice da primeira amostra
  uint16_t n;      // amostras desta janela (a próxima começa em start + n)
  float length;    // duração exata em amostras (de cruzamento a cruzamento)
  uint8_t cycles;  // ciclos da janela (nominal quando sem sincronismo)
  uint8_t flags;
  float freq;                  // cycles × fs / length
  float rms[kCh], dc[kCh];
  float rmsLL[kPhases];        // L1–L2, L2–L3, L3–L1
  float harm[kCh][kMaxH + 1];  // subgrupo de cada ordem (RMS); [1] = fundamental
  float thd[kCh];              // % da fundamental (THDS, subgrupos 2..50)
  Phasor fund[kCh];            // fundamental corrigida (fase absoluta na janela)
  float p[kPhases], q1[kPhases], s[kPhases];  // por fase: W, var (fundamental), VA
  float u2, u0;                // desequilíbrio de tensão (%)
};

enum class EventType : uint8_t { Dip, Swell, Interruption };

struct Event {
  EventType type;
  uint8_t channel;    // canal do valor extremo (0..2: L1..L3 ou L12..L31 em 3 fios)
  uint64_t start;     // amostra em que Urms(1/2) cruzou o limiar
  uint32_t duration;  // amostras
  float extremePct;   // residual (afundamento, interrupção) ou máximo (elevação), % de Udin
};

struct Frequency {
  uint64_t start;  // primeira amostra do intervalo de 10 s
  float hz;
  uint16_t cycles;
  uint8_t flags;
};

enum class Level : uint8_t { Cycles150, Min10, Hour2 };

struct Aggregate {
  Level level;
  uint64_t start;   // primeira amostra
  uint32_t samples;
  uint16_t count;   // janelas (150 ciclos, 10 min) ou intervalos de 10 min (2 h)
  uint8_t flags;
  float rms[kCh], rmsLL[kPhases];
  float harm[kCh][kMaxH + 1];
  float thd[kCh];
  float p[kPhases], q1[kPhases], s[kPhases];
  float u2, u0;
};

struct Energy {
  double whImport[kPhases], whExport[kPhases];
  double varhInductive[kPhases], varhCapacitive[kPhases];
};

class Listener {
 public:
  virtual ~Listener() {}
  virtual void onWindow(const Window &) {}
  // Amostras da janela (n linhas de kCh valores físicos, a 1ª começa no cruzamento
  // ascendente da referência), chamado logo antes de onWindow. Para osciloscópio.
  virtual void onSamples(const Window &, const float * /*rows*/, uint32_t /*n*/) {}
  virtual void onEvent(const Event &) {}
  virtual void onFrequency(const Frequency &) {}
  virtual void onAggregate(const Aggregate &) {}
};

class Engine {
 public:
  // buffer: capacity × kCh floats (capacity ≤ kMaxWindow e ≥ 1,5 janela nominal).
  // Devolve false se a configuração não couber.
  bool begin(const Config &config, float *buffer, uint32_t capacity, Listener *listener);
  // Troca a configuração sem zerar a contagem de amostras, a numeração das janelas
  // nem a energia. Só calibração (cal[]) mudou: vale a partir da próxima amostra.
  // Mudou outra coisa: a janela em curso é descartada (salto em start), as
  // agregações abertas saem como parciais e a medição recomeça. O relógio
  // (epochMsAtSample0) não muda aqui: ver setClock. false se não couber.
  bool reconfigure(const Config &config);
  // Acerta o relógio: hora (ms UTC) da amostra 0. Um ajuste menor que kClockStepMs
  // só corrige a hora; um salto fecha as agregações abertas como parciais e
  // realinha as fronteiras de 10 s, 10 min e 2 h.
  void setClock(int64_t epochMsAtSample0);
  // Hora (ms UTC) de uma amostra, pelo relógio atual.
  double utcMs(uint64_t sample) const { return msAt(sample); }
  // Uma amostra dos 8 canais, em volts no pino do ADC. flags: kFlagAdc, kFlagOverrange.
  void push(const float volts[kCh], uint8_t flags);

  const Energy &energy() const { return energy_; }
  uint64_t samples() const { return total_; }
  bool synced() const { return synced_; }
  // Amostras até o integrador assentar depois de (re)começar; janelas até lá saem
  // marcadas (kFlagAdc). 0 sem canal integrado.
  uint32_t integratorSettle() const;

 private:
  struct Acc {
    bool open;
    uint64_t start;
    uint32_t samples;
    uint16_t count;
    uint8_t flags;
    double rms2[kCh], ll2[kPhases], h2[kCh][kMaxH + 1], thd2[kCh];
    double p[kPhases], q1[kPhases], s[kPhases], u2sq, u0sq;
  };

  void crossing(bool rising, double t);
  void halfCycle();
  void closeWindow(uint64_t boundary, uint8_t cycles, uint8_t flags, double tEnd);
  void processWindow(uint32_t n, uint8_t cycles, uint8_t flags, double tStart, double tEnd);
  void aggregate(const Window &w);
  void restart();
  void closeIntervals();
  void alignIntervals();
  void frequencyTick();
  double msAt(uint64_t sample) const;
  uint64_t sampleAtMs(double ms) const;
  static void accClear(Acc &a);
  static void accAdd(Acc &a, const float rms[], const float ll[], const float (*harm)[kMaxH + 1],
                     const float thd[], const float p[], const float q1[], const float s[], float u2, float u0,
                     uint64_t start, uint32_t samples, uint8_t flags);
  void accEmit(Acc &a, Level level);

  Config cfg_;
  Listener *out_ = nullptr;
  float *buf_ = nullptr;
  uint32_t cap_ = 0;
  uint8_t cyclesPerWindow_ = 12;
  uint32_t nominalWindow_ = 3200;
  float nominalHalf_ = 133.3f;

  uint64_t total_ = 0;     // amostras recebidas
  uint64_t bufStart_ = 0;  // índice absoluto de buf_[0]
  uint32_t used_ = 0;      // amostras em buf_
  bool windowOpen_ = false;
  bool synced_ = false;
  uint8_t crossings_ = 0;  // cruzamentos ascendentes desde o início da janela
  uint8_t winFlags_ = 0;
  uint32_t seq_ = 0;

  // referência: passa-baixas de 2ª ordem e detector com histerese
  float b0_ = 0, b1_ = 0, b2_ = 0, a1_ = 0, a2_ = 0, z1_ = 0, z2_ = 0;
  float refDc_ = 0, prevY_ = 0, hyst_ = 0;
  int8_t armed_ = 0;  // +1: abaixo de −hist (espera subida); −1: acima de +hist
  double lastRise_ = -1e18;
  uint8_t plausible_ = 0;

  // Urms(1/2)
  double half2_[kPhases] = {0}, prevHalf2_[kPhases] = {0};
  uint32_t halfN_ = 0, prevHalfN_ = 0;
  bool havePrevHalf_ = false;

  // eventos
  bool dip_ = false, swell_ = false, interr_ = false, eventInWindow_ = false;
  Event dipE_{}, swellE_{}, interrE_{};

  // frequência de 10 s
  uint64_t freqEnd_ = 0, freqStart_ = 0;
  double freqEndMs_ = 0;  // fronteira de 10 s do relógio que freqEnd_ representa
  double freqFirst_ = 0, freqLast_ = 0;
  uint16_t freqCount_ = 0;
  uint8_t freqFlags_ = kFlagPartial;

  // agregação
  Acc acc150_{}, acc10_{}, acc2h_{};
  int64_t idx10_ = 0, idx2h_ = 0;
  bool first10_ = true, first2h_ = true;

  Energy energy_{};
  Window win_{};
  double tStart_ = 0;   // instante (em amostras) em que a janela aberta começou
  float prevRow_[kCh] = {0};  // amostra anterior a buf_[0]: borda esquerda da integração

  // integrador dos canais de Rogowski: y = a·y + g·(x + x₋₁)/2
  double integY_[kCh] = {0}, integX_[kCh] = {0};
  double integA_ = 1, integG_ = 0;
  uint64_t integSettleEnd_ = 0;
};

}  // namespace pq
