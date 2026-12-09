"""Revisão de potência (placa 01) e vias de costura (placas 01 e 02); nas 03 e 04 não faz nada.

    python.exe potencia.py <pcb> 01|02|02b|03|04
"""
# Placa 01:
#  1) zonas de cobre ao longo das rotas de potência (trilhas + pads infladas), por rede
#     e por camada, com prioridade acima do GND: o preenchimento deixa cada trecho tão
#     largo quanto a folga dos vizinhos permite;
#  2) vias de costura GND / SYS ao lado dos pads de capacitores sem via próxima;
#  3) DRC; remove as vias novas que violarem e repete.
# Placa 02: só as vias de costura de GND e GND_ISO (sinais de baixa corrente).
import json, math, os, subprocess, sys, tempfile
import pcbnew

from kicad_env import CLI

PCB, PLACA = sys.argv[1], sys.argv[2]
MM = pcbnew.FromMM
POUR = {  # rede: quanto inflar (mm) de cada lado da trilha/pad
    "/SW1": 1.0, "/SW2": 1.0, "/SW_H": 1.0, "/SW_A": 1.0, "/BAT": 1.2, "/BAT_PACK": 1.2,
    "/+5V_HMI": 1.2, "/+5V_AUX": 0.8, "/VBUS": 0.8, "/PMID": 1.0, "/VIN_DC": 0.8, "/VIN_DC_J": 0.8,
    "/VIN_USB": 0.8, "/SRC1": 0.8, "/SRC2": 0.8, "/SYS": 1.0,
}
STITCH = {"GND": pcbnew.In1_Cu, "/SYS": pcbnew.In2_Cu}  # redes com plano interno
if PLACA in ("03", "04"):  # adaptador dos M8 e áudio: 2 camadas, sem plano interno
    POUR, STITCH = {}, {}
if PLACA.startswith("02"):
    POUR = {}
    STITCH = {"GND": pcbnew.In1_Cu, "/GND_ISO": pcbnew.In1_Cu}
VIA_D, VIA_DRILL, CLR = 0.6, 0.3, 0.2


def pours(board):
    made = 0
    for net, grow in POUR.items():
        netinfo = board.FindNet(net)
        for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
            buf = pcbnew.SHAPE_POLY_SET()
            for t in board.GetTracks():
                if t.GetNetname() == net and t.GetClass() == "PCB_TRACK" and t.GetLayer() == layer:
                    t.TransformShapeToPolygon(buf, layer, MM(grow), MM(0.01), pcbnew.ERROR_INSIDE)
            if buf.OutlineCount() == 0:
                continue
            for fp in board.GetFootprints():
                for p in fp.Pads():
                    if p.GetNetname() == net and p.IsOnLayer(layer):
                        p.TransformShapeToPolygon(buf, layer, MM(min(grow, 0.6)), MM(0.01), pcbnew.ERROR_INSIDE)
            buf.Simplify()
            zn = pcbnew.ZONE(board)
            zn.SetLayer(layer)
            zn.SetNetCode(netinfo.GetNetCode())
            zn.SetAssignedPriority(10)
            zn.SetMinThickness(MM(0.25))
            zn.SetLocalClearance(MM(CLR))
            zn.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
            zn.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
            zn.SetZoneName(f"pot {net} {board.GetLayerName(layer)}")
            ol = zn.Outline()  # copia os contornos (SetOutline toma posse do objeto e quebra no Python)
            for i in range(buf.OutlineCount()):
                ol.AddOutline(buf.Outline(i))
            board.Add(zn)
            made += 1
    return made


def obstacles(board, net, layers):
    """Formas de cobre de outras redes (e furos de qualquer rede) nas camadas dadas."""
    out = []
    for fp in board.GetFootprints():
        for p in fp.Pads():
            for layer in layers:
                if p.IsOnLayer(layer) and (p.GetNetname() != net or p.HasHole()):
                    out.append(p.GetEffectiveShape(layer))
    for t in board.GetTracks():
        if t.GetNetname() != net or t.GetClass() == "PCB_VIA":
            for layer in layers:
                if t.IsOnLayer(layer):
                    out.append(t.GetEffectiveShape(layer))
    return out


def stitch(board):
    added = []
    edge = board.GetBoardEdgesBoundingBox()
    for net, plane in STITCH.items():
        netinfo = board.FindNet(net)
        # zonas fixas de outras redes (cobre_fixo_01.py): a via e a trilha até ela ficam fora
        fixas = [z for z in board.Zones() if z.GetZoneName().startswith("fixo ") and z.GetNetname() != net]
        vias = [t.GetPosition() for t in board.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == net]
        for fp in board.GetFootprints():
            if not fp.GetReference().startswith(("C", "U", "Q", "L", "D", "J")):
                continue
            for p in fp.Pads():
                if p.GetNetname() != net or p.HasHole() or not p.IsOnLayer(pcbnew.F_Cu):
                    continue
                c = p.GetPosition()
                if any(math.hypot(v.x - c.x, v.y - c.y) < MM(1.6) for v in vias):
                    continue
                obs = obstacles(board, net, (pcbnew.F_Cu, pcbnew.B_Cu))
                half = max(p.GetSize().x, p.GetSize().y) / 2
                done = False
                for r in (half + MM(0.7), half + MM(1.1)):
                    for k in range(12):
                        a = 2 * math.pi * k / 12
                        pos = pcbnew.VECTOR2I(int(c.x + r * math.cos(a)), int(c.y + r * math.sin(a)))
                        if not edge.Contains(pos) or min(pos.x - edge.GetLeft(), edge.GetRight() - pos.x,
                                                         pos.y - edge.GetTop(), edge.GetBottom() - pos.y) < MM(1.0):
                            continue
                        circle = pcbnew.SHAPE_CIRCLE(pos, MM(VIA_D / 2))
                        seg = pcbnew.SHAPE_SEGMENT(c, pos, MM(0.4))
                        if any(o.Collide(circle, MM(CLR)) for o in obs):
                            continue
                        if any(o.Collide(seg, MM(CLR)) for o in obs):
                            continue
                        if any(z.Outline().Collide(pos, MM(VIA_D / 2 + CLR)) for z in fixas):
                            continue
                        if any(z.GetLayer() == pcbnew.F_Cu and z.Outline().Collide(pcbnew.SEG(c, pos), MM(0.2 + CLR))
                               for z in fixas):
                            continue
                        if any(math.hypot(v.x - pos.x, v.y - pos.y) < MM(VIA_D + 0.3) for v in vias):
                            continue
                        via = pcbnew.PCB_VIA(board)
                        via.SetPosition(pos)
                        via.SetWidth(MM(VIA_D))
                        via.SetDrill(MM(VIA_DRILL))
                        via.SetNet(netinfo)
                        board.Add(via)
                        tr = pcbnew.PCB_TRACK(board)
                        tr.SetStart(c)
                        tr.SetEnd(pos)
                        tr.SetWidth(MM(0.4))
                        tr.SetLayer(pcbnew.F_Cu)
                        tr.SetNet(netinfo)
                        board.Add(tr)
                        vias.append(pos)
                        added += [via.m_Uuid.AsString(), tr.m_Uuid.AsString()]
                        done = True
                        break
                    if done:
                        break
    return added


def drc(path):
    out = os.path.join(tempfile.gettempdir(), "potencia_drc.json")
    subprocess.run([CLI, "pcb", "drc", "--format", "json", "--severity-error", "-o", out, path], capture_output=True)
    return json.load(open(out, encoding="utf-8"))


board = pcbnew.LoadBoard(PCB)
if PLACA == "02":  # rev A: jacks P2 e jumpers: a biblioteca os marca fora da BOM; o esquema não
    for fp in board.GetFootprints():
        if fp.GetReference() in ("J6", "J7", "J8", "J9") or fp.GetReference().startswith("JP"):
            fp.SetExcludedFromBOM(False)
for z in list(board.Zones()):  # refaz as zonas de potência se o script rodar de novo
    if z.GetZoneName().startswith("pot "):
        board.Remove(z)
nz = pours(board)
added = set(stitch(board))
print(f"{nz} zonas de potência, {len(added) // 2} vias de costura novas")
for it in range(4):
    board.BuildConnectivity()  # sem isso o preenchimento acha ilhas com a conectividade velha
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(PCB, board)
    d = drc(PCB)
    bad = {i["uuid"] for v in d["violations"] for i in v["items"]} & added
    print(f"DRC {it}: {len(d['violations'])} violações, {len(d['unconnected_items'])} sem conexão; removendo {len(bad)} itens novos")
    if not bad:
        break
    board = pcbnew.LoadBoard(PCB)
    for t in list(board.GetTracks()):
        if t.m_Uuid.AsString() in bad:
            board.Remove(t)
    added -= bad
for v in d["violations"][:15]:
    print(" ", v["type"], " | ".join(i["description"] for i in v["items"])[:150])
