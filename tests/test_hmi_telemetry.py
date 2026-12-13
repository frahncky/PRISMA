"""Decodificador da HMI ESP32-P4 (firmware/hmi_esp32p4/main/telemetry.c), compilado no PC.

O ensaio C (tests/hmi_telemetry_check.c) cobre fragmentação, canais, sequência, forma de
onda, eventos, ACK, o enlace com CRC-32 e o boot do S3. Precisa do cJSON (cJSON.c e cJSON.h)
em .work/hmi_hostcheck/ ou na pasta de PRISMA_CJSON_DIR; sem ele, o teste é pulado.
"""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CJSON = Path(os.environ.get("PRISMA_CJSON_DIR", ROOT / ".work/hmi_hostcheck"))


def test_decodificador_da_hmi(tmp_path):
    if not shutil.which("gcc"):
        pytest.skip("GCC não instalado")
    if not (CJSON / "cJSON.c").is_file():
        pytest.skip(f"cJSON ausente em {CJSON}")
    exe = tmp_path / "hmi_check"
    build = subprocess.run(["gcc", "-std=c11", "-Wall", "-Wextra", "-Werror", f"-I{CJSON}",
                            "-Ifirmware/hmi_esp32p4/main", "tests/hmi_telemetry_check.c",
                            "firmware/hmi_esp32p4/main/telemetry.c", str(CJSON / "cJSON.c"), "-lm", "-o", str(exe)],
                           cwd=ROOT, capture_output=True, text=True)
    assert build.returncode == 0, build.stderr
    run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr
    assert "CRC link, boot, power: OK" in run.stdout

