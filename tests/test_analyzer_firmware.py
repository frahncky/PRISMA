"""Cadeia de aquisição do firmware do PRISMA ANALYZER (firmware/analyzer_esp32s3), no PC.

tests/analyzer/acq_check.cpp simula os dois ADS131M04 com quadros SPI de 24 bits e
CRC e passa as amostras pelo mesmo caminho do ESP32-S3: lib/ads131m (quadros),
lib/analyzer_acq (combinação, marcas, fila, volts), lib/pq_core (medição) e
pq_json (as linhas que saem pela USB e pela rede). A exatidão do núcleo em si é
testada em tests/test_pq_core.py.
"""
from pathlib import Path
import json
import math
import shutil
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[1]
FW = ROOT / "firmware/analyzer_esp32s3"
FS = 16000


@pytest.fixture(scope="module")
def check(tmp_path_factory):
    if not shutil.which("g++"):
        pytest.skip("G++ não instalado")
    exe = tmp_path_factory.mktemp("analyzer") / "acq_check"
    libs = [FW / "lib/ads131m", FW / "lib/analyzer_acq", FW / "lib/pq_core"]
    sources = [str(p) for lib in libs for p in sorted(lib.glob("*.cpp"))]
    build = subprocess.run(["g++", "-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror",
                            *[f"-I{lib}" for lib in libs], "tests/analyzer/acq_check.cpp", *sources,
                            "-o", str(exe)], cwd=ROOT, capture_output=True, text=True)
    assert build.returncode == 0, build.stderr

    def run(*args) -> str:
        result = subprocess.run([str(exe), *map(str, args)], capture_output=True, text=True, timeout=60)
        assert result.returncode == 0, result.stderr
        return result.stdout
    return run


def lines(text: str) -> dict:
    out: dict = {}
    for line in text.splitlines():
        if not line.strip():  # o CR LF do firmware vira CR CR LF na saída de texto do Windows
            continue
        item = json.loads(line)
        out.setdefault(item["type"], []).append(item)
    return out


def test_driver_fila_e_conversao(check):
    assert check("unit").strip() == "ok unit"


def test_cadeia_de_24_bits_mede_tensao_corrente_e_potencia(check):
    out = lines(check("chain", "sec=1.2"))
    windows = [w for w in out["pq_window"] if w["seq"] >= 3]
    assert windows and all(w["flags"] == 0 for w in windows)
    p = 127 * 50 * math.cos(math.radians(30))
    for w in windows:
        assert abs(w["hz"] - 60) < 1e-3
        for k in range(3):
            assert abs(w["v"][k] / 127 - 1) < 1e-5   # 24 bits: quantização desprezível
            assert abs(w["i"][k] / 50 - 1) < 1e-5
            assert abs(w["p"][k] / p - 1) < 3e-5
        assert abs(w["v"][3] - 2 / math.sqrt(2)) < 1e-3  # PE–N
        assert abs(w["i"][3] - 5 / math.sqrt(2)) < 1e-3  # neutro (3ª harmônica)
    assert out["counters"][0] == {"type": "counters", "crc_v": 0, "crc_i": 0, "overrange": 0}


def test_ganho_do_pga_e_desfeito_na_conversao(check):
    # 5 A com PGA 8 dá o mesmo sinal no ADC que 40 A com PGA 1.
    out = lines(check("chain", "sec=0.8", "irms=5", "pga_i=8"))
    w = out["pq_window"][-1]
    assert w["flags"] == 0
    assert abs(w["i"][0] / 5 - 1) < 1e-5


def test_crc_errado_marca_so_a_janela_afetada(check):
    out = lines(check("chain", "sec=1.2", "corrupt=0.5"))
    sample = 0.5 * FS
    for w in out["pq_window"]:
        hit = w["start"] <= sample < w["start"] + w["n"]
        assert bool(w["flags"] & 0x04) == hit, w["seq"]
    assert out["counters"][0]["crc_v"] == 1


def test_fundo_de_escala_marca_as_janelas(check):
    out = lines(check("chain", "sec=0.8", "vpeak_fs=0.9"))  # 0,19 V + 0,9 × 1,2 V passa de 98 %
    assert all(w["flags"] & 0x08 for w in out["pq_window"])
    assert out["counters"][0]["overrange"] > 0


def test_agregacao_de_150_ciclos_sai_com_harmonicas(check):
    out = lines(check("chain", "sec=6.2"))
    agg = out["pq_agg"][1]  # a primeira inclui as janelas da partida
    assert agg["level"] == "150c" and agg["count"] == 15
    assert len(agg["h_v"]) == 3 and all(len(h) == 50 for h in agg["h_v"])
    assert abs(agg["h_v"][0][0] / 127 - 1) < 1e-4
    assert abs(agg["h_i"][0][0] / 50 - 1) < 1e-4
