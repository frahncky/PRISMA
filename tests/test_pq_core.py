"""Núcleo de medição classe S do PRISMA ANALYZER (firmware/analyzer_esp32s3/lib/pq_core).

tests/analyzer/pq_check.cpp gera os 8 canais como o ADS131M04 os entregaria (atraso
do canal, RC da entrada, sinc3, offset, quantização de 24 bits) a partir de sinais
de valor conhecido. Os limites abaixo são as metas de docs/analyzer/especificacao-metrologica.md
com folga, e bem mais apertados que a classe S: o erro do algoritmo tem de ser
desprezível perto do orçamento de incerteza do hardware.
"""
from pathlib import Path
import cmath
import json
import math
import shutil
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "firmware/analyzer_esp32s3/lib/pq_core"
FS = 16000
VH = "5:10,7:5,49:1"  # harmônicas de tensão do cenário (ordem:%)


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    if not shutil.which("g++"):
        pytest.skip("G++ não instalado")
    exe = tmp_path_factory.mktemp("pq") / "pq_check"
    build = subprocess.run(["g++", "-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror", f"-I{CORE}",
                            "tests/analyzer/pq_check.cpp", str(CORE / "pq_core.cpp"), "-o", str(exe)],
                           cwd=ROOT, capture_output=True, text=True)
    assert build.returncode == 0, build.stderr

    def go(**params) -> dict:
        args = [f"{k}={v}" for k, v in params.items()]
        result = subprocess.run([str(exe), *args], capture_output=True, text=True, timeout=120)
        assert result.returncode == 0, result.stderr
        out = {"w": [], "e": [], "f": [], "a": [], "energy": None}
        for line in result.stdout.splitlines():
            item = json.loads(line)
            kind = item.pop("t")
            if kind == "energy":
                out["energy"] = item
            else:
                out[kind].append(item)
        return out
    return go


def steady(windows):
    """Janelas depois da partida (filtro da referência e CC assentados)."""
    return [w for w in windows if w["seq"] >= 3 and w["flags"] == 0]


def rel(measured, expected):
    return abs(measured - expected) / abs(expected)


def assert_contiguous(windows):
    for a, b in zip(windows, windows[1:]):
        assert b["start"] == a["start"] + a["n"]
        assert b["seq"] == a["seq"] + 1


@pytest.mark.parametrize("f", [60.0, 59.87, 61.3])
def test_rms_harmonicas_e_potencia_com_frequencia_fora_da_nominal(run, f):
    out = run(sec=1.2, f=f, vh=VH, vrms=127, irms=50, phi=30)
    windows = steady(out["w"])
    assert len(windows) >= 2
    assert_contiguous(out["w"])
    v_rms = 127 * math.sqrt(1 + 0.10**2 + 0.05**2 + 0.01**2)
    p = 127 * 50 * math.cos(math.radians(30))
    q = 127 * 50 * math.sin(math.radians(30))
    thd = math.hypot(10, 5, 1)
    for w in windows:
        assert w["cycles"] == 12
        assert abs(w["n"] - 12 * FS / f) <= 1             # amostras inteiras da janela
        assert abs(w["length"] - 12 * FS / f) < 0.05      # duração exata: 12 ciclos
        for k in range(3):
            assert rel(w["rms"][k], v_rms) < 2e-5         # meta ±0,2 %: o algoritmo fica 100× abaixo
            assert rel(w["harm"][k][1], 127) < 2e-5
            assert rel(w["harm"][k][5], 12.7) < 2e-4
            assert rel(w["harm"][k][7], 6.35) < 2e-4
            assert rel(w["harm"][k][49], 1.27) < 2e-3     # 2,9 kHz: sinc3 + RC corrigidos
            assert abs(w["thd"][k] - thd) < 0.002
            assert rel(w["p"][k], p) < 2e-5
            assert rel(w["q1"][k], q) < 2e-5
            assert rel(w["s"][k], v_rms * 50) < 2e-5
            assert rel(w["rms"][4 + k], 50) < 2e-5
        assert w["u2"] < 0.02
        assert abs(w["freq"] - f) < 0.001


def test_sem_correcao_do_filtro_a_harmonica_49_sai_atenuada(run):
    """Garante que o teste acima mede a correção: sem ela, a 49ª perde > 10 %."""
    raw = steady(run(sec=0.8, vh=VH, comp=0)["w"])[-1]
    assert raw["harm"][0][49] < 1.27 * 0.9


def test_janela_de_10_ciclos_em_50_hz(run):
    out = run(sec=1, fnom=50, f=50, vrms=230)
    for w in steady(out["w"]):
        assert w["cycles"] == 10 and w["n"] == 3200
        assert rel(w["rms"][0], 230) < 1e-4


def test_atraso_do_sensor_de_corrente_e_compensado(run):
    # 120 µs a 60 Hz são 2,6°: com FP 0,5 isso muda P em ~8 %.
    ok = steady(run(sec=1, phi=60, delay=120)["w"])[-1]
    p, q = 127 * 50 * 0.5, 127 * 50 * math.sin(math.radians(60))
    assert rel(ok["p"][0], p) < 5e-5
    assert rel(ok["q1"][0], q) < 5e-5
    wrong = steady(run(sec=1, phi=60, delay=120, caldelay=0)["w"])[-1]
    assert rel(wrong["p"][0], p) > 0.05


def test_desequilibrio_pelas_componentes_simetricas(run):
    a = cmath.exp(2j * math.pi / 3)
    va, vb, vc = 1, 1.05 * cmath.exp(-2j * math.pi / 3), cmath.exp(2j * math.pi / 3)
    pos = va + a * vb + a * a * vc
    neg = va + a * a * vb + a * vc
    zero = va + vb + vc
    u2, u0 = abs(neg) / abs(pos) * 100, abs(zero) / abs(pos) * 100
    for wiring in ("4w", "3w"):
        w = steady(run(sec=1, unb=5, wiring=wiring)["w"])[-1]
        assert abs(w["u2"] - u2) < 0.001
        assert abs(w["u0"] - (u0 if wiring == "4w" else 0)) < 0.001


def test_afundamento_residual_duracao_e_marcacao(run):
    out = run(sec=1.5, dip="0.5:0.1:50")
    dips = [e for e in out["e"] if e["type"] == "dip"]
    assert len(dips) == 1
    cycle = FS / 60
    assert abs(dips[0]["extreme"] - 50) < 0.5
    assert abs(dips[0]["start"] - 0.5 * FS) <= cycle
    assert abs(dips[0]["duration"] - 0.1 * FS) <= cycle
    for w in out["w"]:
        overlaps = w["start"] < 0.6 * FS + cycle and w["start"] + w["n"] > 0.5 * FS
        assert bool(w["flags"] & 0x02) == overlaps, w["seq"]


def test_interrupcao_mantem_janelas_contiguas_e_marcadas(run):
    out = run(sec=2, intr="0.5:0.3")
    windows = out["w"]
    assert_contiguous(windows)
    interruptions = [e for e in out["e"] if e["type"] == "interruption"]
    assert len(interruptions) == 1
    assert abs(interruptions[0]["duration"] - 0.3 * FS) <= 2 * FS / 60  # Urms(1/2): ±2 ciclos
    during = [w for w in windows if w["start"] < 0.8 * FS and w["start"] + w["n"] > 0.5 * FS]
    assert during and all(w["flags"] & 0x03 == 0x03 for w in during)  # sem sincronismo + evento
    assert all(w["flags"] == 0 for w in windows if w["start"] > 1.0 * FS)  # ressincronizou


def test_elevacao(run):
    out = run(sec=1.5, swell="0.5:0.2:120")
    swells = [e for e in out["e"] if e["type"] == "swell"]
    assert len(swells) == 1 and abs(swells[0]["extreme"] - 120) < 0.5
    assert abs(swells[0]["duration"] - 0.2 * FS) <= FS / 60


def test_frequencia_de_10_segundos(run):
    out = run(sec=21, f=59.873)
    freqs = out["f"]
    assert len(freqs) == 2
    for f in freqs:
        assert f["flags"] == 0
        assert abs(f["hz"] - 59.873) < 0.001  # meta ±10 mHz
        assert f["cycles"] >= 595


def test_agregacao_alinhada_ao_relogio_de_10_min(run):
    # A amostra 0 fica 3 s antes de uma fronteira de 10 min.
    out = run(sec=7, epoch=600_000_000 - 3000)
    aggs = out["a"]
    short = [a for a in aggs if a["level"] == 0]
    ten = [a for a in aggs if a["level"] == 1]
    assert short[0]["count"] == 15 and not short[0]["flags"] & 0x10
    assert short[1]["flags"] & 0x10                       # fechado pela fronteira: parcial
    assert len(ten) == 1 and ten[0]["flags"] & 0x10       # primeiro intervalo de 10 min: parcial
    assert ten[0]["samples"] == short[0]["samples"] + short[1]["samples"]
    boundary = 3 * FS
    assert ten[0]["start"] + ten[0]["samples"] >= boundary
    assert short[2]["start"] == ten[0]["start"] + ten[0]["samples"]
    assert short[2]["count"] == 15 and short[2]["flags"] == 0
    assert out["f"][0]["flags"] & 0x10                    # 10 s incompletos no começo


def test_energia_integra_a_potencia_das_janelas(run):
    out = run(sec=2, phi=30)
    wh = sum(w["p"][0] * w["length"] / FS / 3600 for w in out["w"])
    assert rel(out["energy"]["wh"][0], wh) < 1e-6
