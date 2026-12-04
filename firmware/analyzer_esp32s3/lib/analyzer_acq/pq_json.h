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
// Host → aparelho:
//   {"cmd":"info"}            reenvia pq_info
//   {"cmd":"wave","every":N}  forma de onda a cada N janelas (0 desliga)
#include <stddef.h>
#include <stdint.h>

#include "pq_core.h"

namespace pqjson {

constexpr unsigned kProtocol = 1;    // versão do protocolo do ANALYZER
constexpr size_t kMaxLine = 8192;    // a maior é pq_wave (~5,9 KB) ou pq_agg (~4 KB)
constexpr unsigned kWavePoints = 400;  // a forma de onda é decimada até caber nisso

struct Info {
  const char *firmware;
  float fs, fNominal, uDin;
  pq::Wiring wiring;
  uint8_t pgaV, pgaI;
};

size_t info(const Info &i, char *out, size_t capacity);
size_t window(const pq::Window &w, float fs, char *out, size_t capacity);
size_t aggregate(const pq::Aggregate &a, char *out, size_t capacity);
size_t event(const pq::Event &e, float fs, char *out, size_t capacity);
size_t frequency(const pq::Frequency &f, char *out, size_t capacity);
// Os 2 primeiros ciclos da janela (ou menos, se a janela for curta), decimados até
// kWavePoints, como int16 por canal com escala própria, em base64.
size_t wave(const pq::Window &w, const float *rows, uint32_t n, float fs, char *out, size_t capacity);

enum class Cmd : uint8_t { None, Info, Wave };
struct Command {
  Cmd cmd = Cmd::None;
  int32_t every = 0;
};
// Lê uma linha de comando do host. false se não for um comando conhecido.
bool parseCommand(const char *line, Command &out);

}  // namespace pqjson
