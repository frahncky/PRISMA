"""Protocolo do PRISMA ANALYZER (docs/analyzer/protocolo.md): linhas JSON ``pq_*``.

O aparelho mede ele mesmo, pelo método da IEC 61000-4-30 classe S, e manda
grandezas físicas já calibradas: o app não recalcula nada, só exibe, registra e
acumula. A forma de onda (``pq_wave``) vem sob demanda, para o osciloscópio.

A calibração fica no aparelho (``pq_config``). ``propose_calibration`` calcula os
coeficientes novos a partir de janelas medidas com uma referência conhecida; o app
manda ``set`` e ``save`` pela USB (pela rede o aparelho recusa).
"""
from __future__ import annotations

import base64
import cmath
from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
import math
import re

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
CLOCKS = ("none", "host", "ntp", "rtc")
WIRING_NAMES = ("1p", "3w", "4w")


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
    clock: str = "none"        # none, host, ntp ou rtc (DS3231 com bateria)
    calibrated: bool = False   # calibração gravada no aparelho (e medida no ganho em uso)
    cal_id: str = ""
    pga: tuple[int, ...] = ()  # ganho dos 8 canais (firmware ≥ 0.4)
    serial: str = ""           # número de série: MAC de fábrica do ESP32-S3, 12 dígitos hex (firmware ≥ 0.13)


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
    utc_ms: float | None = None  # hora UTC da primeira amostra (relógio do aparelho acertado)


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
    utc_ms: float | None = None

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
    utc_ms: float | None = None

    def describe(self) -> str:
        name = EVENT_TEXT.get(self.kind, self.kind)
        which = "máximo" if self.kind == "swell" else "residual"
        when = ""
        if self.utc_ms is not None:
            stamp = datetime.fromtimestamp(self.utc_ms / 1000, timezone.utc)
            when = f" em {stamp:%Y-%m-%d %H:%M:%S}.{stamp.microsecond // 1000:03d} UTC"
        return (f"{name} em V{self.channel + 1}: {which} {self.extreme_pct:.1f} % de Udin, "
                f"{self.duration_ms:.0f} ms{when}")


@dataclass(frozen=True)
class AnalyzerFrequency:
    start: int
    hz: float
    cycles: int
    flags: int
    utc_ms: float | None = None


@dataclass(frozen=True)
class AnalyzerWave:
    """Forma de onda de 2 ciclos dos 8 canais (valores físicos), a partir do cruzamento de V1."""
    seq: int
    start: int
    fs: float
    values: np.ndarray  # n × 8


@dataclass(frozen=True)
class AnalyzerConfig:
    """Calibração e configuração em uso no aparelho."""
    saved: bool                  # igual à gravada na flash
    cal_id: str
    cal_utc_ms: int              # 0 = gravada sem relógio
    f_nominal: float
    udin: float
    wiring: str
    scale: tuple[float, ...]     # 8 canais: unidade física por volt no pino
    offset: tuple[float, ...]    # volts no pino
    delay_us: tuple[float, ...]  # atraso do canal
    pga: tuple[int, ...] = ()       # ganho do PGA em uso (firmware ≥ 0.4)
    cal_pga: tuple[int, ...] = ()   # ganho em que a escala de cada canal foi medida
    range: tuple[float, ...] = ()   # fundo de escala em RMS de seno (V ou A), com o ganho em uso
    rogowski: tuple[bool, ...] = ()      # canal vem de bobina de Rogowski (firmware ≥ 0.5)
    cal_rogowski: tuple[bool, ...] = ()  # era bobina quando a escala foi medida
    # Calibração v3 (firmware ≥ 0.7)
    from_sensor: tuple[bool, ...] = ()   # corrente pela EEPROM do sensor (scale = ganho da entrada, V/V)
    missing: tuple[bool, ...] = ()       # pelo sensor, sem sensor identificado: o canal mede 0
    changed: tuple[bool, ...] = ()       # pelo sistema, com outro sensor no lugar do da calibração
    cal_rom: tuple[str, ...] = ()        # ROM do sensor de cada conector na gravação ("" = nenhum)
    div_tc: float = 0.0                  # coeficiente térmico do divisor (ppm/°C)
    t_cal: tuple[float | None, ...] = ()  # °C (tensão, corrente) na gravação; None = sem medida
    r_cal: tuple[float, ...] = ()        # referência lida na gravação (V no pino); 0 = sem medida
    lin_points: tuple[int, ...] = ()     # pontos da correção por corrente do sensor em uso (0 = sem)
    overrange: tuple[bool, ...] = ()     # pelo sensor, com i_max acima do fundo de escala (firmware ≥ 0.12)

    def sensor_mismatch(self) -> list[int]:
        """Canais cuja escala foi medida com outro tipo de sensor (TC × Rogowski).

        Canais pelo sensor ficam de fora: o tipo vem da EEPROM."""
        return [c for c, (r, k) in enumerate(zip(self.rogowski, self.cal_rogowski))
                if r != k and not (self.from_sensor and self.from_sensor[c])]

    def sensor_missing(self) -> list[int]:
        return [c for c, x in enumerate(self.missing) if x]

    def sensor_changed(self) -> list[int]:
        return [c for c, x in enumerate(self.changed) if x]

    def sensor_overrange(self) -> list[int]:
        return [c for c, x in enumerate(self.overrange) if x]

    def gain_mismatch(self) -> list[int]:
        """Canais cuja escala foi medida em outro ganho: precisam de nova calibração."""
        return [c for c, (g, k) in enumerate(zip(self.pga, self.cal_pga)) if g != k]

    def range_at(self, channel: int, gain: int) -> float | None:
        """Fundo de escala (RMS) do canal se o ganho for ``gain``."""
        if not self.range or not self.pga:
            return None
        return self.range[channel] * self.pga[channel] / gain


@dataclass(frozen=True)
class AnalyzerAck:
    cmd: str
    ok: bool
    error: str = ""


@dataclass(frozen=True)
class AnalyzerPower:
    """Liga/desliga da rev F (``pq_power``): botão, modo de transporte e chave da tela."""
    event: str        # button, off, cancel, refused, hmi
    why: str = ""
    in_s: int = -1    # off: segundos até o pack desligar
    on: int = -1      # hmi: 1 tela ligada, 0 desligada

    def describe(self) -> str:
        if self.event == "off":
            return f"O aparelho desliga em {self.in_s} s (modo de transporte). Toque no botão para cancelar."
        if self.event == "cancel":
            return f"Desligamento cancelado ({self.why})." if self.why else "Desligamento cancelado."
        if self.event == "refused":
            return f"O aparelho não desligou: {self.why}."
        if self.event == "hmi":
            return "Tela ligada." if self.on == 1 else "Tela desligada; a medição continua."
        return "Toque curto no botão liga/desliga."


POWER_EVENTS = ("button", "off", "cancel", "refused", "hmi")
SENSOR_STATES = ("empty", "short", "foreign", "invalid", "identified", "bus_error")
SENSOR_TYPES = ("ct_voltage", "ct_current", "rogowski", "rogowski_integrated")


@dataclass(frozen=True)
class AnalyzerSensor:
    """Identificação do sensor de corrente de um conector (``pq_sensor``, placa rev B)."""
    port: int                 # 0..3 = I1, I2, I3, IN
    channel: int              # 4..7
    state: str                # SENSOR_STATES
    rom: str = ""             # ROM 1-Wire (16 dígitos hex): número de série eletrônico
    why: str = ""             # motivo, quando não identificado
    sensor: str = ""          # SENSOR_TYPES (só identificado)
    model: str = ""
    cert: str = ""
    cal_utc: int = 0
    ratio: float = 0.0
    delay_us: float = 0.0
    f_ref: int = 0
    i_nom: float = 0.0
    i_max: float = 0.0
    class_pct: float = 0.0
    pga: int = 0
    points: int = 0

    @property
    def identified(self) -> bool:
        return self.state == "identified"


@dataclass(frozen=True)
class AnalyzerSelfTest:
    """Autoteste dos canais 4–7 dos ADS131M08 (``pq_selftest``, placa rev B, a cada 5 s).

    Índice 0 = lado da tensão (isolado), 1 = lado da corrente. ``None`` = sem medida."""
    blocks: int                               # blocos de 0,1 s recebidos desde a partida
    bad: int                                  # amostras descartadas (CRC, DRDY)
    temp: tuple[float | None, ...]            # °C pelo NTC
    ref: tuple[float | None, ...]             # ADR4525 ÷ 3 no pino (V), filtrado (minutos)
    gain: tuple[float | None, ...]            # g = r_cal / ref (1 = como na calibração)
    offset_uv: tuple[float | None, ...]       # canais em curto: V6, V7, I6, I7 (µV)
    noise_uv: tuple[float | None, ...]        # desvio padrão dos mesmos (µV RMS)


ANALYZER_TYPES = (AnalyzerInfo, AnalyzerWindow, AnalyzerAggregate, AnalyzerEvent, AnalyzerFrequency, AnalyzerWave,
                  AnalyzerConfig, AnalyzerAck, AnalyzerSensor, AnalyzerSelfTest, AnalyzerPower)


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


def _maybe(payload: dict, key: str, n: int) -> tuple[float | None, ...]:
    """Lista de n números ou null (sem medida)."""
    value = payload.get(key)
    if not isinstance(value, list) or len(value) != n:
        raise ValueError(f"pq: campo '{key}' deve ter {n} valores")
    return tuple(None if x is None else _num({key: x}, key) for x in value)


def _utc(payload: dict) -> float | None:
    return _num(payload, "utc") if "utc" in payload else None


def _serial(payload: dict) -> str:
    value = payload.get("serial", "")
    if not isinstance(value, str) or (value and not re.fullmatch(r"[0-9A-F]{12}", value)):
        raise ValueError("pq_info: número de série inválido")
    return value


def _text(payload: dict, key: str, limit: int = 40) -> str:
    value = payload.get(key, "")
    if not isinstance(value, str) or len(value) > limit:
        raise ValueError(f"pq: campo '{key}' deve ser texto de até {limit} caracteres")
    return value


GAINS = (1, 2, 4, 8, 16, 32, 64, 128)


def _gains(payload: dict, key: str) -> tuple[int, ...]:
    if key not in payload:
        return ()
    value = payload[key]
    if not isinstance(value, list) or len(value) != 8 or any(x not in GAINS or isinstance(x, bool) for x in value):
        raise ValueError(f"pq: '{key}' deve ter 8 ganhos (1, 2, 4 ... 128)")
    return tuple(value)


def _flags(payload: dict, key: str) -> tuple[bool, ...]:
    if key not in payload:
        return ()
    value = payload[key]
    if not isinstance(value, list) or len(value) != 8 or any(x not in (0, 1) or isinstance(x, bool) for x in value):
        raise ValueError(f"pq: '{key}' deve ter 8 valores 0 ou 1")
    return tuple(bool(x) for x in value)


def _roms(payload: dict) -> tuple[str, ...]:
    value = payload.get("cal_rom", [])
    if (not isinstance(value, list) or len(value) not in (0, 4)
            or any(not isinstance(x, str) or (x and (len(x) != 16 or any(c not in "0123456789ABCDEF" for c in x)))
                   for x in value)):
        raise ValueError("pq: 'cal_rom' deve ter 4 ROMs de 16 dígitos hex (ou vazias)")
    return tuple(value)


def _points(payload: dict) -> tuple[int, ...]:
    value = payload.get("lin_points", [])
    if not isinstance(value, list) or len(value) not in (0, 8) or any(
            isinstance(x, bool) or not isinstance(x, int) or not 0 <= x <= 8 for x in value):
        raise ValueError("pq: 'lin_points' deve ter 8 inteiros de 0 a 8")
    return tuple(value)


def _temps(payload: dict) -> tuple[float | None, ...]:
    value = payload.get("t_cal", [])
    if not isinstance(value, list) or len(value) not in (0, 2):
        raise ValueError("pq: 't_cal' deve ter 2 valores")
    return tuple(None if x is None else _num({"t": x}, "t") for x in value)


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
            fund=tuple(complex(_num({"x": re}, "x"), _num({"x": im}, "x")) for re, im in fund), utc_ms=_utc(payload))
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
                                 **_common(payload), h_v=harmonics[0], h_i=harmonics[1], utc_ms=_utc(payload))
    if kind == "pq_event":
        event = payload.get("kind")
        if event not in EVENT_TEXT:
            raise ValueError("pq_event: tipo desconhecido")
        return AnalyzerEvent(event, _int(payload, "channel", 0, 2), _int(payload, "start"),
                             _num(payload, "duration_ms"), _num(payload, "extreme_pct"), _utc(payload))
    if kind == "pq_freq":
        return AnalyzerFrequency(_int(payload, "start"), _num(payload, "hz"), _int(payload, "cycles", 0, 65535),
                                 _int(payload, "flags", 0, 255), _utc(payload))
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
        if not isinstance(firmware, str) or len(firmware) > 40 or wiring not in WIRING_NAMES:
            raise ValueError("pq_info inválido")
        clock = payload.get("clock", "none")
        if clock not in CLOCKS:
            raise ValueError("pq_info: relógio desconhecido")
        return AnalyzerInfo(firmware, _int(payload, "protocol", 1, 255), _num(payload, "fs"),
                            _num(payload, "f_nominal"), _num(payload, "udin"), wiring,
                            _int(payload, "pga_v", 1, 128), _int(payload, "pga_i", 1, 128), clock,
                            bool(_int(payload, "calibrated", 0, 1)) if "calibrated" in payload else False,
                            _text(payload, "cal_id"), _gains(payload, "pga"), _serial(payload))
    if kind == "pq_config":
        wiring = payload.get("wiring")
        if wiring not in WIRING_NAMES:
            raise ValueError("pq_config: ligação desconhecida")
        return AnalyzerConfig(bool(_int(payload, "saved", 0, 1)), _text(payload, "cal_id"),
                              _int(payload, "cal_utc", 0), _num(payload, "f_nominal"), _num(payload, "udin"), wiring,
                              _vec(payload, "scale", 8), _vec(payload, "offset", 8), _vec(payload, "delay_us", 8),
                              _gains(payload, "pga"), _gains(payload, "cal_pga"),
                              _vec(payload, "range", 8) if "range" in payload else (),
                              _flags(payload, "rogowski"), _flags(payload, "cal_rogowski"),
                              _flags(payload, "from_sensor"), _flags(payload, "sensor_missing"),
                              _flags(payload, "sensor_changed"), _roms(payload),
                              _num(payload, "div_tc") if "div_tc" in payload else 0.0,
                              _temps(payload), _vec(payload, "r_cal", 2) if "r_cal" in payload else (),
                              _points(payload), _flags(payload, "sensor_overrange"))
    if kind == "pq_ack":
        return AnalyzerAck(_text(payload, "cmd", 16), bool(_int(payload, "ok", 0, 1)), _text(payload, "error", 80))
    if kind == "pq_sensor":
        state = payload.get("state")
        if state not in SENSOR_STATES:
            raise ValueError("pq_sensor: estado desconhecido")
        rom = _text(payload, "rom", 16)
        if rom and (len(rom) != 16 or any(c not in "0123456789ABCDEF" for c in rom)):
            raise ValueError("pq_sensor: 'rom' deve ter 16 dígitos hex")
        base = dict(port=_int(payload, "port", 0, 3), channel=_int(payload, "ch", 4, 7), state=state, rom=rom,
                    why=_text(payload, "why", 60))
        if state != "identified":
            return AnalyzerSensor(**base)
        if payload.get("sensor") not in SENSOR_TYPES:
            raise ValueError("pq_sensor: tipo de sensor desconhecido")
        return AnalyzerSensor(**base, sensor=payload["sensor"], model=_text(payload, "model", 16),
                              cert=_text(payload, "cert", 16), cal_utc=_int(payload, "cal_utc", 0, 2 ** 32 - 1),
                              ratio=_num(payload, "ratio"), delay_us=_num(payload, "delay_us"),
                              f_ref=_int(payload, "f_ref", 50, 60), i_nom=_num(payload, "i_nom"),
                              i_max=_num(payload, "i_max"), class_pct=_num(payload, "class"),
                              pga=_int(payload, "pga", 1, 128), points=_int(payload, "points", 0, 8))
    if kind == "pq_selftest":
        return AnalyzerSelfTest(_int(payload, "blocks", 0), _int(payload, "bad", 0), _maybe(payload, "t", 2),
                                _maybe(payload, "ref", 2), _maybe(payload, "g", 2), _maybe(payload, "offset_uv", 4),
                                _maybe(payload, "noise_uv", 4))
    if kind == "pq_power":
        event = payload.get("event")
        if event not in POWER_EVENTS:
            raise ValueError("pq_power: evento desconhecido")
        return AnalyzerPower(event, _text(payload, "why", 60),
                             _int(payload, "in_s", 0, 3600) if "in_s" in payload else -1,
                             _int(payload, "on", 0, 1) if "on" in payload else -1)
    raise ValueError(f"Mensagem do ANALYZER desconhecida: {kind}")


def command(name: str, **args) -> bytes:
    """Linha de comando para o aparelho, ex.: ``command("wave", every=2)``."""
    return (json.dumps({"cmd": name, **args}, separators=(",", ":")) + "\n").encode("ascii")


SENSOR_CHUNK = 32  # bytes por sensor_data: a linha fica abaixo dos 127 caracteres do aparelho


def sensor_write_commands(port: int, rom: str, raw: bytes) -> list[bytes]:
    """Comandos que gravam o registro ``raw`` (128 bytes, ``SensorRecord.encode``) no sensor
    do conector ``port`` (0..3 = I1, I2, I3, IN). ``rom`` é a do ``pq_sensor`` do conector:
    o aparelho recusa se for outro sensor. Só pela USB, com a placa rev B."""
    from prisma.core.sensor_record import SIZE, SensorRecord

    if port not in range(4):
        raise ValueError("conector deve ser 0..3 (I1, I2, I3, IN)")
    if len(rom) != 16 or any(c not in "0123456789ABCDEFabcdef" for c in rom) or int(rom, 16) == 0:
        raise ValueError("ROM deve ter 16 dígitos hex")
    if len(raw) != SIZE:
        raise ValueError(f"o registro tem {SIZE} bytes")
    SensorRecord.decode(raw)  # o aparelho recusaria um registro inválido: falha aqui antes
    out = [command("sensor_data", off=off, hex=raw[off:off + SENSOR_CHUNK].hex())
           for off in range(0, SIZE, SENSOR_CHUNK)]
    out.append(command("sensor_write", port=port, rom=rom.upper()))
    return out


@dataclass(frozen=True)
class CalibrationProposal:
    """Coeficientes novos calculados contra uma referência, prontos para mandar."""
    windows: int
    frequency_hz: float
    scale: dict[int, tuple[float, float]]     # canal: (atual, novo)
    delay_us: dict[int, tuple[float, float]]  # canal de corrente: (atual, novo)
    spread: dict[int, float]                  # dispersão relativa das leituras (estabilidade)
    reading: dict[int, float] = field(default_factory=dict)      # média lida (como encontrado), V ou A
    angle_error: dict[int, float] = field(default_factory=dict)  # canal de corrente: ângulo lido − referência (°)
    v_ref: float | None = None
    i_ref: float | None = None
    phi_ref_deg: float | None = None

    def commands(self) -> list[bytes]:
        out = []
        for ch in sorted(set(self.scale) | set(self.delay_us)):
            args: dict = {"ch": ch}
            if ch in self.scale:
                args["scale"] = float(f"{self.scale[ch][1]:.9g}")
            if ch in self.delay_us:
                args["delay_us"] = round(self.delay_us[ch][1], 3)
            out.append(command("set", **args))
        return out


MIN_CAL_WINDOWS = 10
MAX_CAL_SPREAD = 2e-3  # 0,2 %: a fonte de referência não está estável


def propose_calibration(windows: list[AnalyzerWindow], config: AnalyzerConfig, v_ref: float | None,
                        i_ref: float | None, phi_ref_deg: float | None = None) -> CalibrationProposal:
    """Escalas (e atraso das correntes) que levam a leitura das fases ao valor da referência.

    A referência aplica a mesma tensão ``v_ref`` (RMS) em V1–V3, a mesma corrente
    ``i_ref`` em I1–I3 e, se ``phi_ref_deg`` for dado, a corrente atrasada desse
    ângulo da tensão da mesma fase. Só entram janelas sem marcas. Nova escala =
    escala atual × referência / média lida. Atraso: o erro de ângulo vira tempo na
    frequência medida (positivo = corrente lida mais atrasada que a referência).
    """
    good = [w for w in windows if w.flags == 0]
    if len(good) < MIN_CAL_WINDOWS:
        raise ValueError(f"São precisas {MIN_CAL_WINDOWS} janelas sem marcas; há {len(good)}.")
    f = float(np.mean([w.frequency_hz for w in good]))
    scale: dict[int, tuple[float, float]] = {}
    delay: dict[int, tuple[float, float]] = {}
    spread: dict[int, float] = {}
    reading: dict[int, float] = {}
    angle_error: dict[int, float] = {}
    for ref, base, name in ((v_ref, 0, "v"), (i_ref, 4, "i")):
        if ref is None:
            continue
        if not ref > 0:
            raise ValueError("A referência deve ser positiva.")
        for k in range(3):
            values = np.array([getattr(w, name)[k] for w in good])
            mean = float(values.mean())
            if mean <= ref * 0.05:
                raise ValueError(f"Canal {CHANNELS[base + k]} lê {mean:.4g}: sem sinal ou fora da escala.")
            spread[base + k] = float(values.std() / mean)
            if spread[base + k] > MAX_CAL_SPREAD:
                raise ValueError(f"Leitura de {CHANNELS[base + k]} instável ({spread[base + k] * 100:.2f} %).")
            if config.range and ref > config.range[base + k] * 0.95:
                raise ValueError(f"A referência ({ref:g}) passa de 95 % do fundo de escala de {CHANNELS[base + k]} "
                                 f"({config.range[base + k]:.4g}): reduza o ganho ou a referência.")
            old = config.scale[base + k]
            scale[base + k] = (old, old * ref / mean)
            reading[base + k] = mean
    if phi_ref_deg is not None:
        for k in range(3):
            angles = [-math.degrees(cmath.phase(w.fund[4 + k] / w.fund[k])) for w in good
                      if abs(w.fund[k]) > 0 and abs(w.fund[4 + k]) > 0]
            if len(angles) < MIN_CAL_WINDOWS:
                raise ValueError(f"Sem fasores de {CHANNELS[k]} e {CHANNELS[4 + k]} para o ângulo.")
            error = (float(np.mean(angles)) - phi_ref_deg + 180) % 360 - 180
            angle_error[4 + k] = error
            old = config.delay_us[4 + k]
            delay[4 + k] = (old, old + math.radians(error) / (2 * math.pi * f) * 1e6)
    return CalibrationProposal(len(good), f, scale, delay, spread, reading, angle_error, v_ref, i_ref, phi_ref_deg)


@dataclass(frozen=True)
class CalibrationCheck:
    """Verificação depois do ajuste ("como deixado"), com as mesmas referências da proposta."""
    windows: int
    reading: dict[int, float]      # média lida, V ou A
    error: dict[int, float]        # leitura ÷ referência − 1 (fração)
    angle_error: dict[int, float]  # canal de corrente: ângulo lido − referência (°)

    def worst_percent(self) -> float:
        return max((abs(e) * 100 for e in self.error.values()), default=0.0)


def verify_calibration(windows: list[AnalyzerWindow], proposal: CalibrationProposal) -> CalibrationCheck:
    """Erro que sobra, nos canais que a proposta ajustou, com janelas medidas depois da gravação."""
    good = [w for w in windows if w.flags == 0]
    if len(good) < MIN_CAL_WINDOWS:
        raise ValueError(f"São precisas {MIN_CAL_WINDOWS} janelas sem marcas; há {len(good)}.")
    reading: dict[int, float] = {}
    error: dict[int, float] = {}
    for ch in proposal.scale:
        ref = proposal.v_ref if ch < 4 else proposal.i_ref
        if not ref:
            continue
        values = [(w.v if ch < 4 else w.i)[ch % 4] for w in good]
        reading[ch] = float(np.mean(values))
        error[ch] = reading[ch] / ref - 1
    angle: dict[int, float] = {}
    if proposal.phi_ref_deg is not None:
        for ch in proposal.delay_us:
            k = ch - 4
            angles = [-math.degrees(cmath.phase(w.fund[ch] / w.fund[k])) for w in good
                      if abs(w.fund[k]) > 0 and abs(w.fund[ch]) > 0]
            if angles:
                angle[ch] = (float(np.mean(angles)) - proposal.phi_ref_deg + 180) % 360 - 180
    return CalibrationCheck(len(good), reading, error, angle)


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


# ---------- bateria (carregador BQ25895 da placa principal rev F, linha de estado) ----------

BATTERY_SOURCES = ("", "usb")
BATTERY_TS = ("normal", "frio", "fresco", "morno", "quente", "sem NTC")
DISCHARGE_FLOOR_A = 0.1  # abaixo disso, com fonte, é ruído do ADC e não carga
BATTERY_CHARGING = {1, 2, 3, 4, 6}  # códigos de carga em andamento (7 = completa); o BQ25895 usa 2 e 3
# REG0C do BQ25895, sem WATCHDOG_FAULT e NTC_FAULT (que vão em chg_restore e bat_ts).
BATTERY_FAULT_BITS = {
    0x40: "falha no boost (OTG)",
    0x08: "sobretensão na bateria",
}
CHARGE_FAULTS = {  # CHRG_FAULT, bits 5:4
    1: "entrada fora da faixa (sobretensão no VBUS ou fonte fraca)",
    2: "carregador desligado por temperatura (TSHUT)",
    3: "tempo de carga esgotado (safety timer)",
}


@dataclass(frozen=True)
class BatteryState:
    """Bateria e carregador pelos campos ``chg``, ``bat_*`` e ``in_*`` da linha de estado."""
    present: bool                 # o BQ25895 responde no I2C
    battery: bool = False         # pack ligado (NTC presente; sem fonte, o aparelho ligado)
    percent: float | None = None  # estimativa pela tensão (sem contador de coulombs)
    voltage_v: float = 0.0
    current_a: float = 0.0        # corrente de carga medida (o BQ25895 não mede a descarga)
    source: str = ""              # "" ou "usb"
    charge: int = 0               # 0 sem carga, 2 pré, 3 rápida, 7 completa
    temperature: str = "normal"   # NTC do pack (JEITA)
    fault: int = 0
    system_v: float = 0.0
    input_v: float = 0.0
    input_limit_a: float = 0.0    # IINLIM programado pelo ESP
    source_limit_a: float = 0.0   # o que a fonte anuncia no CC (0 sem Rp)
    input_limited: bool = False   # a fonte chegou ao limite (VDPM/IDPM)
    thermal: bool = False         # carga reduzida pela temperatura do chip
    restores: int = 0             # o carregador voltou aos padrões e foi reprogramado
    shutting_down: bool = False   # modo de transporte pedido: o pack desliga em 10 s

    @property
    def on_battery(self) -> bool:
        return self.present and self.battery and not self.source

    @property
    def discharging(self) -> bool:
        """A bateria está alimentando o aparelho: sem fonte, ou com a fonte no limite e sem carga
        (ex.: USB-C de 1,5 A com a tela no brilho máximo)."""
        return self.present and self.battery and (
            not self.source or self.current_a < -DISCHARGE_FLOOR_A
            or (self.input_limited and self.current_a < DISCHARGE_FLOOR_A))

    @property
    def charging(self) -> bool:
        return self.charge in BATTERY_CHARGING

    def faults(self) -> list[str]:
        out = [text for bit, text in BATTERY_FAULT_BITS.items() if self.fault & bit]
        charge = (self.fault >> 4) & 0x03
        if charge:
            out.append(CHARGE_FAULTS[charge])
        return out

    def label(self) -> str:
        """Texto curto para o painel: "72 %", "⚡ 72 %" (na fonte), "sem bateria" ou ""."""
        if not self.present:
            return ""
        if not self.battery or self.percent is None:
            return "sem bateria"
        return ("" if self.on_battery else "⚡ ") + f"{self.percent:.0f} %"


def battery_from_status(adc: dict) -> BatteryState | None:
    """``None`` se o firmware não tem carregador (sem o campo ``chg``)."""
    if "chg" not in adc:
        return None
    if adc.get("chg") != 1:
        return BatteryState(present=False)

    def num(key: str, default: float = 0.0) -> float:
        value = adc.get(key)
        ok = isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
        return float(value) if ok else default

    def index(key: str, names: tuple[str, ...]) -> str:
        value = int(num(key))
        return names[value] if 0 <= value < len(names) else names[0]

    battery = num("bat") == 1
    percent = num("bat_pct", -1.0)
    return BatteryState(present=True, battery=battery,
                        percent=min(100.0, percent) if battery and percent >= 0 else None,
                        voltage_v=num("bat_mv") / 1000, current_a=num("bat_ma") / 1000,
                        source=index("bat_in", BATTERY_SOURCES), charge=int(num("bat_chg")),
                        temperature=index("bat_ts", BATTERY_TS), fault=int(num("bat_fault")),
                        system_v=num("sys_mv") / 1000, input_v=num("vbus_mv") / 1000,
                        input_limit_a=num("in_ma") / 1000, source_limit_a=num("in_src_ma") / 1000,
                        input_limited=num("in_dpm") == 1, thermal=num("chg_hot") == 1,
                        restores=int(num("chg_restore")), shutting_down=num("chg_ship") == 1)


__all__ = ["ANALYZER_TYPES", "AnalyzerAck", "AnalyzerAggregate", "AnalyzerConfig", "AnalyzerEvent",
           "AnalyzerFrequency", "AnalyzerInfo", "AnalyzerPower", "AnalyzerSensor", "AnalyzerWave", "AnalyzerWindow", "BatteryState",
           "CHANNELS", "CalibrationProposal", "PROTOCOL", "analyzer_measurement", "battery_from_status", "command",
           "flag_text", "parse_analyzer", "propose_calibration"]
