"""Bateria do PRISMA ANALYZER (placa principal rev F, BQ25895): diagnóstico, indicador no painel e
desligamento controlado do Raspberry no quiosque."""
import json
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from prisma.core.analyzer import battery_from_status
from prisma.core.analyzer_diagnostics import ERROR, INFO, WARNING, AnalyzerDiagnostics
from prisma.core.battery_guard import ShutdownGuard, power_off, poweroff_command
from prisma.main import parse_args
from prisma.ui import theme
from prisma.ui.touch_panel import PanelData, TouchPanel, battery_view

BASE = {"chg": 1, "bat": 1, "bat_mv": 3800, "bat_pct": 50.0, "bat_in": 0, "bat_chg": 0, "bat_ts": 0,
        "bat_fault": 0, "sys_mv": 3790, "vbus_mv": 0, "in_ma": 0, "in_src_ma": 0, "in_dpm": 0, "chg_hot": 0,
        "chg_restore": 0}
USB = {"bat_in": 1, "vbus_mv": 5000, "in_ma": 1500, "in_src_ma": 3000}
WEAK = {**USB, "bat_chg": 3, "bat_ma": 0, "in_dpm": 1}  # fonte no limite: a bateria ajuda


def bat(**changes):
    return battery_from_status({**BASE, **changes})


def codes(adc, previous=None) -> dict:
    diag = AnalyzerDiagnostics()
    if previous is not None:
        diag.update_status(previous)
    diag.update_status(adc)
    return {f.code: f for f in diag.findings() if f.code.startswith("bat.")}


def test_bateria_ignora_campos_ruins():
    state = battery_from_status({"chg": 1, "bat": 1, "bat_pct": "x", "bat_in": 9, "bat_ts": -1, "bat_mv": True})
    assert state.present and state.percent is None and state.source == "" and state.temperature == "normal"
    assert state.voltage_v == 0 and state.label() == "sem bateria"
    assert bat(bat_pct=104.0).percent == 100.0


def test_diagnostico_da_bateria():
    assert codes({"proc_max_us": 1}) == {}  # firmware sem carregador
    assert codes(BASE) == {}
    assert codes({"chg": 0})["bat.charger"].level == WARNING
    assert codes({**BASE, "bat": 0})["bat.absent"].level == WARNING
    assert codes({**BASE, "bat_pct": 12.0})["bat.level"].level == WARNING
    assert codes({**BASE, "bat_pct": 4.0})["bat.level"].level == ERROR
    assert "bat.level" not in codes({**BASE, **USB, "bat_pct": 4.0, "bat_chg": 3, "bat_ma": 900})  # carregando
    assert "bat.level" not in codes({**BASE, **USB, "bat_pct": 4.0, "bat_chg": 3, "bat_ma": 400, "in_dpm": 1})
    weak = codes({**BASE, **WEAK, "bat_pct": 4.0})["bat.level"]  # USB-C não dá conta
    assert weak.level == ERROR and "USB-C" in weak.text and "1,5 A" in weak.text
    fault = codes({**BASE, "bat_fault": 0x28})["bat.fault"]
    assert fault.level == ERROR and "bateria" in fault.text and "TSHUT" in fault.text
    assert "VBUS" in codes({**BASE, "bat_fault": 0x10})["bat.fault"].text
    assert codes({**BASE, "bat_ts": 4})["bat.temp"].level == WARNING
    assert codes({**BASE, **USB, "bat_ts": 2, "bat_chg": 3})["bat.temp"].level == INFO
    assert codes({**BASE, **USB, "bat_chg": 3, "chg_hot": 1})["bat.thermal"].level == INFO
    assert "NTC" in codes({**BASE, **USB, "bat": 0, "bat_ts": 5})["bat.absent"].text
    assert "bat.temp" not in codes({**BASE, "bat_ts": 2})  # sem carga, nada é reduzido
    assert codes({**BASE, "bat_ma": -5800})["bat.current"].level == WARNING
    assert "bat.restore" not in codes({**BASE, "chg_restore": 3})  # primeira linha: sem referência
    assert codes({**BASE, "chg_restore": 3}, previous=BASE)["bat.restore"].level == WARNING
    assert "bat.restore" not in codes({**BASE, "chg_restore": 3}, previous={**BASE, "chg_restore": 3})


@pytest.mark.parametrize("state, text, color", [
    (None, "", theme.MUTED),
    (battery_from_status({"chg": 0}), "", theme.MUTED),
    (bat(), "🔋 50 %", theme.TEXT),
    (bat(bat_pct=12.0), "🔋 12 %", theme.WARNING),
    (bat(bat_pct=3.0), "🔋 3 %", theme.DANGER),
    (bat(bat_pct=3.0, **USB, bat_chg=3, bat_ma=800), "⚡ 3 %", theme.SUCCESS),
    (bat(bat_pct=3.0, **WEAK), "⚡ 3 %", theme.DANGER),  # fonte fraca: descarregando
    (bat(bat=0), "sem bateria", theme.WARNING),
])
def test_indicador_de_bateria(state, text, color):
    assert battery_view(state) == (text, color)


def test_guarda_arma_cancela_e_desliga_uma_vez():
    guard = ShutdownGuard(threshold=5, confirm=3, countdown_s=60)
    low, ok, plugged = bat(bat_pct=4.0), bat(bat_pct=6.0), bat(bat_pct=4.0, **USB, bat_chg=3, bat_ma=900)
    assert [guard.update(low, t) for t in (0, 5)] == ["", ""]
    assert guard.update(ok, 10) == "" and guard.remaining(10) is None  # uma leitura acima zera
    assert [guard.update(low, t) for t in (15, 20, 25)] == ["", "", "armed"]
    assert guard.remaining(30) == 55 and "55 s" in guard.notice(30)
    assert not guard.due(84)
    assert guard.update(plugged, 40) == "cancelled" and guard.notice(40) == ""  # ligou a fonte
    assert guard.update(None, 45) == ""
    for t in (50, 55, 60):
        guard.update(low, t)
    # Sem leitura (carregador calado, pack fora): não cancela a contagem armada.
    for silent in (battery_from_status({"chg": 0}), bat(bat=0), None):
        assert guard.update(silent, 70) == "" and guard.remaining(70) == 50
    assert guard.update(bat(bat_pct=4.0, **WEAK), 75) == ""  # fonte fraca: segue
    assert guard.due(120) and not guard.due(121)  # sem linhas de estado, a contagem continua
    assert guard.update(low, 125) == "" and guard.remaining(125) is None
    guard.retry(130)  # o comando falhou: nova contagem
    assert guard.remaining(130) == 60 and guard.due(190)


def test_guarda_sem_leitura_nao_arma():
    guard = ShutdownGuard(confirm=2)
    low = bat(bat_pct=4.0)
    assert guard.update(low, 0) == "" and guard.update(None, 5) == "" and guard.update(low, 10) == ""
    assert guard.update(low, 15) == "armed"


def test_comando_de_desligar():
    assert poweroff_command("linux") == ["systemctl", "poweroff"]
    assert poweroff_command("win32") == ["shutdown", "/s", "/t", "0"]
    import subprocess
    calls = []

    def ok(cmd, **kw):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, "", "")
    assert power_off(ok) == "" and calls == [poweroff_command()]

    def denied(cmd, **kw):
        return subprocess.CompletedProcess(cmd, 1, "", "Interactive authentication required.\n")
    assert "saiu com 1: Interactive authentication required." in power_off(denied)

    def missing(cmd, **kw):
        raise FileNotFoundError("não há")
    assert "não há" in power_off(missing)

    def hung(cmd, **kw):
        raise subprocess.TimeoutExpired(cmd, kw["timeout"])
    assert "timed out" in power_off(hung)


def test_painel_mostra_bateria_e_aviso(app):
    state = {"bat": bat(), "notice": ""}
    panel = TouchPanel(lambda: PanelData(None, "AQUISIÇÃO SERIAL REAL — COM3", age_s=0.1, battery=state["bat"],
                                         notice=state["notice"]))
    try:
        assert not panel.battery_label.isHidden() and panel.battery_label.text() == "🔋 50 %"
        assert "na bateria" in panel.battery_label.toolTip()
        state["notice"] = "Bateria no fim: o sistema desliga em 42 s"
        panel.refresh()
        assert not panel.banner.isHidden() and "42 s" in panel.link_text and "42 s" in panel.banner.text()
        state["bat"] = None
        panel.refresh()
        assert panel.battery_label.isHidden()
    finally:
        panel.close()


def test_quiosque_desliga_o_sistema_com_a_bateria_no_fim(app, monkeypatch):
    from prisma.core.protocol import parse_message
    from prisma.ui import kiosk
    from prisma.ui.main_window import MainWindow

    monkeypatch.setattr(kiosk, "keep_display_on", lambda on: True)
    window = MainWindow()
    window.timer.stop()
    clock = {"t": 1000.0}
    window._clock = lambda: clock["t"]
    calls = []
    window._power_off = lambda: calls.append(1) or ""

    def status(**adc):
        payload = {"type": "status", "source": "PRISMA-ANALYZER", "message": "ADC OK",
                   "adc": {"proc_max_us": 1, **BASE, **adc}}
        window._on_status(parse_message(json.dumps(payload)))
        clock["t"] += 5

    try:
        window.enable_battery_shutdown(ShutdownGuard(confirm=2, countdown_s=30))
        status(bat_pct=3.0)
        status(bat_pct=3.0)
        assert window.analyzer_battery.percent == 3.0
        assert window.battery_notice() == ""  # fora do quiosque nada acontece
        window.enter_kiosk(hide_cursor=False)
        status(bat_pct=3.0)
        status(bat_pct=3.0)
        # armado em t = 1015 (2ª linha no quiosque), desliga em 1045; agora t = 1020
        assert "desliga em 30 s" in window.console.toPlainText() and "25 s" in window.battery_notice()
        window.touch_panel.refresh()
        assert window.touch_panel.battery_label.text() == "🔋 3 %"
        assert "desliga em" in window.touch_panel.link_text
        clock["t"] += 24
        window._check_shutdown()
        assert calls == []
        clock["t"] += 2
        window._check_shutdown()
        window._check_shutdown()
        assert calls == [1] and "desligando o sistema" in window.console.toPlainText()
        window._power_off = lambda: calls.append(2) or "systemctl poweroff saiu com 1"
        window.shutdown_guard.retry(clock["t"])
        clock["t"] += 31
        window._check_shutdown()
        assert calls == [1, 2] and "nova tentativa em 30 s" in window.console.toPlainText()
        assert "30 s" in window.battery_notice()
        window._on_disconnected()
        assert window.analyzer_battery is None
    finally:
        window.exit_kiosk()
        window.close()


def test_argumento_desligar_bateria():
    args = parse_args(["--quiosque", "--port", "/dev/ttyACM0", "--desligar-bateria"])
    assert args.quiosque and args.desligar_bateria
    assert not parse_args([]).desligar_bateria


def test_quiosque_pela_rede_nao_desliga(app, monkeypatch):
    from prisma.core.protocol import parse_message
    from prisma.ui import kiosk
    from prisma.ui.main_window import MainWindow

    class NetReader:
        network = True

    monkeypatch.setattr(kiosk, "keep_display_on", lambda on: True)
    window = MainWindow()
    window.timer.stop()
    try:
        window.enable_battery_shutdown(ShutdownGuard(confirm=1))
        window.enter_kiosk(hide_cursor=False)
        window.reader = NetReader()
        payload = {"type": "status", "source": "PRISMA-ANALYZER", "message": "ADC OK",
                   "adc": {"proc_max_us": 1, **BASE, "bat_pct": 2.0}}
        window._on_status(parse_message(json.dumps(payload)))
        assert window.analyzer_battery.percent == 2.0 and window.shutdown_guard.remaining(0) is None
    finally:
        window.reader = None
        window.exit_kiosk()
        window.close()
