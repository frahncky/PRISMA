#pragma once
// Roteamento das linhas JSON do ANALYZER para tópicos MQTT (sem Arduino: testado no PC).
//
// As mensagens são as mesmas da USB e do TCP (docs/analyzer/protocolo.md), sem o CR LF.
// Tópico: <prefixo>/<série>/<sufixo>, com a série = MAC de fábrica (12 dígitos hex).
//
//   pq_info                 info            QoS 1, retido
//   pq_config               config          QoS 1, retido
//   pq_sensor               sensor/<porta>  QoS 1, retido
//   pq_agg  level 10min/2h  agg/10min, agg/2h   QoS 1
//   pq_agg  level 150c      agg/150c        QoS 0 (só com Options::agg3s)
//   pq_event                event           QoS 1
//   pq_freq                 freq            QoS 0
//   pq_window               window          QoS 0 (só com Options::windows)
//   pq_selftest, status     selftest, status    QoS 0, no máximo 1 a cada slowPeriodMs
//   pq_wave, pq_ack e o resto: não publica (são respostas a quem pediu pela USB/TCP).
//
// O aparelho só publica: nenhum tópico é assinado, então nada pela rede muda a medição.
#include <cstddef>
#include <cstdint>

namespace iot {

struct Options {
  bool windows = false;            // pq_window, 5 por segundo
  bool agg3s = false;              // pq_agg de 150/180 ciclos (3 s), com harmônicas
  uint32_t slowPeriodMs = 60000;   // status e pq_selftest
};

struct Route {
  char suffix[24];
  uint8_t qos;
  bool retain;
};

class Router {
 public:
  explicit Router(const Options &o = Options()) : o_(o) {}
  // Uma linha (com ou sem CR LF no fim). nowMs: relógio monotônico em ms.
  // Devolve false quando a linha não vai para o MQTT.
  bool route(const char *line, size_t len, uint32_t nowMs, Route &r);

 private:
  bool slow(uint32_t &last, bool &sent, uint32_t nowMs);
  Options o_;
  uint32_t lastStatus_ = 0, lastSelfTest_ = 0;
  bool statusSent_ = false, selfTestSent_ = false;
};

// "<prefixo>/<série>/<sufixo>"; 0 se não couber.
size_t topic(const char *prefix, const char *serial, const char *suffix, char *out, size_t cap);

// Tamanho da linha sem o CR LF do fim (o payload publicado).
size_t payloadLen(const char *line, size_t len);

// Chama fn(linha, tamanho) para cada linha terminada em LF de um bloco (o resto, sem LF, é ignorado).
template <class F>
void forEachLine(const uint8_t *data, size_t len, F fn) {
  size_t start = 0;
  for (size_t i = 0; i < len; ++i) {
    if (data[i] == 0x0A) {
      fn(reinterpret_cast<const char *>(data + start), i + 1 - start);
      start = i + 1;
    }
  }
}

}  // namespace iot
