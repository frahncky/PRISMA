#include "button.h"

namespace btn {

Press Button::feed(bool down, uint32_t nowMs) {
  if (!started_) {  // o nível da partida vale como estável; apertado = ainda do toque que ligou
    started_ = true;
    raw_ = stable_ = down;
    rawSince_ = nowMs;
    armed_ = !down;
    return Press::None;
  }
  if (down != raw_) {
    raw_ = down;
    rawSince_ = nowMs;
  }
  if (raw_ != stable_ && nowMs - rawSince_ >= kDebounceMs) {
    stable_ = raw_;
    if (stable_) {
      downSince_ = rawSince_;
      longSent_ = false;
    } else {
      const bool shortPress = armed_ && !longSent_;
      armed_ = true;
      if (shortPress) return Press::Short;
    }
  }
  if (stable_ && armed_ && !longSent_ && nowMs - downSince_ >= kLongMs) {
    longSent_ = true;
    return Press::Long;
  }
  return Press::None;
}

}  // namespace btn
