"""Publicação MQTT do firmware do PRISMA ANALYZER (lib/iot), no PC.

tests/analyzer/mqtt_check.cpp passa as linhas do firmware pelo mesmo roteador do
ESP32-S3 (iot::forEachLine + iot::Router). As linhas vêm do acq_check (as mesmas que
saem pela USB) ou, para o que leva minutos de sinal (agregação de 10 min e de 2 h,
eventos, estado, autoteste), do formato de docs/analyzer/protocolo.md.
"""
from pathlib import Path
import json
import shutil
import subprocess

import pytest

from test_analyzer_firmware import check, lines  # noqa: F401  (fixture do acq_check)

ROOT = Path(__file__).resolve().parents[1]
FW = ROOT / "firmware/analyzer_esp32s3"
PREFIX = "prisma/A1B2C3D4E5F6/"


@pytest.fixture(scope="module")
def mqtt(tmp_path_factory):
    if not shutil.which("g++"):
        pytest.skip("G++ não instalado")
    exe = tmp_path_factory.mktemp("mqtt") / "mqtt_check"
    lib = FW / "lib/iot"
    build = subprocess.run(["g++", "-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror", f"-I{lib}",
                            "tests/analyzer/mqtt_check.cpp", *map(str, sorted(lib.glob("*.cpp"))), "-o", str(exe)],
                           cwd=ROOT, capture_output=True, text=True)
    assert build.returncode == 0, build.stderr

    def run(text: str, *args) -> list[list[str]]:
        result = subprocess.run([str(exe), *map(str, args)], input=text.encode(), capture_output=True, timeout=30)
        assert result.returncode == 0, result.stderr
        return [line.split() for line in result.stdout.decode().splitlines()]
    return run


def proto(**fields) -> str:
    return json.dumps(fields, separators=(",", ":")) + "\r\n"


def test_linhas_reais_do_firmware(check, mqtt):
    text = check("chain", "sec=6.2")
    out = mqtt(text)
    routed = [r for r in out if r[0] != "-"]
    skipped = {r[1] for r in out if r[0] == "-"}
    # pq_info vai retido; janelas e agregações de 3 s ficam fora por padrão
    assert [PREFIX + "info", "1", "1"] == routed[0][:3]
    assert {"pq_window", "pq_agg"} <= skipped
    assert all(r[0] != PREFIX + "window" for r in routed)
    # o payload é a linha sem o CR LF
    info = next(line for line in text.splitlines() if '"pq_info"' in line)
    assert int(routed[0][3]) == len(info.rstrip("\r\n"))


def test_opcoes_publicam_janelas_e_agregacao_de_3_s(check, mqtt):
    out = mqtt(check("chain", "sec=6.2"), "windows=1", "agg3s=1")
    topics = [r[0] for r in out]
    assert topics.count(PREFIX + "window") >= 25            # 5 por segundo
    agg = [r for r in out if r[0] == PREFIX + "agg/150c"]
    assert agg and agg[0][1:3] == ["0", "0"]                # QoS 0, não retido
    assert max(int(r[3]) for r in agg) < 8192               # cabe no buffer do cliente


def test_configuracao_e_sensores_retidos(check, mqtt):
    out = mqtt(check("cal", '{"cmd":"set","ch":0,"scale":900}', '{"cmd":"config"}'))
    assert [r[:3] for r in out if r[0] != "-"] == [[PREFIX + "config", "1", "1"]] * 2
    assert "pq_ack" in {r[1] for r in out if r[0] == "-"}   # a resposta fica com quem pediu
    sensor = proto(type="pq_sensor", port=3, ch=7, state="identified", rom="F20000000010032D")
    assert mqtt(sensor) == [[PREFIX + "sensor/3", "1", "1", str(len(sensor) - 2)]]


def test_agregacoes_longas_e_eventos_com_qos_1(mqtt):
    text = (proto(type="pq_agg", level="10min", start=9600000, utc=1765000000000, flags=0)
            + proto(type="pq_agg", level="2h", start=115200000, flags=16)
            + proto(type="pq_event", kind="dip", channel=0, start=8112, duration_ms=108.4, extreme_pct=49.96)
            + proto(type="pq_freq", start=160000, hz=59.873, cycles=598, flags=0))
    assert [r[:3] for r in mqtt(text)] == [[PREFIX + "agg/10min", "1", "0"], [PREFIX + "agg/2h", "1", "0"],
                                           [PREFIX + "event", "1", "0"], [PREFIX + "freq", "0", "0"]]


def test_estado_e_autoteste_no_maximo_1_por_minuto(mqtt):
    status = proto(type="status", source="PRISMA-ANALYZER", message="ADC OK", adc={"windows": 1})
    selftest = proto(type="pq_selftest", blocks=3000, bad=0)
    # 5 s entre linhas, como no aparelho: de 26 linhas de cada, saem a 1ª, a de 60 s e a de 120 s
    out = mqtt((status + selftest) * 26, "step=2500")
    assert [r[0] for r in out if r[0] != "-"] == [PREFIX + "status", PREFIX + "selftest"] * 3
    assert len(mqtt((status + selftest) * 26, "step=2500", "slow=5000")) == 52
    assert all(r[0] != "-" for r in mqtt((status + selftest) * 26, "step=2500", "slow=5000"))


def test_linhas_invalidas_e_bloco_sem_fim_de_linha(mqtt):
    text = 'texto solto\r\n{"sem":"tipo"}\r\n{"type":"pq_sensor","port":"x"}\r\n{"type":"pq_info"'
    assert mqtt(text) == [["-", "?"], ["-", "?"], ["-", "pq_sensor"]]   # a última, sem LF, não sai


def test_topico_montado_e_buffer_curto(mqtt):
    topic = PREFIX + "agg/10min"
    assert mqtt("", "topic") == [[str(len(topic)), topic], ["0"]]   # não cabe em 16 bytes: 0