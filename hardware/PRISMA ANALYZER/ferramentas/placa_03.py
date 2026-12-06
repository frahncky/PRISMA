"""Placa 03 — adaptador dos M8: monta a PCB (2 camadas) a partir da netlist de esquema_03.py.

Rodar com o Python do KiCad (gerar_pcb.py 03 faz isso):
    python.exe placa_03.py <netlist> <pcb> [<dsn>]

Uma tira de 70 × 22 mm com os 4 M8 na face de cima, no passo dos furos da parede da caixa
(m8_passo no caixa.scad), e um JST PH de 4 vias na face de baixo, junto de cada M8. A placa
fica presa só pelos M8: cada um passa pela parede e aperta com a porca por fora. O footprint
do M8 vem da biblioteca do projeto (PRISMA.pretty, gravada por esquema_03.py).
"""
import os
import re
import sys

import pcbnew

from kicad_env import FOOTPRINTS as KI

NET, PCB = sys.argv[1], sys.argv[2]
W, H = 70.0, 22.0
OX, OY = 50.0, 50.0
PASSO = 18.0           # = m8_passo no caixa.scad
Y_M8, Y_JST = 14.0, 4.0
LOCAL = os.path.join(os.path.dirname(os.path.abspath(PCB)), "PRISMA.pretty")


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
    comps[find(comp, "ref")[0][1]] = dict(value=find(comp, "value")[0][1], fp=find(comp, "footprint")[0][1],
                                          tstamp=find(comp, "tstamps")[0][1])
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


# J1, J3, J5, J7: M8 (IA, IB, IC, IN); J2, J4, J6, J8: o JST do mesmo canal.
for ref, c in sorted(comps.items(), key=lambda kv: int(kv[0][1:])):
    n = int(ref[1:]) - 1
    k, jst = n // 2, n % 2
    lib, name = c["fp"].split(":")
    fp = pcbnew.FootprintLoad(LOCAL if lib == "PRISMA" else f"{KI}/{lib}.pretty", name)
    assert fp is not None, c["fp"]
    fp.SetReference(ref)
    fp.SetValue(c["value"])
    fp.SetFPIDAsString(c["fp"])
    fp.SetPath(pcbnew.KIID_PATH("/" + c["tstamp"]))
    fp.SetExcludedFromBOM(False)
    xc = 8.0 + k * PASSO
    fp.SetPosition(mm(xc, Y_JST if jst else Y_M8))
    board.Add(fp)                                  # antes do Flip: fora da placa ele derruba o pcbnew
    if jst:                                        # JST na face de baixo, pinos centrados no eixo do M8
        fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        pads = list(fp.Pads())
        cx = sum(p.GetPosition().x for p in pads) / len(pads)
        cy = sum(p.GetPosition().y for p in pads) / len(pads)
        alvo = mm(xc, Y_JST)
        fp.Move(pcbnew.VECTOR2I(int(alvo.x - cx), int(alvo.y - cy)))
    for pad in fp.Pads():
        nn = padnet.get((ref, pad.GetNumber()))
        if nn:
            pad.SetNet(nets[nn])
    fp.Value().SetVisible(False)
    if jst:                                        # nome do canal na face de baixo, junto do JST
        t = pcbnew.PCB_TEXT(board)
        t.SetText(["I1", "I2", "I3", "IN"][k])
        t.SetPosition(mm(xc + 6.6, Y_JST))
        t.SetLayer(pcbnew.B_SilkS)
        t.SetMirrored(True)
        t.SetTextSize(pcbnew.VECTOR2I_MM(1.0, 1.0))
        t.SetTextThickness(pcbnew.FromMM(0.15))
        board.Add(t)

r = pcbnew.PCB_SHAPE(board)
r.SetShape(pcbnew.SHAPE_T_RECT)
r.SetStart(mm(0, 0))
r.SetEnd(mm(W, H))
r.SetLayer(pcbnew.Edge_Cuts)
r.SetWidth(pcbnew.FromMM(0.1))
board.Add(r)

pcbnew.SaveBoard(PCB, board)
if len(sys.argv) > 3:
    print("DSN", pcbnew.ExportSpecctraDSN(board, sys.argv[3]))
print("ok", len(comps), "componentes,", len(netnames), "redes")
