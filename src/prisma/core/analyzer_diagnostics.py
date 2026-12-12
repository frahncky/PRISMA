"""Autodiagnóstico do PRISMA ANALYZER (especificação metrológica, §7), no app.

Junta o que o aparelho informa (``pq_info``, ``pq_config``, ``pq_window`` e a linha
de estado) e aponta o que deixa a medição duvidosa:

- calibração: ausente, em outro ganho, sem data, vencida ou perto de vencer;
- relógio não acertado;
- aquisição: CRC, DRDY, confirmação de ganho, fila e saída perdendo dados, tempo
  de leitura perto do limite;
- autoteste da rev B (``pq_selftest``): referência desviada da calibração ou fora,
  as duas referências discordando, NTC aberto, calibração usada longe da temperatura
  em que foi feita;
- ligação: fase ausente, sequência invertida, sensor de corrente invertido ou na
  fase errada, soma das correntes diferente do neutro, tensão neutro–terra alta e
  saturação.

Os achados de ligação só aparecem depois de ``CONFIRM`` janelas seguidas e só somem
depois de ``CONFIRM`` janelas sem eles: uma janela de transitório não pisca na tela.
"""
from __future__ import annotations

import cmath
from dataclasses import dataclass
import math

from .analyzer import (CHANNELS, FLAG_NO_SYNC, FLAG_OVERRANGE, AnalyzerConfig, AnalyzerInfo, AnalyzerSelfTest,
                       AnalyzerWindow, BatteryState, battery_from_status)

ERROR, WARNING, INFO = "erro", "aviso", "info"
LEVEL_ORDER = {ERROR: 0, WARNING: 1, INFO: 2}

CONFIRM = 5                      # janelas seguidas para um achado de ligação aparecer ou sumir
CAL_VALID_DAYS = 365             # validade da calibração (§7: ex.: 12 meses)
CAL_NOTICE_DAYS = 30             # aviso antes de vencer
VOLTAGE_PRESENT = 0.10           # fração de Udin: abaixo disso a fase está ausente
CURRENT_PRESENT = 0.01           # fração do fundo de escala: abaixo disso, sem corrente para julgar ângulo
CURRENT_FLOOR_A = 0.05           # sem fundo de escala informado
NEUTRAL_EARTH_V = 10.0           # tensão PE–N acima disso é suspeita
NEUTRAL_MISMATCH = 0.10          # |I1+I2+I3 ∓ IN| acima de 10 % da maior corrente
ACQ_LIMIT = 0.8                  # leitura acima de 80 % do período de amostragem
RTC_OFFSET_MS = 1000.0           # o firmware regrava o RTC acima de 50 ms; 1 s fora indica falha
# Campo "reset" da linha de estado (firmware 0.15): partidas que indicam problema.
RESET_ABNORMAL = {
    4: "a última partida foi por erro do firmware (pânico): veja o log da USB",
    5: "a última partida foi pelo watchdog: uma tarefa do aparelho travou",
    7: "a última partida foi por queda de tensão: bateria fraca ou fonte instável",
}
BATTERY_LOW = 15.0               # % na bateria: aviso
BATTERY_CRITICAL = 5.0           # %: o quiosque desliga o Raspberry (core/battery_guard.py)
DISCHARGE_LIMIT_A = 5.5          # descarga acima disso: perto do limite do J14 (2 × 3 A); o BQ25895 não a mede
DAY_MS = 86_400_000
REF_WARN = 5e-4                  # |g − 1| acima de 0,05 %: aviso (LEIAME da placa 02, autoteste)
REF_ERROR = 2e-3                 # acima de 0,2 %: a referência ou o ADC está fora
REF_CROSS = 1e-3                 # os dois lados discordam mais que 0,1 %
CAL_TEMP_SPAN = 10.0             # °C entre a calibração e agora
SIDES = ("tensão", "corrente")


@dataclass(frozen=True)
class Finding:
    level: str
    code: str   # identificador estável (para histerese e testes)
    text: str

    def line(self) -> str:
        return f"[{self.level}] {self.text}"


def _angle(z: complex) -> float:
    return math.degrees(cmath.phase(z))


def _wrap(deg: float) -> float:
    return (deg + 180.0) % 360.0 - 180.0


class AnalyzerDiagnostics:
    def __init__(self) -> None:
        self.info: AnalyzerInfo | None = None
        self.config: AnalyzerConfig | None = None
        self._static: dict[str, Finding] = {}    # calibração, relógio (valem até a próxima mensagem)
        self._status: dict[str, Finding] = {}    # da última linha de estado
        self._selftest: dict[str, Finding] = {}  # do último pq_selftest
        self._last_status: dict | None = None
        self._streak: dict[str, int] = {}        # ligação: janelas seguidas com (>0) ou sem (<0) o achado
        self._wiring: dict[str, Finding] = {}    # confirmados
        self._candidates: dict[str, Finding] = {}
        self._reported: dict[str, Finding] = {}  # o que changes() já entregou

    # ---------- entradas ----------

    def update_info(self, info: AnalyzerInfo, now_ms: float) -> None:
        self.info = info
        self._recheck_static(now_ms)

    def update_config(self, config: AnalyzerConfig, now_ms: float) -> None:
        self.config = config
        self._recheck_static(now_ms)

    def update_status(self, adc: dict, fs: float | None = None) -> None:
        """Contadores da linha de estado: o que subiu desde a anterior é problema novo."""
        previous, self._last_status = self._last_status, dict(adc)
        found: dict[str, Finding] = {}

        def rose(key: str) -> float:
            now = float(adc.get(key, 0) or 0)
            before = float(previous.get(key, 0) or 0) if previous else 0.0
            return now - before if now >= before else now  # contador zerado: o aparelho reiniciou

        checks = (
            ("crc", ERROR, rose("crc_err_i") + rose("crc_err_v"), "quadros SPI com CRC errado"),
            ("drdy", ERROR, rose("drdy_timeouts"), "ADC sem ~DRDY (clock, alimentação ou cabo)"),
            ("sync", ERROR, rose("v_not_ready"), "ADC de tensão fora de sincronismo"),
            ("gain", ERROR, rose("gain_err"), "troca de faixa sem confirmação do ADC: ganho incerto"),
            ("missed", WARNING, rose("drdy_missed"), "amostras perdidas na leitura (DRDY atrasado)"),
            ("ring", WARNING, rose("ring_overflow"), "fila cheia: o processamento não acompanhou"),
            ("out", WARNING, rose("out_drop_lines") + rose("usb_drop_bytes") + rose("tcp_drop_bytes"),
             "saída descartou dados (host lento ou desconectado)"),
            ("iso_faults", ERROR, rose("iso_faults"),
             "falha da alimentação isolada (isoPower do ISOW7741): o ADC de tensão ficou sem alimentação"),
        )
        for code, level, count, text in checks:
            if previous is not None and count > 0:
                found[f"status.{code}"] = Finding(level, f"status.{code}", f"{text}: {count:g} desde o último estado")
        if fs and adc.get("acq_max_us"):
            period_us = 1e6 / fs
            if float(adc["acq_max_us"]) > ACQ_LIMIT * period_us:
                found["status.acq_time"] = Finding(
                    WARNING, "status.acq_time",
                    f"leitura dos ADCs levou {float(adc['acq_max_us']):.0f} µs de {period_us:.1f} µs por amostra: "
                    "perto do limite (considere OSR 512)")
        rtc = adc.get("rtc")
        if rtc == 0:
            found["status.rtc"] = Finding(INFO, "status.rtc", "RTC (DS3231) não responde no I2C: sem NTP e sem PC, "
                                                              "a hora some a cada partida")
        elif rtc == 1:
            found["status.rtc"] = Finding(WARNING, "status.rtc", "RTC perdeu a hora (bateria CR2032 fraca ou ausente, "
                                                                 "ou oscilador parado): troque a bateria e acerte "
                                                                 "pelo NTP ou pelo PC")
        offset = adc.get("rtc_offset_ms")
        if rtc == 2 and offset is not None and abs(float(offset)) > RTC_OFFSET_MS:
            found["status.rtc_offset"] = Finding(
                WARNING, "status.rtc_offset",
                f"RTC {float(offset) / 1000:+.2f} s fora do NTP/PC: deriva acima do DS3231 (±2 ppm) "
                "ou a regravação não está acontecendo")
        if adc.get("iso_ok") == 0:  # rev C (firmware 0.17): EN/FLT do ISOW7741 no IO21
            found["status.iso"] = Finding(ERROR, "status.iso", "alimentação isolada (isoPower do ISOW7741) em falha "
                                                               "agora: as tensões não valem. Desligue e confira a "
                                                               "placa de medição")
        if adc.get("synced") == 0:
            found["status.nosync"] = Finding(WARNING, "status.nosync", "sem sincronismo com a tensão de referência (V1)")
        reset = adc.get("reset")  # firmware 0.15: motivo da última partida
        if reset in RESET_ABNORMAL:
            found["status.reset"] = Finding(WARNING, "status.reset", RESET_ABNORMAL[reset])
        if adc.get("wdt") == 0:
            found["status.wdt"] = Finding(INFO, "status.wdt", "watchdog desligado: um travamento não reinicia o "
                                                              "aparelho")
        found.update(self._battery_checks(battery_from_status(adc),
                                          rose("chg_restore") if previous is not None else 0.0))
        self._status = found

    @staticmethod
    def _battery_checks(bat: BatteryState | None, restored: float) -> dict[str, Finding]:
        """Carregador BQ25895 e bateria da placa principal rev F (firmware com ANALYZER_CHARGER=1)."""
        out: dict[str, Finding] = {}

        def add(level: str, code: str, text: str) -> None:
            out[code] = Finding(level, code, text)

        if bat is None:
            return out
        if not bat.present:
            add(WARNING, "bat.charger", "carregador (BQ25895) não responde no I2C: sem leitura da bateria, e a carga "
                                        "fica nos padrões do chip (2 A, limitada pela entrada de 500 mA)")
            return out
        if not bat.battery:
            add(WARNING, "bat.absent", "bateria ausente (NTC do pack aberto: pack fora, BMS desligado ou J15 solto): "
                                       "uma queda da fonte desliga o aparelho")
        elif bat.discharging and bat.percent is not None:
            # Com fonte ligada e a bateria descarregando, a fonte não dá conta da carga.
            fix = ("ligue a fonte" if bat.on_battery else
                   "a fonte USB-C não dá conta da carga (entrada limitada a "
                   f"{bat.input_limit_a:.1f} A)".replace(".", ","))
            if bat.percent <= BATTERY_CRITICAL:
                add(ERROR, "bat.level", f"bateria em {bat.percent:.0f} %: {fix} agora (o aparelho vai desligar)")
            elif bat.percent <= BATTERY_LOW:
                add(WARNING, "bat.level", f"bateria em {bat.percent:.0f} %: {fix}")
        if bat.faults():
            add(ERROR, "bat.fault", "carregador em falha: " + ", ".join(bat.faults()))
        if bat.temperature in ("frio", "quente"):
            add(WARNING, "bat.temp", f"bateria {'fria' if bat.temperature == 'frio' else 'quente'} (NTC fora de "
                                     "0–60 °C): carga suspensa")
        elif bat.temperature in ("fresco", "morno") and bat.charging:
            add(INFO, "bat.temp", f"bateria {'fresca' if bat.temperature == 'fresco' else 'morna'}: carga com "
                                  "corrente ou tensão reduzida (JEITA)")
        if bat.thermal and bat.charging:
            add(INFO, "bat.thermal", "carga reduzida pela temperatura do carregador (regulação térmica do BQ25895)")
        if -bat.current_a > DISCHARGE_LIMIT_A:
            add(WARNING, "bat.current", f"descarga de {-bat.current_a:.1f} A, perto do limite do BATFET (6 A): "
                                        "reduza o brilho da tela ou ligue a fonte")
        if restored > 0:
            add(WARNING, "bat.restore", "o carregador voltou aos padrões (watchdog do BQ25895 ou reinício) e foi "
                                        "reprogramado: o laço do ESP32-S3 parou por mais de 40 s?")
        return out

    def update_selftest(self, st: AnalyzerSelfTest) -> None:
        """Canais 4–7 dos ADS131M08: referência, NTC e a temperatura da calibração."""
        found: dict[str, Finding] = {}
        if st.blocks:
            for k, side in enumerate(SIDES):
                if st.ref[k] is None:
                    found[f"selftest.ref{k}"] = Finding(ERROR, f"selftest.ref{k}", f"referência do lado da {side} "
                                                        "fora da faixa (ADR4525 ou o ADC): medição sem conferência")
                elif st.gain[k] is not None and abs(st.gain[k] - 1) > REF_WARN:
                    level = ERROR if abs(st.gain[k] - 1) > REF_ERROR else WARNING
                    found[f"selftest.g{k}"] = Finding(level, f"selftest.g{k}",
                                                      f"referência do lado da {side} {(st.gain[k] - 1) * 100:+.3f} % "
                                                      "em relação à calibração: deriva da referência ou do ADC")
                if st.temp[k] is None and st.ref[k] is not None:
                    found[f"selftest.ntc{k}"] = Finding(WARNING, f"selftest.ntc{k}",
                                                        f"NTC do lado da {side} aberto ou em curto: sem temperatura")
            if all(g is not None for g in st.gain) and abs(st.gain[0] - st.gain[1]) > REF_CROSS:
                found["selftest.cross"] = Finding(WARNING, "selftest.cross", "as referências dos dois ADCs "
                                                  f"discordam {abs(st.gain[0] - st.gain[1]) * 100:.3f} %: a que "
                                                  "mudou indica o lado com problema")
            config = self.config
            if config is not None and config.t_cal:
                for k, side in enumerate(SIDES):
                    t, cal = st.temp[k], config.t_cal[k]
                    if t is not None and cal is not None and abs(t - cal) > CAL_TEMP_SPAN:
                        found[f"selftest.tcal{k}"] = Finding(
                            INFO, f"selftest.tcal{k}", f"lado da {side} a {t:.1f} °C; a calibração foi feita a "
                                                       f"{cal:.1f} °C")
        self._selftest = found

    def update_window(self, w: AnalyzerWindow) -> None:
        present = self._wiring_checks(w)
        for code in set(self._streak) | set(present):
            if code in present:
                self._streak[code] = max(self._streak.get(code, 0), 0) + 1
                self._candidates[code] = present[code]
                if self._streak[code] >= CONFIRM:
                    self._wiring[code] = present[code]  # texto atualizado com os valores da janela
            else:
                self._streak[code] = min(self._streak.get(code, 0), 0) - 1
                if self._streak[code] <= -CONFIRM:
                    self._wiring.pop(code, None)
                    self._candidates.pop(code, None)
                    del self._streak[code]

    # ---------- saídas ----------

    def findings(self) -> list[Finding]:
        items = (list(self._static.values()) + list(self._status.values()) + list(self._selftest.values())
                 + list(self._wiring.values()))
        return sorted(items, key=lambda f: (LEVEL_ORDER[f.level], f.code))

    def changes(self) -> tuple[list[Finding], list[Finding]]:
        """(novos, resolvidos) desde a última chamada, por código."""
        now = {f.code: f for f in self.findings()}
        new = [f for code, f in now.items() if code not in self._reported]
        gone = [f for code, f in self._reported.items() if code not in now]
        self._reported = now
        return sorted(new, key=lambda f: (LEVEL_ORDER[f.level], f.code)), gone

    def worst(self) -> str | None:
        items = self.findings()
        return items[0].level if items else None

    # ---------- regras ----------

    def _recheck_static(self, now_ms: float) -> None:
        found: dict[str, Finding] = {}
        info, config = self.info, self.config
        if info is not None:
            if info.clock == "none":
                found["clock"] = Finding(INFO, "clock", "hora do aparelho não acertada: médias de 10 min e 2 h "
                                                        "contadas a partir da partida, sem hora UTC")
        if config is not None:
            mismatch = config.gain_mismatch()
            if not config.cal_id and not (info and info.calibrated):
                found["cal.none"] = Finding(WARNING, "cal.none", "aparelho sem calibração gravada: valores pelas "
                                                                 "escalas nominais")
            elif config.cal_utc_ms <= 0:
                found["cal.date"] = Finding(WARNING, "cal.date", "calibração gravada sem data (relógio não acertado "
                                                                 "na gravação): validade desconhecida")
            else:
                age = (now_ms - config.cal_utc_ms) / DAY_MS
                left = CAL_VALID_DAYS - age
                if left < 0:
                    found["cal.expired"] = Finding(WARNING, "cal.expired",
                                                   f"calibração {config.cal_id} vencida há {-left:.0f} dias")
                elif left < CAL_NOTICE_DAYS:
                    found["cal.expiring"] = Finding(INFO, "cal.expiring",
                                                    f"calibração {config.cal_id} vence em {left:.0f} dias")
            sensor = config.sensor_mismatch()
            if sensor:
                names = ", ".join(CHANNELS[c] for c in sensor)
                found["cal.sensor"] = Finding(WARNING, "cal.sensor", f"{names} com tipo de sensor (TC ou Rogowski) "
                                                                     f"diferente do da calibração: recalibre")
            missing = config.sensor_missing()
            if missing:
                names = ", ".join(CHANNELS[c] for c in missing)
                found["cal.sensor_missing"] = Finding(
                    ERROR, "cal.sensor_missing", f"{names} configurada(s) pelo sensor, mas sem sensor identificado no "
                                                 "conector: o canal mede 0")
            changed = config.sensor_changed()
            if changed:
                names = ", ".join(CHANNELS[c] for c in changed)
                found["cal.sensor_changed"] = Finding(
                    WARNING, "cal.sensor_changed", f"{names} com outro sensor no lugar do usado na calibração: "
                                                   "recalibre ou passe o canal a usar os dados do sensor")
            over = config.sensor_overrange()
            if over:
                names = ", ".join(CHANNELS[c] for c in over)
                found["cal.sensor_overrange"] = Finding(
                    WARNING, "cal.sensor_overrange", f"{names}: a corrente máxima declarada pelo sensor passa do fundo "
                                                     "de escala do canal (±1,2 V / ganho): o ADC satura antes. Reduza o "
                                                     "ganho ou use sensor de 333 mV (ou com divisor no plugue)")
            if mismatch:
                names = ", ".join(CHANNELS[c] for c in mismatch)
                found["cal.gain"] = Finding(WARNING, "cal.gain", f"{names} fora do ganho em que foram calibrados: "
                                                                 "recalibre esses canais")
            if not config.saved:
                found["cal.unsaved"] = Finding(INFO, "cal.unsaved", "calibração alterada e não gravada: volta à "
                                                                    "gravada se o aparelho reiniciar")
        self._static = found

    def _current_floor(self, ch: int) -> float:
        if self.config is not None and self.config.range:
            return CURRENT_PRESENT * self.config.range[ch]
        return CURRENT_FLOOR_A

    def _wiring_checks(self, w: AnalyzerWindow) -> dict[str, Finding]:
        out: dict[str, Finding] = {}

        def add(level: str, code: str, text: str) -> None:
            out[code] = Finding(level, code, text)

        if w.flags & FLAG_OVERRANGE:
            add(ERROR, "wire.overrange", "saturação: algum canal passou de 98 % do fundo de escala (reduza o ganho "
                                         "ou confira o sensor)")
        wiring = self.info.wiring if self.info else "4w"
        udin = self.info.udin if self.info else max(w.v[:3])
        phases = 1 if wiring == "1p" else 3
        # Em 3 fios, Udin é fase–fase; os canais V medem contra o ponto comum (≈ Udin/√3).
        v_ref = udin / math.sqrt(3) if wiring == "3w" else udin
        has_v = [w.v[k] > VOLTAGE_PRESENT * v_ref for k in range(phases)]
        for k in range(phases):
            if not has_v[k] and any(has_v):
                add(ERROR, f"wire.v{k + 1}", f"tensão V{k + 1} ausente ({w.v[k]:.1f} V): fase desligada ou ponta solta")
        if not any(has_v) or w.flags & FLAG_NO_SYNC:
            return out  # sem tensão não há referência para o resto
        if phases == 3 and all(has_v):
            a12 = _wrap(_angle(w.fund[1] / w.fund[0]))
            a13 = _wrap(_angle(w.fund[2] / w.fund[0]))
            if abs(a12 - 120) < 30 and abs(a13 + 120) < 30:
                add(WARNING, "wire.sequence", "sequência de fases invertida (V1-V3-V2): troque duas fases das "
                                              "pontas de tensão, ou confirme que a rede é assim")
            elif not (abs(a12 + 120) < 30 and abs(a13 - 120) < 30):
                add(WARNING, "wire.angles", f"ângulos entre as tensões fora de 120° (V2 {a12:.0f}°, V3 {a13:.0f}°): "
                                            "ponta de tensão trocada com neutro ou rede muito desequilibrada")
        if wiring in ("4w", "1p") and w.v[3] > NEUTRAL_EARTH_V:
            add(WARNING, "wire.pe", f"tensão neutro–terra alta ({w.v[3]:.1f} V): neutro solto ou carga no neutro")
        # Correntes: ângulo de cada corrente contra a tensão da mesma fase (positivo = atrasada).
        angles: dict[int, float] = {}
        for k in range(phases):
            if has_v[k] and w.i[k] > self._current_floor(4 + k) and abs(w.fund[4 + k]) > 0:
                angles[k] = _wrap(-_angle(w.fund[4 + k] / w.fund[k]))
        if wiring == "3w":
            return out  # em 3 fios as tensões são contra um ponto comum: o ângulo por fase não é o da carga
        # Cada corrente contra as outras (que concordam entre si): ~180° = sensor invertido,
        # ~120° = sensor em outra fase. Comparar entre fases não depende do fator de potência.
        odd: set[int] = set()
        for k, a in angles.items():
            others = [angles[j] for j in angles if j != k]
            if not others or max(abs(_wrap(x - others[0])) for x in others) > 30:
                continue
            ref = others[0] + sum(_wrap(x - others[0]) for x in others) / len(others)
            off = _wrap(a - ref)
            if abs(off) > 150:
                odd.add(k)
                add(ERROR, f"wire.i{k + 1}.reverse",
                    f"I{k + 1} oposta às outras correntes ({off:.0f}°): sensor de corrente invertido "
                    "(seta do TC ao contrário)")
            elif abs(abs(off) - 120) < 30:
                odd.add(k)
                add(WARNING, f"wire.i{k + 1}.phase",
                    f"I{k + 1} defasada {off:.0f}° das outras correntes: sensor provavelmente em outra fase")
        normal = [a for k, a in angles.items() if k not in odd]
        if (len(normal) >= 2 or (phases == 1 and normal)) and all(abs(a) > 90 for a in normal):
            add(INFO, "wire.export", "potência ativa negativa em todas as fases: geração/exportação, ou "
                                     "sensor(es) de corrente invertido(s)")
        if wiring == "4w":
            total = sum(w.fund[4 + k] for k in range(3))
            neutral = w.fund[7]
            biggest = max(w.i[:3])
            floor = self._current_floor(7)
            if biggest > self._current_floor(4):
                mismatch = min(abs(total - neutral), abs(total + neutral))  # o sentido do sensor de neutro varia
                if w.i[3] > floor and mismatch > NEUTRAL_MISMATCH * biggest:
                    add(WARNING, "wire.neutral",
                        f"I1+I2+I3 = {abs(total):.3g} A e IN mede {abs(neutral):.3g} A (fundamental): sensor de "
                        "neutro ou de fase com escala, sentido ou posição errados")
                elif w.i[3] <= floor and abs(total) > NEUTRAL_MISMATCH * biggest + floor:
                    add(INFO, "wire.neutral_missing",
                        f"corrente de neutro esperada {abs(total):.3g} A, mas IN mede ~0: sensor de neutro ausente?")
        return out


__all__ = ["AnalyzerDiagnostics", "CONFIRM", "ERROR", "Finding", "INFO", "WARNING"]
