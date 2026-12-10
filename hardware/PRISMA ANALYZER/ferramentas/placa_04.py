"""Placa 04 — áudio: monta a PCB (2 camadas) a partir da netlist de esquema_04.py.

Rodar com o Python do KiCad (gerar_pcb.py 04 faz isso):
    python.exe placa_04.py <netlist> <pcb> [<dsn>]

Uma tira de 60 × 22 mm presa por 2 parafusos M3 em colunas da frente da caixa, na faixa
de baixo, com a face de baixo (B) virada para a frente e todos os componentes na face de
cima (F), para dentro da caixa. As posições abaixo são vistas pela face F, ou seja, por
dentro da caixa: na vista de frente o x fica espelhado. O microfone (U2) e os dois furos
ficam no eixo de simetria, então não dependem do espelhamento:

- porta do microfone (furo de 0,5 mm do footprint) no centro da placa; na face B, Ø 5 mm em
  volta da porta sem trilha nem via (só o GND), para uma junta de espuma assentar lisa. A
  caixa não tem mais o furo nem o tubo da frente (2026-12-08): a entrada de som está em aberto;
- furos M3 a ±26 mm do centro (p04_furos no caixa.scad), com área proibida de Ø 7 mm em volta
  (cabeça do parafuso na face F);
- J2 (alto-falante) do lado do alto-falante: x pequeno na face F = direita na vista de frente.
"""
import math
import re
import sys

import pcbnew

from kicad_env import FOOTPRINTS as KI

NET, PCB = sys.argv[1], sys.argv[2]
W, H = 60.0, 22.0
OX, OY = 50.0, 50.0
MIC = (30.0, 11.0)                    # porta do microfone = centro da placa
FUROS = [(4.0, 11.0), (56.0, 11.0)]   # M3, a ±26 mm do centro
FURO_D, PROIBIDO_D = 3.2, 7.0
JUNTA_D = 5.0                         # área lisa da face B para uma junta de espuma na porta do microfone
P = {  # centro dos pads (mm, face F, a partir do canto superior esquerdo)
    "J1": (44.0, 16.0),   # Pi (I2S), 8 vias; JST de 90° abrindo para a borda de baixo (y = 22)
    "J2": (11.0, 16.0),   # alto-falante, idem
    "U1": (18.0, 7.5),    # MAX98357A
    "C1": (25.0, 5.0),    # 10 µF no VDD do U1
    "C2": (25.0, 9.0),    # 100 nF no VDD do U1
    "R1": (11.0, 5.0),    # 680 kΩ do ~SD_MODE
    "C3": (36.5, 7.5),    # 100 nF no VDD do U2
    "R2": (24.0, 14.0),   # 100 kΩ no SD do U2
}


def tokens(text):
    return re.findall(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()]+', text)


def parse(tok, i=0):
    out = []
    while i < len(tok):
        t = tok[i]
        if t == "(":
            sub, i = parse(tok, i + 1)
            out.append(sub)
        elif t == ")":
            return out, i + 1
        else:
            out.append(t[1:-1] if t.startswith('"') else t)
            i += 1
    return out, i


def find(node, key):
    return [c for c in node if isinstance(c, list) and c and c[0] == key]


root = parse(tokens(open(NET, encoding="utf-8").read()))[0][0]
comps = {}
for comp in find(find(root, "components")[0], "comp"):
    ds = ""
    for f in find(find(comp, "fields")[0], "field") if find(comp, "fields") else []:
        if find(f, "name") and find(f, "name")[0][1] == "Datasheet" and len(f) > 2:
            ds = f[2] if isinstance(f[2], str) else ""
    comps[find(comp, "ref")[0][1]] = dict(value=find(comp, "value")[0][1], fp=find(comp, "footprint")[0][1],
                                          tstamp=find(comp, "tstamps")[0][1], ds=ds)
padnet, netnames = {}, []
for net in find(find(root, "nets")[0], "net"):
    name = find(net, "name")[0][1]
    netnames.append(name)
    for node in find(net, "node"):
        padnet[(find(node, "ref")[0][1], find(node, "pin")[0][1])] = name

board = pcbnew.LoadBoard(PCB)
board.SetCopperLayerCount(2)
nets = {}
for name in netnames:
    ni = pcbnew.NETINFO_ITEM(board, name)
    board.Add(ni)
    nets[name] = ni


def mm(x, y):
    return pcbnew.VECTOR2I_MM(OX + x, OY + y)


def mover(fp, alvo, pads):
    """Leva o centro dos pads dados para alvo (mm)."""
    cx = sum(p.GetPosition().x for p in pads) / len(pads)
    cy = sum(p.GetPosition().y for p in pads) / len(pads)
    a = mm(*alvo)
    fp.Move(pcbnew.VECTOR2I(int(a.x - cx), int(a.y - cy)))


assert set(comps) == set(P) | {"U2"}, sorted(comps)
for ref, c in sorted(comps.items()):
    lib, name = c["fp"].split(":")
    fp = pcbnew.FootprintLoad(f"{KI}/{lib}.pretty", name)
    assert fp is not None, c["fp"]
    fp.SetReference(ref)
    fp.SetValue(c["value"])
    fp.SetFPIDAsString(c["fp"])
    fp.SetPath(pcbnew.KIID_PATH("/" + c["tstamp"]))
    if c["ds"]:
        fp.GetField(pcbnew.FIELD_T_DATASHEET).SetText(c["ds"])
    fp.SetPosition(mm(0, 0))
    board.Add(fp)
    if ref == "U2":   # a porta (furo sem número) no centro da placa
        porta = [p for p in fp.Pads() if not p.GetNumber()]
        assert len(porta) == 1, "o footprint do ICS-43434 deveria ter a porta como furo sem número"
        mover(fp, MIC, porta)
    else:
        mover(fp, P[ref], [p for p in fp.Pads() if p.GetNumber()])
    for pad in fp.Pads():
        nn = padnet.get((ref, pad.GetNumber()))
        if nn:
            pad.SetNet(nets[nn])
    fp.Value().SetVisible(False)

r = pcbnew.PCB_SHAPE(board)
r.SetShape(pcbnew.SHAPE_T_RECT)
r.SetStart(mm(0, 0))
r.SetEnd(mm(W, H))
r.SetLayer(pcbnew.Edge_Cuts)
r.SetWidth(pcbnew.FromMM(0.1))
board.Add(r)

def proibida(nome, centro, d, camadas, cobre):
    """Área proibida redonda: sem trilha nem via; sem cobre de zona se cobre=False."""
    area = pcbnew.ZONE(board)
    area.SetIsRuleArea(True)
    area.SetZoneName(nome)
    area.SetLayerSet(camadas)
    area.SetDoNotAllowTracks(True)
    area.SetDoNotAllowVias(True)
    area.SetDoNotAllowZoneFills(not cobre)
    area.SetDoNotAllowPads(False)
    area.SetDoNotAllowFootprints(False)
    ol = area.Outline()
    ol.NewOutline()
    for k in range(24):
        a = 2 * math.pi * k / 24
        p = mm(centro[0] + d / 2 * math.cos(a), centro[1] + d / 2 * math.sin(a))
        ol.Append(p.x, p.y)
    board.Add(area)


for x, y in FUROS:
    furo = pcbnew.PCB_SHAPE(board)
    furo.SetShape(pcbnew.SHAPE_T_CIRCLE)
    furo.SetCenter(mm(x, y))
    furo.SetEnd(mm(x + FURO_D / 2, y))
    furo.SetLayer(pcbnew.Edge_Cuts)
    furo.SetWidth(pcbnew.FromMM(0.1))
    board.Add(furo)
    proibida("cabeça do parafuso", (x, y), PROIBIDO_D, pcbnew.LSET.AllCuMask(), cobre=False)

# Face B em volta da porta: só o GND contínuo, para a junta de espuma do tubo assentar lisa e vedar.
camada_b = pcbnew.LSET()
camada_b.AddLayer(pcbnew.B_Cu)
proibida("junta do microfone", MIC, JUNTA_D, camada_b, cobre=True)

t = pcbnew.PCB_TEXT(board)
t.SetText("PRISMA 04 audio")
t.SetPosition(mm(W / 2, 20.6))
t.SetLayer(pcbnew.B_SilkS)
t.SetMirrored(True)
t.SetTextSize(pcbnew.VECTOR2I_MM(1.0, 1.0))
t.SetTextThickness(pcbnew.FromMM(0.15))
board.Add(t)

pcbnew.SaveBoard(PCB, board)
if len(sys.argv) > 3:
    print("DSN", pcbnew.ExportSpecctraDSN(board, sys.argv[3]))
print("ok", len(comps), "componentes,", len(netnames), "redes")
