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


def test_ajuste_pequeno_do_relogio_so_move_a_fronteira(run):
    # Fronteira de 10 min a 3 s da partida; em 1 s o relógio atrasa 0,5 s (deriva).
    epoch = 600_000_000 - 3000
    out = run(sec=7, epoch=epoch, clock=f"1:{epoch - 500}")
    ten = [a for a in out["a"] if a["level"] == 1]
    assert len(ten) == 1 and ten[0]["flags"] & 0x10
    end = ten[0]["start"] + ten[0]["samples"]
    assert 3.5 * FS <= end < 3.5 * FS + 3300                 # a fronteira foi para 3,5 s
    short = [a for a in out["a"] if a["level"] == 0]
    assert short[0]["count"] == 15 and not short[0]["flags"] & 0x10
    assert_contiguous(out["w"])


def test_salto_do_relogio_fecha_os_intervalos_como_parciais(run):
    # Sem relógio na partida; em 2 s chega a hora certa, 3 s antes de uma fronteira de 10 min.
    out = run(sec=8, clock=f"2:{600_000_000 - 3000 - 2000}")
    levels = [(a["level"], bool(a["flags"] & 0x10)) for a in out["a"]]
    # No salto: 150 ciclos, 10 min e 2 h abertos saem parciais. Na fronteira (5 s): de novo.
    assert levels[:3] == [(0, True), (1, True), (2, True)]
    ten = [a for a in out["a"] if a["level"] == 1]
    assert len(ten) == 2
    end = ten[1]["start"] + ten[1]["samples"]
    assert 5 * FS <= end < 5 * FS + 3300
    assert ten[1]["start"] < 2 * FS + 3300                    # começa no salto
    assert_contiguous(out["w"])                               # as janelas não param


def test_nova_calibracao_vale_sem_parar_a_medicao(run):
    out = run(sec=2, recal="1:1.01")
    before = [w for w in steady(out["w"]) if w["start"] + w["n"] <= FS]
    after = [w for w in out["w"] if w["start"] > FS]
    assert before and after
    assert all(rel(w["rms"][0], 127) < 1e-4 for w in before)
    assert all(rel(w["rms"][0], 127 * 1.01) < 1e-4 for w in after)
    assert all(rel(w["rms"][4], 50 * 1.01) < 1e-4 for w in after)
    assert_contiguous(out["w"])


def test_nova_frequencia_nominal_recomeca_a_medicao(run):
    out = run(sec=3, f=50, fnom=60, renom="1:50")
    w = out["w"]
    seqs = [x["seq"] for x in w]
    assert seqs == list(range(len(w)))                        # a numeração continua
    gaps = [b["start"] - (a["start"] + a["n"]) for a, b in zip(w, w[1:])]
    assert sum(1 for g in gaps if g > 0) == 1                 # a janela em curso foi descartada
    late = [x for x in w if x["start"] > 1.5 * FS and x["flags"] == 0]
    assert late and all(x["cycles"] == 10 for x in late)
    assert all(rel(x["rms"][0], 127) < 1e-4 for x in late)
    assert any(a["flags"] & 0x10 for a in out["a"] if a["start"] < FS)


def test_calibracao_proposta_pelo_app_acerta_o_nucleo(run):
    """De ponta a ponta: escala 1 % errada e atraso de 50 µs sem compensação → o app propõe os certos."""
    from prisma.core.analyzer import AnalyzerConfig, AnalyzerWindow, propose_calibration

    out = run(sec=4, delay=50, caldelay=0, recal="0:1.01")
    windows = [AnalyzerWindow(w["seq"], w["start"], w["n"], w["length"] / FS, w["cycles"], w["flags"], w["freq"],
                              tuple(w["rms"][:4]), tuple(w["rms"][4:]), tuple(w["ll"]), tuple(w["thd"][:3]),
                              tuple(w["thd"][4:7]), tuple(w["p"]), tuple(w["q1"]), tuple(w["s"]), w["u2"], w["u0"],
                              tuple(complex(*x) for x in w["fund"]))
               for w in steady(out["w"])]
    informed = tuple(s * 1.01 for s in (943.9,) * 4 + (148.1,) * 4)
    config = AnalyzerConfig(False, "", 0, 60, 127, "4w", informed, (0.0,) * 8, (0.0,) * 8)
    p = propose_calibration(windows, config, 127, 50, 30)
    for k in range(3):
        assert rel(p.scale[k][1], 943.9) < 1e-5
        assert rel(p.scale[4 + k][1], 148.1) < 1e-5
        assert abs(p.delay_us[4 + k][1] - 50) < 0.05


@pytest.mark.parametrize("fnom,f,vrms", [(60, 60.0, 127), (50, 50.0, 230), (60, 61.3, 127)])
def test_rogowski_integrado_mede_como_tc(run, fnom, f, vrms):
    """Correntes de bobina (v ∝ di/dt, adiantada 90°): o núcleo integra e corrige raia a raia."""
    out = run(sec=4, rog=1, fnom=fnom, f=f, vrms=vrms, irms=50, phi=30, ih="5:20,25:5,49:2", delay=40)
    assert_contiguous(out["w"])
    windows = [w for w in out["w"] if w["flags"] == 0]
    assert len(windows) >= 6
    irms = 50 * math.sqrt(1 + 0.2**2 + 0.05**2 + 0.02**2)
    p = vrms * 50 * math.cos(math.radians(30))
    q = vrms * 50 * math.sin(math.radians(30))
    for w in windows:
        for k in range(3):
            assert rel(w["rms"][4 + k], irms) < 5e-5
            assert rel(w["p"][k], p) < 5e-5
            assert rel(w["q1"][k], q) < 1e-4
        assert rel(w["harm"][4][5], 10) < 1e-4
        assert rel(w["harm"][4][25], 2.5) < 1e-4
        assert rel(w["harm"][4][49], 1) < 1e-3      # IEC 61000-4-7: ±5 %
        assert w["dc"][4] == 0                      # a bobina não mede CC: o offset integrado sai
        assert rel(w["rms"][0], vrms * 1.0) < 2e-5   # as tensões não são integradas


def test_rogowski_marca_a_partida_ate_o_integrador_assentar(run):
    out = run(sec=3, rog=1, irms=50, phi=0)
    flags = [w["flags"] for w in out["w"]]
    settle = 6 * FS / (2 * math.pi * 0.5) / FS      # 6 constantes de tempo do passa-altas (s)
    for w in out["w"]:
        end = (w["start"] + w["n"]) / FS
        if end <= settle:
            assert w["flags"] & 0x04                # amostras do transitório marcadas
    assert flags[-1] == 0



def _curve(points, level):
    """Ganho e atraso da curva no nível, como o núcleo interpola (constante fora)."""
    levels = [a for a, _, _ in points]
    gains = [1 / (1 + e) for _, e, _ in points]
    delays = [d for _, _, d in points]
    if level <= levels[0]:
        return gains[0], delays[0]
    if level >= levels[-1]:
        return gains[-1], delays[-1]
    k = next(i for i, a in enumerate(levels) if a >= level)
    t = (level - levels[k - 1]) / (levels[k] - levels[k - 1])
    return gains[k - 1] + t * (gains[k] - gains[k - 1]), delays[k - 1] + t * (delays[k] - delays[k - 1])


def _lin(points):
    return "/".join(f"{a}:{e}:{d}" for a, e, d in points)


@pytest.mark.parametrize("rog", [0, 1])
def test_curva_do_sensor_corrige_razao_e_fase_pela_corrente(run, rog):
    """TC que lê 1,2 % a mais e atrasa 30 µs nesta corrente: a curva do certificado desfaz os dois."""
    points = [(5, 0.012, 30), (100, 0.012, 30)]
    out = run(sec=4 if rog else 1.2, rog=rog, phi=60, irms=50, ih="5:20", sens="0.012:30", lin=_lin(points))
    windows = [w for w in out["w"] if w["flags"] == 0 and w["seq"] >= 3]
    assert windows
    irms = 50 * math.sqrt(1 + 0.2**2)
    p, q = 127 * 50 * 0.5, 127 * 50 * math.sin(math.radians(60))
    for w in windows:
        for k in range(3):
            assert rel(w["rms"][4 + k], irms) < 5e-5
            assert rel(w["harm"][4 + k][1], 50) < 5e-5
            assert rel(w["harm"][4 + k][5], 10) < 2e-4
            assert rel(w["p"][k], p) < 1e-4
            assert rel(w["q1"][k], q) < 1e-4
            assert rel(w["rms"][k], 127) < 2e-5          # as tensões não mudam
    # Sem a curva, o mesmo sensor erra 1,2 % na corrente e 0,65° na fase: Q sai ~1,9 % alto.
    raw = steady(run(sec=1.2, phi=60, irms=50, sens="0.012:30")["w"])[-1]
    assert rel(raw["rms"][4], 50 * 1.012) < 5e-5
    assert rel(raw["q1"][0], q) > 0.015


@pytest.mark.parametrize("irms", [2, 20, 50, 150])
def test_curva_escolhe_o_ponto_pelo_rms_da_janela(run, irms):
    """Entre os pontos o ganho e o atraso são interpolados pelo RMS medido; fora deles, constantes."""
    points = [(5, 0.02, 40), (20, 0.008, 15), (100, -0.003, 0)]
    err, dly = 0.006, 10                                # o que o sensor de verdade faz nesta corrente
    w = steady(run(sec=1.2, phi=30, irms=irms, sens=f"{err}:{dly}", lin=_lin(points))["w"])[-1]
    level = irms * (1 + err)                            # o núcleo vê a corrente ainda sem a correção
    gain, delay = _curve(points, level)
    i = level * gain
    resid = math.radians(360 * 60 * (dly - delay) * 1e-6)   # atraso que sobra: a corrente atrasa mais
    assert rel(w["rms"][4], i) < 5e-5
    assert rel(w["p"][0], 127 * i * math.cos(math.radians(30) + resid)) < 1e-4
    assert rel(w["q1"][0], 127 * i * math.sin(math.radians(30) + resid)) < 1e-4


def test_curva_num_canal_de_tensao_e_recusada(run):
    with pytest.raises(AssertionError):
        run(sec=0.2, lin="5:0.01:0/100:0.01:0", linv=1)
