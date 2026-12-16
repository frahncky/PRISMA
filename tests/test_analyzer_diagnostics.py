"""Autodiagnóstico do PRISMA ANALYZER: calibração, relógio, aquisição e ligação."""
import cmath
import math

import pytest

from prisma.core.analyzer import AnalyzerConfig, AnalyzerInfo, AnalyzerWindow
from prisma.core.analyzer_diagnostics import CONFIRM, AnalyzerDiagnostics

V, I = 127.0, 50.0
NOW = 1_780_000_000_000.0
DAY = 86_400_000
INFO = AnalyzerInfo("0.4.0", 1, 16000, 60, 127, "4w", 1, 1, "ntp", True, "CERT", (1,) * 8)


def config(**kw):
    base = dict(saved=True, cal_id="CERT", cal_utc_ms=int(NOW - 100 * DAY), f_nominal=60, udin=127, wiring="4w",
                scale=(943.857,) * 4 + (148.148,) * 4, offset=(0.0,) * 8, delay_us=(0.0,) * 8, pga=(1,) * 8,
                cal_pga=(1,) * 8, range=(800.0,) * 4 + (125.7,) * 4)
    base.update(kw)
    return AnalyzerConfig(**base)


def window(v=(V, V, V), vang=(0, -120, 120), i=(I, I, I), iang=(30, 30, 30), i_n=None, vpe=0.5, flags=0):
    """iang: atraso de cada corrente em relação à tensão da sua fase (graus)."""
    fv = [cmath.rect(v[k], math.radians(vang[k])) for k in range(3)]
    fi = [cmath.rect(i[k], math.radians(vang[k] - iang[k])) for k in range(3)]
    total = sum(fi)
    fn = total if i_n is None else i_n
    p = tuple(v[k] * i[k] * math.cos(math.radians(iang[k])) for k in range(3))
    return AnalyzerWindow(0, 0, 3200, 0.2, 12, flags, 60.0, tuple(v) + (vpe,), tuple(i) + (abs(fn),), (220.0,) * 3,
                          (0.0,) * 3, (0.0,) * 3, p, (0.0,) * 3, (V * I,) * 3, 0.0, 0.0,
                          tuple(fv) + (0j,) + tuple(fi) + (fn,))


def codes(d):
    return {f.code for f in d.findings()}


def run(d, w, n=CONFIRM):
    for _ in range(n):
        d.update_window(w)


@pytest.fixture
def diag():
    d = AnalyzerDiagnostics()
    d.update_info(INFO, NOW)
    d.update_config(config(), NOW)
    return d


def test_ligacao_correta_nao_acusa_nada(diag):
    run(diag, window(), 20)
    assert diag.findings() == []


def test_calibracao_ausente_vencida_perto_de_vencer_e_ganho(diag):
    d = AnalyzerDiagnostics()
    d.update_config(config(cal_id="", cal_utc_ms=0, saved=False), NOW)
    assert {"cal.none", "cal.unsaved"} <= codes(d)
    d.update_config(config(cal_utc_ms=int(NOW - 400 * DAY)), NOW)
    assert "cal.expired" in codes(d) and "vencida há 35 dias" in d.findings()[0].text
    d.update_config(config(cal_utc_ms=int(NOW - 350 * DAY)), NOW)
    assert codes(d) == {"cal.expiring"}
    d.update_config(config(cal_utc_ms=0), NOW)
    assert codes(d) == {"cal.date"}
    d.update_config(config(pga=(1,) * 4 + (8,) * 4), NOW)
    assert codes(d) == {"cal.gain"} and "I1, I2, I3, IN" in d.findings()[0].text


def test_sensor_com_corrente_maxima_acima_do_fundo_de_escala(diag):
    over = (False,) * 5 + (True,) + (False,) * 2
    diag.update_config(config(from_sensor=over, overrange=over), NOW)
    found = {f.code: f for f in diag.findings()}
    assert set(found) == {"cal.sensor_overrange"} and found["cal.sensor_overrange"].text.startswith("I2:")
    diag.update_config(config(from_sensor=over), NOW)
    assert diag.findings() == []


def test_relogio_nao_acertado(diag):
    diag.update_info(AnalyzerInfo("0.4.0", 1, 16000, 60, 127, "4w", 1, 1, "none"), NOW)
    assert "clock" in codes(diag)


def test_sensor_de_corrente_invertido_aparece_so_depois_de_confirmar(diag):
    bad = window(iang=(30, 30 + 180, 30))
    run(diag, bad, CONFIRM - 1)
    assert diag.findings() == []                       # uma janela isolada não acusa
    diag.update_window(bad)
    assert codes(diag) == {"wire.i2.reverse"}
    new, gone = diag.changes()
    assert [f.code for f in new] == ["wire.i2.reverse"] and gone == []
    run(diag, window(), CONFIRM)
    assert diag.findings() == []                       # corrigido: some depois de CONFIRM janelas boas
    assert [f.code for f in diag.changes()[1]] == ["wire.i2.reverse"]


def test_sequencia_invertida_e_fase_ausente(diag):
    run(diag, window(vang=(0, 120, -120), iang=(30, 30, 30)))
    assert "wire.sequence" in codes(diag)
    d = AnalyzerDiagnostics()
    d.update_info(INFO, NOW)
    run(d, window(v=(V, 3.0, V)))
    assert "wire.v2" in codes(d)
    # Rev H: sem o borne do PE, o canal 3 não gera aviso nenhum, nem com tensão nele.
    d = AnalyzerDiagnostics()
    d.update_info(INFO, NOW)
    run(d, window(vpe=25.0))
    assert codes(d) == set()


@pytest.mark.parametrize("shift", [120, -120])
def test_corrente_na_fase_errada(diag, shift):
    # Sensor de I2 no condutor da fase 3 (+120°) ou da fase 1 (−120°): não é confundido com invertido.
    run(diag, window(iang=(30, 30 + shift, 30)))
    assert codes(diag) == {"wire.i2.phase"}


def test_monofasico_com_potencia_negativa_e_informacao():
    d = AnalyzerDiagnostics()
    d.update_info(AnalyzerInfo("0.4.0", 1, 16000, 60, 127, "1p", 1, 1, "ntp"), NOW)
    run(d, window(iang=(200, 30, 30)))
    assert codes(d) == {"wire.export"}


def test_exportacao_em_todas_as_fases_e_so_informacao(diag):
    run(diag, window(iang=(200, 200, 200)))
    assert codes(diag) == {"wire.export"} and diag.worst() == "info"


def test_neutro_que_nao_bate_com_a_soma(diag):
    unbalanced = dict(i=(50.0, 20.0, 10.0), iang=(10, 10, 10))
    run(diag, window(**unbalanced))
    assert diag.findings() == []                       # IN = soma: ok (nos dois sentidos do sensor)
    w = window(**unbalanced)
    run(diag, window(**unbalanced, i_n=-w.fund[7]))
    assert diag.findings() == []
    run(diag, window(**unbalanced, i_n=w.fund[7] * 0.5))
    assert "wire.neutral" in codes(diag)
    d = AnalyzerDiagnostics()
    d.update_info(INFO, NOW)
    d.update_config(config(), NOW)
    run(d, window(**unbalanced, i_n=0j))
    assert codes(d) == {"wire.neutral_missing"}


def test_saturacao(diag):
    run(diag, window(flags=0x08))
    assert diag.worst() == "erro" and "wire.overrange" in codes(diag)


def test_contadores_da_linha_de_estado(diag):
    status = {"crc_err_i": 0, "crc_err_v": 0, "drdy_timeouts": 0, "gain_err": 0, "ring_overflow": 0,
              "acq_max_us": 30, "synced": 1}
    diag.update_status(status, 16000)
    assert diag.findings() == []                       # a primeira linha só serve de base
    diag.update_status(dict(status, crc_err_v=3, ring_overflow=2, acq_max_us=55), 16000)
    assert codes(diag) == {"status.crc", "status.ring", "status.acq_time"}
    assert "3 desde o último estado" in next(f.text for f in diag.findings() if f.code == "status.crc")
    diag.update_status(dict(status, crc_err_v=3, ring_overflow=2), 16000)
    assert diag.findings() == []                       # não subiu mais: resolvido
    diag.update_status(dict(status, crc_err_v=1), 16000)  # contador menor: aparelho reiniciou
    assert codes(diag) == {"status.crc"}


def test_falha_do_isopower_da_rev_c(diag):
    status = {"synced": 1, "iso_ok": 1, "iso_faults": 0}
    diag.update_status(status, 16000)
    assert diag.findings() == []
    diag.update_status(dict(status, iso_ok=0, iso_faults=1), 16000)
    assert codes(diag) == {"status.iso", "status.iso_faults"} and diag.worst() == "erro"
    diag.update_status(dict(status, iso_faults=1), 16000)
    assert diag.findings() == []                       # voltou e não caiu de novo
    diag.update_status(dict(status, iso_faults=3), 16000)
    assert codes(diag) == {"status.iso_faults"}        # caiu e voltou entre duas linhas de estado
    assert "2 desde o último estado" in diag.findings()[0].text


def test_motivo_da_partida_e_watchdog(diag):
    status = {"synced": 1, "reset": 1, "wdt": 1}
    diag.update_status(status, 16000)
    assert diag.findings() == []                       # ligado normalmente, com watchdog
    diag.update_status(dict(status, reset=5), 16000)
    assert codes(diag) == {"status.reset"} and "watchdog" in diag.findings()[0].text
    assert diag.worst() == "aviso"
    diag.update_status(dict(status, reset=7), 16000)
    assert "queda de tensão" in diag.findings()[0].text
    diag.update_status(dict(status, wdt=0), 16000)
    assert codes(diag) == {"status.wdt"}
    diag.update_status({"synced": 1}, 16000)
    assert diag.findings() == []                       # firmware antigo, sem os campos


def test_status_com_reset_e_wdt_e_aceito_pelo_protocolo():
    from prisma.core.protocol import parse_message
    line = ('{"type":"status","source":"PRISMA-ANALYZER","message":"ADC OK","uptime_s":12,"fs":16000,'
            '"adc":{"synced":1,"heap_free":120000,"reset":5,"wdt":1}}')
    status = parse_message(line)
    assert status.adc["reset"] == 5 and status.adc["wdt"] == 1


def test_rtc_com_bateria(diag):
    status = {"synced": 1}
    diag.update_status(status, 16000)
    assert diag.findings() == []                       # firmware sem RTC: nada a dizer
    diag.update_status(dict(status, rtc=1), 16000)
    assert codes(diag) == {"status.rtc"} and "bateria" in diag.findings()[0].text
    assert diag.worst() == "aviso"
    diag.update_status(dict(status, rtc=2, rtc_offset_ms=12), 16000)
    assert diag.findings() == []                       # deriva normal: o firmware regrava
    diag.update_status(dict(status, rtc=2, rtc_offset_ms=-2500), 16000)
    assert codes(diag) == {"status.rtc_offset"} and "-2.50 s" in diag.findings()[0].text
    diag.update_status(dict(status, rtc=0), 16000)
    assert codes(diag) == {"status.rtc"} and diag.worst() == "info"


def test_autoteste_da_rev_b():
    from dataclasses import replace
    from prisma.core.analyzer import AnalyzerSelfTest
    from prisma.core.analyzer_diagnostics import AnalyzerDiagnostics
    ok = AnalyzerSelfTest(50, 0, (31.0, 30.0), (0.8333, 0.8334), (1.0001, 1.0002), (20.0, -5.0, 1.0, 2.0),
                          (3.0, 3.1, 6.0, 3.0))
    diag = AnalyzerDiagnostics()
    diag.update_selftest(ok)
    assert diag.findings() == []
    diag.update_selftest(replace(ok, gain=(1.001, 1.0002)))
    assert [(f.code, f.level) for f in diag.findings()] == [("selftest.g0", "aviso")]
    diag.update_selftest(replace(ok, gain=(1.003, 1.0002)))
    codes = {f.code: f.level for f in diag.findings()}
    assert codes == {"selftest.g0": "erro", "selftest.cross": "aviso"}
    diag.update_selftest(replace(ok, ref=(None, 0.8334), temp=(None, 30.0), gain=(None, 1.0)))
    assert [f.code for f in diag.findings()] == ["selftest.ref0"]          # sem referência, o NTC não é acusado
    diag.update_selftest(replace(ok, temp=(31.0, None)))
    assert [f.code for f in diag.findings()] == ["selftest.ntc1"]
    diag.update_selftest(replace(ok, blocks=0, ref=(None, None)))
    assert diag.findings() == []                                            # ainda sem bloco: nada a julgar
