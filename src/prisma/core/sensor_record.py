"""Registro de identificação do sensor de corrente do PRISMA ANALYZER (EEPROM do plugue).

O mesmo formato que o firmware lê (firmware/analyzer_esp32s3/lib/analyzer_acq/sensor_id):
128 bytes, little-endian, CRC-32 no fim. Descrição em
hardware/PRISMA ANALYZER/02_medição/LEIAME.md ("Identificação do sensor").

Uso típico: montar um :class:`SensorRecord` a partir do certificado do sensor e
gravar :meth:`SensorRecord.encode` na EEPROM DS28E07 do plugue.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum
import math
import struct
import zlib

SIZE = 128
VERSION = 1
POINTS = 8
TEXT = 16


class SensorType(IntEnum):
    VOLTAGE_CT = 1    # TC com saída em tensão: razão em A/V
    CURRENT_CT = 2    # TC com saída em corrente e carga no plugue: razão em A/V na carga
    ROGOWSKI = 3      # bobina passiva: razão em V/(A·Hz); o aparelho integra
    ROGOWSKI_INT = 4  # bobina com integrador próprio: razão em A/V


@dataclass(frozen=True)
class Point:
    pct_in: float       # corrente do ponto, % da nominal
    ratio_err: float    # erro de razão (fração: +0,001 = o sensor lê 0,1 % a mais)
    delay_us: float     # atraso adicional do sensor nesse ponto


@dataclass(frozen=True)
class SensorRecord:
    type: SensorType
    pga: int
    f_ref: int
    ratio: float
    delay_us: float
    i_nom: float
    i_max: float
    class_pct: float
    model: str = ""
    cal_utc: int = 0          # s UTC
    cert: str = ""
    points: tuple[Point, ...] = field(default_factory=tuple)

    def check(self) -> None:
        """ValueError com o motivo se o firmware recusaria o registro."""
        if self.type not in SensorType.__members__.values():
            raise ValueError("tipo desconhecido")
        if self.pga not in (1, 2, 4, 8, 16, 32, 64, 128):
            raise ValueError("pga deve ser 1, 2, 4 ... 128")
        if self.f_ref not in (50, 60):
            raise ValueError("f_ref deve ser 50 ou 60")
        if not (math.isfinite(self.ratio) and self.ratio > 0):
            raise ValueError("razão inválida")
        if not (math.isfinite(self.delay_us) and abs(self.delay_us) <= 2000):
            raise ValueError("atraso fora de ±2000 µs")
        if not (self.i_nom > 0 and self.i_max >= self.i_nom):
            raise ValueError("corrente inválida")
        if not (0 < self.class_pct <= 10):
            raise ValueError("classe fora de 0..10 %")
        for name, value in (("modelo", self.model), ("certificado", self.cert)):
            if len(value) > TEXT or any(not (0x20 <= ord(c) <= 0x7E) or c in '"\\' for c in value):
                raise ValueError(f"{name}: até {TEXT} caracteres ASCII, sem aspas nem barra invertida")
        if len(self.points) > POINTS:
            raise ValueError(f"no máximo {POINTS} pontos")
        last = 0.0
        for p in self.points:
            if not (last < p.pct_in <= 6553.5):
                raise ValueError("pontos fora de ordem")
            if abs(p.ratio_err) > 0.32 or abs(p.delay_us) > 327:
                raise ValueError("ponto fora da faixa")
            last = p.pct_in

    def encode(self) -> bytes:
        self.check()
        raw = bytearray(SIZE)
        struct.pack_into("<3sBBBHffffH", raw, 0, b"PRS", VERSION, int(self.type), self.pga, self.f_ref,
                         self.ratio, self.delay_us, self.i_nom, self.i_max, round(self.class_pct * 100))
        raw[28:28 + len(self.model)] = self.model.encode("ascii")
        struct.pack_into("<I", raw, 44, self.cal_utc)
        raw[48:48 + len(self.cert)] = self.cert.encode("ascii")
        for k, p in enumerate(self.points):
            struct.pack_into("<Hhh", raw, 64 + 6 * k, round(p.pct_in * 10), round(p.ratio_err * 1e5),
                             round(p.delay_us * 100))
        struct.pack_into("<I", raw, 124, zlib.crc32(bytes(raw[:124])))
        return bytes(raw)

    @classmethod
    def decode(cls, raw: bytes) -> "SensorRecord":
        if len(raw) != SIZE:
            raise ValueError(f"o registro tem {SIZE} bytes")
        if raw[:3] != b"PRS":
            raise ValueError("sem registro PRISMA")
        if raw[3] != VERSION:
            raise ValueError("versão do registro desconhecida")
        if struct.unpack_from("<I", raw, 124)[0] != zlib.crc32(raw[:124]):
            raise ValueError("CRC não confere")
        kind, pga, f_ref, ratio, delay, i_nom, i_max, klass = struct.unpack_from("<BBHffffH", raw, 4)
        points = []
        for k in range(POINTS):
            pct, err, d = struct.unpack_from("<Hhh", raw, 64 + 6 * k)
            if pct:
                points.append(Point(pct / 10, err * 1e-5, d * 0.01))
        if kind not in SensorType.__members__.values():
            raise ValueError("tipo desconhecido")
        record = cls(SensorType(kind), pga, f_ref, ratio, delay, i_nom, i_max, klass / 100,
                     _text(raw[28:44]), struct.unpack_from("<I", raw, 44)[0], _text(raw[48:64]), tuple(points))
        record.check()
        return record

    def channel_scale(self, f_nominal: float, board_gain: float = 1.0) -> float:
        """Escala nominal do canal (A por volt no pino; Rogowski: na frequência nominal)."""
        if self.type == SensorType.ROGOWSKI:
            return board_gain / (self.ratio * f_nominal)
        return self.ratio * board_gain


def _text(raw: bytes) -> str:
    return raw.split(b"\0", 1)[0].decode("ascii")
