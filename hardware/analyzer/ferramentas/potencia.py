"""Cobre de potência e vias de costura da placa principal, depois da rota.

    python.exe potencia.py <pcb>

1) Áreas de cobre ao longo das rotas da bateria e dos conversores (POUR): as trilhas e os pads
   de cada rede, inflados, viram uma zona por face, com prioridade acima do GND externo. O
   preenchimento deixa cada trecho tão largo quanto a folga dos vizinhos permite; perto dos
   pinos de 0,5 mm (BQ25895, TPS61022, TPS63001) fica a largura que cabe. As trilhas de 0,3 mm
   do Freerouting continuam por baixo.
2) Vias em paralelo (VIAS_EXTRA): cada via dessas redes ganha até mais 3 ao lado, ligadas por
   trilhas curtas nas duas faces, para a troca de face não passar por uma via só (~1 A cada).
3) Vias de costura de GND e GND_ISO: cada pad SMD da face F (de C, U, Q, L, D ou J) numa dessas
   redes, sem via a menos de 1,6 mm, ganha uma via ao plano da In1 e uma trilha curta até ela.
4) DRC: os itens novos que o DRC recusar saem, e repete.
"""
import json, math, os, subprocess, sys, tempfile
import pcbnew

from kicad_env import CLI

PCB = sys.argv[1]
MM = pcbnew.FromMM
STITCH = {"GND": pcbnew.In1_Cu, "/GND_ISO": pcbnew.In1_Cu}  # redes com plano interno
VIA_D, VIA_DRILL, CLR = 0.6, 0.3, 0.2
# Rede: quanto inflar (mm) de cada lado da trilha. Correntes da rev F (REV_F.md): pack ~4 A no
# pico (VBAT, SYS), boost até 2 A na saída (+5V_BST, +5V_HMI) e ~2,5 A na chave (BST_SW),
# carga e entrada até ~1,5 A (VBUS, PMID, CHG_SW).
POUR = {"/VBAT": 2.0, "/SYS": 2.0, "/BST_SW": 1.2, "/+5V_BST": 1.2, "/+5V_HMI": 1.2, "/CHG_SW": 1.0,
        "/PMID": 1.0, "/VBUS": 1.0}
VIAS_EXTRA = 3
LAYERS = (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)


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
            # Uma zona por pedaço: a zona do KiCad 10 fica só com o primeiro contorno de vários.
            for i in range(buf.OutlineCount()):
                zn = pcbnew.ZONE(board)
                zn.SetLayer(layer)
                zn.SetNetCode(netinfo.GetNetCode())
                zn.SetAssignedPriority(10)
                zn.SetMinThickness(MM(0.25))
                zn.SetLocalClearance(MM(CLR))
                zn.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
                zn.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
                zn.SetZoneName(f"pot {net} {board.GetLayerName(layer)} {i + 1}")
                ol = zn.Outline()  # copia o contorno (SetOutline toma posse do objeto e quebra no Python)
                ol.NewOutline()
                o = buf.Outline(i)
                for j in range(o.PointCount()):
                    ol.Append(o.CPoint(j).x, o.CPoint(j).y)
                board.Add(zn)
                made += 1
    return made


def overlap_vias(board):
    """Grupo de vias de potência com menos de 1 + VIAS_EXTRA (canto apertado): mais vias onde o
    cobre já preenchido da rede cobre o círculo inteiro da via nas duas faces, a até 4 mm do grupo.
    Sem trilha: o próprio cobre liga. Chamar depois de um preenchimento."""
    added = []
    regras = keepouts(board)
    for net in POUR:
        fills = {}
        for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
            fills[layer] = [z.GetFilledPolysList(layer) for z in board.Zones()
                            if z.GetZoneName().startswith(f"pot {net} ") and z.GetLayer() == layer]
        if not fills[pcbnew.F_Cu] or not fills[pcbnew.B_Cu]:
            continue
        netinfo = board.FindNet(net)
        vias = [t.GetPosition() for t in board.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == net]
        obs = obstacles(board, net, LAYERS, own_vias=False)
        ring = [(math.cos(2 * math.pi * k / 12), math.sin(2 * math.pi * k / 12)) for k in range(12)] + [(0, 0)]

        def covered(pos):
            r = MM(VIA_D / 2 + 0.05)
            pts = [pcbnew.VECTOR2I(int(pos.x + r * cx), int(pos.y + r * cy)) for cx, cy in ring]
            return all(any(f.Contains(q) for f in fills[layer]) for layer in fills for q in pts)

        for c in list(vias):
            group = [v for v in vias if math.hypot(v.x - c.x, v.y - c.y) < MM(1.6)]
            need = 1 + VIAS_EXTRA - len(group)
            step = MM(0.4)
            cands = sorted(((dx, dy) for dx in range(-10, 11) for dy in range(-10, 11)),
                           key=lambda d: d[0] ** 2 + d[1] ** 2)
            for dx, dy in cands:
                if need <= 0:
                    break
                pos = pcbnew.VECTOR2I(c.x + dx * step, c.y + dy * step)
                if math.hypot(dx, dy) * 0.4 > 4.0:
                    continue
                if any(math.hypot(v.x - pos.x, v.y - pos.y) < MM(VIA_D + 0.3) for v in vias):
                    continue
                if any(z.Outline().Collide(pos, MM(VIA_D / 2)) for z in regras):
                    continue
                if any(o.Collide(pcbnew.SHAPE_CIRCLE(pos, MM(VIA_D / 2)), MM(CLR)) for o in obs):
                    continue
                if not covered(pos):
                    continue
                via = pcbnew.PCB_VIA(board)
                via.SetPosition(pos)
                via.SetWidth(MM(VIA_D))
                via.SetDrill(MM(VIA_DRILL))
                via.SetNet(netinfo)
                board.Add(via)
                added.append(via.m_Uuid.AsString())
                vias.append(pos)
                need -= 1
    return added


def keepouts(board):
    """Áreas de regra que proíbem via (fosso, alta tensão, isoladores)."""
    return [z for z in board.Zones() if z.GetIsRuleArea() and z.GetDoNotAllowVias()]


def power_vias(board):
    """Até VIAS_EXTRA vias ao lado de cada via das redes de POUR, com trilha nas duas faces."""
    added = []
    edge = board.GetBoardEdgesBoundingBox()
    regras = keepouts(board)
    for net in POUR:
        netinfo = board.FindNet(net)
        width = MM(0.6)
        vias = [t.GetPosition() for t in board.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == net]
        for c in list(vias):
            obs = obstacles(board, net, LAYERS, own_vias=False)  # a distância às vias é conferida à parte
            n = 0
            for r in (MM(1.0), MM(1.3), MM(1.7), MM(2.2)):  # perto primeiro; longe se for o que há
                for k in range(8):
                    if n >= VIAS_EXTRA:
                        break
                    a = 2 * math.pi * k / 8
                    pos = pcbnew.VECTOR2I(int(c.x + r * math.cos(a)), int(c.y + r * math.sin(a)))
                    if not edge.Contains(pos) or min(pos.x - edge.GetLeft(), edge.GetRight() - pos.x,
                                                     pos.y - edge.GetTop(), edge.GetBottom() - pos.y) < MM(1.0):
                        continue
                    if any(math.hypot(v.x - pos.x, v.y - pos.y) < MM(VIA_D + 0.3) for v in vias):
                        continue
                    if any(z.Outline().Collide(pos, MM(VIA_D / 2)) for z in regras):
                        continue
                    circle = pcbnew.SHAPE_CIRCLE(pos, MM(VIA_D / 2))
                    seg = pcbnew.SHAPE_SEGMENT(c, pos, width)
                    if any(o.Collide(circle, MM(CLR)) or o.Collide(seg, MM(CLR)) for o in obs):
                        continue
                    via = pcbnew.PCB_VIA(board)
                    via.SetPosition(pos)
                    via.SetWidth(MM(VIA_D))
                    via.SetDrill(MM(VIA_DRILL))
                    via.SetNet(netinfo)
                    board.Add(via)
                    added.append(via.m_Uuid.AsString())
                    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
                        tr = pcbnew.PCB_TRACK(board)
                        tr.SetStart(c)
                        tr.SetEnd(pos)
                        tr.SetWidth(width)
                        tr.SetLayer(layer)
                        tr.SetNet(netinfo)
                        board.Add(tr)
                        added.append(tr.m_Uuid.AsString())
                    vias.append(pos)
                    n += 1
    return added


def obstacles(board, net, layers, own_vias=True):
    """Formas de cobre de outras redes (e furos de qualquer rede) nas camadas dadas. own_vias:
    também as vias da própria rede (a costura não põe via sobre via)."""
    out = []
    for fp in board.GetFootprints():
        for p in fp.Pads():
            for layer in layers:
                if p.IsOnLayer(layer) and (p.GetNetname() != net or p.HasHole()):
                    out.append(p.GetEffectiveShape(layer))
    for t in board.GetTracks():
        if t.GetNetname() != net or (own_vias and t.GetClass() == "PCB_VIA"):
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
for z in list(board.Zones()):  # refaz o cobre de potência se o script rodar de novo
    if z.GetZoneName().startswith("pot "):
        board.Remove(z)
extra = power_vias(board)
nz = pours(board)  # depois das vias: as trilhas curtas entram no contorno
board.BuildConnectivity()
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
soltas = overlap_vias(board)
added = set(stitch(board))
print(f"{nz} zonas de potência, {len(extra) // 3 + len(soltas)} vias de potência em paralelo "
      f"({len(soltas)} no cobre), {len(added) // 2} vias de costura novas")
groups = {extra[i]: set(extra[i:i + 3]) for i in range(0, len(extra), 3)}  # via e as 2 trilhas dela
added |= set(extra) | set(soltas)
for it in range(4):
    board.BuildConnectivity()  # sem isso o preenchimento acha ilhas com a conectividade velha
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(PCB, board)
    d = drc(PCB)
    bad = {i["uuid"] for v in d["violations"] for i in v["items"]} & added
    for via, items in groups.items():  # via de potência recusada: as trilhas dela saem junto, e vice-versa
        if bad & items:
            bad |= items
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
