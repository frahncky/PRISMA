"""Janela do PRISMA: instrumentos virtuais, editor C e aquisição serial."""
from __future__ import annotations

from collections import deque
from pathlib import Path
import json
import time
from dataclasses import replace
from datetime import datetime, timezone
import sqlite3
import numpy as np
import pyqtgraph as pg

from PySide6.QtCore import QSize, QTimer, Qt
from PySide6.QtGui import QAction, QFont, QIcon, QKeySequence
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QMainWindow,
    QInputDialog, QMessageBox, QPlainTextEdit, QPushButton, QSplitter, QTabWidget,
    QVBoxLayout, QWidget, QGridLayout, QSizePolicy,
    QTableWidgetItem,
)

from prisma import __version__
from prisma.core.measurement import (summary_measurement, LIMIT_THD_PERCENT, LIMIT_UNBALANCE_PERCENT, MeterStats, SignalBuffer, analyze,
                                     sequence_components, three_phase, with_wiring, WIRINGS, WIRING_LABELS)
from prisma.core.protocol import CMD_INFO, Sample
from prisma.core.analyzer import (GAINS, AnalyzerAck, AnalyzerAggregate, AnalyzerConfig, AnalyzerEvent,
                                  AnalyzerFrequency, AnalyzerInfo, AnalyzerPower, AnalyzerSelfTest, AnalyzerSensor,
                                  AnalyzerWave,
                                  AnalyzerWindow, BatteryState, MIN_CAL_WINDOWS,
                                  analyzer_measurement, battery_from_status, command as analyzer_command, flag_text,
                                  sensor_write_commands)
from prisma.core.analyzer_diagnostics import AnalyzerDiagnostics
from prisma.core.battery_guard import ShutdownGuard, power_off
from prisma.core.recording import CsvRecorder
from prisma.core.link import link_label, network_address, network_url
from prisma.core.serial_reader import SerialReader
from prisma.core.history import SqliteRecorder
from prisma.ui import theme
from prisma.ui.editor import CodeEditor, EditorPanel
from prisma.ui.features import FeaturesMixin
from prisma.ui.meter import MeterTable, degrees as _degrees, si

COLORS = theme.PHASE
# DEMOEM: ADC de 16 bits com VREFH = VDD do regulador de 3,3 V (confirmar com multímetro).
ADC_VREF_V = 3.3
ADC_FULL_SCALE = 65535
CURRENT_CHANNELS = ("ia", "ib", "ic")


def nominal_gain(channel: str) -> float:
    """Volts no pino por contagem, sem calibração.

    Tensões: entrada simples, 0..65535 = 0..Vref. Correntes: entrada diferencial
    (complemento de 2, ±Vref) que o firmware manda em binário deslocado, então
    cada contagem vale Vref / 32768 (o dobro).
    """
    return ADC_VREF_V / 32768 if channel in CURRENT_CHANNELS else ADC_VREF_V / ADC_FULL_SCALE
ICON_PATH = Path(__file__).with_name("assets") / "prisma.svg"


def app_icon() -> QIcon:
    return QIcon(str(ICON_PATH))

FIRMWARE_SKELETON = """/* PRISMA - exemplo ilustrativo (NÃO é firmware pronto para gravação).
 * Alvo planejado: Freescale MCF51EM256 / ColdFire V1.
 * Configurar relógio, SCI, ADC e GPIO com as ferramentas da DEMOEM.
 * O firmware real deverá emitir JSON conforme docs/protocolo.md.
 */
#include <stdint.h>

int main(void)
{
    /* TODO: inicializar hardware e configurar SCI e ADC. */
    while (1) {
        /* TODO: ler sinais e transmitir amostras por SCI. */
    }
    return 0;
}
"""

STYLE = theme.STYLE


class NoticeLabel(QLabel):
    """Aviso que só aparece quando há texto (sinal ausente, análise indisponível…)."""

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("notice")
        self.setTextFormat(Qt.TextFormat.RichText)
        self.setWordWrap(True)
        self.hide()

    def setText(self, text: str) -> None:  # noqa: N802 (API do Qt)
        super().setText(text)
        self.setVisible(bool(text))


class MainWindow(FeaturesMixin, QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("PRISMA · Analisador de energia")
        self.resize(1480, 920)
        self.setMinimumSize(1060, 700)
        self.setStyleSheet(STYLE)
        self.setWindowIcon(app_icon())
        self.paused = False
        self._session_t0: float | None = None
        self._last_record_t = float("-inf")
        self.raw_counts = False
        pg.setConfigOptions(antialias=True, background=theme.PLOT_BG, foreground=theme.MUTED)
        self.buffer = SignalBuffer()
        self.stats = MeterStats()
        self._clock = time.monotonic  # substituível nos testes
        self._energy_sample_t: float | None = None
        # Medição contínua da placa (quadros de resumo): energia sem lacunas.
        self.last_summary = None
        self._summary_clock: float | None = None  # relógio do PC na chegada do último resumo
        self._summary_t: float | None = None      # base de tempo da energia: soma das janelas
        self._last_summary_seq: int | None = None
        self.summaries_lost = 0
        # PRISMA ANALYZER: o aparelho mede (IEC 61000-4-30 classe S) e o app exibe.
        self.analyzer_info: AnalyzerInfo | None = None
        self.analyzer_window: AnalyzerWindow | None = None
        self.analyzer_frequency: AnalyzerFrequency | None = None
        self.analyzer_harmonics: list[float] = []  # % da fundamental de V1, da última agregação de 150/180 ciclos
        self.analyzer_events: list[AnalyzerEvent] = []
        self._analyzer_clock: float | None = None  # relógio do PC na chegada da última janela
        self._analyzer_t: float | None = None      # base de tempo da energia: soma das durações das janelas
        self._analyzer_seq: int | None = None
        self._analyzer_asked = False
        self.analyzer_config: AnalyzerConfig | None = None
        self.analyzer_sensors: dict[int, AnalyzerSensor] = {}  # último pq_sensor de cada conector
        self.analyzer_selftest: AnalyzerSelfTest | None = None  # último pq_selftest (rev B)
        self._cal_check: dict | None = None  # verificação depois do ajuste, à espera de janelas
        self.analyzer_recent: deque[AnalyzerWindow] = deque(maxlen=50)  # ~10 s, para a calibração
        self.analyzer_diag = AnalyzerDiagnostics()
        self.analyzer_battery: BatteryState | None = None  # bateria da placa principal (linha de estado)
        self.shutdown_guard: ShutdownGuard | None = None  # --desligar-bateria (quiosque)
        self._power_off = power_off  # substituível nos testes
        self._analyzer_time_sent: float | None = None  # relógio do PC no último acerto da hora do aparelho
        self.energy = self.stats.energy
        self.reader: SerialReader | None = None
        self.kiosk = False
        self.wiring = "tri"  # ligação do experimento: mono, bi ou tri (ver set_wiring)
        self._last_data_clock: float | None = None  # chegada do último dado da placa (monotônico)
        self._serial_open_clock: float | None = None
        self._telemetry_warning_shown = False
        self.recorder: CsvRecorder | SqliteRecorder | None = None
        self.current_file: Path | None = None
        self.demo_index = 0
        self.mode = "DEMONSTRAÇÃO — SINAIS SINTÉTICOS"
        self._invalid_sample_logs = 0
        self._build_ui()
        self.reset_energy()
        self._build_menu()
        self._build_features()
        self.set_wiring(str(self.settings.value("wiring", "tri")), save=False)
        self.refresh_ports()
        self.timer = QTimer(self)
        self.timer.setInterval(50)
        self.timer.timeout.connect(self._tick)
        self.timer.start()
        self._log(f"PRISMA v{__version__} iniciado em MODO DEMONSTRAÇÃO (sem dados de hardware).")
        self._log("Abra um projeto para configurar a toolchain. Integração DEMOEM ainda requer validação física.")

    def _build_menu(self) -> None:
        menu = self.menuBar().addMenu("Arquivo")
        for name, fn in (("Abrir código C…", self.open_code), ("Salvar código C…", self.save_code)):
            action = QAction(name, self)
            action.triggered.connect(fn)
            menu.addAction(action)
        view = self.menuBar().addMenu("Exibir")
        for name, fn, keys in (
            ("Pausar / retomar gráficos", self.toggle_pause, "Space"),
            ("Exportar imagem dos instrumentos…", self.export_snapshot, "Ctrl+Shift+S"),
            ("Tela cheia", self.toggle_fullscreen, "F11"),
            ("Painel touch", self.open_touch_panel, "F10"),
        ):
            action = QAction(name, self)
            action.setShortcut(QKeySequence(keys))
            action.triggered.connect(lambda _=False, f=fn: f())
            view.addAction(action)
        info = self.menuBar().addMenu("Ajuda")
        about = QAction("Sobre o PRISMA", self)
        about.triggered.connect(self.show_about)
        info.addAction(about)
        acquisition = self.menuBar().addMenu("Aquisição")
        self.record_action = QAction("Iniciar registro CSV…", self)
        self.record_action.triggered.connect(self.toggle_recording)
        acquisition.addAction(self.record_action)
        calibrate = QAction("Calibrar o PRISMA ANALYZER…", self)
        calibrate.triggered.connect(lambda _=False: self.calibrate_analyzer())
        acquisition.addAction(calibrate)
        current_range = QAction("Faixa das correntes do PRISMA ANALYZER…", self)
        current_range.triggered.connect(lambda _=False: self.choose_analyzer_range())
        acquisition.addAction(current_range)
        sensor = QAction("Sensor das correntes do PRISMA ANALYZER…", self)
        sensor.triggered.connect(lambda _=False: self.choose_analyzer_sensor())
        acquisition.addAction(sensor)
        sensor_record = QAction("Gravar o registro do sensor de corrente…", self)
        sensor_record.triggered.connect(lambda _=False: self.write_analyzer_sensor())
        acquisition.addAction(sensor_record)
        diagnosis = QAction("Diagnóstico do PRISMA ANALYZER…", self)
        diagnosis.triggered.connect(lambda _=False: self.show_analyzer_diagnosis())
        acquisition.addAction(diagnosis)
        self.record_label = QLabel("CSV: inativo")
        self.statusBar().addPermanentWidget(self.record_label)

    def toggle_recording(self, checked=False, *, backend: str = "csv") -> None:
        if self.recorder is not None:
            self.stop_recording()
            return
        if not self.mode.startswith(("DEMONSTRAÇÃO", "AQUISIÇÃO SERIAL REAL")):
            QMessageBox.information(self, "Registro CSV", "Ative o modo demo ou aguarde amostras da serial.")
            return
        sqlite = backend == "sqlite"
        filename, _ = QFileDialog.getSaveFileName(self, "Registrar amostras",
            "historico.sqlite" if sqlite else "aquisicao.csv",
            "SQLite (*.sqlite *.db)" if sqlite else "CSV (*.csv)")
        if not filename:
            return
        try:
            metadata = json.dumps({"name": self.calibration.name, "channels": self.calibration.channels}, ensure_ascii=False)
            source = f"{self.mode} | calibração: {metadata}"
            self.recorder = SqliteRecorder(Path(filename), source, metadata) if sqlite else CsvRecorder(Path(filename), source)
        except (OSError, sqlite3.Error) as exc:
            QMessageBox.critical(self, "Erro ao iniciar registro", str(exc))
            return
        self.record_action.setText("Parar registro")
        self.sqlite_action.setText("Parar registro")
        self.record_label.setText(f"{'SQLite' if sqlite else 'CSV'}: gravando · 0 amostras")
        self._log(f"Registro iniciado: {filename} | {self.mode}")

    def stop_recording(self) -> None:
        recorder = self.recorder
        self.recorder = None
        if recorder is None:
            return
        try:
            recorder.close()
        except (OSError, sqlite3.Error) as exc:
            self._log(f"Erro ao finalizar CSV: {exc}")
        self.record_action.setText("Iniciar registro CSV…")
        self.sqlite_action.setText("Iniciar histórico SQLite…")
        self.record_label.setText("CSV: inativo")
        self._log(f"Registro CSV encerrado: {recorder.count} amostras | {recorder.path}")

    def _record_sample(self, sample: Sample) -> None:
        if self.recorder is not None:
            try:
                self.recorder.write(sample)
            except (OSError, sqlite3.Error) as exc:
                self._log(f"Erro de escrita CSV: {exc}")
                self.stop_recording()

    def _card(self, caption: str, color: str = theme.TEXT, hint: str = "",
              action: QWidget | None = None) -> tuple[QFrame, QLabel, QLabel]:
        frame = QFrame()
        frame.setObjectName("card")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(14, 6, 14, 6)
        layout.setSpacing(2)
        title = QLabel(caption)
        title.setObjectName("cardCaption")
        title.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        value = QLabel("—")
        value.setObjectName("cardValue")
        value.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        value.setStyleSheet(f"color: {color};")
        sub = QLabel(hint)
        sub.setObjectName("cardHint")
        sub.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        if action is None:
            layout.addWidget(title)
        else:
            head = QHBoxLayout()
            head.addWidget(title)
            head.addStretch(1)
            head.addWidget(action)
            layout.addLayout(head)
        layout.addWidget(value, stretch=1)
        layout.addWidget(sub, alignment=Qt.AlignmentFlag.AlignBottom)
        return frame, value, sub

    @staticmethod
    def _plot(title: str) -> pg.PlotWidget:
        plot = pg.PlotWidget()
        plot.setBackground(theme.PLOT_BG)
        plot.setTitle(title, color=theme.MUTED, size="10pt")
        plot.showGrid(x=True, y=True, alpha=0.12)
        for axis in ("left", "bottom"):
            plot.getAxis(axis).setPen(pg.mkPen(theme.BORDER))
            plot.getAxis(axis).setTextPen(pg.mkPen(theme.MUTED))
            plot.getAxis(axis).setTickFont(QFont("Segoe UI", 9))
        plot.getAxis("left").setWidth(52)
        plot.setMenuEnabled(False)
        return plot

    @staticmethod
    def _titled(title: str, widget: QWidget) -> tuple[QFrame, QLabel]:
        """Card com título no mesmo estilo do osciloscópio."""
        frame = QFrame()
        frame.setObjectName("card")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(10, 8, 10, 8)
        label = QLabel(title)
        label.setObjectName("panelTitle")
        label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        label.setToolTip(title)
        label.setMinimumHeight(28)
        layout.addWidget(label)
        layout.addWidget(widget, stretch=1)
        return frame, label

    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Barra lateral: marca, navegação e estado da conexão.
        rail = QFrame()
        rail.setObjectName("rail")
        rail.setFixedWidth(224)
        side = QVBoxLayout(rail)
        side.setContentsMargins(16, 18, 16, 16)
        side.setSpacing(4)
        brand_row = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(app_icon().pixmap(QSize(42, 42)))
        brand_row.addWidget(logo)
        names = QVBoxLayout()
        names.setSpacing(0)
        brand = QLabel("PRISMA")
        brand.setObjectName("brand")
        sub = QLabel("Analisador de energia")
        sub.setObjectName("brandSub")
        names.addWidget(brand)
        names.addWidget(sub)
        brand_row.addLayout(names, stretch=1)
        side.addLayout(brand_row)
        side.addSpacing(24)
        navigation_label = QLabel("ÁREA DE TRABALHO")
        navigation_label.setObjectName("railSection")
        side.addWidget(navigation_label)
        side.addSpacing(6)
        self.nav_buttons: list[tuple[QPushButton, QWidget]] = []
        self._nav_layout = QVBoxLayout()
        self._nav_layout.setSpacing(2)
        side.addLayout(self._nav_layout)
        side.addStretch(1)
        panel_button = QPushButton("  Painel touch")
        panel_button.setIcon(theme.icon("scope", theme.ACCENT))
        panel_button.setToolTip("Abrir painel de medição em tela cheia (F10)")
        panel_button.clicked.connect(lambda: self.open_touch_panel())
        side.addWidget(panel_button)
        side.addSpacing(16)
        device_label = QLabel("CONEXÃO DO EQUIPAMENTO")
        device_label.setObjectName("railSection")
        side.addWidget(device_label)
        self.hw_status = QLabel()
        side.addWidget(self.hw_status)
        self.board_label = QLabel("DEMOEM · MCF51EM256")
        self.board_label.setWordWrap(True)
        self.board_label.setObjectName("brandSub")
        self.board_label.setStyleSheet(f"color: {theme.SUBTLE}; font-weight: 400; letter-spacing: 0;")
        side.addWidget(self.board_label)
        self._set_link_status("Serial desconectada", theme.SUBTLE)
        outer.addWidget(rail)

        content = QVBoxLayout()
        content.setContentsMargins(0, 0, 0, 0)
        content.setSpacing(0)
        outer.addLayout(content, stretch=1)

        # Barra superior: título da página, estado e conexão.
        topbar = QFrame()
        topbar.setObjectName("topbar")
        header = QVBoxLayout(topbar)
        header.setContentsMargins(20, 10, 16, 10)
        header.setSpacing(0)
        top = QHBoxLayout()
        header.addLayout(top)
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(8)
        self.page_title = QLabel("Instrumentação")
        self.page_title.setObjectName("pageTitle")
        self.page_title.hide()  # A área atual já está identificada na navegação.
        self.mode_label = QLabel()
        self.mode_label.setObjectName("pill")
        top.addWidget(self.mode_label)
        self.pause_chip = QLabel("Pausado")
        self.pause_chip.setObjectName("pill")
        self.pause_chip.setStyleSheet(theme.pill_style("pause"))
        self.pause_chip.setVisible(False)
        top.addWidget(self.pause_chip)
        top.addStretch(1)
        self.page_description = QLabel()
        self.page_description.setObjectName("pageDescription")
        self.page_description.setWordWrap(True)
        self.page_description.hide()
        self.btn_pause = QPushButton()
        self.btn_pause.setObjectName("icon")
        self.btn_pause.setCheckable(True)
        self.btn_pause.setIcon(theme.icon("pause"))
        self.btn_pause.setAccessibleName("Pausar ou retomar gráficos")
        self.btn_pause.setToolTip("Pausar gráficos (Espaço). A aquisição e o registro continuam.")
        self.btn_pause.clicked.connect(lambda _=False: self.toggle_pause())
        self.btn_snapshot = QPushButton()
        self.btn_snapshot.setObjectName("icon")
        self.btn_snapshot.setIcon(theme.icon("camera"))
        self.btn_snapshot.setAccessibleName("Exportar imagem dos instrumentos")
        self.btn_snapshot.setToolTip("Exportar imagem dos instrumentos (Ctrl+Shift+S)")
        self.btn_snapshot.clicked.connect(lambda _=False: self.export_snapshot())
        self.btn_report = QPushButton()
        self.btn_report.setObjectName("icon")
        self.btn_report.setIcon(theme.icon("report"))
        self.btn_report.setAccessibleName("Gerar relatório da análise")
        self.btn_report.setToolTip("Gerar relatório HTML com gráficos e tabelas da análise atual")
        self.btn_report.clicked.connect(lambda _=False: self.export_report())
        top.addWidget(self.btn_pause)
        top.addWidget(self.btn_snapshot)
        top.addWidget(self.btn_report)
        connection = top
        self.wiring_combo = QComboBox()
        for key, label in WIRING_LABELS.items():
            self.wiring_combo.addItem(label, key)
        self.wiring_combo.setToolTip("Ligação do experimento: fases com sensores (A; A e B; A, B e C)")
        self.wiring_combo.currentIndexChanged.connect(
            lambda _=0: self.set_wiring(self.wiring_combo.currentData()))
        self.wiring_combo.setAccessibleName("Ligação do experimento")
        connection.addWidget(self.wiring_combo)
        self.port_combo = QComboBox()
        self.port_combo.setMinimumWidth(240)
        self.port_combo.setMaximumWidth(380)
        self.port_combo.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.port_combo.setToolTip("Porta serial da placa ou gateway na rede (Wi-Fi)")
        self.port_combo.activated.connect(self._on_port_activated)
        self.port_combo.setAccessibleName("Porta serial ou gateway de rede")
        connection.addWidget(self.port_combo, stretch=1)
        refresh = QPushButton()
        refresh.setObjectName("icon")
        refresh.setIcon(theme.icon("refresh"))
        refresh.setAccessibleName("Atualizar dispositivos disponíveis")
        refresh.setToolTip("Atualizar portas COM e gateways salvos")
        refresh.clicked.connect(self.refresh_ports)
        connection.addWidget(refresh)
        self.b_connect = QPushButton("Conectar")
        self.b_connect.setObjectName("primary")
        self.b_connect.setIcon(theme.icon("plug", "#ffffff"))
        self.b_connect.clicked.connect(self.connect_serial)
        connection.addWidget(self.b_connect)
        self.btn_demo = QPushButton("Demo")
        self.btn_demo.setText("")
        self.btn_demo.setObjectName("icon")
        self.btn_demo.setAccessibleName("Iniciar demonstração")
        self.btn_demo.setIcon(theme.icon("wave"))
        self.btn_demo.setToolTip("Sinais trifásicos sintéticos, sem placa")
        self.btn_demo.clicked.connect(self.start_demo)
        connection.addWidget(self.btn_demo)
        content.addWidget(topbar)

        # Ações que pertencem a outras páginas (posicionadas nelas).
        self.btn_open = QPushButton("Abrir")
        self.btn_open.setIcon(theme.icon("open"))
        self.btn_open.clicked.connect(self.open_code)
        self.btn_save = QPushButton("Salvar")
        self.btn_save.setIcon(theme.icon("save"))
        self.btn_save.clicked.connect(self.save_code)
        self.btn_compile = QPushButton("Compilar")
        self.btn_compile.setIcon(theme.icon("build"))
        self.btn_flash = QPushButton("Gravar")
        self.btn_flash.setIcon(theme.icon("flash"))
        for b in (self.btn_compile, self.btn_flash):
            b.setEnabled(False)

        self.tabs = QTabWidget()
        self.tabs.tabBar().hide()
        self.tabs.currentChanged.connect(self._sync_nav)
        content.addWidget(self.tabs, stretch=1)

        # Página de instrumentação: medições + indicadores em cima, gráficos embaixo.
        # Duas faixas (e não três) para caber em telas de 720 px de altura.
        dashboard = QWidget()
        dash = QVBoxLayout(dashboard)
        dash.setContentsMargins(20, 16, 20, 14)
        dash.setSpacing(14)
        self.details = NoticeLabel()
        dash.addWidget(self.details)
        metrics = QHBoxLayout()
        metrics.setSpacing(14)
        self.meter = MeterTable()
        self.metric_labels = self.meter.voltage_labels
        metrics.addWidget(self.meter, stretch=3)
        kpis = QGridLayout()
        kpis.setHorizontalSpacing(12)
        kpis.setVerticalSpacing(10)
        card, self.frequency_label, self.frequency_hint = self._card("Frequência", theme.ACCENT, "fundamental")
        kpis.addWidget(card, 0, 0)
        card, self.thd_label, self.thd_hint = self._card("THD tensão · fase A", hint="h2–h15")
        kpis.addWidget(card, 0, 1)
        reset = QPushButton("Zerar")
        reset.setObjectName("ghost")
        reset.setToolTip("Zerar energia, demanda máxima e valores mínimos/máximos")
        reset.clicked.connect(lambda _=False: self.reset_energy())
        card, self.energy_label, self.energy_hint = self._card("Energia ativa", theme.SUCCESS, "aguardando correntes",
                                                               action=reset)
        kpis.addWidget(card, 1, 0)
        card, self.reactive_energy_label, _ = self._card("Energia reativa", hint="fundamental")
        kpis.addWidget(card, 1, 1)
        card, self.unbalance_label, self.unbalance_hint = self._card(
            "Desequilíbrio de tensão", hint=f"limite {LIMIT_UNBALANCE_PERCENT:.0f} % (PRODIST)")
        kpis.addWidget(card, 2, 0)
        card, self.sequence_label, self.sequence_hint = self._card("Sequência de fases", hint="")
        kpis.addWidget(card, 2, 1)
        metrics.addLayout(kpis, stretch=2)
        # A grade tem três linhas. Reservar altura proporcional evita que os
        # cards sejam comprimidos e pintem sobre a linha seguinte em 1366×768.
        dash.addLayout(metrics, stretch=3)

        self.wave = self._plot("Osciloscópio")
        self.wave.setLabel("left", "Tensão", units="V")
        self.wave.setLabel("bottom", "Tempo", units="s")
        self.curves = {
            phase: self.wave.plot(pen=pg.mkPen(theme.PHASE[phase], width=2), name=f"V{phase.lower()}")
            for phase in ("A", "B", "C")
        }
        scope_card = QFrame()
        scope_card.setObjectName("card")
        scope_layout = QVBoxLayout(scope_card)
        scope_layout.setContentsMargins(10, 8, 10, 8)
        scope_head = QHBoxLayout()
        scope_title = QLabel("OSCILOSCÓPIO")
        scope_title.setObjectName("panelTitle")
        scope_head.addWidget(scope_title)
        scope_head.addSpacing(14)
        self.scope_legend = QLabel(theme.phase_legend("V"))
        self.scope_legend.setStyleSheet("font-weight: 700;")
        scope_head.addWidget(self.scope_legend)
        scope_head.addStretch(1)
        self.trigger_check = QCheckBox("Disparo")
        self.trigger_check.setChecked(True)
        self.trigger_check.setToolTip("Alinha a tela na subida do canal com mais sinal, mantendo a forma de onda parada.")
        scope_head.addWidget(self.trigger_check)
        scope_head.addSpacing(10)
        scope_head.addWidget(QLabel("Janela"))
        self.cycles_combo = QComboBox()
        self.cycles_combo.addItems(["2 ciclos", "4 ciclos", "8 ciclos", "250 ms"])
        self.cycles_combo.setCurrentIndex(1)
        scope_head.addWidget(self.cycles_combo)
        scope_layout.addLayout(scope_head)
        self.wave.setTitle(None)
        self.wave.setMinimumHeight(160)
        scope_layout.addWidget(self.wave)

        self.phasor = self._plot("")
        self.phasor.setTitle(None)
        self.phasor.setAspectLocked(True)
        self.phasor.getAxis("left").setStyle(showValues=False)
        self.phasor.getAxis("bottom").setStyle(showValues=False)
        self.phasor.setXRange(-185, 185, padding=0)
        self.phasor.setYRange(-185, 185, padding=0)
        self.harmonics = self._plot("")
        self.harmonics.setTitle(None)
        self.harmonics.showGrid(x=False, y=True, alpha=0.12)
        self.harmonics.setXRange(1.5, 15.5, padding=0)
        charts = QHBoxLayout()
        charts.setSpacing(14)
        scope_card.setMinimumWidth(0)
        scope_card.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        charts.addWidget(scope_card, stretch=5)
        card, self.phasor_title = self._titled("FASORES", self.phasor)
        card.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        charts.addWidget(card, stretch=3)
        card, self.harmonics_title = self._titled("HARMÔNICAS · FASE A (%)", self.harmonics)
        card.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        charts.addWidget(card, stretch=3)
        dash.addLayout(charts, stretch=2)
        self.tabs.addTab(dashboard, "Instrumentação")

        # Página do editor de firmware.
        editor_page = QWidget()
        editor_layout = QVBoxLayout(editor_page)
        editor_layout.setContentsMargins(20, 16, 20, 12)
        editor_bar = QHBoxLayout()
        self.file_label = QLabel("Sem arquivo · exemplo ilustrativo")
        self.file_label.setObjectName("muted")
        editor_bar.addWidget(self.file_label)
        editor_bar.addStretch(1)
        editor_bar.addWidget(self.btn_open)
        editor_bar.addWidget(self.btn_save)
        editor_layout.addLayout(editor_bar)
        self.editor = CodeEditor(FIRMWARE_SKELETON)
        self.editor_panel = EditorPanel(self.editor)
        editor_layout.addWidget(self.editor_panel)
        self.editor_page = editor_page
        self.tabs.addTab(editor_page, "Firmware C")
        self._add_nav("Instrumentação", dashboard, "scope")
        self._add_nav("Firmware C", editor_page, "code")

        # Console recolhível.
        self.console = QPlainTextEdit()
        self.console.setReadOnly(True)
        self.console.setObjectName("log")
        self.console.setFixedHeight(130)
        self.console.setVisible(False)
        console_wrap = QWidget()
        console_layout = QVBoxLayout(console_wrap)
        console_layout.setContentsMargins(20, 0, 20, 10)
        console_layout.addWidget(self.console)
        content.addWidget(console_wrap)
        self.btn_console = QPushButton("Console")
        self.btn_console.setObjectName("ghost")
        self.btn_console.setIcon(theme.icon("terminal", theme.MUTED, 16))
        self.btn_console.setCheckable(True)
        self.btn_console.toggled.connect(self.console.setVisible)
        self.statusBar().addPermanentWidget(self.btn_console)
        self._set_mode(self.mode)

    def _set_link_status(self, text: str, color: str) -> None:
        self.hw_status.setText(f"<span style='color:{color}'>●</span> {text}")
        self.hw_status.setStyleSheet(f"color: {theme.MUTED};")

    def _log(self, message: str) -> None:
        self.console.appendPlainText(message)

    def _set_mode(self, label: str, real: bool = False) -> None:
        self.mode = label
        short = label.split(" — ")[0].capitalize()
        kind = "real" if real else ("demo" if label.startswith("DEMONSTRAÇÃO") else "idle")
        self.mode_label.setText(("● " if real else "") + short)
        self.mode_label.setToolTip(label)
        self.mode_label.setStyleSheet(theme.pill_style(kind))
        self.statusBar().showMessage(label.capitalize())

    NETWORK_ITEM = "__network__"

    def _network_entry(self, url: str) -> int:
        """Índice do gateway ``url`` na lista, inserido antes de "Gateway na rede…" se faltar."""
        index = self.port_combo.findData(url)
        if index < 0:
            index = max(0, self.port_combo.findData(self.NETWORK_ITEM))
            self.port_combo.insertItem(index, f"Rede · {link_label(url).removesuffix(' (rede)')}", url)
        return index

    def select_port(self, port: str) -> bool:
        try:
            url = network_url(port)
        except ValueError:
            return False
        if url is not None:
            self.port_combo.setCurrentIndex(self._network_entry(url))
            return True
        index = self.port_combo.findData(port)
        if index >= 0:
            self.port_combo.setCurrentIndex(index)
        return index >= 0

    def refresh_ports(self) -> None:
        from serial.tools import list_ports
        selected = self.port_combo.currentData()
        self.port_combo.clear()
        ports = list(list_ports.comports())
        for port in ports:
            self.port_combo.addItem(f"{port.device} — {port.description}", port.device)
        if not ports:
            self.port_combo.addItem("Nenhuma porta COM", None)
        self.port_combo.addItem("Gateway na rede…", self.NETWORK_ITEM)
        saved = self.settings.value("last_network")
        if saved:
            self._network_entry(str(saved))
        if selected and selected != self.NETWORK_ITEM:
            self.select_port(selected)
        elif ports:
            self.port_combo.setCurrentIndex(0)

    def _on_port_activated(self, index: int) -> None:
        if self.port_combo.itemData(index) == self.NETWORK_ITEM:
            self.ask_network_address()

    def ask_network_address(self) -> str | None:
        """Pede IP:porta do gateway (ESP32-S3 ou scripts/ponte_tcp.py) e o seleciona."""
        from PySide6.QtWidgets import QInputDialog
        current = str(self.settings.value("last_network", "tcp://prisma.local:3333"))
        text, ok = QInputDialog.getText(
            self, "Gateway na rede",
            "Endereço do gateway (IP ou nome, porta padrão 3333):\n"
            "ex.: 192.168.0.20:3333 ou prisma.local",
            text=current.removeprefix("tcp://"))
        url = None
        if ok and text.strip():
            try:
                url = network_url(text) or network_url("tcp://" + text.strip())
            except ValueError as exc:
                QMessageBox.warning(self, "Endereço inválido", str(exc))
        if url is None:
            self.refresh_ports()
            return None
        self.settings.setValue("last_network", url)
        self.port_combo.setCurrentIndex(self._network_entry(url))
        return url

    def connect_serial(self) -> None:
        if self.reader is not None and self.reader.isRunning():
            self.stop_recording()
            self.reader.stop()
            if not self.reader.wait(1200):
                self._log("A serial ainda está encerrando.")
                return
            self.reader = None
            self._on_disconnected()
            self._set_mode("DESCONECTADO — SEM AQUISIÇÃO")
            self._connect_button(False)
            return
        port = self.port_combo.currentData()
        if port == self.NETWORK_ITEM:
            port = self.ask_network_address()
            if port is None:
                return
        if port is None:
            QMessageBox.warning(
                self, "Sem porta COM",
                "Nenhuma porta COM detectada. Confirme o driver e a configuração serial da placa."
            )
            return
        self.settings.setValue("last_port", port)
        self._session_t0, self._last_record_t = None, float("-inf")
        self.stop_recording()
        self.buffer.clear()
        self.reset_energy()
        self._invalidate_analysis()
        self.hardware_view.setPlainText("Aguardando telemetria de estados do firmware.")
        self._invalid_sample_logs = 0
        self._last_data_clock = None
        self._serial_open_clock = None
        self._telemetry_warning_shown = False
        self._set_mode(f"CONECTANDO A {link_label(port)} — SEM DADOS")
        self.reader = SerialReader(port, self.device_profile.baudrate, parent=self, parser=self.sample_parser)
        self.reader.persistent = self.reader.network or self.kiosk  # o quiosque não desiste da serial
        reader = self.reader
        self.reader.connected.connect(lambda: self._on_connected(port) if self.reader is reader else None)
        self.reader.sample_received.connect(lambda sample: self._on_sample(sample) if self.reader is reader else None)
        self.reader.status_received.connect(lambda status: self._on_status(status) if self.reader is reader else None)
        self.reader.block_received.connect(lambda block: self._on_block(block) if self.reader is reader else None)
        self.reader.summary_received.connect(lambda summary: self._on_summary(summary) if self.reader is reader else None)
        self.reader.reply_received.connect(lambda reply: self._on_command_reply(reply) if self.reader is reader else None)
        self.reader.analyzer_received.connect(lambda item: self._on_analyzer(item) if self.reader is reader else None)
        self._pending_commands.clear()
        self._board_info_asked = False
        self._analyzer_asked = False
        self._analyzer_time_sent = None
        self.analyzer_config = None
        self.analyzer_sensors.clear()
        self.analyzer_recent.clear()
        self._cal_check = None
        self.analyzer_diag = AnalyzerDiagnostics()
        self.analyzer_battery = None
        self.board_info = None
        self.reader.message.connect(self._log)
        self.reader.disconnected.connect(lambda: self._on_disconnected() if self.reader is reader else None)
        self.reader.reconnecting.connect(lambda: self._on_reconnecting(port) if self.reader is reader else None)
        self.reader.start()
        self._connect_button(True)

    def _connect_button(self, connected: bool) -> None:
        self.b_connect.setText("Desconectar" if connected else "Conectar")
        self.b_connect.setIcon(theme.icon("unplug" if connected else "plug", "#c8f5dc" if connected else "#ffffff"))
        self.b_connect.setProperty("connected", connected)
        self.b_connect.style().unpolish(self.b_connect)
        self.b_connect.style().polish(self.b_connect)

    def _on_connected(self, port: str) -> None:
        self._serial_open_clock = self._clock()
        self._set_link_status(f"{link_label(port)} aberta · aguardando telemetria", theme.WARNING)
        self._set_mode(f"PORTA {link_label(port)} ABERTA — SEM DADOS")
        self.details.setText(f"Aguardando telemetria de {link_label(port)}…")
        self.details.setToolTip(
            f"Porta aberta a {self.device_profile.baudrate} baud; nenhum dado válido recebido ainda."
        )

    def _mark_data(self) -> None:
        self._last_data_clock = self._clock()
        self._telemetry_warning_shown = False
        if self.reader is not None:
            label = link_label(getattr(self.reader, "port", "COM"))
            self._set_link_status(f"{label} · recebendo dados", theme.SUCCESS)
            if not self.mode.startswith("AQUISIÇÃO SERIAL REAL"):
                self._set_mode(f"AQUISIÇÃO SERIAL REAL — {label}", real=True)

    def data_age(self) -> float | None:
        """Segundos desde o último dado da placa; None sem placa (demonstração ou nunca chegou)."""
        if self.mode.startswith("DEMONSTRAÇÃO") or self._last_data_clock is None:
            return None
        return time.monotonic() - self._last_data_clock

    def _on_sample(self, sample: Sample, record_t: float | None = None) -> None:
        try:
            sample = self.calibration.apply(sample)
            self.buffer.add(sample)
        except ValueError as exc:
            if self._invalid_sample_logs < 5:
                self._log(f"Amostra ignorada: {exc}")
                self._invalid_sample_logs += 1
            return
        self._record_sample(sample if record_t is None else replace(sample, t=record_t))
        if record_t is None:
            self._mark_data()

    def _update_connection_health(self) -> None:
        """Distingue porta aberta de equipamento realmente transmitindo."""
        if self.reader is None or self._serial_open_clock is None or self._last_data_clock is not None:
            return
        if self._clock() - self._serial_open_clock < 3.0 or self._telemetry_warning_shown:
            return
        self._telemetry_warning_shown = True
        label = link_label(self.reader.port)
        self._set_link_status(f"{label} aberta · sem telemetria", theme.WARNING)
        self._set_mode(f"PORTA {label} ABERTA — SEM TELEMETRIA")
        self.details.setText(f"Sem telemetria de {label}. Verifique a conexão e o perfil serial.")
        self.details.setToolTip(
            f"Porta aberta a {self.device_profile.baudrate} baud, mas nenhum dado válido foi recebido."
        )

    def _block_record_times(self, block, arrival: float | None = None) -> list[float]:
        """Tempo real (s desde o início da sessão) de cada amostra de uma rajada.

        O bloco chega ao fim da transmissão; o início da aquisição é a chegada menos
        a transmissão (≈ 12 caracteres por amostra + cabeçalho, 10 bits por caractere)
        e menos a duração da própria rajada. Dentro do bloco o passo é 1/fs exato.
        """
        arrival = time.monotonic() if arrival is None else arrival
        if self._session_t0 is None:
            self._session_t0 = arrival
        n = len(block.samples)
        wire = block.wire_bytes if getattr(block, "wire_bytes", None) else n * 12 + 150
        transmission = wire * 10 / max(1, self.device_profile.baudrate)
        start = arrival - self._session_t0 - transmission - n / block.fs_hz
        start = max(start, self._last_record_t + 1 / block.fs_hz)
        times = [start + i / block.fs_hz for i in range(n)]
        self._last_record_t = times[-1]
        return times

    def _pin_volts(self) -> bool:
        """Rajada exibida como tensão no pino do ADC: escala nominal ou só a etapa 1 da calibração."""
        return self.raw_counts and (not self.calibration.channels or self.calibration.pin_volts)

    def _apply_units(self) -> None:
        label = "Tensão no pino ADC" if self._pin_volts() else "Tensão"
        self.wave.setLabel("left", label, units="V")
        self.phasor.setLabel("left", "Imaginário", units="V")
        self.phasor.setLabel("bottom", "Real", units="V")
        if self.raw_counts:
            self.phasor.enableAutoRange()

    def _summary_fresh(self) -> bool:
        """Chegou resumo da placa há pouco: energia e frequência vêm dele."""
        return self._summary_clock is not None and self._clock() - self._summary_clock < 3.0

    def _on_summary(self, summary) -> None:
        """Janela contínua (~1 s) da placa: energia, demanda e frequência sem lacunas.

        O tempo da energia é a soma das durações das janelas (relógio da placa),
        a partir do relógio do PC no primeiro resumo. Janela perdida (seq salta)
        não é estimada: só contada em ``summaries_lost``.
        """
        self._enter_raw_mode()
        self._mark_data()
        if not self._board_info_asked:
            # Resumo 0x02 prova firmware PRISMA contínuo: identifica sem atrapalhar outros aparelhos.
            self._board_info_asked = self.send_board_command(CMD_INFO, quiet=True)
        if self._last_summary_seq is not None and summary.seq > self._last_summary_seq + 1:
            self.summaries_lost += summary.seq - self._last_summary_seq - 1
        self._last_summary_seq = summary.seq
        self.last_summary = summary
        self._summary_clock = self._clock()
        if self._summary_t is None:
            self._summary_t = self._summary_clock
        self._summary_t += summary.duration_s
        gains = {ch: cfg["gain"] for ch, cfg in self._calibration_base().items()}
        signs = {}
        if self.last_analysis is not None:
            signs = {p: -1.0 if x.reactive_fundamental_var < 0 else 1.0 for p, x in self.last_analysis[0].power.items()}
        result = with_wiring(summary_measurement(summary, gains, signs, self.calibration.delays_s()), self.wiring)
        self.stats.update(self._summary_t, result)
        self._show_continuous(summary, result)

    def _show_continuous(self, summary, result) -> None:
        pin = self._pin_volts()
        values = " · ".join(f"V{p.lower()} {result.rms[p]:.4f} V" if pin else f"V{p.lower()} {result.rms[p]:.2f} V"
                            for p in "ABC")
        if result.current_rms:
            values += " · " + " · ".join(
                f"I{p.lower()} {result.current_rms[p]:.4f} V" if pin else f"I{p.lower()} {result.current_rms[p]:.3f} A"
                for p in "ABC")
        frequency = (f"f = {summary.frequency_hz:.3f} Hz ({summary.cycles} ciclos)" if summary.synced
                     else "sem cruzamentos (sinal DC ou ausente)")
        problems = []
        if summary.timeout_mask:
            problems.append(f"timeout ADC {summary.timeout_mask}")
        if self.summaries_lost:
            problems.append(f"{self.summaries_lost} janela(s) perdida(s)")
        self.continuous_label.setText(
            f"<b>Medição contínua</b> · janela {summary.seq}: {summary.n} amostras ({summary.duration_s:.3f} s) · "
            f"{frequency} · RMS {values}" + (f" · <span style='color:{theme.WARNING}'>⚠ {', '.join(problems)}</span>"
                                             if problems else ""))
        if summary.synced:
            self.frequency_label.setText(f"{summary.frequency_hz:.3f} Hz")
            self.frequency_hint.setText("medição contínua · janela de ~1 s")

    def _enter_raw_mode(self) -> None:
        """Primeira rajada ou resumo da placa: unidades de contagem e frequência automática."""
        if not self.raw_counts:
            self.raw_counts = True
            self._apply_units()
            if self.frequency_combo.currentIndex() != 2:
                self.frequency_combo.setCurrentIndex(2)
            # Cada rajada começa num instante arbitrário do ciclo: só o ângulo entre fases
            # é estável, então a fase A vira a referência (0°).
            if self.phasor_reference.currentIndex() == 0:
                self.phasor_reference.setCurrentIndex(1)
            if not self.calibration.channels:
                self._log(f"Dados da placa recebidos: frequência em Automática (40–70 Hz). Sem calibração, os valores "
                          f"são a tensão no pino do ADC (contagem × {ADC_VREF_V} V / {ADC_FULL_SCALE}).")
            else:
                self._log(f"Dados da placa recebidos: frequência em Automática (40–70 Hz). Calibração ativa: "
                          f"{self.calibration.name}.")

    def _analyzer_fresh(self) -> bool:
        """Chegou janela do PRISMA ANALYZER há pouco: as grandezas vêm do aparelho."""
        return self._analyzer_clock is not None and self._clock() - self._analyzer_clock < 3.0

    def _on_analyzer(self, item) -> None:
        """Mensagem do PRISMA ANALYZER: o aparelho já mediu, o app exibe e acumula."""
        self._mark_data()
        if not self._analyzer_asked and self.reader is not None:
            self.reader.send(analyzer_command("info"))
            self.reader.send(analyzer_command("config"))
            self.reader.send(analyzer_command("wave", every=2))  # osciloscópio: 2 ciclos a cada 2 janelas
            self._analyzer_asked = True
        if self.raw_counts:  # valores físicos, já calibrados no aparelho
            self.raw_counts = False
            self._apply_units()
        if isinstance(item, AnalyzerInfo):
            if item != self.analyzer_info:
                calibration = (f"calibração {item.cal_id}" if item.calibrated
                               else "SEM CALIBRAÇÃO GRAVADA (valores nominais)")
                clock = {"ntp": "relógio pelo NTP", "host": "relógio pelo PC",
                         "rtc": "relógio pelo RTC (bateria)"}.get(item.clock, "relógio não acertado")
                self._log(f"PRISMA ANALYZER · firmware {item.firmware} · {item.fs:.0f} amostras/s · "
                          f"{item.f_nominal:.0f} Hz · Udin {item.udin:g} V · ligação {item.wiring} · "
                          f"medição no aparelho (IEC 61000-4-30 classe S) · {calibration} · {clock}.")
            self.analyzer_info = item
            self.analyzer_diag.update_info(item, time.time() * 1000)
            self._set_analyzer_time(item)
        elif isinstance(item, AnalyzerWindow):
            self._on_analyzer_window(item)
            self._calibration_check(item)
        elif isinstance(item, AnalyzerAggregate):
            if item.level == "150c":
                self.analyzer_harmonics = item.harmonic_percent(0)
            else:
                flags = f" · {flag_text(item.flags)}" if item.flags else ""
                self._log(f"Agregação {item.level}: V {item.v[0]:.2f}/{item.v[1]:.2f}/{item.v[2]:.2f} V · "
                          f"THD {item.thd_v[0]:.2f} % · u2 {item.u2:.2f} %{flags}")
        elif isinstance(item, AnalyzerEvent):
            self.analyzer_events.append(item)
            del self.analyzer_events[:-500]
            self._log(item.describe())
        elif isinstance(item, AnalyzerFrequency):
            self.analyzer_frequency = item
        elif isinstance(item, AnalyzerConfig):
            self.analyzer_config = item
            self._calibration_check(item)
            self.analyzer_diag.update_config(item, time.time() * 1000)
        elif isinstance(item, AnalyzerAck):
            if not item.ok:
                self._log(f"O aparelho recusou o comando {item.cmd or '(inválido)'}: {item.error}")
            elif item.cmd == "save":
                self._log("Calibração gravada no aparelho.")
            elif item.cmd == "sensor_write":
                self._log("Registro gravado no sensor e conferido. O aparelho relê o conector em ~4 s.")
        elif isinstance(item, AnalyzerPower):
            self._log(item.describe())
        elif isinstance(item, AnalyzerSelfTest):
            self.analyzer_selftest = item
            self.analyzer_diag.update_selftest(item)
        elif isinstance(item, AnalyzerSensor):
            self.analyzer_sensors[item.port] = item
            name = ("I1", "I2", "I3", "IN")[item.port]
            states = {"empty": "sem sensor identificável", "short": "pino de identificação em curto",
                      "foreign": f"dispositivo desconhecido ({item.why})",
                      "invalid": f"registro inválido ({item.why})", "bus_error": f"falha no barramento ({item.why})"}
            self._log(f"Sensor {name}: {item.model} · {item.sensor} · classe {item.class_pct:g} % · "
                      f"{item.i_nom:g} A · certificado {item.cert or '—'} · ROM {item.rom}" if item.identified
                      else f"Sensor {name}: {states.get(item.state, item.state)}.")
        if isinstance(item, (AnalyzerInfo, AnalyzerConfig, AnalyzerWindow, AnalyzerSelfTest)):
            self._report_diagnosis()
        if isinstance(item, AnalyzerWave):
            # Cada forma de onda começa no cruzamento de V1: o osciloscópio mostra a última.
            self.buffer.clear()
            for k, row in enumerate(item.values):
                self.buffer.add(Sample(k / item.fs, *map(float, row[:3]), *map(float, row[4:7])))

    ANALYZER_TIME_EVERY_S = 3600.0

    def _analyzer_by_usb(self) -> bool:
        try:
            return self.reader is not None and network_address(self.reader.port) is None
        except ValueError:
            return False

    def _set_analyzer_time(self, info: AnalyzerInfo) -> None:
        """Acerta o relógio do aparelho pela hora do PC (só pela USB; com NTP o aparelho se acerta)."""
        if info.clock == "ntp" or not self._analyzer_by_usb():
            return
        now = self._clock()
        if self._analyzer_time_sent is not None and now - self._analyzer_time_sent < self.ANALYZER_TIME_EVERY_S:
            return
        self._analyzer_time_sent = now
        self.reader.send(analyzer_command("time", unix_ms=int(time.time() * 1000)))

    def calibrate_analyzer(self, dialog_factory=None) -> bool:
        """Assistente: calcula as escalas contra uma referência e grava no aparelho pela USB."""
        from prisma.ui.analyzer_calibration import AnalyzerCalibrationDialog

        if self.analyzer_config is None or not self._analyzer_fresh():
            QMessageBox.information(self, "Calibração", "Conecte o PRISMA ANALYZER e espere as primeiras janelas.")
            return False
        if not self._analyzer_by_usb():
            QMessageBox.information(self, "Calibração", "A calibração só é aceita pela USB (acesso físico ao "
                                    "aparelho). Conecte pelo cabo.")
            return False
        dialog = (dialog_factory or AnalyzerCalibrationDialog)(self, self.analyzer_config,
                                                               lambda: list(self.analyzer_recent))
        if not dialog.exec() or dialog.proposal is None:
            return False
        for line in dialog.proposal.commands():
            self.reader.send(line)
        self.reader.send(analyzer_command("save", id=dialog.identification()))
        self._log(f"Calibração enviada ao aparelho: {len(dialog.proposal.commands())} canal(is), "
                  f"{dialog.proposal.windows} janelas.")
        from prisma.core.analyzer_report import default_dir, write_calibration_report
        report = dict(info=self.analyzer_info, config=self.analyzer_config, proposal=dialog.proposal,
                      cal_id=dialog.identification(), when=datetime.now(timezone.utc),
                      sensors=dict(self.analyzer_sensors), selftest=self.analyzer_selftest)
        try:
            path = write_calibration_report(default_dir(), **report)
        except OSError as exc:
            self._log(f"Relatório de calibração não gravado: {exc}")
            return True
        self._log(f"Relatório de calibração: {path}. Mantenha a referência ligada: o app confere o ajuste "
                  f"com as próximas janelas.")
        self._cal_check = dict(report=report, base=default_dir(), armed=False, skip=self.CAL_CHECK_SKIP, windows=[])
        return True

    CAL_CHECK_SKIP = 2  # janelas descartadas depois da confirmação: podem ter começado com a calibração antiga

    def _calibration_check(self, item) -> None:
        """Como deixado: depois que o aparelho confirma a gravação, mede o erro que sobrou e completa o relatório."""
        from prisma.core.analyzer import verify_calibration
        from prisma.core.analyzer_report import write_calibration_report
        pending = self._cal_check
        if pending is None:
            return
        if isinstance(item, AnalyzerConfig):
            pending["armed"] = item.saved and item.cal_id == pending["report"]["cal_id"]
            pending["windows"].clear()
            return
        if not pending["armed"]:
            return
        if pending["skip"] > 0:
            pending["skip"] -= 1
            return
        if item.flags == 0:
            pending["windows"].append(item)
        if len(pending["windows"]) < MIN_CAL_WINDOWS:
            return
        self._cal_check = None
        check = verify_calibration(pending["windows"], pending["report"]["proposal"])
        try:
            path = write_calibration_report(pending["base"], check=check, **pending["report"])
        except OSError as exc:
            self._log(f"Verificação do ajuste não gravada no relatório: {exc}")
            return
        self._log(f"Verificação do ajuste ({check.windows} janelas): maior erro {check.worst_percent():.3f} %. "
                  f"Relatório atualizado: {path}")

    def _on_status(self, status) -> None:
        self._on_hardware_status(status)
        if "proc_max_us" in status.adc:  # linha de estado do PRISMA ANALYZER
            fs = self.analyzer_info.fs if self.analyzer_info else None
            self.analyzer_diag.update_status(status.adc, fs)
            self._report_diagnosis()
            self.analyzer_battery = battery_from_status(status.adc)
            # Só pela USB: pela rede, linhas de estado forjadas poderiam desligar a tela.
            if self.shutdown_guard is not None and self.kiosk and not getattr(self.reader, "network", False):
                action = self.shutdown_guard.update(self.analyzer_battery, self._clock())
                if action == "armed":
                    self._log(f"Bateria em {self.analyzer_battery.percent:.0f} % sem fonte: o sistema desliga em "
                              f"{self.shutdown_guard.countdown_s:.0f} s se a fonte não for ligada.")
                elif action == "cancelled":
                    self._log("Desligamento cancelado: fonte ligada ou bateria acima do limite.")

    def enable_battery_shutdown(self, guard: ShutdownGuard | None = None) -> None:
        """Quiosque no Raspberry do aparelho: desliga o sistema com a bateria no fim."""
        self.shutdown_guard = guard or ShutdownGuard()
        self._shutdown_timer = QTimer(self)
        self._shutdown_timer.timeout.connect(self._check_shutdown)
        self._shutdown_timer.start(1000)

    def _check_shutdown(self) -> None:
        guard = self.shutdown_guard
        if guard is None or not self.kiosk or not guard.due(self._clock()):
            return
        self._log("Bateria no fim: desligando o sistema.")
        if self.recorder is not None:
            self.stop_recording()  # fecha o CSV/SQLite antes de cair
        error = self._power_off()
        if error:
            guard.retry(self._clock())
            self._log(f"Não foi possível desligar o sistema ({error}): nova tentativa em "
                      f"{guard.countdown_s:.0f} s; desligue-o à mão se puder.")

    def battery_notice(self) -> str:
        guard = self.shutdown_guard
        return guard.notice(self._clock()) if guard is not None and self.kiosk else ""

    def _report_diagnosis(self) -> None:
        new, gone = self.analyzer_diag.changes()
        for finding in new:
            self._log(f"Diagnóstico {finding.level}: {finding.text}.")
        for finding in gone:
            self._log(f"Diagnóstico resolvido: {finding.text}.")

    def show_analyzer_diagnosis(self) -> str:
        items = self.analyzer_diag.findings()
        text = ("\n".join(f.line() for f in items) if items else
                "Nenhum problema encontrado na calibração, no relógio, na aquisição e na ligação.")
        QMessageBox.information(self, "Diagnóstico do PRISMA ANALYZER", text)
        return text

    def write_analyzer_sensor(self, dialog_factory=None) -> bool:
        """Grava o certificado do sensor na EEPROM do plugue (placa rev B, só pela USB)."""
        from prisma.ui.analyzer_sensor_record import SensorRecordDialog, writable

        title = "Registro do sensor de corrente"
        if self.reader is None or not any(writable(s) for s in self.analyzer_sensors.values()):
            QMessageBox.information(self, title, "Nenhum sensor com EEPROM identificado. Conecte o PRISMA ANALYZER "
                                    "(placa de medição rev B, firmware 0.9 ou mais novo) com o sensor no conector.")
            return False
        if not self._analyzer_by_usb():
            QMessageBox.information(self, title, "O registro do sensor só é gravado pela USB (acesso físico ao "
                                    "aparelho). Conecte pelo cabo.")
            return False
        dialog = (dialog_factory or SensorRecordDialog)(self, dict(self.analyzer_sensors))
        if not dialog.exec() or dialog.record is None:
            return False
        try:
            lines = sensor_write_commands(dialog.port, dialog.rom, dialog.record.encode())
        except ValueError as exc:
            QMessageBox.warning(self, title, str(exc))
            return False
        for line in lines:
            self.reader.send(line)
        self._log(f"Gravando o registro no sensor de {('I1', 'I2', 'I3', 'IN')[dialog.port]} (ROM {dialog.rom}, "
                  f"{dialog.record.model or 'sem modelo'}, certificado {dialog.record.cert or '—'}).")
        return True

    def choose_analyzer_sensor(self, choose: bool | None = None) -> bool | None:
        """Tipo de sensor de I1–IN: TC (sinal proporcional) ou bobina de Rogowski (o aparelho integra)."""
        config = self.analyzer_config
        if config is None or not config.rogowski or not self._analyzer_fresh():
            QMessageBox.information(self, "Sensor das correntes", "Conecte o PRISMA ANALYZER (firmware 0.5 ou mais "
                                    "novo) e espere as primeiras janelas.")
            return None
        if not self._analyzer_by_usb():
            QMessageBox.information(self, "Sensor das correntes", "O sensor só muda pela USB (acesso físico ao "
                                    "aparelho). Conecte pelo cabo.")
            return None
        options = ["TC (saída proporcional à corrente)", "Bobina de Rogowski (o aparelho integra)"]
        if choose is None:
            item, ok = QInputDialog.getItem(self, "Sensor das correntes", "Sensor ligado em I1, I2, I3 e IN:",
                                            options, 1 if config.rogowski[4] else 0, False)
            if not ok:
                return None
            rogowski = options.index(item) == 1
        else:
            rogowski = choose
        for ch in range(4, 8):
            self.reader.send(analyzer_command("set", ch=ch, rogowski=int(rogowski)))
        calibrated_as = config.cal_rogowski[4] if config.cal_rogowski else rogowski
        self._log("Sensor das correntes: " + ("bobina de Rogowski" if rogowski else "TC") +
                  ("." if calibrated_as == rogowski else
                   ". A escala gravada foi medida com o outro sensor: recalibre e grave."))
        return rogowski

    def choose_analyzer_range(self, choose=None) -> int | None:
        """Ganho do PGA das correntes (I1–IN): a faixa de medição. Só pela USB; a troca não para a leitura."""
        config = self.analyzer_config
        if config is None or not config.pga or not self._analyzer_fresh():
            QMessageBox.information(self, "Faixa das correntes", "Conecte o PRISMA ANALYZER (firmware 0.4 ou mais "
                                    "novo) e espere as primeiras janelas.")
            return None
        if not self._analyzer_by_usb():
            QMessageBox.information(self, "Faixa das correntes", "A faixa só muda pela USB (acesso físico ao "
                                    "aparelho). Conecte pelo cabo.")
            return None
        options = [f"Ganho {g} · até {config.range_at(4, g):.4g} A RMS" for g in GAINS]
        current = GAINS.index(config.pga[4]) if config.pga[4] in GAINS else 0
        if choose is None:
            item, ok = QInputDialog.getItem(self, "Faixa das correntes", "Fundo de escala de I1, I2, I3 e IN "
                                            "(com o sensor atual):", options, current, False)
            if not ok:
                return None
            gain = GAINS[options.index(item)]
        else:
            gain = choose
        for ch in range(4, 8):
            self.reader.send(analyzer_command("set", ch=ch, pga=gain))
        self._log(f"Faixa das correntes: ganho {gain} (até {config.range_at(4, gain):.4g} A RMS). A escala foi "
                  f"medida no ganho {config.cal_pga[4]}" + ("." if gain == config.cal_pga[4] else
                                                            ": recalibre e grave."))
        return gain

    def _on_analyzer_window(self, window: AnalyzerWindow) -> None:
        if self._analyzer_seq is not None and window.seq > self._analyzer_seq + 1:
            self.summaries_lost += window.seq - self._analyzer_seq - 1
        self._analyzer_seq = window.seq
        self.analyzer_window = window
        self.analyzer_recent.append(window)
        self.analyzer_diag.update_window(window)
        self._analyzer_clock = self._clock()
        if self._analyzer_t is None:
            self._analyzer_t = self._analyzer_clock
        self._analyzer_t += window.duration_s
        result = with_wiring(analyzer_measurement(window, self.analyzer_harmonics), self.wiring)
        self.stats.update(self._analyzer_t, result)
        values = " · ".join(f"V{p.lower()} {result.rms[p]:.2f} V" for p in result.phases)
        values += " · " + " · ".join(f"I{p.lower()} {result.current_rms[p]:.3f} A" for p in result.phases)
        problems = [flag_text(window.flags)] if window.flags else []
        if self.summaries_lost:
            problems.append(f"{self.summaries_lost} janela(s) perdida(s)")
        diagnosis = [f for f in self.analyzer_diag.findings() if f.level != "info"]
        if diagnosis:
            problems.append(f"{len(diagnosis)} diagnóstico(s): {diagnosis[0].text}")
        self.continuous_label.setText(
            f"<b>PRISMA ANALYZER</b> · janela {window.seq}: {window.cycles} ciclos ({window.duration_s:.4f} s) · "
            f"f = {window.frequency_hz:.3f} Hz · RMS {values}"
            + (f" · <span style='color:{theme.WARNING}'>⚠ {', '.join(problems)}</span>" if problems else ""))

    def _draw_analyzer(self) -> None:
        """Osciloscópio com a última forma de onda e as grandezas medidas pelo aparelho."""
        t, values = self.buffer.arrays(duration_s=1.0)
        used = WIRINGS[self.wiring]
        if t.size:
            x = t - t[0]
            self.wave.setXRange(0.0, float(x[-1]), padding=0)
        for i, phase in enumerate(("A", "B", "C")):
            if t.size and phase in used:
                self.curves[phase].setData(x, values[:, i])
            else:
                self.curves[phase].setData([], [])
        result = with_wiring(analyzer_measurement(self.analyzer_window, self.analyzer_harmonics), self.wiring)
        self._show_result(result, self._analyzer_t - self.analyzer_window.duration_s, self._analyzer_t)

    def _on_block(self, block) -> None:
        """Rajada de taxa fixa: um reinício do firmware (seq menor) recomeça o buffer."""
        self._enter_raw_mode()
        self._mark_data()
        self._show_block(block, ADC_VREF_V, ADC_FULL_SCALE)
        last = self.buffer.arrays(duration_s=0.0)[0]
        if last.size and block.samples[0].t <= last[-1]:
            self.buffer.clear()
        # Sem calibração, escala nominal; com calibração, os coeficientes partem das contagens.
        scale = nominal_gain("va") if not self.calibration.channels else None
        scale_i = nominal_gain("ia")
        starts = self._block_record_times(block)
        for sample, record_t in zip(block.samples, starts):
            if scale is not None:
                currents = (sample.ia, sample.ib, sample.ic)
                sample = Sample(sample.t, sample.va * scale, sample.vb * scale, sample.vc * scale,
                                *(None if c is None else c * scale_i for c in currents))
            self._on_sample(sample, record_t)
        names = "/".join(block.channels)
        warning = f" · timeout ADC {block.timeout_mask}" if block.timeout_mask else ""
        unit = (f"tensão no pino ADC (nominal, Vref {ADC_VREF_V} V)" if scale
                else "tensão no pino ADC (ADC calibrado)" if self.calibration.pin_volts else "calibração ativa")
        self.statusBar().showMessage(
            f"Rajada {block.seq}: {len(block.samples)} amostras de {names} a {block.fs_hz:.1f} Hz · {unit}{warning}")

    def _on_reconnecting(self, port: str) -> None:
        """Gateway na rede caiu: a thread tenta de novo; os dados já recebidos ficam."""
        self.analyzer_battery = None  # a bateria não fica congelada no painel
        self._set_link_status(f"{link_label(port)} — reconectando…", theme.WARNING)
        self._set_mode(f"RECONECTANDO A {link_label(port)} — DADOS RETIDOS")
        self._board_info_asked = False

    def _on_disconnected(self) -> None:
        self.stop_recording()
        self.analyzer_battery = None  # sem dados novos, a bateria some do painel
        self._serial_open_clock = None
        self._last_data_clock = None
        self._telemetry_warning_shown = False
        self._set_link_status("Serial desconectada", theme.SUBTLE)
        self._connect_button(False)
        if not self.mode.startswith("DEMONSTRAÇÃO"):
            self._set_mode("SERIAL DESCONECTADA — DADOS RETIDOS")

    def start_demo(self) -> None:
        self.stop_recording()
        if self.reader is not None and self.reader.isRunning():
            self.reader.stop()
            if not self.reader.wait(1200):
                self._log("Aguardando encerramento da serial antes de trocar a origem.")
                return
        self.reader = None
        self.buffer.clear()
        self.reset_energy()
        self._invalidate_analysis()
        self.hardware_view.setPlainText("Demonstração: nenhum estado físico recebido.")
        self.last_summary = None
        self._summary_clock = None
        self._analyzer_clock = None
        self.demo_index = 0
        self._set_link_status("Serial desconectada", theme.SUBTLE)
        self._connect_button(False)
        self._set_mode("DEMONSTRAÇÃO — SINAIS SINTÉTICOS")
        if self.raw_counts:
            self.raw_counts = False
            self._apply_units()
            self.phasor.setXRange(-185, 185, padding=0)
            self.phasor.setYRange(-185, 185, padding=0)
        self._log("Modo demonstração ativado. Dados não provêm da placa.")

    def _tick(self) -> None:
        if self.mode.startswith("DEMONSTRAÇÃO"):
            self._generate_demo_batch()
        self._update_connection_health()
        self._draw_signals()
        if self.recorder is not None:
            try:
                self.recorder.flush()
                kind = "SQLite" if isinstance(self.recorder, SqliteRecorder) else "CSV"
                self.record_label.setText(f"{kind}: gravando · {self.recorder.count} amostras")
            except (OSError, sqlite3.Error) as exc:
                self._log(f"Erro de escrita CSV: {exc}")
                self.stop_recording()

    def _generate_demo_batch(self) -> None:
        # 2400 amostras/s: Nyquist de 1200 Hz permite analisar até h15 (900 Hz).
        indices = np.arange(self.demo_index, self.demo_index + 120, dtype=float)
        t = indices / 2400.0
        phases = (0.0, -2 * np.pi / 3, 2 * np.pi / 3)
        for tt in t:
            va = np.sqrt(2) * 127 * (
                np.sin(2 * np.pi * 60 * tt + phases[0])
                + 0.025 * np.sin(2 * np.pi * 180 * tt)
            )
            vb = np.sqrt(2) * 127 * np.sin(2 * np.pi * 60 * tt + phases[1])
            vc = np.sqrt(2) * 127 * np.sin(2 * np.pi * 60 * tt + phases[2])
            currents = [float(np.sqrt(2) * 5 * np.sin(2 * np.pi * 60 * tt + phase - np.arccos(0.9))) for phase in phases]
            try:
                sample = self.calibration.apply(Sample(float(tt), float(va), float(vb), float(vc), *currents))
                self.buffer.add(sample)
            except ValueError as exc:
                if self._invalid_sample_logs < 5:
                    self._log(f"Amostra demo ignorada: {exc}")
                    self._invalid_sample_logs += 1
                continue
            self._record_sample(sample)
        self.demo_index += 120

    def _draw_signals(self) -> None:
        if self.paused:
            return
        if self._analyzer_fresh():
            self._draw_analyzer()
            return
        t, values = self.buffer.arrays(duration_s=0.25)
        if t.size < 12:
            self.last_analysis = None
            return
        span = self._scope_span()
        trigger = self._trigger_index(t, values, span)
        if trigger is None:
            x = t - t[-1]
            keep = x >= -span
            self.wave.setXRange(-span, 0.0, padding=0)
        else:
            # Disparo na subida do canal de referência: a forma de onda fica parada na tela.
            x = t - t[trigger]
            keep = (x >= 0) & (x <= span)
            self.wave.setXRange(0.0, span, padding=0)
        used = WIRINGS[self.wiring]
        for i, phase in enumerate(("A", "B", "C")):
            if phase in used:
                self.curves[phase].setData(x[keep], values[keep, i])
            else:
                self.curves[phase].setData([], [])
        if (t[-1] - t[0]) < 0.12:
            return
        try:
            frequency = (60.0, 50.0, None)[self.frequency_combo.currentIndex()]
            window = ("rectangular", "hann")[self.window_combo.currentIndex()]
            values, currents = self.calibration.align(t, values, self.buffer.currents())
            result = with_wiring(analyze(t, values, fundamental_hz=frequency, currents=currents, window=window),
                                 self.wiring)
        except ValueError as exc:
            self.last_analysis = None
            self.frequency_label.setText("—")
            self.thd_label.setText("—")
            self.unbalance_label.setText("—")
            self.sequence_label.setText("—")
            self.sequence_hint.setText("")
            self.power_view.clearContents()
            self.meter.clear()
            self.phasor.clear()
            self.harmonics.clear()
            weak = "estimar frequência" in str(exc) or "instável" in str(exc)
            if weak:
                # Sem ciclos suficientes: o RMS por fase ainda vale e ajuda a ver qual canal sumiu.
                rms = np.sqrt(np.mean((values - values.mean(axis=0)) ** 2, axis=0))
                fmt = "{:.3f} V" if self._pin_volts() else "{:.2f} V"
                for label, value in zip(self.metric_labels.values(), rms):
                    label.setText(fmt.format(value))
                silent = [p for p, v in zip("ABC", np.ptp(values, axis=0)) if v < 1e-6 or v < 0.02 * np.ptp(values).max()]
                self.frequency_label.setText("Sem sinal")
                self.frequency_hint.setText("ciclos insuficientes no bloco")
                self.details.setText(
                    f"<b style='color:{theme.WARNING}'>Sinal ausente ou fraco</b><br>"
                    f"<span style='color:{theme.MUTED}'>Fases sem sinal: {', '.join(silent) or 'nenhuma'}. "
                    f"Não há ciclos suficientes para medir frequência, fasores e harmônicas. "
                    f"Na DEMOEM isso ocorre quando o gerador QE8 corta as saídas (por exemplo, ao girar os potenciômetros).</span>")
            else:
                self.details.setText(f"Análise indisponível: {exc}")
            return
        self._show_result(result, float(t[0]), float(t[-1]))

    def _show_result(self, result, t_start: float, t_end: float) -> None:
        """Fasores, harmônicas, medidor, potências, sequência e energia de uma medição."""
        self._last_frequency = result.frequency_hz
        if self._analyzer_fresh():
            f = self.analyzer_frequency
            if f is not None and not f.flags & 0x01:
                self.frequency_label.setText(f"{f.hz:.3f} Hz")
                self.frequency_hint.setText("IEC 61000-4-30 · 10 s")
            else:
                self.frequency_label.setText(f"{result.frequency_hz:.3f} Hz")
                self.frequency_hint.setText("janela de 10/12 ciclos")
        elif self._summary_fresh() and self.last_summary.synced:
            self.frequency_label.setText(f"{self.last_summary.frequency_hz:.3f} Hz")
            self.frequency_hint.setText("medição contínua · janela de ~1 s")
        else:
            self.frequency_label.setText(f"{result.frequency_hz:.2f} Hz")
            self.frequency_hint.setText(("automática" if self.frequency_combo.currentIndex() == 2 else "referência fixa"))
        self.phasor.clear()
        self.phasor.addItem(pg.InfiniteLine(
            pos=0, angle=0, pen=pg.mkPen(theme.BORDER, width=1)
        ))
        self.phasor.addItem(pg.InfiniteLine(
            pos=0, angle=90, pen=pg.mkPen(theme.BORDER, width=1)
        ))
        reference = self.phasor_reference.currentIndex()
        ref_phase = ("A", "B", "C")[reference - 1] if reference else None
        if ref_phase is not None and ref_phase not in result.phases:
            ref_phase = "A"  # referência numa fase fora da ligação: usa a A
        rotation = np.exp(-1j * np.angle(result.phasors[ref_phase])) if ref_phase else 1
        for phase in result.phases:
            ph = result.phasors[phase] * rotation
            item = self.phasor.plot(
                [0, ph.real], [0, ph.imag],
                pen=pg.mkPen(COLORS[phase], width=5 if self.selected_phase == phase else 3),
                symbol="o", symbolSize=7, symbolBrush=COLORS[phase]
            )
            item.sigPointsClicked.connect(lambda item, points, event, p=phase: self._select_phasor(p))
            if self.selected_phase == phase:
                self.selected_phasor.setText(f"Fase {phase}: {abs(ph):.3f} V ∠ {_degrees(ph, 2)}°")
            tag = pg.TextItem(f"V{phase.lower()}", color=COLORS[phase], anchor=(0.5, 0.5))
            tag.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
            tag.setPos(ph.real * 1.25, ph.imag * 1.25)
            self.phasor.addItem(tag)
        # Correntes tracejadas, em escala (65 % do maior fasor de tensão): o que importa é o ângulo.
        v_peak = max(abs(result.phasors[p]) for p in result.phases)
        i_peak = max((abs(result.current_phasors[p]) for p in result.phases if p in result.current_phasors),
                     default=0.0)
        if i_peak > 1e-12:
            scale = 0.65 * v_peak / i_peak
            for phase in result.phases:
                current = result.current_phasors[phase] * rotation * scale
                self.phasor.plot([0, current.real], [0, current.imag],
                                 pen=pg.mkPen(COLORS[phase], width=2, style=Qt.PenStyle.DashLine))
                tag = pg.TextItem(f"I{phase.lower()}", color=COLORS[phase], anchor=(0.5, 0.5))
                tag.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
                tag.setPos(current.real * 1.3, current.imag * 1.3)
                self.phasor.addItem(tag)
        self.phasor_title.setText("FASORES" if i_peak > 1e-12 else "FASORES DE TENSÃO")
        self.harmonics.clear()
        heights = np.array(result.harmonic_percent[1:])
        last_harmonic = len(result.harmonic_percent)
        if heights.size and result.thd_percent is not None:
            self.harmonics.addItem(pg.BarGraphItem(
                x=np.arange(2, last_harmonic + 1), height=heights,
                width=0.6, brush=theme.ACCENT, pen=pg.mkPen(None)
            ))
            self.harmonics.setYRange(0, max(5, float(heights.max()) * 1.4), padding=0)
            self.harmonics_title.setText(f"HARMÔNICAS · FASE A (%) · h2–h{last_harmonic}")
            self.thd_label.setText(f"{result.thd_percent:.1f} %")
            over = result.thd_percent > LIMIT_THD_PERCENT
            self.thd_label.setStyleSheet(f"color:{theme.WARNING}" if over else "")
            self.thd_hint.setText(f"h2–h{last_harmonic}" + (f" · acima de {LIMIT_THD_PERCENT:.0f} % (PRODIST)" if over else ""))
        else:
            self.harmonics_title.setText("HARMÔNICAS · taxa insuficiente")
            self.thd_label.setText("—")
            self.harmonics.setYRange(0, 5, padding=0)
            self.thd_hint.setText("THD indisponível (taxa insuficiente)")
        self.meter.show_result(result, rotation, self._pin_volts())
        self._show_energy(result, t_end)
        self.power_view.clearContents()
        for row, (phase, power) in enumerate((p, x) for p, x in result.power.items() if p in result.phases):
            cells = [phase, f"{result.current_rms[phase]:.3f}", f"{power.active_w:.3f}",
                f"{power.reactive_fundamental_var:.3f}", f"{power.apparent_va:.3f}",
                f"{power.power_factor:.4f}" if power.power_factor is not None else "---"]
            for column, value in enumerate(cells):
                self.power_view.setItem(row, column, QTableWidgetItem(value))
        if three_phase(result):
            seq = sequence_components(result.phasors)
            unbalance = seq.unbalance_percent
            over = unbalance is not None and unbalance > LIMIT_UNBALANCE_PERCENT
            self.unbalance_label.setText("—" if unbalance is None else f"{unbalance:.1f} %")
            self.unbalance_label.setStyleSheet(f"color:{theme.WARNING}" if over else "")
            self.unbalance_hint.setText(f"limite {LIMIT_UNBALANCE_PERCENT:.0f} % (PRODIST)")
            self.sequence_label.setText(seq.rotation or "—")
            self.sequence_label.setStyleSheet(f"color:{theme.WARNING}" if seq.rotation == "ACB" else "")
            self.sequence_hint.setText({"ABC": "direta", "ACB": "⚠ inversa"}.get(seq.rotation or "", "indefinida"))
        else:
            for label in (self.unbalance_label, self.sequence_label):
                label.setText("—")
                label.setStyleSheet("")
            self.unbalance_hint.setText("só na ligação trifásica")
            self.sequence_hint.setText("só na ligação trifásica")
        self.details.setText("")
        self.record_trend(result)
        self.last_analysis = (result, self.mode,
            json.dumps({"name": self.calibration.name, "channels": self.calibration.channels}, ensure_ascii=False),
            t_start, t_end)

    def _show_energy(self, result, t_end: float) -> None:
        """Acumula energia, demanda e tendência pelo relógio do computador.

        O tempo das amostras não serve: em rajada cada bloco fica em seq × 10 s
        (ver BURST_SPACING_S), o que multiplicaria a energia. Só conta quando
        chegou amostra nova; a mesma janela reanalisada a cada 50 ms não soma
        de novo, e uma serial parada não acumula valor antigo.
        """
        # Com resumos da placa a energia já vem deles (_on_summary), sem lacunas.
        if t_end != self._energy_sample_t and not self._summary_fresh() and not self._analyzer_fresh():
            self._energy_sample_t = t_end
            self.stats.update(self._clock(), result)
        if not result.power:
            self.energy_label.setText("---")
            self.reactive_energy_label.setText("---")
            self.energy_hint.setText("sem canais de corrente")
            return
        self.energy_label.setText(si(self.energy.active_wh, "Wh"))
        self.reactive_energy_label.setText(si(self.energy.reactive_varh, "varh"))
        minutes, seconds = divmod(int(self.energy.seconds), 60)
        hours, minutes = divmod(minutes, 60)
        self.energy_hint.setText(f"acumulada em {hours:d}:{minutes:02d}:{seconds:02d}")

    def reset_energy(self) -> None:
        self.stats.reset()
        self._energy_sample_t = None
        self._summary_t = None
        self._last_summary_seq = None
        self._analyzer_t = None
        self._analyzer_seq = None
        self.summaries_lost = 0
        if hasattr(self, "energy_label"):
            self.energy_label.setText("0 Wh")
            self.reactive_energy_label.setText("0 varh")
            self.energy_hint.setText("acumulada em 0:00:00")

    def _trigger_index(self, t: np.ndarray, values: np.ndarray, span: float) -> int | None:
        """Primeira subida do canal com mais sinal que ainda deixa `span` segundos à frente."""
        if not self.trigger_check.isChecked():
            return None
        channel = int(np.argmax(np.ptp(values, axis=0)))
        y = values[:, channel] - values[:, channel].mean()
        if np.ptp(y) <= 0:
            return None
        level = 0.1 * np.ptp(y)  # histerese contra ruído e degraus
        rising = np.flatnonzero((y[:-1] < level) & (y[1:] >= level)) + 1
        rising = rising[t[rising] + span <= t[-1]]
        return int(rising[0]) if rising.size else None

    def _scope_span(self) -> float:
        index = self.cycles_combo.currentIndex()
        if index == 3:
            return 0.25
        frequency = getattr(self, "_last_frequency", None) or 60.0
        return min(0.25, (2, 4, 8)[index] / frequency)

    def _add_nav(self, label: str, widget: QWidget, icon_name: str = "scope") -> None:
        button = QPushButton("  " + label)
        button.setIcon(theme.icon(icon_name, theme.MUTED))
        button.setIconSize(QSize(18, 18))
        button.setProperty("title", label)
        button.setProperty("iconName", icon_name)
        button.setObjectName("nav")
        button.setCheckable(True)
        button.clicked.connect(lambda _=False, w=widget: (self.tabs.setCurrentWidget(w), self._sync_nav()))
        self._nav_layout.addWidget(button)
        self.nav_buttons.append((button, widget))
        self._sync_nav()

    def _sync_nav(self, index: int | None = None) -> None:
        current = self.tabs.currentWidget()
        descriptions = {
            "scope": "Medições por fase, qualidade de energia e sinais em tempo real.",
            "analysis": "Explore potências, fasores e parâmetros da análise elétrica.",
            "chip": "Acompanhe o equipamento, a aquisição e os canais de entrada.",
            "code": "Edite o código-fonte e prepare o firmware do experimento.",
            "build": "Configure o projeto, compile e acompanhe a saída das ferramentas.",
        }
        for button, widget in self.nav_buttons:
            button.setChecked(widget is current)
            if widget is current and hasattr(self, "page_title"):
                self.page_title.setText(button.property("title"))
                self.page_description.setText(descriptions.get(button.property("iconName"), "Ferramentas de instrumentação e análise do PRISMA."))

    def set_wiring(self, wiring: str, save: bool = True) -> None:
        """Ligação do experimento (mono, bi ou tri): fases mostradas, totais e alertas.

        Não descarta dados nem zera a energia: só muda o que entra nos cálculos a
        partir de agora. Ao trocar de experimento, zere energia e demanda.
        """
        if wiring not in WIRINGS:
            wiring = "tri"
        changed = wiring != self.wiring
        self.wiring = wiring
        index = self.wiring_combo.findData(wiring)
        if index >= 0 and index != self.wiring_combo.currentIndex():
            self.wiring_combo.blockSignals(True)
            self.wiring_combo.setCurrentIndex(index)
            self.wiring_combo.blockSignals(False)
        used = WIRINGS[wiring]
        for phase, curve in self.curves.items():
            curve.setVisible(phase in used)
        self.scope_legend.setText(theme.phase_legend("V", used))
        if save:
            self.settings.setValue("wiring", wiring)
        if changed:
            self._log(f"Ligação: {WIRING_LABELS[wiring].lower()} (fases {', '.join(used)}). "
                      "Zere energia e demanda se o experimento mudou.")

    def enter_kiosk(self, screen=None, hide_cursor: bool = True):
        """Medidor na tela dedicada: só o painel, sem demonstração; sair leva à manutenção."""
        from PySide6.QtGui import QCursor
        from PySide6.QtWidgets import QApplication
        from prisma.ui.kiosk import keep_display_on
        self.kiosk = True
        if self.mode.startswith("DEMONSTRAÇÃO"):
            # Um medidor nunca mostra valores sintéticos: limpa e espera a placa.
            self.buffer.clear()
            self.reset_energy()
            self._invalidate_analysis()
            self._set_mode("DESCONECTADO — NENHUMA PORTA CONFIGURADA")
        if not keep_display_on(True):
            self._log("Quiosque: a tela pode apagar sozinha (ajuste a energia do sistema).")
        if hide_cursor:
            QApplication.setOverrideCursor(QCursor(Qt.CursorShape.BlankCursor))
        self._kiosk_cursor = hide_cursor
        self.hide()
        panel = self.open_touch_panel(screen=screen, kiosk=True)
        panel.closed.connect(self.exit_kiosk)
        return panel

    def exit_kiosk(self) -> None:
        if not self.kiosk:
            return
        from PySide6.QtWidgets import QApplication
        from prisma.ui.kiosk import keep_display_on
        self.kiosk = False
        if self.reader is not None:
            self.reader.persistent = self.reader.network
        keep_display_on(False)
        if getattr(self, "_kiosk_cursor", False):
            QApplication.restoreOverrideCursor()
            self._kiosk_cursor = False
        self._log("Quiosque encerrado: janela de manutenção aberta (F10 volta ao painel).")
        self.showMaximized()

    def open_touch_panel(self, fullscreen: bool = True, screen=None, kiosk: bool = False):
        """Abre o painel touch (medidor inteligente em tela cheia) sobre a medição atual.

        ``screen`` fixa o monitor; sem ele, usa o da janela principal.
        """
        from prisma.ui.touch_panel import PanelData, TouchPanel

        def data() -> PanelData:
            t, voltages = self.buffer.arrays(duration_s=0.12)
            currents = self.buffer.currents(duration_s=0.12)
            return PanelData(self.last_analysis[0] if self.last_analysis else None, self.mode, self.stats,
                             t, voltages, currents, self.data_age(), self.analyzer_battery, self.battery_notice())
        panel = getattr(self, "touch_panel", None)
        if panel is None or not panel.isVisible() or panel.kiosk != kiosk:
            if panel is not None and panel.isVisible():
                panel.close()
            panel = TouchPanel(data, self, kiosk=kiosk)
            panel.setWindowIcon(self.windowIcon())
            self.touch_panel = panel
        screen = screen or self.screen()
        if screen is not None:
            # Posiciona antes de mostrar: em tela cheia o Windows usa o monitor onde a janela está.
            panel.setScreen(screen)
            panel.setGeometry(screen.availableGeometry())
        panel.showFullScreen() if fullscreen else panel.show()
        panel.raise_()
        panel.activateWindow()
        return panel

    def toggle_pause(self) -> None:
        self.paused = not self.paused
        self.btn_pause.setChecked(self.paused)
        self.btn_pause.setIcon(theme.icon("play" if self.paused else "pause"))
        self.btn_pause.setToolTip("Retomar gráficos (Espaço)" if self.paused else "Pausar gráficos (Espaço)")
        self.pause_chip.setVisible(self.paused)
        self._log("Gráficos pausados; aquisição e registro continuam." if self.paused else "Gráficos retomados.")

    def export_snapshot(self, filename: str | None = None) -> None:
        if filename is None:
            filename, _ = QFileDialog.getSaveFileName(self, "Exportar imagem", "prisma-instrumentos.png", "PNG (*.png)")
        if not filename:
            return
        if not self.tabs.widget(0).grab().save(filename, "PNG"):
            QMessageBox.critical(self, "Imagem", f"Não foi possível salvar {filename}.")
            return
        self._log(f"Imagem salva: {filename}")

    def toggle_fullscreen(self) -> None:
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def show_about(self) -> None:
        box = QMessageBox(self)
        box.setWindowTitle("Sobre o PRISMA")
        box.setIconPixmap(app_icon().pixmap(QSize(72, 72)))
        box.setText(f"<h3>PRISMA v{__version__}</h3>"
                    "Plataforma de Registro, Instrumentação, Sinais, Medição e Análise.<br>"
                    "<i>Programar · Medir · Analisar</i>")
        box.setInformativeText("Os gráficos iniciais são sintéticos. As medições não têm certificação metrológica.")
        box.exec()

    def _select_phasor(self, phase: str) -> None:
        self.selected_phase = phase

    def open_code(self) -> None:
        filename, _ = QFileDialog.getOpenFileName(
            self, "Abrir código C", "", "Arquivos C (*.c *.h);;Todos (*.*)"
        )
        if not filename:
            return
        try:
            self.editor.setPlainText(Path(filename).read_text(encoding="utf-8"))
            self.current_file = Path(filename)
            self.editor.document().setModified(False)
            self.tabs.setCurrentWidget(self.editor_page)
            self.file_label.setText(filename)
            self._log(f"Código aberto: {filename}")
        except OSError as exc:
            QMessageBox.critical(self, "Erro ao abrir", str(exc))

    def save_code(self) -> None:
        name = str(self.current_file) if self.current_file else "main.c"
        filename, _ = QFileDialog.getSaveFileName(
            self, "Salvar código C", name, "Arquivos C (*.c *.h);;Todos (*.*)"
        )
        if not filename:
            return
        try:
            Path(filename).write_text(self.editor.toPlainText(), encoding="utf-8")
            self.current_file = Path(filename)
            self.editor.document().setModified(False)
            self.file_label.setText(filename)
            self._log(f"Código salvo: {filename}")
        except OSError as exc:
            QMessageBox.critical(self, "Erro ao salvar", str(exc))

    def closeEvent(self, event) -> None:
        self.runner.close()
        self.debugger.close()
        self.stop_recording()
        if self.reader is not None and self.reader.isRunning():
            self.reader.stop()
            if not self.reader.wait(1500):
                event.ignore()
                return
        super().closeEvent(event)
