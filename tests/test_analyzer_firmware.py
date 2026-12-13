"""Cadeia de aquisição do firmware do PRISMA ANALYZER (firmware/analyzer_esp32s3), no PC.

tests/analyzer/acq_check.cpp simula os dois ADS131M04 com quadros SPI de 24 bits e
CRC e passa as amostras pelo mesmo caminho do ESP32-S3: lib/ads131m (quadros),
lib/analyzer_acq (combinação, marcas, fila, volts), lib/pq_core (medição) e
pq_json (as linhas que saem pela USB e pela rede). A exatidão do núcleo em si é
testada em tests/test_pq_core.py.
"""
from pathlib import Path
import base64
import cmath
import json
import math
import struct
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
    assert out["counters"][0] == {"type": "counters", "crc_v": 0, "crc_i": 0, "overrange": 0, "gain_err": 0}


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


def test_identificacao_pq_info(check):
    info = lines(check("chain", "sec=0.1"))["pq_info"][0]
    assert info["device"] == "PRISMA-ANALYZER" and info["protocol"] == 1
    assert info["fs"] == FS and info["f_nominal"] == 60 and info["wiring"] == "4w"
    assert info["channels"] == ["V1", "V2", "V3", "VPE", "I1", "I2", "I3", "IN"]
    assert info["serial"] == "A1B2C3D4E5F6"


def test_janela_traz_duracao_e_fasores_fundamentais(check):
    w = lines(check("chain", "sec=1"))["pq_window"][-1]
    assert w["cycles"] == 12 and abs(w["dur"] - 0.2) < 1e-4
    v = [complex(*x) for x in w["fund"]]
    assert abs(abs(v[0]) - 127) < 0.01
    assert abs(math.degrees(cmath.phase(v[1] / v[0])) + 120) < 0.01     # V2 atrasada 120°
    i = complex(*w["fund"][4])
    assert abs(math.degrees(cmath.phase(i / v[0])) + 30) < 0.01          # I1 atrasada 30°


def test_forma_de_onda_sob_demanda(check):
    out = lines(check("chain", "sec=1", "wave=2"))
    waves = out["pq_wave"]
    assert waves and all(w["seq"] % 2 == 0 for w in waves)
    w = waves[-1]
    assert w["n"] <= 400 and w["fs"] == FS / 2
    assert abs(w["n"] / w["fs"] - 2 / 60) < 2 / w["fs"]  # 2 ciclos
    raw = base64.b64decode(w["data"])
    assert len(raw) == w["n"] * 8 * 2
    values = struct.unpack(f"<{w['n'] * 8}h", raw)
    v1 = [values[k * 8] * w["scale"][0] for k in range(w["n"])]
    i1 = [values[k * 8 + 4] * w["scale"][4] for k in range(w["n"])]
    assert abs(max(v1) / (127 * math.sqrt(2)) - 1) < 2e-3
    assert abs(max(i1) / (50 * math.sqrt(2)) - 1) < 2e-3
    assert "pq_wave" not in lines(check("chain", "sec=1"))  # sem pedido, não sai


def test_comandos_do_host(check):
    out = check("cmd", '{"cmd":"info"}', '{"cmd": "wave", "every": 3}', '{"cmd":"wave","every":0}',
                '{"cmd":"wave"}', '{"cmd":"apagar"}', 'lixo', '{"cmd":"wave","every":-1}').split()
    rows = [tuple(map(int, out[k:k + 3])) for k in range(0, len(out), 3)]
    assert rows == [(1, 1, 0), (1, 2, 3), (1, 2, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0)]


def test_app_decodifica_a_saida_do_firmware(check):
    from prisma.core.analyzer import (AnalyzerAggregate, AnalyzerInfo, AnalyzerWave, AnalyzerWindow,
                                      analyzer_measurement)
    from prisma.core.protocol import StreamDecoder

    text = check("chain", "sec=6.2", "wave=5")
    lines_fw = [x for x in text.splitlines() if x.strip() and '"counters"' not in x]  # só o que o firmware manda
    raw = "\n".join(lines_fw).encode() + b"\n"
    messages = StreamDecoder().feed(raw)
    errors = [m for m in messages if isinstance(m, Exception)]
    assert not errors, errors[:3]
    info = next(m for m in messages if isinstance(m, AnalyzerInfo))
    assert info.fs == FS and info.wiring == "4w" and info.serial == "A1B2C3D4E5F6"
    windows = [m for m in messages if isinstance(m, AnalyzerWindow)]
    waves = [m for m in messages if isinstance(m, AnalyzerWave)]
    agg = [m for m in messages if isinstance(m, AnalyzerAggregate)][1]
    assert waves and waves[-1].values.shape[1] == 8
    harmonics = agg.harmonic_percent(0)
    assert len(harmonics) == 50 and abs(harmonics[0] - 100) < 1e-9 and max(harmonics[1:]) < 0.01

    m = analyzer_measurement(windows[-1], harmonics)
    assert abs(m.rms["A"] / 127 - 1) < 1e-5 and abs(m.current_rms["C"] / 50 - 1) < 1e-5
    assert abs(abs(m.phasors["A"]) / (127 * math.sqrt(2)) - 1) < 1e-5            # fasor em valor de pico
    assert abs(math.degrees(cmath.phase(m.current_phasors["A"] / m.phasors["A"])) + 30) < 0.01
    assert abs(m.power["B"].power_factor - math.cos(math.radians(30))) < 1e-5
    assert m.power["A"].reactive_fundamental_var > 0                               # indutivo


def test_app_aceita_a_linha_de_estado_do_firmware():
    from prisma.core.protocol import HardwareStatus, parse_message

    line = ('{"type":"status","source":"PRISMA-ANALYZER","message":"ADC OK","uptime_s":12,"fs":16000,'
            '"adc":{"adc_id_i":9220,"adc_id_v":9220,"spi_hz_i":16000000,"spi_hz_v":8000000,"crc_err_i":0,'
            '"crc_err_v":0,"v_not_ready":0,"overrange":0,"drdy_missed":0,"drdy_timeouts":0,"acq_max_us":41,'
            '"ring":8192,"ring_high":310,"ring_overflow":0,"proc_max_us":21000,"windows":60,"flagged_windows":1,'
            '"synced":1,"psram":1,"out_drop_lines":0,"usb_drop_bytes":0,"tcp_drop_bytes":0,"heap_free":180000}}')
    status = parse_message(line)
    assert isinstance(status, HardwareStatus) and status.message == "ADC OK"
    assert status.adc["proc_max_us"] == 21000 and status.adc["synced"] == 1


def test_comandos_do_app_sao_os_que_o_firmware_entende(check):
    from prisma.core.analyzer import command

    out = check("cmd", command("info").decode().strip(), command("wave", every=2).decode().strip()).split()
    assert out == ["1", "1", "0", "1", "2", "2"]


def test_calibracao_por_comando_com_limites(check):
    out = check("cal",
                '{"cmd":"set","ch":4,"scale":149.25,"delay_us":12.5}',
                '{"cmd":"save","id":"CERT-2026-001"}',
                '{"cmd":"set","ch":1,"scale":-3}',
                '{"cmd":"set","scale":2}',
                '{"cmd":"set","ch":9,"scale":2}',
                '{"cmd":"set","f_nominal":50,"udin":220,"wiring":"3w"}',
                '{"cmd":"set","wiring":"5w"}',
                '{"cmd":"save","id":"aspas\\"no meio"}',
                '{"cmd":"defaults"}',
                '{"cmd":"config"}')
    items = [json.loads(x) for x in out.splitlines() if x.strip()]
    acks = [x for x in items if x["type"] == "pq_ack"]
    configs = [x for x in items if x["type"] == "pq_config"]
    assert [(a["cmd"], a["ok"]) for a in acks] == [
        ("set", 1), ("save", 1), ("set", 0), ("set", 0), ("", 0), ("set", 1), ("", 0), ("", 0), ("defaults", 1)]
    assert "scale" in acks[2]["error"]            # escala negativa recusada
    assert acks[3]["error"] == "falta ch"
    first, saved = configs[0], configs[1]
    assert first["scale"][4] == pytest.approx(149.25) and first["delay_us"][4] == 12.5 and first["saved"] == 0
    assert saved["saved"] == 1 and saved["cal_id"] == "CERT-2026-001" and saved["cal_utc"] == 1733300000000
    assert configs[2]["scale"][1] == pytest.approx(943.857)  # o set recusado não mudou nada
    changed = configs[4]  # comandos malformados não geram pq_config
    assert (changed["f_nominal"], changed["udin"], changed["wiring"], changed["saved"]) == (50, 220, "3w", 0)
    assert configs[-1]["scale"][4] == pytest.approx(148.148) and configs[-1]["wiring"] == "4w"


def test_hora_utc_nas_mensagens(check):
    epoch = 1_733_300_000_000
    out = lines(check("chain", "sec=1.2", f"epoch={epoch}"))
    for w in out["pq_window"]:
        assert w["utc"] == pytest.approx(epoch + w["start"] * 1000 / FS, abs=1)
    assert "utc" not in lines(check("chain", "sec=0.5"))["pq_window"][0]  # sem relógio, sem utc


def test_pq_info_informa_relogio_e_calibracao(check):
    info = lines(check("chain", "sec=0.1"))["pq_info"][0]
    assert info["clock"] == "none" and info["calibrated"] == 0 and info["cal_id"] == ""


def test_troca_de_faixa_sem_parar_a_leitura(check):
    # 5 A medidos no ganho 1; em 0,7 s a faixa passa ao ganho 8 (WREG no quadro de leitura).
    out = lines(check("chain", "sec=1.6", "irms=5", "switch_at=0.7", "switch_pga=8"))
    windows = [w for w in out["pq_window"] if w["seq"] >= 1]
    switch = 0.7 * FS
    for a, b in zip(windows, windows[1:]):
        assert b["start"] == a["start"] + a["n"]                     # janelas contíguas
    for w in windows:
        hit = w["start"] <= switch + 1 and switch < w["start"] + w["n"]
        assert bool(w["flags"] & 0x04) == hit, w["seq"]                # só a janela da troca sai marcada
        if not w["flags"] and w["seq"] >= 3:                           # depois da partida
            assert abs(w["i"][0] / 5 - 1) < 1e-5                       # antes e depois: mesma corrente
    assert out["counters"][0]["gain_err"] == 0


def test_troca_de_faixa_sem_confirmacao_do_adc(check):
    out = lines(check("chain", "sec=1.2", "irms=5", "switch_at=0.5", "switch_pga=8", "bad_ack=1"))
    assert out["counters"][0]["gain_err"] == 1


def test_faixa_por_canal_e_ganho_da_calibracao(check):
    out = check("cal",
                '{"cmd":"set","ch":4,"pga":8}',
                '{"cmd":"set","ch":5,"pga":3}',
                '{"cmd":"set","ch":4,"scale":150.1}')
    configs = [json.loads(x) for x in out.splitlines() if '"pq_config"' in x]
    first, last = configs[0], configs[-1]
    assert first["pga"][4] == 8 and first["cal_pga"][4] == 1           # escala medida no ganho 1
    assert first["range"][4] == pytest.approx(1.2 / 8 / math.sqrt(2) * 148.148, rel=1e-5)
    assert first["range"][0] == pytest.approx(1.2 / math.sqrt(2) * 943.857, rel=1e-5)
    assert configs[1]["pga"][5] == 1                                    # ganho 3 não existe
    assert last["cal_pga"][4] == 8                                      # escala nova vale no ganho 8
    assert '"error":"pga deve ser 1, 2, 4 ... 128"' in out


def test_sensor_rogowski_por_canal_e_tipo_da_calibracao(check):
    out = check("cal",
                '{"cmd":"set","ch":5,"rogowski":1}',
                '{"cmd":"set","ch":1,"rogowski":1}',
                '{"cmd":"set","ch":5,"rogowski":2}',
                '{"cmd":"set","ch":5,"scale":3125}',
                '{"cmd":"set","ch":5,"rogowski":0}')
    acks = [json.loads(x) for x in out.splitlines() if '"pq_ack"' in x]
    configs = [json.loads(x) for x in out.splitlines() if '"pq_config"' in x]
    assert [a["ok"] for a in acks] == [1, 0, 0, 1, 1]         # rogowski=2 é malformado (ack sem cmd)
    assert acks[1]["error"] == "rogowski so nas correntes (ch 4..7)"
    assert configs[0]["rogowski"] == [0, 0, 0, 0, 0, 1, 0, 0] and configs[0]["cal_rogowski"][5] == 0
    assert configs[2]["cal_rogowski"] == [0, 0, 0, 0, 0, 1, 0, 0]   # escala nova medida com a bobina
    assert configs[3]["rogowski"][5] == 0 and configs[3]["cal_rogowski"][5] == 1  # trocou sem recalibrar


def test_app_le_o_sensor_rogowski(check):
    from prisma.core.analyzer import AnalyzerConfig, parse_analyzer

    out = check("cal", '{"cmd":"set","ch":4,"rogowski":1}')
    line = next(x for x in out.splitlines() if '"pq_config"' in x)
    config = parse_analyzer(json.loads(line))
    assert isinstance(config, AnalyzerConfig)
    assert config.rogowski == (False, False, False, False, True, False, False, False)
    assert config.sensor_mismatch() == [4]


def _rogowski_record():
    from prisma.core.sensor_record import Point, SensorRecord, SensorType
    return SensorRecord(SensorType.ROGOWSKI, pga=16, f_ref=50, ratio=85e-6 / 50, delay_us=-3.5, i_nom=1000,
                        i_max=3000, class_pct=1, model="RFX-3000", cal_utc=1733300000, cert="CERT-S-01",
                        points=(Point(5, 0.004, 1.2), Point(20, 0.001, 0.4), Point(100, -0.0005, 0.0)))


def test_registro_do_sensor_gravado_pelo_app_e_lido_pelo_firmware(check):
    record = _rogowski_record()
    raw = record.encode()
    out = json.loads(check("sensor", raw.hex(), 50, 1, 60))       # 60 A = 6 % de In
    assert out["type"] == 3 and out["pga"] == 16 and out["f_ref"] == 50
    assert out["model"] == "RFX-3000" and out["cert"] == "CERT-S-01" and out["cal_utc"] == 1733300000
    assert out["ratio"] == pytest.approx(record.ratio, rel=1e-6) and out["class"] == pytest.approx(1)
    assert [p[0] for p in out["points"]] == [5, 20, 100]
    assert out["points"][0][1] == pytest.approx(0.004) and out["points"][0][2] == pytest.approx(1.2)
    # 85 µV/A a 50 Hz -> 11 765 A/V na nominal; o núcleo integra o canal
    assert out["scale"] == pytest.approx(1 / 85e-6, rel=1e-6) == pytest.approx(record.channel_scale(50), rel=1e-6)
    assert out["rogowski"] == 1 and out["ch_pga"] == 16 and out["ch_delay"] == pytest.approx(-3.5)
    err = 0.004 + (6 - 5) / (20 - 5) * (0.001 - 0.004)              # interpolado entre 5 % e 20 %
    assert out["corr"] == pytest.approx(1 / (1 + err), rel=1e-6)
    assert bytes.fromhex(out["raw"]) == raw                         # o firmware grava o mesmo registro
    from prisma.core.sensor_record import SensorRecord
    assert SensorRecord.decode(raw) == SensorRecord.decode(bytes.fromhex(out["raw"]))


def test_registro_do_sensor_corrompido_ou_invalido(check):
    from dataclasses import replace
    from prisma.core.sensor_record import SensorRecord
    raw = bytearray(_rogowski_record().encode())
    raw[10] ^= 1
    assert json.loads(check("sensor", raw.hex()))["error"] == "CRC nao confere"
    assert json.loads(check("sensor", "00" * 128))["error"] == "sem registro PRISMA"
    with pytest.raises(ValueError, match="pga"):
        replace(_rogowski_record(), pga=3).encode()
    with pytest.raises(ValueError, match="CRC"):
        SensorRecord.decode(bytes(raw))
    tc = json.loads(check("sensor", replace(_rogowski_record(), type=1, ratio=300.3, pga=1).encode().hex(), 60, 2))
    assert tc["rogowski"] == 0 and tc["scale"] == pytest.approx(600.6, rel=1e-6)   # rev A: atenuador ÷2


def test_driver_le_e_grava_o_sensor_pelo_1wire(check):
    # DS2484 + PCA9536 + TMUX1108 + DS28E07 simulados: o registro gravado pelo app
    # é gravado na EEPROM pelo driver e lido de volta pela varredura.
    out = check("link", _rogowski_record().encode().hex()).splitlines()
    assert out[-1].strip() == "ok link"
    ports = [json.loads(x) for x in out[:-1] if x.strip()]
    assert [p["state"] for p in ports] == ["identified", "empty", "short", "identified"]
    assert [p["ch"] for p in ports] == [4, 5, 6, 7]
    a, d = ports[0], ports[3]
    assert len(a["rom"]) == 16 and a["rom"].endswith("2D")  # família do DS28E07 no byte baixo
    assert a["rom"] != d["rom"]
    assert d["sensor"] == "rogowski" and d["model"] == "RFX-3000" and d["cert"] == "CERT-S-01"
    assert d["pga"] == 16 and d["points"] == 3 and d["i_nom"] == 1000 and d["class"] == 1
    assert d["ratio"] == pytest.approx(85e-6 / 50, rel=1e-6)
    from prisma.core.protocol import parse_message
    from prisma.core.analyzer import AnalyzerSensor
    seen = [parse_message(x) for x in out[:-1] if x.strip()]
    assert all(isinstance(x, AnalyzerSensor) for x in seen)
    assert [x.identified for x in seen] == [True, False, False, True]
    assert seen[3].sensor == "rogowski" and seen[3].model == "RFX-3000" and seen[3].pga == 16 and seen[3].channel == 7
    assert seen[2].state == "short" and seen[2].rom == ""


def test_comando_sensors(check):
    from_fw = check("cmd", '{"cmd":"sensors"}', '{"cmd":"sensor"}').split()
    assert from_fw[:2] == ["1", "8"] and from_fw[3:5] == ["0", "0"]  # Cmd::Sensors; nome errado recusado


def test_calibracao_v3_sensor_identificado_temperatura_e_conversao_da_v2(check):
    out = check("calv3", _rogowski_record().encode().hex()).splitlines()
    assert out[-1].startswith("ok calv3")
    assert int(out[-1].split()[-1]) < 1536                     # cabe no buffer do main.cpp
    config = json.loads(out[0])
    assert config["from_sensor"] == [0, 0, 0, 0, 0, 1, 0, 0]
    assert config["sensor_missing"] == [0, 0, 0, 0, 0, 1, 0, 0]  # I2 pelo sensor, sem o sensor
    assert config["sensor_changed"] == [0, 0, 0, 0, 1, 0, 0, 0]  # I1 calibrada com outro sensor
    assert config["cal_rom"][0] == "770000000000302D" and config["cal_rom"][2] == ""
    assert config["div_tc"] == -35 and config["t_cal"] == [25, None]
    assert config["scale"][5] == pytest.approx(1.009) and config["range"][5] == 0  # sem sensor, sem medida
    assert config["lin_points"] == [0] * 8                     # sem sensor, sem correção por corrente
    assert config["sensor_overrange"] == [0] * 8

    from prisma.core.analyzer import parse_analyzer
    parsed = parse_analyzer(config)
    assert parsed.from_sensor[5] and parsed.sensor_missing() == [5] and parsed.sensor_changed() == [4]
    assert parsed.sensor_overrange() == []
    assert parse_analyzer({**config, "sensor_overrange": [0, 0, 0, 0, 0, 1, 0, 0]}).sensor_overrange() == [5]
    assert parsed.cal_rom[0] == "770000000000302D" and parsed.t_cal == (25.0, None)
    assert parsed.lin_points == (0,) * 8
    with pytest.raises(ValueError):
        parse_analyzer({**config, "lin_points": [9] + [0] * 7})


def test_gravacao_do_sensor_pelos_comandos_do_app(check):
    """O app monta sensor_data + sensor_write; o firmware monta, confere a ROM e grava."""
    from prisma.core.analyzer import sensor_write_commands
    raw = _rogowski_record().encode()
    rom = check("upload").split()[1]
    lines = [x.decode().strip() for x in sensor_write_commands(2, rom, raw)]
    assert len(lines) == 5 and all(len(x) <= 127 for x in lines)
    out = check("upload", *lines).splitlines()
    assert out[0] == "write 2 ok" and bytes.fromhex(out[1]) == raw
    other = [x.decode().strip() for x in sensor_write_commands(2, "F20000000010032D", raw)]
    assert check("upload", *other).splitlines()[0] == "write 2 outro sensor no conector"
    assert check("upload", *lines[1:]).splitlines()[0] == "write 2 registro incompleto (sensor_data)"
    with pytest.raises(ValueError):
        sensor_write_commands(4, rom, raw)
    with pytest.raises(ValueError):
        sensor_write_commands(0, "00", raw)
    with pytest.raises(ValueError, match="CRC"):
        sensor_write_commands(0, rom, raw[:-1] + bytes([raw[-1] ^ 1]))


def test_quadro_de_10_palavras_e_autoteste_da_rev_b(check):
    """ADS131M08: canais 4–7 de cada ADC (referência, NTC, curtos) viram o pq_selftest."""
    out = check("selftest", 35, 25, 2.5 / 3, 2.5 / 3, 3).splitlines()
    assert out[-1] == "ok selftest"
    st = json.loads(out[0])
    assert st["type"] == "pq_selftest" and st["blocks"] == 30 and st["bad"] == 1
    assert st["t"][0] == pytest.approx(35, abs=0.05) and st["t"][1] == pytest.approx(25, abs=0.05)
    assert st["ref"] == [pytest.approx(2.5 / 3, rel=2e-6)] * 2
    assert st["g"][0] == pytest.approx(0.8335 / (2.5 / 3), rel=1e-5) and st["g"][1] is None   # sem r_cal
    assert st["offset_uv"][0] == pytest.approx(20, abs=0.5) and st["offset_uv"][1] == pytest.approx(-5, abs=0.5)
    assert st["noise_uv"][0] == pytest.approx(3, rel=0.1) and st["noise_uv"][2] == pytest.approx(6, rel=0.1)
    # Referência ausente (canal 4 em 0): sem referência não há temperatura nem g.
    st = json.loads(check("selftest", 35, 25, 0, 2.5 / 3, 3).splitlines()[0])
    assert st["ref"][0] is None and st["t"][0] is None and st["g"][0] is None and st["t"][1] is not None

    from prisma.core.analyzer import parse_analyzer
    parsed = parse_analyzer(st)
    assert parsed.temp[0] is None and parsed.temp[1] == pytest.approx(25, abs=0.05)


def test_autoteste_do_firmware_passa_nos_criterios_da_bancada(check):
    """A linha pq_selftest do firmware (sinais nominais da rev B) é aprovada pela bancada."""
    from prisma.core.analyzer_bench import OK, BenchSession
    line = json.loads(check("selftest", 26, 25, 2.5 / 3, 2.5 / 3, 3).splitlines()[0])
    session = BenchSession(ambient_c=24)
    session.feed_line(0.0, json.dumps(line))
    session.feed_line(3.0, json.dumps({**line, "blocks": line["blocks"] + 30}))
    checks = [c for c in session.evaluate() if c.step == "3 autoteste"]
    assert checks and all(c.result == OK for c in checks), [c.line() for c in checks]


def test_rtc_ds3231_grava_na_virada_e_le_com_erro_de_1_ms(check):
    """RTC (DS3231 da placa principal): datas, OSF (bateria), gravação na virada e TickCatcher."""
    assert check("rtc").strip() == "ok rtc"


def test_botao_liga_desliga_e_modo_de_transporte(check):
    """Rev F: botão no IO48 (o toque que ligou não conta; curto e longo), pq_power lido pelo app
    e os comandos power e hmi que o app manda."""
    from prisma.core.analyzer import AnalyzerPower, battery_from_status, command, parse_analyzer

    out = [line for line in check("button").splitlines() if line.strip()]
    assert out[-1] == "ok button"
    off, refused, hmi = (parse_analyzer(json.loads(line)) for line in out[:-1])
    assert off == AnalyzerPower("off", in_s=10) and "10 s" in off.describe()
    assert refused == AnalyzerPower("refused", why="fonte USB ligada")
    assert hmi == AnalyzerPower("hmi", on=0) and "medição continua" in hmi.describe()
    with pytest.raises(ValueError):
        parse_analyzer({"type": "pq_power", "event": "reboot"})
    parsed = check("cmd", command("power", off=1).decode().strip(), command("hmi", on=0).decode().strip()).split()
    assert parsed == ["1", "11", "0", "1", "12", "0"]
    assert battery_from_status({"chg": 1, "bat": 1, "chg_ship": 1}).shutting_down
    assert not battery_from_status({"chg": 1, "bat": 1}).shutting_down


def test_enlace_da_hmi_poe_crc32_em_cada_linha(check):
    """Rev F: cada linha da UART da HMI leva TAB + CRC-32 (o do zlib) do JSON; o pq_info leva boot."""
    import zlib

    out = [line.rstrip("\r") for line in check("hmilink").splitlines() if line.strip()]
    assert out[-1] == "ok hmilink"
    framed = out[:-1]
    assert len(framed) == 2
    for line in framed:
        body, crc = line.rsplit("\t", 1)
        assert json.loads(body) and crc == f"{zlib.crc32(body.encode()):08X}"


def test_carregador_bq25895_configura_renova_e_le_a_bateria(check):
    """Rev F: ICHG, IINLIM pelo CC da USB-C, watchdog do chip, leitura e estimativa da carga."""
    out = check("charger").splitlines()
    assert out[-1] == "ok charger"
    absent, battery, usb, hot, no_battery = (json.loads(line) for line in out[:-1])
    assert absent == {"chg": 0}
    assert battery["chg"] == 1 and battery["bat"] == 1 and battery["bat_in"] == 0 and "bat_ma" not in battery
    assert battery["bat_mv"] == 3704 and battery["bat_pct"] == pytest.approx(51.9) and battery["in_ma"] == 0
    assert "chg_temp" not in battery and battery["chg_restore"] == 0
    assert usb["bat_in"] == 1 and usb["bat_chg"] == 3 and usb["bat_ma"] == 950 and usb["vbus_mv"] == 5000
    assert usb["in_ma"] == 1500 and usb["in_src_ma"] == 3000 and usb["in_dpm"] == 0
    assert hot["bat_ts"] == 4 and hot["bat_fault"] == 0x08 and hot["chg_restore"] == 1 and hot["bat_pct"] > 99.9
    assert no_battery["bat"] == 0 and no_battery["bat_ts"] == 5 and "bat_pct" not in no_battery


def test_app_le_a_bateria_da_linha_de_estado(check):
    from prisma.core.analyzer import battery_from_status

    absent, battery, usb, hot, no_battery = (json.loads(line) for line in check("charger").splitlines()[:-1])
    assert battery_from_status({}) is None
    assert battery_from_status(absent).present is False
    state = battery_from_status(battery)
    assert state.on_battery and state.discharging and state.percent == pytest.approx(51.9)
    assert state.label() == "52 %"
    state = battery_from_status(usb)
    assert not state.on_battery and not state.discharging and state.charging and state.source == "usb"
    assert state.current_a == pytest.approx(0.95) and state.input_limit_a == 1.5 and state.source_limit_a == 3.0
    assert state.label() == "⚡ 53 %"
    state = battery_from_status(hot)
    assert state.faults() == ["sobretensão na bateria"] and state.temperature == "quente"
    state = battery_from_status(no_battery)
    assert state.percent is None and state.temperature == "sem NTC" and state.label() == "sem bateria"
