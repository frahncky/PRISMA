"""Arquivos de fabricação de uma placa já gerada por gerar_pcb.py.

    python fabricar.py 01|02|03|04

Lê o esquema e a PCB da pasta da placa (instalados por gerar_pcb.py --instalar) e grava em
ferramentas/saida/<nome>/fabricacao/:
  - <nome>_gerber.zip: Gerber (cobre, máscara, pasta, serigrafia, contorno) e furação Excellon
    em mm, PTH e NPTH separados. Placas 01 e 02: 4 camadas de cobre; 03 e 04: 2 camadas
    (a 03 sem pasta, a 04 com pasta só na face F);
  - bom.csv: lista de material agrupada por valor e footprint (do esquema);
  - posicao.csv: posição e rotação de cada peça, em mm (montagem automática);
  - montagem.pdf: contorno, F.Fab e serigrafia, com todas as referências
    (as que serigrafia.py mandou para a F.Fab aparecem aqui);
  - pedido.txt (placas 01 e 02, também dentro do zip): o empilhamento a pedir. As PCBs não
    trazem stackup, e o padrão do fabricante põe 0,5 oz nas camadas internas.

Recusa se o DRC final (drc_final.json) não estiver limpo; se algum arquivo de que a placa
depende (esquema_0X.py, placa_0X.py, scripts das etapas) mudou depois da geração (fontes.json);
ou se o esquema e a PCB da pasta da placa não são os da última instalação (instalado.json):
edição no KiCad, ou uma geração nova sem --instalar. Nos três casos, rode gerar_pcb.py --instalar. Os arquivos são de rascunho enquanto houver itens [conferir]
na documentação da placa.
"""
import json, os, sys, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from gerar_pcb import PROJETOS, fontes_mudadas, run  # noqa: E402
from kicad_env import CLI  # noqa: E402

CAMADAS = ("F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts")
CAMADAS_2 = "F.Cu,B.Cu,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts"   # placa 03: 2 camadas, sem SMD
CAMADAS_04 = "F.Cu,B.Cu,F.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts"   # placa 04: 2 camadas, SMD na face F
# Revisão de 2026-12-09, item 11 da placa 01: o plano SYS (In2) leva até 5 A.
PEDIDO = {
    "01": "4 camadas, FR4 1,6 mm.\nCobre: 1 oz (35 um) nas faces E 1 oz nas camadas internas (In1 = GND, In2 = SYS).\n"
          "Nao aceitar 0,5 oz nas internas: o plano SYS da In2 conduz ate 5 A.\n"
          "Ordem: F.Cu, In1.Cu, In2.Cu, B.Cu. Mascara nas duas faces; vias tampadas (tented).\n",
    "02": "4 camadas, FR4 1,6 mm.\nCobre: 1 oz nas faces, 0,5 ou 1 oz nas internas.\n"
          "Ordem: F.Cu, In1.Cu, In2.Cu, B.Cu. Mascara nas duas faces; vias tampadas (tented).\n"
          "Ranhuras da barreira de isolacao: fresar conforme Edge.Cuts.\n",
}


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in PROJETOS:
        sys.exit(__doc__)
    placa = sys.argv[1]
    nome = PROJETOS[placa]
    work = os.path.join(HERE, "saida", nome)
    proj = os.path.join(os.path.dirname(HERE), nome)
    pcb, sch = (os.path.join(proj, f"{nome}.{ext}") for ext in ("kicad_pcb", "kicad_sch"))
    rel = os.path.join(work, "drc_final.json")
    refaz = f"rode gerar_pcb.py {placa} --instalar"
    if not os.path.exists(pcb) or not os.path.exists(rel):
        sys.exit(f"sem PCB em {proj} ou sem DRC em {work}: {refaz}")
    mudadas = fontes_mudadas(work)
    if mudadas is None:
        sys.exit(f"a placa não tem o registro das fontes (fontes.json): {refaz}")
    if mudadas:
        sys.exit("mudaram depois da geração da placa:\n  " + "\n  ".join(mudadas) + f"\n{refaz}")
    mudadas = fontes_mudadas(work, "instalado.json")
    if mudadas is None:
        sys.exit(f"a última geração não foi instalada na pasta da placa: {refaz}")
    if mudadas:
        sys.exit("não são os arquivos da última instalação (edição no KiCad?):\n  " + "\n  ".join(mudadas)
                 + f"\n{refaz}")
    d = json.load(open(rel, encoding="utf-8"))
    erros = [v for v in d["violations"] if v["severity"] == "error"]
    if erros or d["unconnected_items"] or d["schematic_parity"]:
        sys.exit(f"DRC não está limpo ({len(erros)} erros, {len(d['unconnected_items'])} sem conexão, "
                 f"{len(d['schematic_parity'])} de paridade): nada foi gerado")

    out = os.path.join(work, "fabricacao")
    gerb = os.path.join(out, "gerber")
    if os.path.isdir(gerb):
        for f in os.listdir(gerb):
            os.remove(os.path.join(gerb, f))
    os.makedirs(gerb, exist_ok=True)

    run([CLI, "pcb", "export", "gerbers", "-o", gerb, "-l", {"03": CAMADAS_2, "04": CAMADAS_04}.get(placa, CAMADAS), "--subtract-soldermask", pcb])
    run([CLI, "pcb", "export", "drill", "-o", gerb, "--format", "excellon", "-u", "mm",
         "--excellon-separate-th", "--generate-map", "--map-format", "gerberx2", pcb])
    if placa in PEDIDO:
        with open(os.path.join(gerb, "pedido.txt"), "w", encoding="utf-8") as f:
            f.write(PEDIDO[placa])
        with open(os.path.join(out, "pedido.txt"), "w", encoding="utf-8") as f:
            f.write(PEDIDO[placa])
    arquivos = sorted(os.listdir(gerb))
    zipado = os.path.join(out, f"{nome}_gerber.zip")
    with zipfile.ZipFile(zipado, "w", zipfile.ZIP_DEFLATED) as z:
        for f in arquivos:
            z.write(os.path.join(gerb, f), f)

    run([CLI, "sch", "export", "bom", "-o", os.path.join(out, "bom.csv"),
         "--fields", "Reference,Value,Footprint,${QUANTITY}", "--labels", "Referências,Valor,Footprint,Qtd",
         "--group-by", "Value,Footprint", "--ref-range-delimiter", "", sch])
    run([CLI, "pcb", "export", "pos", "-o", os.path.join(out, "posicao.csv"), "--format", "csv",
         "--units", "mm", "--side", "both", pcb])
    run([CLI, "pcb", "export", "pdf", "-o", os.path.join(out, "montagem.pdf"), "--mode-single",
         "-l", "Edge.Cuts,F.Fab,F.SilkS", "--black-and-white", "--drill-shape-opt", "0", pcb])

    with open(os.path.join(out, "bom.csv"), encoding="utf-8") as f:
        linhas = sum(1 for _ in f) - 1
    with open(os.path.join(out, "posicao.csv"), encoding="utf-8") as f:
        pecas = sum(1 for _ in f) - 1
    print(f"{out}\n  {os.path.basename(zipado)}: {len(arquivos)} arquivos\n"
          f"  bom.csv: {linhas} linhas\n  posicao.csv: {pecas} peças\n  montagem.pdf")
    return 0


if __name__ == "__main__":
    sys.exit(main())
