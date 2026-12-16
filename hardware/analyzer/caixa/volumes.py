"""Gera volumes.scad: as caixas envolventes das peças da placa principal e da CrowPanel,
já nas coordenadas da caixa, para a conferência de interferências do caixa.scad.

    python volumes.py CAMINHO_DO_STEP_DA_CROWPANEL
    python volumes.py --so-placa      refaz só a placa principal; a CrowPanel fica como está


O STEP da CrowPanel é o do GitHub da Elecrow (repositório
CrowPanel-Advanced-7inch-ESP32-P4-HMI-AI-Display-1024x600-IPS-Touch-Screen, pasta
"3D file", arquivo ESP32-P4-7_0-inch-20251229.stp). Ele não vai para o repositório.
A placa principal é exportada aqui mesmo pelo kicad-cli.

Precisa do pacote cadquery-ocp (pip install cadquery-ocp), só para ler os STEP.

Coordenadas (as mesmas do caixa.scad, "vista F"): olhando a caixa de frente, já
girada 180° em relação à vista do KiCad; x da esquerda para a direita e y de cima
para baixo, a partir do canto de cima à esquerda da placa da CrowPanel; z cresce para
trás. Nesta vista, x é o x do KiCad (vista pela face dos componentes) e
y = 104 - y do KiCad.
"""
import os
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ferramentas"))
from kicad_env import CLI  # noqa: E402

from OCP.Bnd import Bnd_Box  # noqa: E402
from OCP.BRepBndLib import BRepBndLib  # noqa: E402
from OCP.STEPControl import STEPControl_Reader  # noqa: E402
from OCP.TopAbs import TopAbs_SOLID  # noqa: E402
from OCP.TopExp import TopExp_Explorer  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(AQUI, "..", "placa_principal", "placa_principal.kicad_pcb")

# z de cada lista é relativo à própria placa (o caixa.scad soma a posição dela na pilha):
# CrowPanel: z = 0 nas costas da placa dela (y = -5,7 no STEP), negativo para a frente;
# placa principal: z = 0 na face de baixo, 1,6 na face dos componentes.
ESP_PLACA = 1.6
CROW_Y_COSTAS = -5.7


def caixas(caminho):
    r = STEPControl_Reader()
    if r.ReadFile(caminho) != 1:
        raise SystemExit(f"não consegui ler {caminho}")
    r.TransferRoots()
    e = TopExp_Explorer(r.OneShape(), TopAbs_SOLID)
    while e.More():
        b = Bnd_Box()
        BRepBndLib.AddOptimal_s(e.Current(), b, False, False)
        lo, hi = b.CornerMin(), b.CornerMax()
        yield (lo.X(), lo.Y(), lo.Z(), hi.X(), hi.Y(), hi.Z())
        e.Next()


def crowpanel(caminho):
    """STEP da Elecrow: X horizontal (x da vista F = 88,45 - X), Y profundidade (vidro em +Y),
    Z vertical (y da vista F = 52 - Z)."""
    out = []
    for x0, y0, z0, x1, y1, z1 in caixas(caminho):
        if z1 - z0 > 120:      # vidro e LCD: o STEP traz os cabos flexíveis abertos, fora da peça
            continue
        if z0 < -60:           # câmera opcional, fora do aparelho
            continue
        out.append((88.45 - x1, 52 - z1, CROW_Y_COSTAS - y1,
                    88.45 - x0, 52 - z0, CROW_Y_COSTAS - y0, "crowpanel"))
    # vidro (164,9 × 100 × 1,5, y 0,5–2,0 no STEP) e LCD (× 3,5, y −3,5–0), centrados na placa
    out.append((6.0, 2.0, CROW_Y_COSTAS - 2.0, 170.9, 102.0, CROW_Y_COSTAS - 0.5, "vidro"))
    out.append((6.0, 2.0, CROW_Y_COSTAS - 0.0, 170.9, 102.0, CROW_Y_COSTAS + 3.5, "LCD"))
    return out


def placa():
    s = open(PCB, encoding="utf-8").read()
    fps = []
    for m in re.finditer(r'\n\t\(footprint "([^"]+)"(.*?)\n\t\)', s, re.S):
        corpo = m.group(2)
        ref = re.search(r'\(property "Reference" "([^"]+)"', corpo).group(1)
        at = re.search(r'\(at ([\d.\-]+) ([\d.\-]+)', corpo)
        fps.append((ref, float(at.group(1)) - 50, float(at.group(2)) - 50))
    with tempfile.TemporaryDirectory() as tmp:
        step = os.path.join(tmp, "placa.step")
        subprocess.run([CLI, "pcb", "export", "step", "--subst-models", "--user-origin", "50x50mm",
                        "-f", "-o", step, PCB], check=True, capture_output=True)
        bxs = list(caixas(step))
    corpo = max(bxs, key=lambda b: (b[3] - b[0]) * (b[4] - b[1]))
    z_topo = corpo[5]
    out = []
    for x0, y0, z0, x1, y1, z1 in bxs:
        if (x0, y0, z0, x1, y1, z1) == corpo:
            continue
        # KiCad: Y = -y; a vista F tem y = 104 - y do KiCad = 104 + Y
        fy0, fy1 = 104 + y0, 104 + y1
        refs = [r for r, fx, fyk in fps if x0 - 0.5 <= fx <= x1 + 0.5 and -y1 - 0.5 <= fyk <= -y0 + 0.5]

        def z(v):
            return ESP_PLACA + (v - z_topo) if v >= z_topo - 1e-6 else v * ESP_PLACA / z_topo
        out.append((x0, fy0, z(z0), x1, fy1, z(z1), refs[0] if refs else "?"))
    return out


def escrever(nome, lista, f):
    f.write(f"{nome} = [\n")
    for x0, y0, z0, x1, y1, z1, rot in lista:
        f.write(f'  [{x0:.2f}, {y0:.2f}, {z0:.2f}, {x1:.2f}, {y1:.2f}, {z1:.2f}, "{rot}"],\n')
    f.write("];\n\n")


def crowpanel_atual():
    """vol_crowpanel do volumes.scad que já existe (a CrowPanel não muda com a placa principal)."""
    s = open(os.path.join(AQUI, "volumes.scad"), encoding="utf-8").read()
    bloco = re.search(r"vol_crowpanel = \[\n(.*?)\n\];", s, re.S).group(1)
    out = []
    for m in re.finditer(r'\[([^\]"]+), "([^"]*)"\]', bloco):
        out.append(tuple(float(v) for v in m.group(1).split(",")) + (m.group(2),))
    return out


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    crow = crowpanel_atual() if sys.argv[1] == "--so-placa" else crowpanel(sys.argv[1])
    pl = placa()
    with open(os.path.join(AQUI, "volumes.scad"), "w", encoding="utf-8") as f:
        f.write("// Gerado por volumes.py: não editar à mão. Caixas envolventes [x0, y0, z0, x1, y1, z1, nome]\n")
        f.write("// na vista F do caixa.scad (y para baixo). z relativo: CrowPanel, 0 nas costas da placa dela;\n"
                "// placa principal, 0 na face de baixo.\n\n")
        escrever("vol_crowpanel", crow, f)
        escrever("vol_placa", pl, f)
    print(f"volumes.scad: {len(crow)} volumes da CrowPanel, {len(pl)} da placa principal")


if __name__ == "__main__":
    main()
