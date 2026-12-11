"""Render 3D das placas do PRISMA ANALYZER, das PCBs instaladas por gerar_pcb.py --instalar.

    python vitrine.py

Saída: 02_medição/3d.png, 03_adaptador_m8/3d.png e 04_audio/3d.png (render do KiCad).

As vistas da caixa montada (caixa/img/vitrine_*.png, de caixa/vitrine.scad) são da caixa da
rev B, com as placas 01 e 02 rev B, e o script parou de gerá-las em 2026-12-11: a placa 01 foi
arquivada (arquivo/analyzer_placa_01/) e a 02 rev C não cabe naquela caixa. A versão que as
gerava está no commit 0bc2844. Voltam quando a caixa nova (caixa/conceito_hat_7.scad) virar projeto.

Requisito: KiCad 10 (kicad-cli, ver kicad_env.py).
"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

from kicad_env import CLI

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)

# (PCB do projeto, render de saída), relativos à pasta PRISMA ANALYZER
PLACAS = {
    "p02": ("02_medição/02_medição.kicad_pcb", "02_medição/3d.png"),
    "p03": ("03_adaptador_m8/03_adaptador_m8.kicad_pcb", "03_adaptador_m8/3d.png"),
    "p04": ("04_audio/04_audio.kicad_pcb", "04_audio/3d.png"),
}


def rodar(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        sys.exit(f"falhou ({r.returncode}): {' '.join(cmd)}\n{r.stdout}\n{r.stderr}")


def pcb(nome):
    caminho = os.path.join(RAIZ, PLACAS[nome][0])
    if not os.path.exists(caminho):
        sys.exit(f"falta {caminho}: rode gerar_pcb.py --instalar antes")
    return caminho


def render_placa(nome):
    rodar([CLI, "pcb", "render", "--quality", "high", "--rotate", "-40,0,30", "--zoom", "0.9", "--perspective",
           "--floor", "-w", "1600", "-h", "1100", "--background", "opaque",
           "-o", os.path.join(RAIZ, PLACAS[nome][1]), pcb(nome)])


def main():
    with ThreadPoolExecutor(len(PLACAS)) as ex:
        for t in [ex.submit(render_placa, n) for n in PLACAS]:
            t.result()
    print("ok")


if __name__ == "__main__":
    main()
