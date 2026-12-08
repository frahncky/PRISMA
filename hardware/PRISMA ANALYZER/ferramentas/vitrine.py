"""Imagens de como o PRISMA ANALYZER vai ficar: as placas em 3D e a caixa montada com elas.

    python vitrine.py            # tudo: STL, renders das placas e vistas da caixa
    python vitrine.py --placas   # só os renders das placas (KiCad)

Usa as placas da rev B geradas por gerar_pcb.py (saida/01_alimentação_revB, saida/02_medição_revB,
saida/03_adaptador_m8 e saida/04_audio) e o caixa.scad atual. Os STL intermediários ficam em saida/vitrine/
(fora do Git).

Saída:
    01_alimentação/revB_3d.png, 02_medição/revB_3d.png, 03_adaptador_m8/3d.png, 04_audio/3d.png   render do KiCad
    caixa/img/vitrine_*.png                                                       caixa/vitrine.scad

Requisitos: KiCad 10 (kicad-cli, ver kicad_env.py) e OpenSCAD 2021.01 (OPENSCAD, padrão
C:/Program Files/OpenSCAD/openscad.exe).
"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

from kicad_env import CLI

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
SAIDA = os.path.join(AQUI, "saida")
STL = os.path.join(SAIDA, "vitrine")
CAIXA = os.path.join(RAIZ, "caixa")
OPENSCAD = os.environ.get("OPENSCAD", "C:/Program Files/OpenSCAD/openscad.exe" if os.name == "nt" else "openscad")

# nome no vitrine.scad: (PCB gerada, render de saída)
PLACAS = {
    "p01": ("01_alimentação_revB/01_alimentação.kicad_pcb", "01_alimentação/revB_3d.png"),
    "p02": ("02_medição_revB/02_medição.kicad_pcb", "02_medição/revB_3d.png"),
    "p03": ("03_adaptador_m8/03_adaptador_m8.kicad_pcb", "03_adaptador_m8/3d.png"),
    "p04": ("04_audio/04_audio.kicad_pcb", "04_audio/3d.png"),
}

# vistas da caixa: (arquivo, câmera eye x,y,z,centro x,y,z, variáveis do vitrine.scad)
VISTAS = [
    ("vitrine_frente.png", "420,520,330,127,-42,100", {}),
    ("vitrine_dentro_frente.png", "330,470,300,127,-50,100", {"tela_on": "false", "bacia_alpha": "0.15"}),
    ("vitrine_tras_aberta.png", "-140,-560,400,127,-50,100", {"tampa_on": "false"}),
    ("vitrine_tras_fechada.png", "-160,-540,360,127,-42,100", {}),
]


def rodar(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        sys.exit(f"falhou ({r.returncode}): {' '.join(cmd)}\n{r.stdout}\n{r.stderr}")


def pcb(nome):
    caminho = os.path.join(SAIDA, PLACAS[nome][0])
    if not os.path.exists(caminho):
        sys.exit(f"falta {caminho}: rode gerar_pcb.py antes")
    return caminho


def render_placa(nome):
    rodar([CLI, "pcb", "render", "--quality", "high", "--rotate", "-40,0,30", "--zoom", "0.9", "--perspective",
           "--floor", "-w", "1600", "-h", "1100", "--background", "opaque",
           "-o", os.path.join(RAIZ, PLACAS[nome][1]), pcb(nome)])


def stl_placa(nome):
    base = os.path.join(STL, nome)
    rodar([CLI, "pcb", "export", "stl", "-f", "--board-only", "-o", base + "_placa.stl", pcb(nome)])
    rodar([CLI, "pcb", "export", "stl", "-f", "--subst-models", "--no-board-body", "-o", base + "_comp.stl", pcb(nome)])


def stl_caixa(peca):
    rodar([OPENSCAD, "-D", f'peca="{peca}"', "-o", os.path.join(STL, peca + ".stl"), os.path.join(CAIXA, "caixa.scad")])


def vista(arquivo, camera, variaveis):
    cmd = [OPENSCAD, "-o", os.path.join(CAIXA, "img", arquivo), "--imgsize=1800,1250", "--colorscheme=Tomorrow",
           "--projection=p", f"--camera={camera}"]
    for k, v in variaveis.items():
        cmd += ["-D", f"{k}={v}"]
    rodar(cmd + [os.path.join(CAIXA, "vitrine.scad")])


def main():
    os.makedirs(STL, exist_ok=True)
    with ThreadPoolExecutor(4) as ex:
        tarefas = [ex.submit(render_placa, n) for n in PLACAS]
        if "--placas" not in sys.argv:
            tarefas += [ex.submit(stl_placa, n) for n in PLACAS]
            tarefas += [ex.submit(stl_caixa, p) for p in ("bacia", "tampa")]
        for t in tarefas:
            t.result()
        if "--placas" not in sys.argv:
            for t in [ex.submit(vista, *v) for v in VISTAS]:
                t.result()
    print("ok")


if __name__ == "__main__":
    main()
