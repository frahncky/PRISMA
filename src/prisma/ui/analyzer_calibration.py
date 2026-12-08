"""Assistente de calibração do PRISMA ANALYZER contra uma referência conhecida.

Com uma fonte (ou um medidor padrão) aplicando valores conhecidos nas três fases,
o assistente pega as últimas janelas do aparelho, calcula as escalas novas (e o
atraso dos sensores de corrente, se o ângulo for dado) e, ao confirmar, o app manda
``set`` e ``save`` pela USB. A calibração fica gravada no aparelho.
"""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QGridLayout, QLabel, QLineEdit,
                               QPushButton, QVBoxLayout)

from prisma.core.analyzer import (CHANNELS, MIN_CAL_WINDOWS, AnalyzerConfig, AnalyzerWindow, CalibrationProposal,
                                  propose_calibration)
from prisma.ui import theme

ID_CHARS = 23


class AnalyzerCalibrationDialog(QDialog):
    def __init__(self, parent, config: AnalyzerConfig, recent: Callable[[], list[AnalyzerWindow]]) -> None:
        super().__init__(parent)
        self.setWindowTitle("Calibrar o PRISMA ANALYZER")
        self.setMinimumWidth(640)
        self.config = config
        self.recent = recent
        self.proposal: CalibrationProposal | None = None
        layout = QVBoxLayout(self)
        intro = QLabel(
            "Aplique valores <b>conhecidos e estáveis</b> nas três fases: a mesma tensão em V1–V3, a mesma "
            "corrente em I1–I3 e, se souber, o ângulo da corrente em relação à tensão (positivo = atrasada). "
            f"Espere pelo menos {MIN_CAL_WINDOWS} janelas sem marcas (~{MIN_CAL_WINDOWS * 0.2:.0f} s) e clique em "
            "<b>Medir</b>. A incerteza da calibração é a da referência somada à leitura: use uma referência "
            "rastreável.")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        grid = QGridLayout()
        self.use_v, self.v_ref = self._row(grid, 0, "Tensão de referência (fase–N)", " V", 1, 1000, 127, 4)
        self.use_i, self.i_ref = self._row(grid, 1, "Corrente de referência", " A", 0.01, 10000, 5, 4)
        self.use_phi, self.phi_ref = self._row(grid, 2, "Ângulo da corrente", " °", -180, 180, 0, 3)
        self.use_phi.setChecked(False)
        grid.addWidget(QLabel("Identificação (certificado ou padrão)"), 3, 0)
        self.cal_id = QLineEdit(config.cal_id)
        self.cal_id.setMaxLength(ID_CHARS)
        self.cal_id.setPlaceholderText("ex.: CERT-2026-001")
        grid.addWidget(self.cal_id, 3, 1, 1, 2)
        layout.addLayout(grid)
        self.measure_button = QPushButton("Medir")
        self.measure_button.clicked.connect(self.measure)
        layout.addWidget(self.measure_button)
        self.result = QLabel("")
        self.result.setWordWrap(True)
        self.result.setTextFormat(Qt.TextFormat.RichText)
        layout.addWidget(self.result)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.save_button = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        self.save_button.setText("Gravar no aparelho")
        self.save_button.setEnabled(False)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)

    @staticmethod
    def _row(grid: QGridLayout, row: int, label: str, suffix: str, low: float, high: float, value: float,
             decimals: int) -> tuple[QCheckBox, QDoubleSpinBox]:
        check = QCheckBox(label)
        check.setChecked(True)
        spin = QDoubleSpinBox()
        spin.setRange(low, high)
        spin.setDecimals(decimals)
        spin.setValue(value)
        spin.setSuffix(suffix)
        check.toggled.connect(spin.setEnabled)
        grid.addWidget(check, row, 0)
        grid.addWidget(spin, row, 1)
        return check, spin

    def measure(self) -> CalibrationProposal | None:
        self.proposal = None
        self.save_button.setEnabled(False)
        try:
            if not (self.use_v.isChecked() or self.use_i.isChecked() or self.use_phi.isChecked()):
                raise ValueError("Marque ao menos uma referência.")
            self.proposal = propose_calibration(
                self.recent(), self.config,
                self.v_ref.value() if self.use_v.isChecked() else None,
                self.i_ref.value() if self.use_i.isChecked() else None,
                self.phi_ref.value() if self.use_phi.isChecked() else None)
        except ValueError as exc:
            self.result.setText(f"<span style='color:{theme.WARNING}'>{exc}</span>")
            return None
        p = self.proposal
        rows = [f"{p.windows} janelas · {p.frequency_hz:.3f} Hz"]
        for ch, (old, new) in sorted(p.scale.items()):
            rows.append(f"{CHANNELS[ch]}: escala {old:.6g} → <b>{new:.6g}</b> ({(new / old - 1) * 100:+.3f} %) · "
                        f"dispersão {p.spread[ch] * 100:.3f} %")
        for ch, (old, new) in sorted(p.delay_us.items()):
            rows.append(f"{CHANNELS[ch]}: atraso {old:.2f} → <b>{new:.2f} µs</b>")
        big = [ch for ch, (old, new) in p.scale.items() if abs(new / old - 1) > 0.05]
        if big:
            rows.append(f"<span style='color:{theme.WARNING}'>Correção acima de 5 % em "
                        f"{', '.join(CHANNELS[c] for c in big)}: confira a ligação e a referência.</span>")
        self.result.setText("<br>".join(rows))
        self.save_button.setEnabled(True)
        return p

    def identification(self) -> str:
        text = self.cal_id.text().strip()
        return "".join(c for c in text if 0x20 <= ord(c) <= 0x7E and c not in '"\\')[:ID_CHARS]
