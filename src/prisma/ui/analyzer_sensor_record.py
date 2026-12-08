"""Gravação do registro de identificação na EEPROM do sensor de corrente (placa 02 rev B).

O operador transcreve o certificado do sensor (razão, atraso, correntes, classe e os
pontos de erro por corrente) e escolhe o conector em que o sensor está ligado. Ao
confirmar, o app monta o registro (``prisma.core.sensor_record``) e manda
``sensor_data`` + ``sensor_write`` pela USB; o aparelho confere a ROM, grava, relê e
manda o ``pq_sensor`` novo.
"""
from __future__ import annotations

from datetime import datetime, timezone

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (QComboBox, QDateEdit, QDialog, QDialogButtonBox, QGridLayout, QLabel, QLineEdit,
                               QTableWidget, QTableWidgetItem, QVBoxLayout)

from prisma.core.analyzer import SENSOR_TYPES, AnalyzerSensor
from prisma.core.sensor_record import POINTS, TEXT, Point, SensorRecord, SensorType
from prisma.ui import theme

PORTS = ("I1", "I2", "I3", "IN")
TYPE_NAMES = {
    SensorType.VOLTAGE_CT: "TC com saída em tensão (razão em A/V)",
    SensorType.CURRENT_CT: "TC com saída em corrente, carga no plugue (razão em A/V)",
    SensorType.ROGOWSKI: "Bobina de Rogowski passiva (razão em V/(A·Hz))",
    SensorType.ROGOWSKI_INT: "Bobina de Rogowski com integrador (razão em A/V)",
}
GAINS = (1, 2, 4, 8, 16, 32, 64, 128)
WRITABLE = ("identified", "invalid")  # um DS28E07 responde: com registro ou em branco


def writable(sensor: AnalyzerSensor) -> bool:
    return sensor.state in WRITABLE and bool(sensor.rom)


def _number(text: str, name: str) -> float:
    try:
        return float(text.strip().replace(",", "."))
    except ValueError:
        raise ValueError(f"{name}: número inválido") from None


class SensorRecordDialog(QDialog):
    def __init__(self, parent, sensors: dict[int, AnalyzerSensor]) -> None:
        super().__init__(parent)
        self.setWindowTitle("Gravar o registro do sensor de corrente")
        self.setMinimumWidth(680)
        self.sensors = {k: s for k, s in sorted(sensors.items()) if writable(s)}
        self.port: int | None = None
        self.rom = ""
        self.record: SensorRecord | None = None
        layout = QVBoxLayout(self)
        intro = QLabel(
            "Transcreva o <b>certificado do sensor</b>. O registro fica na EEPROM do plugue: com o canal em "
            "<b>corrente pelo sensor</b>, o aparelho usa a razão, o atraso e os pontos de erro por corrente "
            "dele, e um sensor pode ser trocado sem recalibrar o aparelho. A gravação regrava o registro "
            "inteiro (os pontos que não forem digitados somem).")
        intro.setWordWrap(True)
        layout.addWidget(intro)

        grid = QGridLayout()
        self.port_box = QComboBox()
        for k, s in self.sensors.items():
            what = f"{s.model} · {s.cert or 'sem certificado'}" if s.identified else "sem registro válido"
            self.port_box.addItem(f"{PORTS[k]} · ROM {s.rom} · {what}", k)
        self.type_box = QComboBox()
        for kind, name in TYPE_NAMES.items():
            self.type_box.addItem(name, int(kind))
        self.ratio = QLineEdit()
        self.delay = QLineEdit("0")
        self.f_ref = QComboBox()
        self.f_ref.addItems(["60", "50"])
        self.i_nom = QLineEdit()
        self.i_max = QLineEdit()
        self.class_pct = QLineEdit("0.5")
        self.pga = QComboBox()
        for g in GAINS:
            self.pga.addItem(str(g), g)
        self.model = QLineEdit()
        self.model.setMaxLength(TEXT)
        self.cert = QLineEdit()
        self.cert.setMaxLength(TEXT)
        self.cal_date = QDateEdit(QDate.currentDate())
        self.cal_date.setCalendarPopup(True)
        self.cal_date.setDisplayFormat("dd/MM/yyyy")
        rows = (("Conector", self.port_box), ("Tipo", self.type_box), ("Razão", self.ratio),
                ("Atraso na f. de referência (µs, + = sensor atrasa)", self.delay),
                ("Frequência de referência (Hz)", self.f_ref), ("Corrente nominal (A RMS)", self.i_nom),
                ("Corrente máxima (A RMS)", self.i_max), ("Classe (%)", self.class_pct),
                ("Ganho do PGA recomendado", self.pga), ("Modelo", self.model), ("Certificado", self.cert),
                ("Data da calibração", self.cal_date))
        for row, (label, widget) in enumerate(rows):
            grid.addWidget(QLabel(label), row, 0)
            grid.addWidget(widget, row, 1)
        layout.addLayout(grid)

        layout.addWidget(QLabel(f"Erro por corrente (até {POINTS} pontos, corrente crescente; linhas vazias são "
                                "ignoradas). Erro de razão: + = o sensor lê a mais."))
        self.points = QTableWidget(POINTS, 3)
        self.points.setHorizontalHeaderLabels(["Corrente (% de In)", "Erro de razão (%)", "Atraso a mais (µs)"])
        self.points.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.points)

        self.message = QLabel("")
        self.message.setWordWrap(True)
        self.message.setTextFormat(Qt.TextFormat.RichText)
        layout.addWidget(self.message)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Gravar no sensor")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        self.port_box.currentIndexChanged.connect(self._fill)
        self._fill()

    def _fill(self) -> None:
        """Começa pelo que o sensor já tem (sem os pontos: o pq_sensor só diz quantos são)."""
        s = self.sensors.get(self.port_box.currentData())
        if s is None or not s.identified:
            return
        self.type_box.setCurrentIndex(max(0, self.type_box.findData(SENSOR_TYPES.index(s.sensor) + 1)))
        self.ratio.setText(f"{s.ratio:.9g}")
        self.delay.setText(f"{s.delay_us:g}")
        self.f_ref.setCurrentText(str(s.f_ref))
        self.i_nom.setText(f"{s.i_nom:g}")
        self.i_max.setText(f"{s.i_max:g}")
        self.class_pct.setText(f"{s.class_pct:g}")
        self.pga.setCurrentIndex(max(0, self.pga.findData(s.pga)))
        self.model.setText(s.model)
        self.cert.setText(s.cert)
        if s.cal_utc:
            when = datetime.fromtimestamp(s.cal_utc, timezone.utc)
            self.cal_date.setDate(QDate(when.year, when.month, when.day))
        if s.points:
            self.message.setText(f"<span style='color:{theme.WARNING}'>O sensor tem {s.points} ponto(s) de erro "
                                 "por corrente: digite-os de novo pelo certificado.</span>")

    def _cell(self, row: int, col: int) -> str:
        item = self.points.item(row, col)
        return item.text().strip() if item else ""

    def set_point(self, row: int, pct_in: float, err_pct: float, delay_us: float) -> None:
        for col, value in enumerate((pct_in, err_pct, delay_us)):
            self.points.setItem(row, col, QTableWidgetItem(f"{value:g}"))

    def build(self) -> SensorRecord:
        """O registro dos campos; ValueError com o motivo se o aparelho o recusaria."""
        if self.port_box.currentData() is None:
            raise ValueError("Nenhum conector com sensor gravável (DS28E07) identificado.")
        points = []
        for row in range(POINTS):
            cells = [self._cell(row, c) for c in range(3)]
            if not any(cells):
                continue
            if not cells[0] or not cells[1]:
                raise ValueError(f"Ponto {row + 1}: corrente e erro são obrigatórios")
            points.append(Point(_number(cells[0], f"ponto {row + 1}"), _number(cells[1], f"ponto {row + 1}") / 100,
                                _number(cells[2] or "0", f"ponto {row + 1}")))
        day = self.cal_date.date()
        cal_utc = int(datetime(day.year(), day.month(), day.day(), tzinfo=timezone.utc).timestamp())
        record = SensorRecord(SensorType(self.type_box.currentData()), self.pga.currentData(),
                              int(self.f_ref.currentText()), _number(self.ratio.text(), "razão"),
                              _number(self.delay.text(), "atraso"), _number(self.i_nom.text(), "corrente nominal"),
                              _number(self.i_max.text(), "corrente máxima"), _number(self.class_pct.text(), "classe"),
                              self.model.text().strip(), cal_utc, self.cert.text().strip(), tuple(points))
        record.check()
        record.encode()  # arredondamentos do formato (ex.: classe em 0,01 %)
        return record

    def accept(self) -> None:
        try:
            self.record = self.build()
        except ValueError as exc:
            self.message.setText(f"<span style='color:{theme.WARNING}'>{exc}</span>")
            return
        self.port = self.port_box.currentData()
        self.rom = self.sensors[self.port].rom
        super().accept()
