"""Importa a rota do Freerouting (SES), enche GND nas camadas externas e salva.

    python.exe rota.py <pcb> <ses> 01|02|03|04

Placa 01: GND em F.Cu e B.Cu na placa toda. Placa 02: as faces externas recebem os mesmos
contornos de GND e GND_ISO que placa_02.py desenha na In1 (ilha da rede e o resto da placa,
com o fosso entre os dois). A placa precisa ter a área de regra "barreira de isolação", e
todo pad de GND_ISO tem de cair dentro do contorno da ilha.
"""
import sys
import pcbnew

PCB, SES, PLACA = sys.argv[1], sys.argv[2], sys.argv[3]
board = pcbnew.LoadBoard(PCB)
assert pcbnew.ImportSpecctraSES(board, SES), "falha ao importar o SES"
bbox = board.GetBoardEdgesBoundingBox()
M = pcbnew.FromMM(0.5)


def zone(layer, net, pontos):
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
    for x, y in pontos:
        ol.Append(x, y)
    board.Add(zn)


if PLACA.startswith("02"):
    assert any(z.GetIsRuleArea() and z.GetZoneName() == "barreira de isolação" for z in board.Zones()), \
        "placa 02 sem a área de regra da barreira"
    planos = {z.GetNetname(): z for z in board.Zones()
              if not z.GetIsRuleArea() and z.GetLayer() == pcbnew.In1_Cu}
    assert set(planos) == {"GND", "/GND_ISO"}, sorted(planos)
    ilha = planos["/GND_ISO"].Outline()
    fora = [p for fp in board.GetFootprints() for p in fp.Pads()
            if p.GetNetname() == "/GND_ISO" and not ilha.Contains(p.GetPosition())]
    assert not fora, f"pad de GND_ISO fora da ilha: {fora[0].GetParentFootprint().GetReference()}"
    contornos = {}
    for net, z in planos.items():
        o = z.Outline().Outline(0)
        contornos[net] = [(o.CPoint(i).x, o.CPoint(i).y) for i in range(o.PointCount())]
for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
    if PLACA.startswith("02"):
        for net, pontos in contornos.items():
            zone(layer, net, pontos)
    else:
        zone(layer, "GND", [(bbox.GetLeft() + M, bbox.GetTop() + M), (bbox.GetRight() - M, bbox.GetTop() + M),
                            (bbox.GetRight() - M, bbox.GetBottom() - M), (bbox.GetLeft() + M, bbox.GetBottom() - M)])
board.BuildConnectivity()  # sem isso o preenchimento acha ilhas com a conectividade velha
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(PCB, board)
tracks = list(board.GetTracks())
vias = sum(1 for t in tracks if t.GetClass() == "PCB_VIA")
print("rota:", len(tracks) - vias, "trilhas,", vias, "vias")
