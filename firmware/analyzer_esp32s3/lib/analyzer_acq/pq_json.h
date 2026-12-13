#pragma once
// Protocolo do PRISMA ANALYZER: linhas JSON (ASCII, uma por mensagem, terminadas
// em \r\n), nos dois sentidos. Especificação: docs/analyzer/protocolo.md.
//
// Aparelho → host (valores físicos: V, A, W, var, VA, Hz, %):
//   pq_info    identificação e configuração (na partida e no comando "info")
//   pq_window  janela de 10/12 ciclos
//   pq_agg     150/180 ciclos, 10 min, 2 h (com harmônicas 1..50)
//   pq_event   afundamento, elevação, interrupção
//   pq_freq    frequência de 10 s
//   pq_wave    forma de onda de 2 ciclos dos 8 canais (sob demanda)
//   status     diagnóstico (a cada 5 s)
//   pq_config  calibração e configuração de medição (comando "config" e depois de mudar)
//   pq_ack     resposta a um comando que muda o aparelho
//   pq_sensor  identificação do sensor de corrente de um conector (rev B: na troca e no comando "sensors")
//   pq_selftest  autoteste dos canais 4–7 dos ADS131M08 (rev B, a cada 5 s)
// Host → aparelho (uma linha JSON por comando, até 127 caracteres):
//   {"cmd":"info"}                     reenvia pq_info
//   {"cmd":"wave","every":N}           forma de onda a cada N janelas (0 desliga)
//   {"cmd":"config"}                   manda pq_config
//   {"cmd":"sensors"}                  manda pq_sensor dos 4 conectores (rev B)
// Só pela USB (mudam o aparelho; pela rede o firmware responde pq_ack com erro):
//   {"cmd":"set","ch":C,"scale":S,"offset":O,"delay_us":D,"pga":G}   canal C (0..7), qualquer subconjunto
//   {"cmd":"set","ch":C,"rogowski":1}  corrente C (4..7) vem de bobina de Rogowski (0 = TC)
//   {"cmd":"set","ch":C,"from_sensor":1}  corrente C pela EEPROM do sensor (scale = ganho da entrada)
//   {"cmd":"set","ch":C,"from_sensor":0,"scale":S}  volta à escala do sistema (exige scale)
//   {"cmd":"set","div_tc":K}           coeficiente térmico do divisor de tensão (ppm/°C)
//   {"cmd":"set","f_nominal":F,"udin":U,"wiring":"4w"}      configuração de medição
//   {"cmd":"save","id":"CERT-123"}     grava na flash (vale na próxima partida)
//   {"cmd":"defaults"}                 volta aos valores nominais (sem gravar)
//   {"cmd":"time","unix_ms":T}         acerta o relógio (ms UTC)
//   {"cmd":"sensor_data","off":O,"hex":"64 dígitos"}  32 bytes do registro do sensor (O = 0, 32, 64, 96)
//   {"cmd":"sensor_write","port":P,"rom":"16 dígitos"}  grava os 128 bytes no sensor do conector P (rev B)
#include <math.h>
#include <stddef.h>
#include <stdint.h>

#include "analyzer_cal.h"
#include "pq_core.h"
#include "selftest.h"
#include "sensor_link.h"

namespace pqjson {

constexpr unsigned kProtocol = 1;    // versão do protocolo do ANALYZER
constexpr size_t kMaxLine = 8192;    // a maior é pq_wave (~5,9 KB) ou pq_agg (~4 KB)
constexpr unsigned kWavePoints = 400;  // a forma de onda é decimada até caber nisso

struct Info {
  const char *firmware;
  float fs, fNominal, uDin;
  pq::Wiring wiring;
  uint8_t pgaV, pgaI;
  const char *clock = "none";  // none, host ou ntp
  bool calibrated = false;     // calibração lida da flash
  const char *calId = "";
  const uint8_t *pga = nullptr;  // ganho dos 8 canais (opcional)
  const char *serial = "";      // número de série (MAC de fábrica, 12 dígitos hex); "" = não sai
  uint32_t boot = 0;            // contador de partidas (NVS): a HMI distingue o reinício; 0 = não sai
};

size_t info(const Info &i, char *out, size_t capacity);
// utcMs: hora UTC (ms) da primeira amostra; negativo = relógio não acertado (sem "utc").
size_t window(const pq::Window &w, float fs, char *out, size_t capacity, double utcMs = -1);
size_t aggregate(const pq::Aggregate &a, char *out, size_t capacity, double utcMs = -1);
size_t event(const pq::Event &e, float fs, char *out, size_t capacity, double utcMs = -1);
size_t frequency(const pq::Frequency &f, char *out, size_t capacity, double utcMs = -1);
// saved: os valores em uso são os gravados na flash. applied/fx: a calibração aplicada
// (cal::apply) para o fundo de escala e os canais com problema; nullptr = só s.
size_t config(const cal::Settings &s, bool saved, char *out, size_t capacity, const pq::Config *applied = nullptr,
              cal::Effect fx = {});
size_t ack(const char *cmd, const char *error, char *out, size_t capacity);  // error nullptr = ok
// Liga/desliga (rev F): event "button" (toque curto), "off" (o pack desliga em inS),
// "cancel" ou "refused" (why), "hmi" (tela ligada ou desligada: on). why nullptr = sem.
size_t power(const char *event, const char *why, int inS, int on, char *out, size_t capacity);
// Estado do conector port (0..3) de I1, I2, I3, IN.
size_t sensorPort(unsigned port, const sensor::Port &p, char *out, size_t capacity);
// Autoteste da rev B (a cada 5 s): temperaturas, referências, g = r_cal/ref, offset e ruído.
size_t selfTest(const selftest::SelfTest &t, const cal::Settings &s, char *out, size_t capacity);
// Os 2 primeiros ciclos da janela (ou menos, se a janela for curta), decimados até
// kWavePoints, como int16 por canal com escala própria, em base64.
size_t wave(const pq::Window &w, const float *rows, uint32_t n, float fs, char *out, size_t capacity);

enum class Cmd : uint8_t {
  None, Info, Wave, Config, Set, Save, Defaults, Time, Sensors, SensorData, SensorWrite, Power, Hmi
};
struct Command {
  Cmd cmd = Cmd::None;
  int32_t every = 0;
  int8_t ch = -1;  // set: canal 0..7
  float scale = NAN, offset = NAN, delayUs = NAN, fNominal = NAN, uDin = NAN;  // NAN = não veio
  uint8_t wiring = 0;                                                         // 0 = não veio
  uint8_t pga = 0;                                                            // 0 = não veio
  int8_t rogowski = -1;                                                       // -1 = não veio
  int8_t fromSensor = -1;                                                     // -1 = não veio
  float divTc = NAN;                                                          // NAN = não veio
  char id[cal::kIdLen] = {};
  int64_t unixMs = -1;
  // sensor_data: 32 bytes a partir de off; sensor_write: conector e ROM esperada.
  static constexpr size_t kChunk = 32;
  uint8_t off = 0;
  uint8_t data[kChunk] = {};
  int8_t port = -1;
  uint64_t rom = 0;
  int8_t flag = -1;  // power: off (1 desliga, 0 cancela); hmi: on (0 ou 1)
};

// Registro do sensor montado pelos sensor_data até o sensor_write (só pela USB).
class SensorUpload {
 public:
  // Guarda o pedaço (o mesmo off de novo substitui). Começar de novo: off 0 apaga o resto.
  void add(const Command &c);
  // nullptr se os 4 pedaços chegaram e o registro é válido; senão o motivo.
  const char *ready() const;
  const uint8_t *raw() const { return raw_; }
  void clear() { have_ = 0; }

 private:
  uint8_t raw_[sensor::kSize] = {};
  uint8_t have_ = 0;  // bit k: pedaço k (off = 32·k)
};
// Lê uma linha de comando do host. false se não for um comando conhecido ou bem formado.
bool parseCommand(const char *line, Command &out);
// Aplica um "set" à calibração. nullptr se ficou válida; senão o motivo (s não muda).
const char *applySet(const Command &c, cal::Settings &s);
const char *cmdName(Cmd c);

}  // namespace pqjson
