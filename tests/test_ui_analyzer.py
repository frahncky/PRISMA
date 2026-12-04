"""A interface com o PRISMA ANALYZER: o aparelho mede e o app exibe, sem recalcular."""
import cmath
import math

import numpy as np
import pytest

from prisma.core.analyzer import (AnalyzerAggregate, AnalyzerEvent, AnalyzerFrequency, AnalyzerInfo, AnalyzerWave,
                                  AnalyzerWindow, command)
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
    assert reader.sent == [command("info"), command("wave", every=2)]  # pede identificação e osciloscópio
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
