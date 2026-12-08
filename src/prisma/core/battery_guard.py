"""Desligamento controlado do computador da tela com a bateria do ANALYZER no fim.

No aparelho, o Raspberry Pi roda o app em modo quiosque e é alimentado pela mesma
bateria (placa 01). Se a bateria acabar com o Pi ligado, o cartão SD pode corromper.
Com ``--desligar-bateria``, o quiosque desliga o sistema quando a bateria fica em
``threshold`` % ou menos, sem fonte ligada:

- só arma depois de ``confirm`` linhas de estado seguidas abaixo do limiar (uma
  leitura ruim ou um pico de corrente não desligam nada);
- arma uma contagem de ``countdown_s`` segundos, mostrada no painel;
- a fonte ligada (ou a carga acima do limiar) durante a contagem cancela;
- se as linhas de estado param durante a contagem, ela continua: o ESP pode ter
  caído junto com a bateria.
"""
from __future__ import annotations

import subprocess
import sys

from .analyzer import BatteryState
from .analyzer_diagnostics import BATTERY_CRITICAL

THRESHOLD = BATTERY_CRITICAL
CONFIRM = 3          # linhas de estado (a cada 5 s): 15 s abaixo do limiar
COUNTDOWN_S = 60.0


def poweroff_command(platform: str = sys.platform) -> list[str]:
    if platform == "win32":
        return ["shutdown", "/s", "/t", "0"]
    return ["systemctl", "poweroff"]  # Raspberry Pi OS: o usuário da sessão local pode (polkit)


class ShutdownGuard:
    def __init__(self, threshold: float = THRESHOLD, confirm: int = CONFIRM, countdown_s: float = COUNTDOWN_S) -> None:
        self.threshold = threshold
        self.confirm = confirm
        self.countdown_s = countdown_s
        self._streak = 0
        self._deadline: float | None = None
        self._fired = False

    def critical(self, bat: BatteryState | None) -> bool:
        return bool(bat and bat.on_battery and bat.percent is not None and bat.percent <= self.threshold)

    def update(self, bat: BatteryState | None, now_s: float) -> str:
        """Uma linha de estado. Devolve "armed", "cancelled" ou ""."""
        if self._fired:
            return ""
        if not self.critical(bat):
            self._streak = 0
            if self._deadline is not None:
                self._deadline = None
                return "cancelled"
            return ""
        self._streak += 1
        if self._deadline is None and self._streak >= self.confirm:
            self._deadline = now_s + self.countdown_s
            return "armed"
        return ""

    def remaining(self, now_s: float) -> float | None:
        """Segundos até desligar (None: não armado)."""
        if self._deadline is None or self._fired:
            return None
        return max(0.0, self._deadline - now_s)

    def due(self, now_s: float) -> bool:
        """True uma vez só, quando a contagem acaba."""
        if self._deadline is None or self._fired or now_s < self._deadline:
            return False
        self._fired = True
        return True

    def notice(self, now_s: float) -> str:
        left = self.remaining(now_s)
        if left is None:
            return ""
        return (f"Bateria no fim: o sistema desliga em {left:.0f} s para proteger o cartão. "
                "Ligue a fonte para cancelar.")


def power_off(runner=subprocess.Popen) -> str:
    """Pede ao sistema para desligar. Devolve "" ou o erro."""
    command = poweroff_command()
    try:
        runner(command)
    except OSError as exc:
        return f"{' '.join(command)}: {exc}"
    return ""


__all__ = ["COUNTDOWN_S", "CONFIRM", "THRESHOLD", "ShutdownGuard", "power_off", "poweroff_command"]
