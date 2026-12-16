"""Importa a rota do Freerouting (SES), enche GND nas camadas externas e salva.

    python.exe rota.py <pcb> <ses>

Placa principal: as faces externas recebem os mesmos contornos de GND e GND_ISO que
placa_principal.py desenha na In1 (ilha da rede e o resto da placa, com o fosso entre os dois).
A placa precisa ter a área de regra "barreira de isolação", e todo pad de GND_ISO tem de cair
dentro do contorno da ilha. Placa sem plano interno (a de sensores, de 2 camadas): as zonas das
faces já vêm de placa_<placa>.py; aqui só se importa a rota e se preenche de novo.
"""
import sys
import pcbnew

PCB, SES = sys.argv[1], sys.argv[2]
board = pcbnew.LoadBoard(PCB)
assert pcbnew.ImportSpecctraSES(board, SES), "falha ao importar o SES"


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


planos = {z.GetNetname(): z for z in board.Zones()
          if not z.GetIsRuleArea() and z.GetLayer() == pcbnew.In1_Cu}
if board.GetCopperLayerCount() > 2:
    assert any(z.GetIsRuleArea() and z.GetZoneName() == "barreira de isolação" for z in board.Zones()), \
        "placa sem a área de regra da barreira"
    assert set(planos) == {"GND", "/GND_ISO"}, sorted(planos)
    ilha = planos["/GND_ISO"].Outline()
    fora = [p for fp in board.GetFootprints() for p in fp.Pads()
            if p.GetNetname() == "/GND_ISO" and not ilha.Contains(p.GetPosition())]
    assert not fora, f"pad de GND_ISO fora da ilha: {fora[0].GetParentFootprint().GetReference()}"
for net, z in planos.items():
    o = z.Outline().Outline(0)
    pontos = [(o.CPoint(i).x, o.CPoint(i).y) for i in range(o.PointCount())]
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        zone(layer, net, pontos)
board.BuildConnectivity()  # sem isso o preenchimento acha ilhas com a conectividade velha
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(PCB, board)
tracks = list(board.GetTracks())
vias = sum(1 for t in tracks if t.GetClass() == "PCB_VIA")
print("rota:", len(tracks) - vias, "trilhas,", vias, "vias")
