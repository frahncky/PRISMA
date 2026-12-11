"""Vias de costura de GND e GND_ISO na placa 02; nas 03 e 04 (2 camadas, sem plano interno) não faz nada.

    python.exe potencia.py <pcb> 02|03|04

Cada pad SMD da face F (de C, U, Q, L, D ou J) numa dessas redes, sem via a menos de 1,6 mm,
ganha uma via ao plano da In1 e uma trilha curta até ela. Depois, DRC: as vias novas que o DRC recusar saem, e repete.
As áreas de cobre de potência que este script também desenhava eram da placa 01, arquivada em
arquivo/analyzer_placa_01/ (versão completa no commit 0bc2844).
"""
import json, math, os, subprocess, sys, tempfile
import pcbnew

from kicad_env import CLI

PCB, PLACA = sys.argv[1], sys.argv[2]
MM = pcbnew.FromMM
STITCH = {"GND": pcbnew.In1_Cu, "/GND_ISO": pcbnew.In1_Cu} if PLACA == "02" else {}  # redes com plano interno
VIA_D, VIA_DRILL, CLR = 0.6, 0.3, 0.2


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
added = set(stitch(board))
print(f"{len(added) // 2} vias de costura novas")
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
