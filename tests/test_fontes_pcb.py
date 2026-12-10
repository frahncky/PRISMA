"""Registro das fontes de uma PCB gerada (gerar_pcb.py) e a conferência do fabricar.py."""
import json
import os
import sys

import pytest

FERRAMENTAS = os.path.join(os.path.dirname(__file__), "..", "hardware", "PRISMA ANALYZER", "ferramentas")
sys.path.insert(0, os.path.abspath(FERRAMENTAS))
import gerar_pcb  # noqa: E402


@pytest.fixture(autouse=True)
def limpar_registro():
    gerar_pcb.FONTES.clear()
    yield
    gerar_pcb.FONTES.clear()


def test_sem_registro(tmp_path):
    assert gerar_pcb.fontes_mudadas(str(tmp_path)) is None


def test_detecta_mudanca_e_arquivo_sumido(tmp_path):
    a, b = tmp_path / "placa.py", tmp_path / "esquema.kicad_sch"
    a.write_text("P = {'C8': (67.25, 44.2, 90)}\n", encoding="utf-8")
    b.write_text("(kicad_sch)\n", encoding="utf-8")
    gerar_pcb.registrar(str(a))
    gerar_pcb.registrar(str(b))
    gerar_pcb.gravar_fontes(str(tmp_path))
    assert gerar_pcb.fontes_mudadas(str(tmp_path)) == []

    a.write_text("P = {'C8': (72, 42, 90)}\n", encoding="utf-8")
    b.unlink()
    assert gerar_pcb.fontes_mudadas(str(tmp_path)) == sorted([str(a), str(b)])


def test_fim_de_linha_nao_conta(tmp_path):
    a = tmp_path / "placa.py"
    a.write_bytes(b"x = 1\ny = 2\n")
    gerar_pcb.registrar(str(a))
    gerar_pcb.gravar_fontes(str(tmp_path))
    a.write_bytes(b"x = 1\r\ny = 2\r\n")
    assert gerar_pcb.fontes_mudadas(str(tmp_path)) == []


def test_segue_os_modulos_locais_importados():
    gerar_pcb.registrar(os.path.join(gerar_pcb.HERE, "placa_01.py"))
    nomes = {os.path.basename(c) for c in gerar_pcb.FONTES}
    assert {"placa_01.py", "cobre_fixo_01.py", "kicad_env.py"} <= nomes
    assert "placa_02.py" not in nomes


def test_caminho_relativo_a_pasta_do_analyzer(tmp_path):
    gerar_pcb.registrar(os.path.join(gerar_pcb.HERE, "placa_01.py"))
    gerar_pcb.gravar_fontes(str(tmp_path))
    reg = json.loads((tmp_path / "fontes.json").read_text(encoding="utf-8"))
    assert "ferramentas/placa_01.py" in reg
    assert gerar_pcb.fontes_mudadas(str(tmp_path)) == []


def test_repositorio_movido_continua_valido(tmp_path, monkeypatch):
    velho, novo, work = tmp_path / "velho", tmp_path / "novo", tmp_path / "saida"
    (velho / "ferramentas").mkdir(parents=True)
    work.mkdir()
    (velho / "ferramentas" / "placa.kicad_sch").write_text("(kicad_sch)\n", encoding="utf-8")
    monkeypatch.setattr(gerar_pcb, "RAIZ", str(velho))
    gerar_pcb.registrar(str(velho / "ferramentas" / "placa.kicad_sch"))
    gerar_pcb.gravar_fontes(str(work))
    velho.rename(novo)
    monkeypatch.setattr(gerar_pcb, "RAIZ", str(novo))
    assert gerar_pcb.fontes_mudadas(str(work)) == []


@pytest.mark.parametrize("codigo", [1, 0])
def test_drc_que_falha_nao_reaproveita_relatorio_velho(tmp_path, monkeypatch, codigo):
    rel = tmp_path / "drc_final.json"
    rel.write_text(json.dumps({"violations": [], "unconnected_items": [], "schematic_parity": []}),
                   encoding="utf-8")

    class Saida:
        returncode, stdout, stderr = codigo, "", "falhou"

    monkeypatch.setattr(gerar_pcb.subprocess, "run", lambda *a, **k: Saida())
    with pytest.raises(SystemExit):
        gerar_pcb.drc("placa.kicad_pcb", str(rel))
    assert not rel.exists()


def test_drc_le_o_relatorio_novo(tmp_path, monkeypatch):
    rel = tmp_path / "drc_final.json"
    rel.write_text('{"velho": true}', encoding="utf-8")

    class Saida:
        returncode, stdout, stderr = 0, "", ""

    def cli(cmd, **k):
        assert not rel.exists()
        rel.write_text('{"violations": []}', encoding="utf-8")
        return Saida()

    monkeypatch.setattr(gerar_pcb.subprocess, "run", cli)
    assert gerar_pcb.drc("placa.kicad_pcb", str(rel)) == {"violations": []}
