"""Protocolo do PRISMA ANALYZER (docs/analyzer/protocolo.md): linhas JSON ``pq_*``.

O aparelho mede ele mesmo, pelo método da IEC 61000-4-30 classe S, e manda
grandezas físicas já calibradas: o app não recalcula nada, só exibe, registra e
acumula. A forma de onda (``pq_wave``) vem sob demanda, para o osciloscópio.
"""
from __future__ import annotations

import base64
from dataclasses import dataclass
import json
import math

import numpy as np

from .measurement import PHASES, Measurement, Power

PROTOCOL = 1
CHANNELS = ("V1", "V2", "V3", "VPE", "I1", "I2", "I3", "IN")

FLAG_NO_SYNC = 0x01
FLAG_EVENT = 0x02
FLAG_ACQUISITION = 0x04
FLAG_OVERRANGE = 0x08
FLAG_PARTIAL = 0x10
FLAG_TEXT = {FLAG_NO_SYNC: "sem sincronismo", FLAG_EVENT: "evento", FLAG_ACQUISITION: "falha de aquisição",
             FLAG_OVERRANGE: "saturação", FLAG_PARTIAL: "intervalo parcial"}
EVENT_TEXT = {"dip": "Afundamento", "swell": "Elevação", "interruption": "Interrupção"}
LEVELS = ("150c", "10min", "2h")


def flag_text(flags: int) -> str:
    return ", ".join(text for bit, text in FLAG_TEXT.items() if flags & bit)


@dataclass(frozen=True)
class AnalyzerInfo:
    firmware: str
    protocol: int
    fs: float
    f_nominal: float
    udin: float
    wiring: str
    pga_v: int
    pga_i: int


@dataclass(frozen=True)
class AnalyzerWindow:
    """Janela de 10/12 ciclos. Fasores fundamentais em RMS, fase absoluta na janela."""
    seq: int
    start: int
    n: int
    duration_s: float
    cycles: int
    flags: int
    frequency_hz: float
    v: tuple[float, ...]       # V1 V2 V3 VPE
    i: tuple[float, ...]       # I1 I2 I3 IN
    vll: tuple[float, ...]     # V12 V23 V31
    thd_v: tuple[float, ...]
    thd_i: tuple[float, ...]
    p: tuple[float, ...]
    q1: tuple[float, ...]
    s: tuple[float, ...]
    u2: float
    u0: float
    fund: tuple[complex, ...]  # V1 V2 V3 VPE I1 I2 I3 IN


@dataclass(frozen=True)
class AnalyzerAggregate:
    level: str
    start: int
    samples: int
    count: int
    flags: int
    v: tuple[float, ...]
    i: tuple[float, ...]
    vll: tuple[float, ...]
    thd_v: tuple[float, ...]
    thd_i: tuple[float, ...]
    p: tuple[float, ...]
    q1: tuple[float, ...]
    s: tuple[float, ...]
    u2: float
    u0: float
    h_v: tuple[tuple[float, ...], ...]  # 3 fases × harmônicas 1..50 (RMS)
    h_i: tuple[tuple[float, ...], ...]

    def harmonic_percent(self, phase: int = 0, current: bool = False) -> list[float]:
        """Harmônicas 1..50 em % da fundamental (o índice 0 é a fundamental, 100 %)."""
        h = (self.h_i if current else self.h_v)[phase]
        return [x / h[0] * 100 for x in h] if h[0] > 0 else []


@dataclass(frozen=True)
class AnalyzerEvent:
    kind: str
    channel: int
    start: int
    duration_ms: float
    extreme_pct: float

    def describe(self) -> str:
        name = EVENT_TEXT.get(self.kind, self.kind)
        which = "máximo" if self.kind == "swell" else "residual"
        return (f"{name} em V{self.channel + 1}: {which} {self.extreme_pct:.1f} % de Udin, "
                f"{self.duration_ms:.0f} ms")


@dataclass(frozen=True)
class AnalyzerFrequency:
    start: int
    hz: float
    cycles: int
    flags: int


@dataclass(frozen=True)
class AnalyzerWave:
    """Forma de onda de 2 ciclos dos 8 canais (valores físicos), a partir do cruzamento de V1."""
    seq: int
    start: int
    fs: float
    values: np.ndarray  # n × 8


ANALYZER_TYPES = (AnalyzerInfo, AnalyzerWindow, AnalyzerAggregate, AnalyzerEvent, AnalyzerFrequency, AnalyzerWave)


def _num(payload: dict, key: str) -> float:
    value = payload.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"pq: campo '{key}' deve ser numérico")
    return float(value)


def _int(payload: dict, key: str, low: int = 0, high: int = 2 ** 63) -> int:
    value = payload.get(key)
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ValueError(f"pq: campo '{key}' deve ser inteiro entre {low} e {high}")
    return value


def _vec(payload: dict, key: str, n: int) -> tuple[float, ...]:
    value = payload.get(key)
    if not isinstance(value, list) or len(value) != n:
        raise ValueError(f"pq: campo '{key}' deve ter {n} valores")
    return tuple(_num({key: x}, key) for x in value)


def _common(payload: dict) -> dict:
    return {"v": _vec(payload, "v", 4), "i": _vec(payload, "i", 4), "vll": _vec(payload, "vll", 3),
            "thd_v": _vec(payload, "thd_v", 3), "thd_i": _vec(payload, "thd_i", 3), "p": _vec(payload, "p", 3),
            "q1": _vec(payload, "q1", 3), "s": _vec(payload, "s", 3), "u2": _num(payload, "u2"),
            "u0": _num(payload, "u0")}


def parse_analyzer(payload: dict):
    kind = payload.get("type")
    if kind == "pq_window":
        fund = payload.get("fund")
        if not isinstance(fund, list) or len(fund) != 8 or any(not isinstance(x, list) or len(x) != 2 for x in fund):
            raise ValueError("pq_window: 'fund' deve ter 8 pares [re, im]")
        return AnalyzerWindow(
            _int(payload, "seq"), _int(payload, "start"), _int(payload, "n", 1, 65535), _num(payload, "dur"),
            _int(payload, "cycles", 0, 255), _int(payload, "flags", 0, 255), _num(payload, "hz"), **_common(payload),
            fund=tuple(complex(_num({"x": re}, "x"), _num({"x": im}, "x")) for re, im in fund))
    if kind == "pq_agg":
        level = payload.get("level")
        if level not in LEVELS:
            raise ValueError("pq_agg: nível desconhecido")
        harmonics = []
        for key in ("h_v", "h_i"):
            rows = payload.get(key)
            if not isinstance(rows, list) or len(rows) != 3:
                raise ValueError(f"pq_agg: '{key}' deve ter 3 fases")
            harmonics.append(tuple(_vec({key: row}, key, 50) for row in rows))
        return AnalyzerAggregate(level, _int(payload, "start"), _int(payload, "samples"),
                                 _int(payload, "count", 0, 65535), _int(payload, "flags", 0, 255),
                                 **_common(payload), h_v=harmonics[0], h_i=harmonics[1])
    if kind == "pq_event":
        event = payload.get("kind")
        if event not in EVENT_TEXT:
            raise ValueError("pq_event: tipo desconhecido")
        return AnalyzerEvent(event, _int(payload, "channel", 0, 2), _int(payload, "start"),
                             _num(payload, "duration_ms"), _num(payload, "extreme_pct"))
    if kind == "pq_freq":
        return AnalyzerFrequency(_int(payload, "start"), _num(payload, "hz"), _int(payload, "cycles", 0, 65535),
                                 _int(payload, "flags", 0, 255))
    if kind == "pq_wave":
        n = _int(payload, "n", 1, 4096)
        scale = np.array(_vec(payload, "scale", 8))
        data = payload.get("data")
        try:
            raw = base64.b64decode(data, validate=True) if isinstance(data, str) else b""
        except ValueError as exc:
            raise ValueError("pq_wave: 'data' não é base64") from exc
        if len(raw) != n * 16:
            raise ValueError("pq_wave: tamanho de 'data' incompatível com n")
        values = np.frombuffer(raw, dtype="<i2").reshape(n, 8).astype(float) * scale
        return AnalyzerWave(_int(payload, "seq"), _int(payload, "start"), _num(payload, "fs"), values)
    if kind == "pq_info":
        firmware = payload.get("firmware")
        wiring = payload.get("wiring")
        if not isinstance(firmware, str) or len(firmware) > 40 or wiring not in ("1p", "3w", "4w"):
            raise ValueError("pq_info inválido")
        return AnalyzerInfo(firmware, _int(payload, "protocol", 1, 255), _num(payload, "fs"),
                            _num(payload, "f_nominal"), _num(payload, "udin"), wiring,
                            _int(payload, "pga_v", 1, 128), _int(payload, "pga_i", 1, 128))
    raise ValueError(f"Mensagem do ANALYZER desconhecida: {kind}")


def command(name: str, **args) -> bytes:
    """Linha de comando para o aparelho, ex.: ``command("wave", every=2)``."""
    return (json.dumps({"cmd": name, **args}, separators=(",", ":")) + "\n").encode("ascii")


def analyzer_measurement(window: AnalyzerWindow, harmonic_percent: list[float] | None = None) -> Measurement:
    """A janela do aparelho no formato das telas do app (fasores em valor de pico, como em ``analyze``)."""
    root2 = math.sqrt(2)
    phasors = {p: window.fund[k] * root2 for k, p in enumerate(PHASES)}
    current_phasors = {p: window.fund[4 + k] * root2 for k, p in enumerate(PHASES)}
    power = {}
    for k, phase in enumerate(PHASES):
        s = window.s[k]
        power[phase] = Power(window.p[k], window.q1[k], s,
                             float(np.clip(window.p[k] / s, -1, 1)) if s > 1e-12 else None)
    return Measurement(
        rms=dict(zip(PHASES, window.v[:3])), phasors=phasors, harmonic_percent=list(harmonic_percent or []),
        frequency_hz=window.frequency_hz, thd_percent=window.thd_v[0],
        current_rms=dict(zip(PHASES, window.i[:3])), power=power, window="IEC 61000-4-30",
        current_phasors=current_phasors)


__all__ = ["ANALYZER_TYPES", "AnalyzerAggregate", "AnalyzerEvent", "AnalyzerFrequency", "AnalyzerInfo",
           "AnalyzerWave", "AnalyzerWindow", "CHANNELS", "PROTOCOL", "analyzer_measurement", "command",
           "flag_text", "parse_analyzer"]
