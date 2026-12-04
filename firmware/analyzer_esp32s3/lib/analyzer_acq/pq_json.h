#pragma once
// Linhas JSON dos resultados do núcleo de medição (saída de bancada do PRISMA
// ANALYZER, uma linha por resultado, terminada em \r\n). Valores em unidades
// físicas: V, A, W, var, VA, Hz, %. Devolvem o tamanho escrito, ou 0 se não couber.
//
//   {"type":"pq_window", ...}  janela de 10/12 ciclos (sem harmônicas)
//   {"type":"pq_agg", ...}     150/180 ciclos, 10 min, 2 h (com harmônicas 1..50)
//   {"type":"pq_event", ...}   afundamento, elevação, interrupção
//   {"type":"pq_freq", ...}    frequência de 10 s
#include <stddef.h>

#include "pq_core.h"

namespace pqjson {

constexpr size_t kMaxLine = 6144;  // a maior é a agregação com 6 × 50 harmônicas

size_t window(const pq::Window &w, char *out, size_t capacity);
size_t aggregate(const pq::Aggregate &a, char *out, size_t capacity);
size_t event(const pq::Event &e, float fs, char *out, size_t capacity);
size_t frequency(const pq::Frequency &f, char *out, size_t capacity);

}  // namespace pqjson
