"""Importa a rota do Freerouting (SES), enche GND nas camadas externas e salva.

    python.exe rota.py <pcb> <ses> 01|02|03|04

Placa 01: GND em F.Cu e B.Cu na placa toda. Placa 02: GND_ISO de um lado da barreira e
GND do outro, sem cruzá-la. A faixa da barreira vem da área de regra "barreira de isolação"
que placa_02.py desenha; o lado do GND_ISO é o dos pads dessa rede (rev B: esquerda;
rev C: direita).
"""
import sys
import pcbnew

PCB, SES, PLACA = sys.argv[1], sys.argv[2], sys.argv[3]
board = pcbnew.LoadBoard(PCB)
assert pcbnew.ImportSpecctraSES(board, SES), "falha ao importar o SES"
bbox = board.GetBoardEdgesBoundingBox()
M = pcbnew.FromMM(0.5)


def zone(layer, net, x1, x2):
    zn = pcbnew.ZONE(board)
    zn.SetLayer(layer)
    zn.SetNetCode(board.FindNet(net).GetNetCode())
    zn.SetAssignedPriority(0)
    zn.SetMinThickness(pcbnew.FromMM(0.2))
    zn.SetLocalClearance(pcbnew.FromMM(0.3))
    zn.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    zn.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    ol = zn.Outline()
    ol.NewOutline()
    for x, y in [(x1, bbox.GetTop() + M), (x2, bbox.GetTop() + M), (x2, bbox.GetBottom() - M),
                 (x1, bbox.GetBottom() - M)]:
        ol.Append(x, y)
    board.Add(zn)


barreira = [z for z in board.Zones() if z.GetIsRuleArea() and z.GetZoneName() == "barreira de isolação"]
assert barreira or not PLACA.startswith("02"), "placa 02 sem a área de regra da barreira"
if barreira:
    faixa = barreira[0].GetBoundingBox()
    xs = [p.GetPosition().x for fp in board.GetFootprints() for p in fp.Pads() if p.GetNetname() == "/GND_ISO"]
    lados = {"/GND_ISO": (bbox.GetLeft() + M, faixa.GetLeft()), "GND": (faixa.GetRight(), bbox.GetRight() - M)}
    if sum(xs) / len(xs) > faixa.GetCenter().x:   # rede à direita da barreira
        lados = {"/GND_ISO": lados["GND"], "GND": lados["/GND_ISO"]}
    assert all(lados["/GND_ISO"][0] <= x <= lados["/GND_ISO"][1] for x in xs), "pad de GND_ISO do lado do sistema"
for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
    if PLACA.startswith("02"):
        for net, (x1, x2) in lados.items():
            zone(layer, net, x1, x2)
    else:
        zone(layer, "GND", bbox.GetLeft() + M, bbox.GetRight() - M)
board.BuildConnectivity()  # sem isso o preenchimento acha ilhas com a conectividade velha
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(PCB, board)
tracks = list(board.GetTracks())
vias = sum(1 for t in tracks if t.GetClass() == "PCB_VIA")
print("rota:", len(tracks) - vias, "trilhas,", vias, "vias")
