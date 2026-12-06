"""Critérios automáticos da bancada da rev B (prisma.core.analyzer_bench e o script)."""
import json
from pathlib import Path
import subprocess
import sys

from prisma.core.analyzer_bench import FAIL, NO_DATA, OK, BenchSession, report

ROOT = Path(__file__).resolve().parents[1]
INFO = {"type": "pq_info", "firmware": "0.10.0", "protocol": 1, "fs": 16000, "f_nominal": 60, "udin": 127,
        "wiring": "4w", "pga_v": 1, "pga_i": 1}


def status(t, **over):
    adc = {"adc_id_i": 0x2820, "adc_id_v": 0x2820, "spi_hz_i": 16e6, "spi_hz_v": 8e6, "crc_err_i": 0,
           "crc_err_v": 0, "v_not_ready": 0, "overrange": 0, "drdy_missed": 0, "drdy_timeouts": 0, "gain_err": 0,
           "acq_max_us": 33, "ring": 8192, "ring_high": 40, "ring_overflow": 0, "proc_max_us": 9000,
           "windows": int(t * 5), "flagged_windows": 0, "synced": 0, "psram": 1, "out_drop_lines": 0,
           "usb_drop_bytes": 0, "tcp_drop_bytes": 0, "heap_free": 150000}
    adc.update(over)
    return {"type": "status", "source": "PRISMA-ANALYZER", "message": "ADC OK", "uptime_s": int(t), "fs": 16000,
            "adc": adc}


def selftest(at, **over):
    line = {"type": "pq_selftest", "blocks": int(at * 10), "bad": 0, "t": [26.4, 25.1],
            "ref": [0.8331, 0.8335], "g": [None, None], "offset_uv": [21.0, -4.0, 3.0, 1.0],
            "noise_uv": [3.2, 3.1, 4.0, 3.5]}
    line.update(over)
    return line


def sensor(port, state="empty", **extra):
    return {"type": "pq_sensor", "port": port, "ch": 4 + port, "state": state, **extra}


def good_session(ambient=24.0, **status_over):
    s = BenchSession(ambient_c=ambient)
    s.feed_line(0.1, json.dumps(INFO))
    for k in range(4):
        s.feed_line(5.0 * k + 1, json.dumps(status(5.0 * k + 1, **status_over)))
        s.feed_line(5.0 * k + 1.1, json.dumps(selftest(5.0 * k + 1.1)))
    for port in range(4):
        s.feed_line(2.0, json.dumps(sensor(port)))
    return s


def results(session):
    return {(c.step, c.name): c for c in session.evaluate()}


def test_placa_boa_e_aprovada():
    checks = good_session().evaluate()
    assert all(c.result == OK for c in checks), report(checks)
    assert report(checks).endswith("APROVADA · %d ok, 0 falha(s), 0 sem dados." % len(checks))


def test_contador_subindo_e_leitura_lenta_reprovam():
    s = good_session()
    s.feed_line(30, json.dumps(status(30, crc_err_v=3, acq_max_us=55)))
    r = results(s)
    assert r[("2 aquisição", "CRC do ADC de tensão")].result == FAIL
    assert "+3 em 29 s" in r[("2 aquisição", "CRC do ADC de tensão")].detail
    assert r[("2 aquisição", "tempo de leitura dos dois SPI")].result == FAIL      # 55 µs > 50 µs
    assert "REPROVADA" in report(s.evaluate())


def test_adc_errado_firmware_antigo():
    s = BenchSession()
    s.feed_line(0, json.dumps({**INFO, "firmware": "0.9.0"}))
    s.feed_line(1, json.dumps(status(1, adc_id_i=0x2410)))
    r = results(s)
    assert r[("1 partida", "firmware da rev B")].result == FAIL
    assert r[("1 partida", "ID do ADC de corrente")].result == FAIL
    assert r[("1 partida", "ID do ADC de tensão")].result == OK


def test_autoteste_fora_dos_limites():
    s = good_session()
    s.feed_line(40, json.dumps(selftest(40, ref=[None, 0.8335], t=[None, 45.0],
                                        noise_uv=[3.0, 40.0, 4.0, 3.5], bad=7)))
    r = results(s)
    assert r[("3 autoteste", "referência do lado da tensão")].result == FAIL
    assert r[("3 autoteste", "referência do lado da corrente")].result == OK
    assert r[("3 autoteste", "NTC do lado da tensão")].result == FAIL
    assert r[("3 autoteste", "NTC do lado da corrente")].result == FAIL           # 45 °C com ambiente de 24
    assert r[("3 autoteste", "canal em curto V7")].result == FAIL
    assert r[("3 autoteste", "amostras descartadas")].result == FAIL
    assert ("3 autoteste", "referências concordam") not in r                     # sem as duas, não compara


def test_referencias_discordando_e_blocos_faltando():
    s = BenchSession()
    s.feed_line(0, json.dumps(INFO))
    s.feed_line(1, json.dumps(selftest(1, ref=[0.8300, 0.8340])))
    s.feed_line(11, json.dumps(selftest(6, ref=[0.8300, 0.8340])))             # 50 blocos em 10 s: 5/s
    r = results(s)
    assert r[("3 autoteste", "referências concordam")].result == FAIL
    assert r[("3 autoteste", "blocos de diagnóstico")].result == FAIL


def test_sem_linhas_sai_sem_dados():
    s = BenchSession()
    s.feed_line(0, "lixo")
    checks = s.evaluate()
    assert s.bad_lines == 1
    assert {c.result for c in checks} == {NO_DATA}
    assert "INCOMPLETA" in report(checks)


def test_sensores():
    s = good_session()
    s.feed_line(3, json.dumps(sensor(1, "invalid", rom="F20000000010032D", why="sem registro PRISMA")))
    s.feed_line(3, json.dumps(sensor(2, "bus_error", why="DS2484 nao responde")))
    r = results(s)
    assert r[("4 sensores", "conector I2")].result == OK and "sem registro válido" in r[("4 sensores",
                                                                                         "conector I2")].detail
    assert r[("4 sensores", "conector I3")].result == FAIL


def test_script_reve_sessao_gravada(tmp_path):
    lines = [(0.1, INFO)] + [(5.0 * k + 1, status(5.0 * k + 1)) for k in range(3)] + \
            [(5.0 * k + 1.1, selftest(5.0 * k + 1.1)) for k in range(3)] + [(2, sensor(p)) for p in range(4)]
    log = tmp_path / "sessao.log"
    log.write_text("".join(f"{t:.3f}\t{json.dumps(x)}\n" for t, x in lines), encoding="utf-8")
    run = subprocess.run([sys.executable, "scripts/bancada_analyzer.py", "--sessao", str(log), "--ambiente", "24"],
                         cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert run.returncode == 0, run.stdout + run.stderr
    assert "APROVADA" in run.stdout
    log.write_text(log.read_text(encoding="utf-8").replace('"ADC OK"', '"ADC NAO RESPONDE"'), encoding="utf-8")
    run = subprocess.run([sys.executable, "scripts/bancada_analyzer.py", "--sessao", str(log)],
                         cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert run.returncode == 1 and "[FALHA] 1 partida · ADCs respondendo" in run.stdout
