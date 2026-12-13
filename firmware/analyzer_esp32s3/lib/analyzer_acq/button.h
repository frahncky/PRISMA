#pragma once
// Botão liga/desliga da rev F (IO48, pelo BAT54W do QON do BQ25895; baixo = apertado).
// Ver hardware/analyzer/placa_principal/REV_F.md.
//
// O mesmo botão tira o BQ25895 do modo de transporte (QON baixo por ~1 s). Quem segura o
// botão para ligar ainda o segura quando o S3 parte: um toque só conta depois de o botão
// ser visto solto, senão o toque longo desligaria o aparelho de novo.
//
// Toque curto: solto antes de kLongMs. Toque longo: kLongMs apertado (sai sem esperar
// soltar, uma vez por toque). Bem abaixo do tQON_RST do BQ25895 (QON baixo por ~15 s
// reinicia o sistema pelo BATFET [conferir]), que fica como saída para um S3 travado.
// Sem Arduino: testado no PC (acq_check button).
#include <stdint.h>

namespace btn {

constexpr uint32_t kDebounceMs = 30;
constexpr uint32_t kLongMs = 3000;

enum class Press : uint8_t { None, Short, Long };

class Button {
 public:
  // down: nível de agora (true = apertado). Chamar a cada volta do laço.
  Press feed(bool down, uint32_t nowMs);
  bool down() const { return stable_; }

 private:
  bool started_ = false, raw_ = false, stable_ = false, armed_ = false, longSent_ = false;
  uint32_t rawSince_ = 0, downSince_ = 0;
};

}  // namespace btn
