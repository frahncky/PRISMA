"""Relatório de calibração do PRISMA ANALYZER (por número de série)."""
from datetime import datetime, timezone

import pytest

from prisma.core.analyzer import (AnalyzerConfig, AnalyzerInfo, AnalyzerSelfTest, AnalyzerSensor,
                                  CalibrationProposal, parse_analyzer)
from prisma.core.analyzer_report import calibration_report, report_path, write_calibration_report

WHEN = datetime(2026, 12, 6, 15, 30, 0, tzinfo=timezone.utc)
INFO = AnalyzerInfo("0.13.0", 1, 16000, 60, 127, "4w", 1, 1, "rtc", True, "CERT-1", (1,) * 8, "A1B2C3D4E5F6")
CONFIG = AnalyzerConfig(True, "CERT-0", 1_760_000_000_000, 60, 127, "4w", (943.857,) * 4 + (148.148,) * 4,
                        (0.0,) * 8, (0.0,) * 8, (1,) * 8)
PROPOSAL = CalibrationProposal(
    12, 60.012, {0: (943.857, 941.97), 4: (148.148, 148.5)}, {4: (0.0, 13.9)}, {0: 0.0002, 4: 0.0004},
    reading={0: 127.254, 4: 49.881}, angle_error={4: 0.3}, v_ref=127.0, i_ref=50.0, phi_ref_deg=30.0)


def test_caminho_por_serie_e_identificacao(tmp_path):
    assert report_path(tmp_path, "A1B2C3D4E5F6", "CERT 2026/01", WHEN) == \
        tmp_path / "A1B2C3D4E5F6" / "20261206-153000_CERT-2026-01.html"
    assert report_path(tmp_path, "", "", WHEN).parent.name == "sem-serie"


def test_relatorio_traz_serie_como_encontrado_sensores_e_condicoes(tmp_path):
    sensor = AnalyzerSensor(0, 4, "identified", "F20000000010032D", sensor="ct_voltage", model="TC-100",
                            cert="C-9", ratio=300.0)
    selftest = AnalyzerSelfTest(50, 0, (31.0, 30.5), (0.83331, 0.83342), (1.0, 1.0), (0.0,) * 4, (0.0,) * 4)
    path = write_calibration_report(tmp_path, INFO, CONFIG, PROPOSAL, "CERT-1", WHEN,
                                    sensors={0: sensor, 1: AnalyzerSensor(1, 5, "empty")}, selftest=selftest,
                                    operator="bancada 1")
    html = path.read_text(encoding="utf-8")
    assert path.parent.name == "A1B2C3D4E5F6"
    assert "<b>A1B2C3D4E5F6</b>" in html and "0.13.0" in html and "bancada 1" in html
    assert "+0.200 %" in html          # V1: 127,254 lido contra 127 V
    assert "-0.238 %" in html          # I1: 49,881 lido contra 50 A
    assert "+0.300°" in html and "0.00 → <b>13.90</b>" in html
    assert "F20000000010032D" in html and "TC-100" in html and "vazio" in html
    assert "31.0 °C" in html and "0.83342 V" in html
    assert "CERT-0" in html and "não declarada" in html


def test_sem_serie_no_firmware_antigo():
    html = calibration_report(None, CONFIG, PROPOSAL, "", WHEN)
    assert "não informado" in html and "Sensores de corrente" not in html


def test_pq_info_com_e_sem_serie():
    base = {"type": "pq_info", "protocol": 1, "firmware": "0.13.0", "fs": 16000, "f_nominal": 60, "udin": 127,
            "wiring": "4w", "pga_v": 1, "pga_i": 1}
    assert parse_analyzer(dict(base, serial="A1B2C3D4E5F6")).serial == "A1B2C3D4E5F6"
    assert parse_analyzer(base).serial == ""
    with pytest.raises(ValueError):
        parse_analyzer(dict(base, serial="<script>"))


def test_verificacao_depois_do_ajuste_mede_escala_e_angulo():
    import cmath
    import math
    from dataclasses import replace

    from prisma.core.analyzer import AnalyzerWindow, verify_calibration
    shifts = (0, -2 * math.pi / 3, 2 * math.pi / 3)

    def w(seq, flags=0):
        fund = ([cmath.rect(127.127, a) for a in shifts] + [0j]
                + [cmath.rect(50.0, a - math.radians(30.2)) for a in shifts] + [0j])
        return AnalyzerWindow(seq, 0, 3200, 0.2, 12, flags, 60.0, (127.127,) * 3 + (0.0,), (50.0,) * 3 + (0.0,),
                              (220.0,) * 3, (0.0,) * 3, (0.0,) * 3, (0.0,) * 3, (0.0,) * 3, (0.0,) * 3, 0.0, 0.0,
                              tuple(fund))

    with pytest.raises(ValueError):
        verify_calibration([w(k) for k in range(5)], PROPOSAL)
    check = verify_calibration([w(k) for k in range(10)] + [w(99, flags=8)], PROPOSAL)
    assert check.windows == 10 and set(check.error) == {0, 4}
    assert abs(check.error[0] - 0.001) < 1e-9 and abs(check.error[4]) < 1e-12
    assert abs(check.angle_error[4] - 0.2) < 1e-9 and abs(check.worst_percent() - 0.1) < 1e-9
    no_angle = verify_calibration([w(k) for k in range(10)], replace(PROPOSAL, phi_ref_deg=None))
    assert no_angle.angle_error == {}
    html = calibration_report(INFO, CONFIG, PROPOSAL, "CERT-1", WHEN, check=check)
    assert "+0.100 %" in html and "+0.200°" in html
