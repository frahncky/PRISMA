"""Bancada da placa 02 rev B do PRISMA ANALYZER: critérios de aprovação automáticos.

Junta as linhas que o aparelho manda durante uma sessão de bancada (``pq_info``,
``status``, ``pq_selftest``, ``pq_sensor``, ``pq_config``) e confere, etapa por etapa,
o que o roteiro da bancada rev B (docs/analyzer/bancada-rev-b.md, na tag
antes-reorganizacao) pede sem instrumento externo:

1. partida: firmware da rev B, os dois ADS131M08 respondendo;
2. aquisição: nenhum contador de erro subindo, leitura dos dois SPI dentro do período;
3. autoteste: referências, NTCs e canais em curto dentro dos limites;
4. sensores: identificação 1-Wire sem falha de barramento.

Os limites marcados [conferir] são de projeto (datasheet e margem) e serão
apertados com as primeiras placas. Uma etapa sem as linhas necessárias sai
"sem dados", não aprovada.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .analyzer import AnalyzerConfig, AnalyzerInfo, AnalyzerSelfTest, AnalyzerSensor
from .protocol import HardwareStatus, parse_message

OK, FAIL, NO_DATA = "ok", "falha", "sem dados"

MIN_FIRMWARE = (0, 10, 0)
ADC_ID = 0x28                 # byte alto do ID do ADS131M08
ACQ_FRACTION = 0.8            # leitura dos dois SPI abaixo de 80 % do período de amostragem
COUNTERS = {                  # contadores da linha de estado que não podem subir
    "crc_err_i": "CRC do ADC de corrente",
    "crc_err_v": "CRC do ADC de tensão",
    "drdy_timeouts": "falta de ~DRDY",
    "v_not_ready": "ADC de tensão fora de sincronismo",
    "gain_err": "troca de ganho sem confirmação",
    "ring_overflow": "fila cheia",
    "out_drop_lines": "linhas de saída perdidas",
}
BLOCKS_PER_S = 10.0           # blocos de diagnóstico de 0,1 s
BLOCK_RATE_TOL = 0.1          # ±10 % (relógio do host)
REF_NOMINAL = 2.5 / 3         # V no pino
REF_TOL = 0.01                # ±1 %: ADR4525 + rede casada + erro de ganho do ADC [conferir]
REF_MATCH = 0.003             # as duas referências concordam em 0,3 % [conferir]
TEMP_AMBIENT = 8.0            # NTC até 8 °C acima do ambiente (aquecimento da placa) [conferir]
TEMP_MATCH = 5.0              # os dois NTCs concordam em 5 °C [conferir]
OFFSET_UV = 500.0             # offset dos curtos (µV no pino) [conferir]
NOISE_UV = 15.0               # ruído dos curtos (µV RMS): ~3× o do datasheet a OSR 256 [conferir]
SIDES = ("tensão", "corrente")
SHORTS = ("V6", "V7", "I6", "I7")
PORTS = ("I1", "I2", "I3", "IN")


@dataclass(frozen=True)
class Check:
    step: str
    name: str
    result: str     # OK, FAIL ou NO_DATA
    detail: str = ""

    def line(self) -> str:
        mark = {OK: "[ ok  ]", FAIL: "[FALHA]", NO_DATA: "[ -- ]"}[self.result]
        return f"{mark} {self.step} · {self.name}" + (f": {self.detail}" if self.detail else "")


@dataclass
class BenchSession:
    """Linhas de uma sessão de bancada, com o instante (s, relógio do host) em que chegaram."""
    ambient_c: float | None = None
    info: AnalyzerInfo | None = None
    config: AnalyzerConfig | None = None
    status: list[tuple[float, dict, str]] = field(default_factory=list)
    selftest: list[tuple[float, AnalyzerSelfTest]] = field(default_factory=list)
    sensors: dict[int, AnalyzerSensor] = field(default_factory=dict)
    bad_lines: int = 0

    def feed_line(self, t_s: float, line: bytes | str) -> None:
        """Uma linha do aparelho; linha que não se lê conta em ``bad_lines``."""
        text = line.decode("utf-8", "replace") if isinstance(line, bytes) else line
        if not text.strip():
            return
        try:
            item = parse_message(text)
        except (ValueError, TypeError):
            self.bad_lines += 1
            return
        self.feed(t_s, item)

    def feed(self, t_s: float, item: object) -> None:
        if isinstance(item, AnalyzerInfo):
            self.info = item
        elif isinstance(item, AnalyzerConfig):
            self.config = item
        elif isinstance(item, HardwareStatus):
            self.status.append((t_s, dict(item.adc), item.message))
        elif isinstance(item, AnalyzerSelfTest):
            self.selftest.append((t_s, item))
        elif isinstance(item, AnalyzerSensor):
            self.sensors[item.port] = item

    # ---------- critérios ----------

    def evaluate(self) -> list[Check]:
        return self._start() + self._acquisition() + self._selftest() + self._sensors()

    def _start(self) -> list[Check]:
        step = "1 partida"
        out = []
        if self.info is None:
            out.append(Check(step, "pq_info", NO_DATA, "o aparelho não se identificou (comando info)"))
        else:
            version = _version(self.info.firmware)
            ok = version >= MIN_FIRMWARE
            out.append(Check(step, "firmware da rev B", OK if ok else FAIL,
                             f"{self.info.firmware}" + ("" if ok else " (precisa de 0.10 ou mais, com ANALYZER_REV_B=1)")))
        if not self.status:
            out.append(Check(step, "linha de estado", NO_DATA, "nenhuma linha status recebida"))
            return out
        _, adc, message = self.status[-1]
        out.append(Check(step, "ADCs respondendo", OK if message == "ADC OK" else FAIL, message))
        for key, side in (("adc_id_v", "tensão"), ("adc_id_i", "corrente")):
            value = int(adc.get(key, 0))
            ok = value >> 8 == ADC_ID
            out.append(Check(step, f"ID do ADC de {side}", OK if ok else FAIL,
                             f"0x{value:04X}" + ("" if ok else " (esperado 0x28xx, ADS131M08)")))
        return out

    def _acquisition(self) -> list[Check]:
        step = "2 aquisição"
        if len(self.status) < 2:
            return [Check(step, "contadores", NO_DATA, "são precisas 2 linhas de estado (≥ 5 s de sessão)")]
        (t0, first, _), (t1, last, _) = self.status[0], self.status[-1]
        out = []
        for key, text in COUNTERS.items():
            rose = float(last.get(key, 0)) - float(first.get(key, 0))
            out.append(Check(step, text, OK if rose <= 0 else FAIL,
                             f"+{rose:g} em {t1 - t0:.0f} s" if rose > 0 else f"0 em {t1 - t0:.0f} s"))
        worst = max(float(adc.get("acq_max_us", 0)) for _, adc, _ in self.status)
        if self.info is None or not self.info.fs > 0:
            out.append(Check(step, "tempo de leitura dos dois SPI", NO_DATA, "sem pq_info (taxa de amostragem)"))
        else:
            limit = ACQ_FRACTION * 1e6 / self.info.fs
            out.append(Check(step, "tempo de leitura dos dois SPI", OK if worst < limit else FAIL,
                             f"máximo {worst:.0f} µs (limite {limit:.0f} µs)"))
        for key, side in (("spi_hz_v", "tensão"), ("spi_hz_i", "corrente")):
            hz = float(last.get(key, 0))
            out.append(Check(step, f"SCLK do ADC de {side}", OK if hz >= 1e6 else FAIL, f"{hz / 1e6:g} MHz"))
        return out

    def _selftest(self) -> list[Check]:
        step = "3 autoteste"
        if len(self.selftest) < 2:
            return [Check(step, "pq_selftest", NO_DATA, "são precisas 2 linhas pq_selftest (≥ 5 s de sessão)")]
        (t0, first), (t1, last) = self.selftest[0], self.selftest[-1]
        out = []
        rate = (last.blocks - first.blocks) / (t1 - t0) if t1 > t0 else 0.0
        ok = abs(rate / BLOCKS_PER_S - 1) <= BLOCK_RATE_TOL
        out.append(Check(step, "blocos de diagnóstico", OK if ok else FAIL, f"{rate:.1f}/s (esperado 10/s)"))
        bad = last.bad - first.bad
        out.append(Check(step, "amostras descartadas", OK if bad <= 0 else FAIL, f"+{max(bad, 0)}"))
        for k, side in enumerate(SIDES):
            ref = last.ref[k]
            ok = ref is not None and abs(ref / REF_NOMINAL - 1) <= REF_TOL
            out.append(Check(step, f"referência do lado da {side}", OK if ok else FAIL,
                             "fora da faixa" if ref is None else
                             f"{ref:.6f} V ({(ref / REF_NOMINAL - 1) * 100:+.3f} % do nominal)"))
        if all(r is not None for r in last.ref):
            diff = last.ref[0] / last.ref[1] - 1
            out.append(Check(step, "referências concordam", OK if abs(diff) <= REF_MATCH else FAIL,
                             f"{diff * 100:+.3f} %"))
        for k, side in enumerate(SIDES):
            t = last.temp[k]
            if t is None:
                out.append(Check(step, f"NTC do lado da {side}", FAIL, "aberto, em curto ou sem referência"))
                continue
            ok = self.ambient_c is None or -2.0 <= t - self.ambient_c <= TEMP_AMBIENT
            detail = f"{t:.2f} °C" + ("" if self.ambient_c is None else f" (ambiente {self.ambient_c:g} °C)")
            out.append(Check(step, f"NTC do lado da {side}", OK if ok else FAIL, detail))
        if all(t is not None for t in last.temp):
            diff = last.temp[0] - last.temp[1]
            out.append(Check(step, "NTCs concordam", OK if abs(diff) <= TEMP_MATCH else FAIL, f"{diff:+.2f} °C"))
        for name, offset, noise in zip(SHORTS, last.offset_uv, last.noise_uv):
            ok = offset is not None and noise is not None and abs(offset) <= OFFSET_UV and noise <= NOISE_UV
            out.append(Check(step, f"canal em curto {name}", OK if ok else FAIL,
                             "sem medida" if offset is None or noise is None else
                             f"offset {offset:+.1f} µV, ruído {noise:.2f} µV RMS"))
        return out

    def _sensors(self) -> list[Check]:
        step = "4 sensores"
        if not self.sensors:
            return [Check(step, "pq_sensor", NO_DATA, "nenhuma linha pq_sensor (comando sensors)")]
        out = []
        for port in range(4):
            s = self.sensors.get(port)
            if s is None:
                out.append(Check(step, f"conector {PORTS[port]}", NO_DATA))
                continue
            what = {"identified": f"identificado: {s.model} · ROM {s.rom}",
                    "invalid": f"DS28E07 sem registro válido ({s.why}) · ROM {s.rom}",
                    "empty": "vazio", "short": "pino de identificação em curto",
                    "foreign": f"dispositivo desconhecido ({s.why})", "bus_error": f"falha do barramento ({s.why})"}
            out.append(Check(step, f"conector {PORTS[port]}", FAIL if s.state == "bus_error" else OK,
                             what.get(s.state, s.state)))
        return out


def report(checks: list[Check]) -> str:
    failed = sum(c.result == FAIL for c in checks)
    missing = sum(c.result == NO_DATA for c in checks)
    lines = [c.line() for c in checks]
    verdict = ("REPROVADA" if failed else "INCOMPLETA" if missing else "APROVADA")
    lines.append(f"Resultado: {verdict} · {len(checks) - failed - missing} ok, {failed} falha(s), "
                 f"{missing} sem dados.")
    return "\n".join(lines)


def _version(text: str) -> tuple[int, ...]:
    parts = []
    for piece in text.split(".")[:3]:
        digits = "".join(ch for ch in piece if ch.isdigit())
        parts.append(int(digits) if digits else 0)
    return tuple(parts + [0] * (3 - len(parts)))
