"""Firmware do PRISMA ANALYZER (firmware/analyzer_esp32s3), compilado no PC com g++.

O executável simula os dois ADS131M04 (quadros SPI de 16 bits com CRC), passa as
amostras pelo driver (lib/ads131m) e pelo núcleo (lib/analyzer_core) e escreve os
bytes que o ESP32-S3 mandaria ao app. Aqui eles passam pelo StreamDecoder do app:
resumos, rajadas, respostas de comando e linhas de estado têm de sair certos.
"""
from pathlib import Path
import math
import shutil
import subprocess

import pytest

from prisma.core.protocol import (CommandReply, HardwareStatus, MeterSummary, SampleBlock, StreamDecoder,
                                  parse_board_info)

ROOT = Path(__file__).resolve().parents[1]
FW = ROOT / "firmware/analyzer_esp32s3"
V_PEAK, I_PEAK, PHI = 10000, 4000, 0.5  # mesmas amplitudes de tests/analyzer/analyzer_check.cpp


@pytest.fixture(scope="module")
def check(tmp_path_factory):
    if not shutil.which("g++"):
        pytest.skip("G++ não instalado")
    executable = tmp_path_factory.mktemp("analyzer") / "analyzer_check"
    build = subprocess.run(["g++", "-std=c++11", "-O1", "-Wall", "-Wextra", "-Werror",
                            f"-I{FW / 'lib/ads131m'}", f"-I{FW / 'lib/analyzer_core'}", "-Ifirmware/include",
                            "tests/analyzer/analyzer_check.cpp", str(FW / "lib/ads131m/ads131m.cpp"),
                            str(FW / "lib/analyzer_core/analyzer_core.cpp"), "-o", str(executable)],
                           cwd=ROOT, capture_output=True, text=True)
    assert build.returncode == 0, build.stderr

    def run(*args) -> bytes:
        result = subprocess.run([str(executable), *map(str, args)], capture_output=True, timeout=60)
        assert result.returncode == 0, result.stderr.decode("utf-8", "replace")
        return result.stdout
    return run


def decode(data: bytes) -> list:
    messages = StreamDecoder().feed(data)
    errors = [m for m in messages if isinstance(m, Exception)]
    assert not errors, errors
    return messages


def of(messages, kind) -> list:
    return [m for m in messages if isinstance(m, kind)]


def test_driver_comandos_registradores_e_crc(check):
    assert check("unit").decode().strip() == "ok unit"


def test_resumos_dao_rms_potencia_e_frequencia(check):
    summaries = of(decode(check("stream", 4.2)), MeterSummary)
    assert len(summaries) >= 3
    assert [s.seq for s in summaries] == list(range(summaries[0].seq, summaries[0].seq + len(summaries)))
    for s in summaries:
        assert s.fs_hz == 8000.0
        assert s.channels == ("va", "vb", "vc", "ia", "ib", "ic")
        assert s.synced and not s.overrun and s.timeout_mask == 0
        assert s.frequency_hz == pytest.approx(60.0, abs=1e-3)
        assert 0.95 <= s.duration_s <= 1.1
        for phase in range(3):
            assert s.ac_rms(phase) == pytest.approx(V_PEAK / math.sqrt(2), rel=1e-3)
            assert s.ac_rms(phase + 3) == pytest.approx(I_PEAK / math.sqrt(2), rel=1e-3)
            assert s.active(phase) == pytest.approx(V_PEAK * I_PEAK / 2 * math.cos(PHI), rel=2e-3)
            assert s.mean(phase) == pytest.approx(32768, abs=2)  # binário deslocado


def test_rajadas_de_6_canais_e_comando_rajada_zero(check):
    messages = decode(check("stream", 4.2))
    bursts = of(messages, SampleBlock)
    # Uma rajada depois de cada janela até o comando RAJADA 0 (em 2,5 s).
    assert [b.seq for b in bursts] == [0, 1]
    for block in bursts:
        assert block.fs_hz == 8000.0 and len(block.samples) == 4096 and block.timeout_mask == 0
        va = [s.va - 32768 for s in block.samples]
        ic = [s.ic - 32768 for s in block.samples]
        assert math.sqrt(sum(x * x for x in va) / len(va)) == pytest.approx(V_PEAK / math.sqrt(2), rel=5e-3)
        assert math.sqrt(sum(x * x for x in ic) / len(ic)) == pytest.approx(I_PEAK / math.sqrt(2), rel=5e-3)
        # A rajada começa logo depois do cruzamento ascendente de A que fecha a janela.
        assert abs(va[0]) < 0.1 * V_PEAK and va[3] > va[0]


def test_info_e_resposta_ao_comando_rajada(check):
    replies = of(decode(check("stream", 3.0)), CommandReply)
    assert [(r.command_id, r.code, r.ok) for r in replies] == [(7, 0x01, True), (8, 0x02, True)]
    info = parse_board_info(replies[0])
    assert (info.channels, info.fs_hz, info.burst_samples, info.burst_every) == (6, 8000.0, 4096, 1)
    assert info.adc_cal == 0xFF and info.windows >= 1
    assert replies[1].data == b"\x00"


def test_linha_de_estado_com_canais_extras(check):
    statuses = of(decode(check("stream", 3.2)), HardwareStatus)
    assert len(statuses) == 3
    last = statuses[-1].adc
    assert last["vpe_rms_counts"] == pytest.approx(300 / math.sqrt(2), rel=5e-3)
    assert last["in_rms_counts"] == pytest.approx(1000 / math.sqrt(2), rel=5e-3)
    assert last["windows_dropped"] == 0 and last["bursts_skipped"] == 0


def test_crc_errado_marca_a_janela(check):
    summaries = of(decode(check("stream", 2.2, "corromper")), MeterSummary)
    assert summaries[0].timeout_mask == 0x02  # bit 1: ADC de tensão
    assert all(s.timeout_mask == 0 for s in summaries[1:])
