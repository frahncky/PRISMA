"""Importa a rota do Freerouting (SES), enche GND nas camadas externas e salva.

    python.exe rota.py <pcb> <ses> 01|02

Placa 01: GND em F.Cu e B.Cu na placa toda. Placa 02: GND_ISO à esquerda e GND à
direita da barreira, sem cruzá-la.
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


for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
    if PLACA == "02":
        xb, bar = bbox.GetLeft() + pcbnew.FromMM(76.0), pcbnew.FromMM(3.4)  # XB e BAR de placa_02.py
        zone(layer, "/GND_ISO", bbox.GetLeft() + M, xb - bar)
        zone(layer, "GND", xb + bar, bbox.GetRight() - M)
    else:
        zone(layer, "GND", bbox.GetLeft() + M, bbox.GetRight() - M)
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(PCB, board)
tracks = list(board.GetTracks())
vias = sum(1 for t in tracks if t.GetClass() == "PCB_VIA")
print("rota:", len(tracks) - vias, "trilhas,", vias, "vias")
