"""Registro das fontes de uma PCB gerada (gerar_pcb.py) e a conferência do fabricar.py."""
import json
import os
import sys

import pytest

FERRAMENTAS = os.path.join(os.path.dirname(__file__), "..", "hardware", "analyzer", "ferramentas")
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
    gerar_pcb.registrar(os.path.join(gerar_pcb.HERE, "esquema_principal.py"))
    nomes = {os.path.basename(c) for c in gerar_pcb.FONTES}
    assert {"esquema_principal.py", "sch_lib.py", "kicad_env.py"} <= nomes   # kicad_env vem pelo sch_lib
    assert "placa_principal.py" not in nomes


def test_caminho_relativo_a_pasta_do_analyzer(tmp_path):
    gerar_pcb.registrar(os.path.join(gerar_pcb.HERE, "placa_principal.py"))
    gerar_pcb.gravar_fontes(str(tmp_path))
    reg = json.loads((tmp_path / "fontes.json").read_text(encoding="utf-8"))
    assert "ferramentas/placa_principal.py" in reg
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


@pytest.mark.parametrize("codigo, grava", [(1, False), (0, False), (1, True)])
def test_drc_que_falha_nao_reaproveita_relatorio_velho(tmp_path, monkeypatch, codigo, grava):
    """Sem relatório novo, ou com o kicad-cli saindo com erro (mesmo que grave um), o drc() para."""
    rel = tmp_path / "drc_final.json"
    rel.write_text(json.dumps({"violations": [], "unconnected_items": [], "schematic_parity": []}),
                   encoding="utf-8")

    class Saida:
        returncode, stdout, stderr = codigo, "", "falhou"

    def cli(cmd, **k):
        assert not rel.exists()            # o relatório velho já foi apagado
        if grava:
            rel.write_text(json.dumps({"violations": []}), encoding="utf-8")
        return Saida()

    monkeypatch.setattr(gerar_pcb.subprocess, "run", cli)
    with pytest.raises(SystemExit):
        gerar_pcb.drc("placa.kicad_pcb", str(rel))
    assert rel.exists() == grava


def test_drc_le_o_relatorio_novo(tmp_path, monkeypatch):
    rel = tmp_path / "drc_final.json"
    rel.write_text('{"velho": true}', encoding="utf-8")
    novo = {"violations": [{"type": "clearance", "severity": "error"}], "unconnected_items": []}

    class Saida:
        returncode, stdout, stderr = 0, "", ""

    def cli(cmd, **k):
        assert not rel.exists()
        rel.write_text(json.dumps(novo), encoding="utf-8")
        return Saida()

    monkeypatch.setattr(gerar_pcb.subprocess, "run", cli)
    assert gerar_pcb.drc("placa.kicad_pcb", str(rel)) == novo


def test_geracao_nova_apaga_registros_e_fabricacao(tmp_path):
    for nome in ("fontes.json", "instalado.json"):
        (tmp_path / nome).write_text("{}", encoding="utf-8")
    fab = tmp_path / "fabricacao"
    fab.mkdir()
    (fab / "placa_gerber.zip").write_bytes(b"geracao anterior")
    (tmp_path / "drc_final.json").write_text("{}", encoding="utf-8")
    gerar_pcb.invalidar(str(tmp_path))
    assert sorted(p.name for p in tmp_path.iterdir()) == ["drc_final.json"]
    gerar_pcb.invalidar(str(tmp_path))     # sem nada para apagar, também não falha
