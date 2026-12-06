"""A interface com o PRISMA ANALYZER: o aparelho mede e o app exibe, sem recalcular."""
import cmath
import math

from dataclasses import replace

import numpy as np
import pytest

from prisma.core.analyzer import (AnalyzerAck, AnalyzerAggregate, AnalyzerConfig, AnalyzerEvent, AnalyzerFrequency,
                                  AnalyzerInfo, AnalyzerWave, AnalyzerWindow, command, parse_analyzer,
                                  propose_calibration)
from prisma.ui.main_window import MainWindow

V, I, PHI = 127.0, 50.0, math.radians(30)


@pytest.fixture
def window(app, tmp_path):
    from PySide6.QtCore import QSettings

    widget = MainWindow()
    widget.timer.stop()
    widget.settings = QSettings(str(tmp_path / "prisma-test.ini"), QSettings.Format.IniFormat)
    yield widget
    widget.close()


class FakeReader:
    port = "COM9"

    def __init__(self):
        self.sent = []

    def send(self, data):
        self.sent.append(data)

    def isRunning(self):
        return False


def make_window(seq, flags=0):
    shifts = (0, -2 * math.pi / 3, 2 * math.pi / 3)
    fund = [cmath.rect(V, a) for a in shifts] + [0j] + [cmath.rect(I, a - PHI) for a in shifts] + [0j]
    p, q = V * I * math.cos(PHI), V * I * math.sin(PHI)
    return AnalyzerWindow(seq=seq, start=seq * 3200, n=3200, duration_s=0.2, cycles=12, flags=flags,
                          frequency_hz=60.0, v=(V, V, V, 0.5), i=(I, I, I, 0.1), vll=(V * 3 ** 0.5,) * 3,
                          thd_v=(2.5, 0.0, 0.0), thd_i=(0.0,) * 3, p=(p,) * 3, q1=(q,) * 3, s=(V * I,) * 3,
                          u2=0.0, u0=0.0, fund=tuple(fund))


def make_aggregate():
    h = [V] + [0.0] * 49
    h[2] = V * 0.025  # 3ª harmônica: 2,5 %
    return AnalyzerAggregate("150c", 0, 48000, 15, 0, (V, V, V, 0.5), (I, I, I, 0.1), (V * 3 ** 0.5,) * 3,
                             (2.5, 0, 0), (0, 0, 0), (1, 1, 1), (1, 1, 1), (1, 1, 1), 0, 0,
                             (tuple(h), tuple(h), tuple(h)), ((I,) + (0.0,) * 49,) * 3)


def test_janelas_do_aparelho_preenchem_a_tela_sem_analise_local(window):
    reader = FakeReader()
    window.reader = reader
    window._on_analyzer(AnalyzerInfo("0.2.0", 1, 16000, 60, 127, "4w", 1, 1))
    # Pede identificação, calibração e osciloscópio, e acerta o relógio do aparelho (pela USB).
    assert reader.sent[:3] == [command("info"), command("config"), command("wave", every=2)]
    assert len(reader.sent) == 4 and reader.sent[3].startswith(b'{"cmd":"time","unix_ms":')
    window._on_analyzer(make_aggregate())
    window._on_analyzer(make_window(0))
    window._on_analyzer(make_window(1))
    window._on_analyzer(AnalyzerFrequency(0, 59.987, 598, 0))
    t = np.arange(267) / 8000
    wave = np.column_stack([math.sqrt(2) * V * np.cos(2 * math.pi * 60 * t + a) for a in (0, -2.1, 2.1)] * 2 +
                           [np.zeros_like(t)] * 2)
    window._on_analyzer(AnalyzerWave(0, 0, 8000, wave[:, [0, 1, 2, 6, 3, 4, 5, 7]]))
    window._draw_signals()

    assert window.meter.cells[("v", "A")].text().startswith("127.0")
    assert window.meter.cells[("pf", "T")].text() == "0.866 Indut."
    assert window.thd_hint.text().startswith("h2–h50")
    assert window.thd_label.text() == "2.5 %"
    assert window.frequency_label.text() == "59.987 Hz"
    assert window.frequency_hint.text() == "IEC 61000-4-30 · 10 s"
    assert window.sequence_label.text() == "ABC"
    assert "PRISMA ANALYZER" in window.continuous_label.text()
    assert "IEC 61000-4-30 classe S" in window.console.toPlainText()
    # Energia pelo tempo do aparelho: a 2ª janela soma 0,2 s de P total.
    p_total = 3 * V * I * math.cos(PHI)
    assert abs(window.energy.active_wh - p_total * 0.2 / 3600) < 1e-6
    # Osciloscópio com a forma de onda recebida (valores físicos, não contagens).
    x, y = window.curves["A"].getData()
    assert len(x) == 267 and abs(max(y) - math.sqrt(2) * V) < 0.5


def test_marcas_perdas_e_eventos_aparecem(window):
    window.reader = FakeReader()
    window._on_analyzer(make_window(0))
    window._on_analyzer(make_window(3, flags=0x06))
    text = window.continuous_label.text()
    assert "evento" in text and "falha de aquisição" in text and "2 janela(s) perdida(s)" in text
    window._on_analyzer(AnalyzerEvent("dip", 0, 8000, 100.0, 49.9))
    assert "Afundamento em V1: residual 49.9 % de Udin, 100 ms" in window.console.toPlainText()
    assert len(window.analyzer_events) == 1


def test_sem_janelas_recentes_volta_a_analise_local(window):
    window.reader = FakeReader()
    window._on_analyzer(make_window(0))
    assert window._analyzer_fresh()
    window._analyzer_clock -= 10
    assert not window._analyzer_fresh()


CONFIG = AnalyzerConfig(True, "", 0, 60, 127, "4w", (943.857,) * 4 + (148.148,) * 4, (0.0,) * 8, (0.0,) * 8)


def scaled_window(seq, gain_v=1.0, gain_i=1.0, phi_deg=30.0):
    w = make_window(seq)
    shifts = (0, -2 * math.pi / 3, 2 * math.pi / 3)
    fund = ([cmath.rect(V * gain_v, a) for a in shifts] + [0j]
            + [cmath.rect(I * gain_i, a - math.radians(phi_deg)) for a in shifts] + [0j])
    from dataclasses import replace
    return replace(w, v=(V * gain_v,) * 3 + (0.5,), i=(I * gain_i,) * 3 + (0.1,), fund=tuple(fund))


def test_relogio_so_pela_usb_e_sem_ntp(window):
    info = AnalyzerInfo("0.3.0", 1, 16000, 60, 127, "4w", 1, 1)
    for port, clock, expected in (("COM9", "none", 1), ("COM9", "ntp", 0), ("COM9", "rtc", 1),
                                    ("prisma.local", "none", 0)):
        reader = FakeReader()
        reader.port = port
        window.reader = reader
        window._analyzer_time_sent = None
        window._set_analyzer_time(AnalyzerInfo("0.3.0", 1, 16000, 60, 127, "4w", 1, 1, clock))
        assert sum(x.startswith(b'{"cmd":"time"') for x in reader.sent) == expected, (port, clock)
    reader = FakeReader()
    window.reader = reader
    window._set_analyzer_time(info)
    window._set_analyzer_time(info)  # só uma vez por hora
    assert len(reader.sent) == 1


def test_proposta_de_calibracao_corrige_escala_e_atraso():
    windows = [scaled_window(k, gain_v=1.004, gain_i=0.998, phi_deg=30.5) for k in range(12)]
    p = propose_calibration(windows, CONFIG, V, I, 30.0)
    assert p.windows == 12
    for ch in range(3):
        assert p.scale[ch][1] == pytest.approx(943.857 / 1.004)
        assert p.scale[4 + ch][1] == pytest.approx(148.148 / 0.998)
        assert p.delay_us[4 + ch][1] == pytest.approx(0.5 / 360 / 60 * 1e6)  # 23,1 µs
    lines = p.commands()
    assert len(lines) == 6 and all(len(x) <= 127 for x in lines)
    assert b'"ch":4' in lines[3] and b'"delay_us":23.148' in lines[3]


def test_proposta_recusa_poucas_janelas_marcadas_ou_instaveis():
    with pytest.raises(ValueError, match="janelas"):
        propose_calibration([scaled_window(k) for k in range(5)], CONFIG, V, None)
    marked = [make_window(k, flags=0x04) for k in range(20)]
    with pytest.raises(ValueError, match="janelas"):
        propose_calibration(marked, CONFIG, V, None)
    unstable = [scaled_window(k, gain_v=1 + 0.01 * (k % 2)) for k in range(12)]
    with pytest.raises(ValueError, match="instável"):
        propose_calibration(unstable, CONFIG, V, None)


def test_assistente_manda_set_e_save_pela_usb(window, tmp_path, monkeypatch):
    monkeypatch.setenv("PRISMA_CAL_DIR", str(tmp_path / "cal"))
    reader = FakeReader()
    window.reader = reader
    window._on_analyzer(CONFIG)
    for k in range(12):
        window._on_analyzer(scaled_window(k, gain_v=1.002))
    reader.sent.clear()

    class Dialog:
        def __init__(self, parent, config, recent):
            self.proposal = propose_calibration(recent(), config, V, None)

        def exec(self):
            return True

        def identification(self):
            return "CERT-1"

    assert window.calibrate_analyzer(Dialog)
    assert [x[:20] for x in reader.sent[:3]] == [b'{"cmd":"set","ch":0,', b'{"cmd":"set","ch":1,',
                                                 b'{"cmd":"set","ch":2,']
    assert reader.sent[3] == command("save", id="CERT-1")
    report = next((tmp_path / "cal").rglob("*_CERT-1.html"))   # sem pq_info: pasta "sem-serie"
    assert report.parent.name == "sem-serie" and "+0.200 %" in report.read_text(encoding="utf-8")
    assert "verificação não feita" in report.read_text(encoding="utf-8")
    # Como deixado: só conta depois que o aparelho confirma a gravação, e descarta as 2 primeiras janelas.
    for k in range(12):
        window._on_analyzer(scaled_window(20 + k, gain_v=1.002))     # antes da confirmação: ignoradas
    window._on_analyzer(replace(CONFIG, cal_id="CERT-1"))
    for k in range(2):
        window._on_analyzer(scaled_window(40 + k, gain_v=1.002))     # podem ter começado com a calibração antiga
    for k in range(10):
        window._on_analyzer(scaled_window(50 + k, gain_v=1.0005))
    html = report.read_text(encoding="utf-8")
    assert "+0.050 %" in html and "10 janelas medidas depois" in html and "verificação não feita" not in html
    assert "maior erro 0.050 %" in window.console.toPlainText() and window._cal_check is None
    reader.port = "192.168.0.20:3333"
    from PySide6.QtWidgets import QMessageBox
    shown = []
    QMessageBox.information, original = (lambda *a: shown.append(a[2])), QMessageBox.information
    try:
        assert not window.calibrate_analyzer(Dialog)  # pela rede, não
    finally:
        QMessageBox.information = original
    assert "USB" in shown[0]
    window._on_analyzer(AnalyzerAck("set", False, "so pela USB"))
    assert "recusou o comando set: so pela USB" in window.console.toPlainText()


def test_mensagens_novas_do_protocolo():
    cfg = parse_analyzer({"type": "pq_config", "saved": 1, "cal_id": "X", "cal_utc": 1733300000000, "f_nominal": 60,
                          "udin": 127, "wiring": "4w", "scale": [1] * 8, "offset": [0] * 8, "delay_us": [0] * 8})
    assert cfg.saved and cfg.cal_utc_ms == 1733300000000
    ev = parse_analyzer({"type": "pq_event", "kind": "dip", "channel": 1, "start": 10, "duration_ms": 50,
                         "extreme_pct": 70, "utc": 1733300000123})
    assert ev.describe().endswith("em 2024-12-04 08:13:20.123 UTC")
    old = parse_analyzer({"type": "pq_info", "firmware": "0.2.0", "protocol": 1, "fs": 16000, "f_nominal": 60,
                          "udin": 127, "wiring": "4w", "pga_v": 1, "pga_i": 1})
    assert old.clock == "none" and not old.calibrated  # firmware anterior, sem os campos novos


CONFIG_PGA = AnalyzerConfig(True, "C", 0, 60, 127, "4w", (943.857,) * 4 + (148.148,) * 4, (0.0,) * 8, (0.0,) * 8,
                            (1,) * 8, (1,) * 8, (800.0,) * 4 + (125.7,) * 4)


def test_faixa_das_correntes_pela_usb(window):
    reader = FakeReader()
    window.reader = reader
    window._on_analyzer(CONFIG_PGA)
    window._on_analyzer(make_window(0))
    assert window.choose_analyzer_range(choose=8) == 8
    assert reader.sent[-4:] == [command("set", ch=ch, pga=8) for ch in range(4, 8)]
    assert "até 15.71 A RMS" in window.console.toPlainText() and "recalibre" in window.console.toPlainText()


def test_sensor_das_correntes_pela_usb(window):
    from dataclasses import replace
    reader = FakeReader()
    window.reader = reader
    tc = replace(CONFIG_PGA, rogowski=(False,) * 8, cal_rogowski=(False,) * 8)
    window._on_analyzer(tc)
    window._on_analyzer(make_window(0))
    assert window.choose_analyzer_sensor(choose=True) is True
    assert reader.sent[-4:] == [command("set", ch=ch, rogowski=1) for ch in range(4, 8)]
    assert "bobina de Rogowski. A escala gravada foi medida com o outro sensor" in window.console.toPlainText()
    window._on_analyzer(replace(tc, rogowski=(False,) * 4 + (True,) * 4))
    assert "I1, I2, I3, IN com tipo de sensor (TC ou Rogowski) diferente" in window.console.toPlainText()


def test_aviso_de_ganho_diferente_do_calibrado(window):
    from dataclasses import replace
    window.reader = FakeReader()
    window._on_analyzer(replace(CONFIG_PGA, pga=(1,) * 4 + (8,) * 4))
    text = window.console.toPlainText()
    assert "I1, I2, I3, IN fora do ganho em que foram calibrados" in text
    assert replace(CONFIG_PGA, pga=(1,) * 4 + (8,) * 4).range_at(4, 1) == pytest.approx(125.7 * 8)


def test_referencia_acima_do_fundo_de_escala_e_recusada():
    from dataclasses import replace
    config = replace(CONFIG_PGA, range=(800.0,) * 4 + (40.0,) * 4)
    with pytest.raises(ValueError, match="fundo de escala"):
        propose_calibration([scaled_window(k) for k in range(12)], config, V, I)  # 50 A > 95 % de 40 A


def test_diagnostico_de_ligacao_no_console_e_na_linha(window, monkeypatch):
    from dataclasses import replace
    from PySide6.QtWidgets import QMessageBox
    window.reader = FakeReader()
    window._on_analyzer(AnalyzerInfo("0.4.0", 1, 16000, 60, 127, "4w", 1, 1, "ntp", True, "C"))
    w = scaled_window(0)
    fund = list(w.fund)
    fund[5] = -fund[5]                      # sensor de I2 invertido
    bad = replace(w, fund=tuple(fund))
    for k in range(6):
        window._on_analyzer(replace(bad, seq=k))
    assert "Diagnóstico erro: I2 oposta às outras correntes" in window.console.toPlainText()
    assert "diagnóstico(s): I2 oposta às outras correntes" in window.continuous_label.text()
    shown = []
    monkeypatch.setattr(QMessageBox, "information", lambda *a: shown.append(a[2]))
    assert "sensor de corrente invertido" in window.show_analyzer_diagnosis()
    for k in range(6, 12):
        window._on_analyzer(replace(w, seq=k))
    assert "Diagnóstico resolvido: I2 oposta" in window.console.toPlainText()


def test_linha_de_estado_alimenta_o_diagnostico(window):
    from prisma.core.protocol import parse_message
    window.reader = FakeReader()
    window._on_analyzer(AnalyzerInfo("0.4.0", 1, 16000, 60, 127, "4w", 1, 1, "ntp", True, "C"))
    base = ('{"type":"status","source":"PRISMA-ANALYZER","message":"ADC OK","adc":{"crc_err_i":0,"crc_err_v":%d,'
            '"drdy_timeouts":0,"gain_err":0,"ring_overflow":0,"acq_max_us":30,"proc_max_us":20000,"synced":1}}')
    window._on_status(parse_message(base % 0))
    window._on_status(parse_message(base % 4))
    assert "quadros SPI com CRC errado: 4 desde o último estado" in window.console.toPlainText()


def _sensor(port, state="identified", rom="F20000000010032D"):
    from prisma.core.analyzer import AnalyzerSensor
    if state != "identified":
        return AnalyzerSensor(port, 4 + port, state, rom, why="sem registro PRISMA")
    return AnalyzerSensor(port, 4 + port, state, rom, sensor="ct_voltage", model="TC-100", cert="C-9",
                          cal_utc=1733270400, ratio=300.0, delay_us=12.5, f_ref=60, i_nom=100.0, i_max=120.0,
                          class_pct=0.5, pga=1, points=2)


def test_dialogo_monta_o_registro_do_certificado(app):
    from prisma.core.sensor_record import SensorRecord, SensorType
    from prisma.ui.analyzer_sensor_record import SensorRecordDialog
    dialog = SensorRecordDialog(None, {0: _sensor(0), 1: _sensor(1, "empty", ""), 2: _sensor(2, "invalid",
                                                                                          "AA0000000010032D")})
    assert dialog.port_box.count() == 2                    # o conector vazio não aparece
    assert dialog.ratio.text() == "300" and dialog.model.text() == "TC-100"   # começa pelo que o sensor tem
    assert "2 ponto(s)" in dialog.message.text()
    dialog.set_point(0, 5, 0.9, 20)
    dialog.set_point(1, 100, 0.2, 3)
    record = dialog.build()
    assert record.type == SensorType.VOLTAGE_CT and record.ratio == 300 and record.delay_us == 12.5
    assert record.cal_utc == 1733270400 and [p.pct_in for p in record.points] == [5, 100]
    assert record.points[0].ratio_err == pytest.approx(0.009)
    assert SensorRecord.decode(record.encode()).cert == "C-9"
    dialog.set_point(2, 50, 0.1, 0)                        # fora de ordem
    with pytest.raises(ValueError, match="ordem"):
        dialog.build()
    dialog.points.clearContents()
    dialog.port_box.setCurrentIndex(1)                     # DS28E07 em branco
    dialog.i_max.setText("80")
    dialog.accept()
    assert dialog.record is None and "corrente" in dialog.message.text()
    dialog.i_max.setText("120")
    dialog.accept()
    assert dialog.port == 2 and dialog.rom == "AA0000000010032D" and dialog.record is not None


def test_registro_do_sensor_gravado_pela_usb(window):
    from prisma.core.analyzer import sensor_write_commands
    from prisma.core.sensor_record import Point, SensorRecord, SensorType
    from PySide6.QtWidgets import QMessageBox
    reader = FakeReader()
    window.reader = reader
    shown = []
    QMessageBox.information, original = (lambda *a: shown.append(a[2])), QMessageBox.information
    try:
        assert not window.write_analyzer_sensor()           # nenhum sensor identificado ainda
        window._on_analyzer(_sensor(1))
        record = SensorRecord(SensorType.VOLTAGE_CT, 1, 60, 300.0, 12.5, 100, 120, 0.5, "TC-100", 0, "C-10",
                              (Point(5, 0.009, 20),))

        class Dialog:
            def __init__(self, parent, sensors):
                assert set(sensors) == {1}
                self.port, self.rom, self.record = 1, sensors[1].rom, record

            def exec(self):
                return True

        reader.sent.clear()
        assert window.write_analyzer_sensor(Dialog)
        assert reader.sent == sensor_write_commands(1, "F20000000010032D", record.encode())
        assert reader.sent[-1] == command("sensor_write", port=1, rom="F20000000010032D")
        window._on_analyzer(AnalyzerAck("sensor_write", True, ""))
        assert "Registro gravado no sensor e conferido" in window.console.toPlainText()
        window._on_analyzer(AnalyzerAck("sensor_write", False, "outro sensor no conector"))
        assert "recusou o comando sensor_write: outro sensor no conector" in window.console.toPlainText()
        reader.port = "192.168.0.20:3333"
        assert not window.write_analyzer_sensor(Dialog)     # pela rede, não
    finally:
        QMessageBox.information = original
    assert "Nenhum sensor" in shown[0] and "USB" in shown[1]
