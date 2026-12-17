"""Firmware de rede do ESP32-C6 (firmware/rede_esp32c6), compilado e testado no PC.

O ensaio C++ (tests/rede_c6/c6_check.cpp) cobre o enlace SDIO com o P4 (quadros, CRC, ressincronia
depois de lixo ou de quadro cortado), o leitor de JSON e a lógica: tópicos MQTT pelo mesmo
roteador do S3 (lib/iot), retidas guardadas e repetidas a cada conexão, configuração vinda do P4
(recusas, o que reinicia o quê), comandos e o estado mandado ao P4. Precisa de GCC.
"""
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
C6 = "firmware/rede_esp32c6/components"
FLAGS = ["-O1", "-Wall", "-Wextra", "-Werror"]
IDF_HEADERS = ["driver/sdio_slave.h", "esp_crt_bundle.h", "esp_event.h", "esp_heap_caps.h", "esp_log.h",
               "esp_mac.h", "esp_netif.h", "esp_netif_sntp.h", "esp_ota_ops.h", "esp_system.h", "esp_timer.h",
               "esp_wifi.h", "freertos/FreeRTOS.h", "freertos/queue.h", "freertos/task.h", "mqtt_client.h",
               "nvs.h", "nvs_flash.h"]


def test_firmware_de_rede_do_c6(tmp_path):
    if not (shutil.which("gcc") and shutil.which("g++")):
        pytest.skip("GCC não instalado")
    link = tmp_path / "c6_link.o"
    build = subprocess.run(["gcc", "-std=c11", *FLAGS, "-c", f"{C6}/c6_link/c6_link.c", "-o", str(link)],
                           cwd=ROOT, capture_output=True, text=True)
    assert build.returncode == 0, build.stderr
    exe = tmp_path / "c6_check"
    build = subprocess.run(["g++", "-std=c++17", *FLAGS, f"-I{C6}/c6_link", f"-I{C6}/c6_core",
                            "-Ifirmware/analyzer_esp32s3/lib/iot", "tests/rede_c6/c6_check.cpp",
                            f"{C6}/c6_core/c6_app.cpp", f"{C6}/c6_core/json_flat.cpp",
                            "firmware/analyzer_esp32s3/lib/iot/mqtt_route.cpp", str(link), "-o", str(exe)],
                           cwd=ROOT, capture_output=True, text=True)
    assert build.returncode == 0, build.stderr
    run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=120)
    assert run.returncode == 0, run.stdout + run.stderr
    assert "C6: OK" in run.stdout


def test_main_do_c6_compila_contra_o_esp_idf_falso(tmp_path):
    """Sem o SDK, confere ao menos a sintaxe do main.cpp e o uso da lógica e do enlace."""
    if not shutil.which("g++"):
        pytest.skip("GCC não instalado")
    stub = ROOT / "tests/rede_c6/idf_stub/esp_idf_stub.h"
    for h in IDF_HEADERS:
        f = tmp_path / h
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(f'#include "{stub.as_posix()}"\n', encoding="utf-8")
    build = subprocess.run(["g++", "-std=c++17", "-fsyntax-only", "-Wall", "-Wextra", "-Werror", f"-I{tmp_path}",
                            f"-I{C6}/c6_core", f"-I{C6}/c6_link", "-Ifirmware/analyzer_esp32s3/lib/iot",
                            "firmware/rede_esp32c6/main/main.cpp"], cwd=ROOT, capture_output=True, text=True)
    assert build.returncode == 0, build.stderr
