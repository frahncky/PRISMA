"""Placa 02 — Medição: monta a PCB (4 camadas) com a barreira de isolação.

Rodar com o Python do KiCad (gerar_pcb.py faz isso):
    python.exe placa_02.py <netlist> <pcb> [<dsn>]

Lado da rede à esquerda de XB, sistema à direita. Planos separados por domínio
(In1 = GND_ISO | GND, In2 = VISO | +3V3), faixa sem cobre de 2×BAR mm em todas as
camadas (área de regra) e ranhuras fresadas fora dos corpos dos isoladores.
"""
import re, sys
import pcbnew

from kicad_env import FOOTPRINTS as KI
NET, PCB = sys.argv[1], sys.argv[2]
W, H = 150.0, 105.0
OX, OY = 50.0, 50.0
XB = 76.0              # centro da barreira (isoladores)
BAR = 3.4              # meia largura da faixa sem cobre (pads dos isoladores começam em 3,625)
SLOT = 0.75            # meia largura da ranhura fresada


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


tree, _ = parse(tokens(open(NET, encoding="utf-8").read()))
root = tree[0]


def find(node, key):
    return [c for c in node if isinstance(c, list) and c and c[0] == key]


comps = {}
for comp in find(find(root, "components")[0], "comp"):
    ref = find(comp, "ref")[0][1]
    ds = ""
    for f in find(find(comp, "fields")[0], "field") if find(comp, "fields") else []:
        if find(f, "name") and find(f, "name")[0][1] == "Datasheet" and len(f) > 2:
            ds = f[2] if isinstance(f[2], str) else ""
    comps[ref] = dict(value=find(comp, "value")[0][1], fp=find(comp, "footprint")[0][1],
                      tstamp=find(comp, "tstamps")[0][1], ds=ds)
padnet, netnames = {}, []
for net in find(find(root, "nets")[0], "net"):
    name = find(net, "name")[0][1]
    netnames.append(name)
    for node in find(net, "node"):
        padnet[(find(node, "ref")[0][1], find(node, "pin")[0][1])] = name

# ---------- posicionamento ----------
P = {}
# Lado isolado (x < XB - BAR): bornes, divisores e ADC de tensão.
rows = [14, 32, 50, 68]
for k, y in enumerate(rows):
    P[f"J{2 + k}"] = (9, y, 0)
    for i in range(6):
        P[f"R{1 + 9 * k + i}"] = (20 + 5.6 * i, y, 0)          # 6 × 330 kΩ
    P[f"R{7 + 9 * k}"] = (53, y + 2.5, 90)                     # 2,10 kΩ
    yg = 38 + 4.5 * k                                          # filtro junto do ADC
    P[f"R{8 + 9 * k}"] = (57, yg, 0)
    P[f"R{9 + 9 * k}"] = (57, yg + 1.8, 0)
    P[f"C{1 + k}"] = (60.5, yg + 0.9, 90)
P["J1"] = (9, 88, 0)
P["U1"] = (66, 46, 0)
P["FB1"] = (66, 37, 0)
for i, ref in enumerate(("C5", "C6", "C7", "C8")):
    P[ref] = (62.5 + 2.5 * i, 54.5, 90)
# Isoladores sobre a barreira: lado 1 (sistema) à direita -> rotação 180.
P["U2"] = (XB, 28, 180)
P["U3"] = (XB, 64, 180)
P["C11"] = (65.5, 24, 90)
P["C12"] = (68.5, 24, 90)
P["C10"] = (83.5, 24, 90)
P["C9"] = (86.5, 24, 90)
P["C14"] = (68.5, 60, 90)
P["C13"] = (83.5, 60, 90)
# Lado do sistema: ADC de corrente, clock, host.
P["U4"] = (100, 30, 0)
P["FB2"] = (100, 22, 0)
for i, ref in enumerate(("C19", "C20", "C21", "C22")):
    P[ref] = (95.5 + 2.5 * i, 38, 90)
P["X1"] = (90, 46, 0)
P["R65"] = (94.5, 46, 0)
P["C23"] = (90, 50, 0)
P["J10"] = (140, 20, 0)
for i, ref in enumerate(("R66", "R67", "R68", "R69")):
    P[ref] = (133, 22 + 3 * i, 0)
# Entradas de corrente: uma coluna por canal, jack na borda de baixo.
for k, xc in enumerate((90, 104, 118, 132)):
    b = 37 + 7 * k
    P[f"J{6 + k}"] = (xc, H - 4.5, 0)   # frente do jack (y local +4,5) na borda
    P[f"R{b}"] = (xc - 3, 82, 90)          # carga 27 Ω
    P[f"JP{1 + k}"] = (xc + 3, 82, 90)
    P[f"D{1 + 2 * k}"] = (xc - 5, 75, 90)
    P[f"D{2 + 2 * k}"] = (xc + 5, 75, 90)
    P[f"R{b + 1}"] = (xc - 2.5, 69, 0)     # P -> PD
    P[f"R{b + 2}"] = (xc - 2.5, 66.5, 0)   # PD -> GND
    P[f"R{b + 3}"] = (xc + 2.5, 69, 0)     # M -> MD
    P[f"R{b + 4}"] = (xc + 2.5, 66.5, 0)   # MD -> GND
    P[f"R{b + 5}"] = (xc - 2.5, 63.5, 0)   # filtro
    P[f"R{b + 6}"] = (xc + 2.5, 63.5, 0)
    P[f"C{15 + k}"] = (xc, 60.5, 0)

missing = sorted(set(comps) - set(P))
assert not missing, missing

board = pcbnew.LoadBoard(PCB)
board.SetCopperLayerCount(4)
board.SetLayerName(pcbnew.In1_Cu, "In1.GND")
board.SetLayerName(pcbnew.In2_Cu, "In2.PWR")
nets = {}
for name in netnames:
    ni = pcbnew.NETINFO_ITEM(board, name)
    board.Add(ni)
    nets[name] = ni


def mm(x, y):
    return pcbnew.VECTOR2I_MM(OX + x, OY + y)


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
    if fp.GetFPIDAsString().startswith("Connector_Audio:"):
        # O footprint traz o recorte da borda; aqui a borda da placa é reta.
        for g in list(fp.GraphicalItems()):
            if g.GetLayer() == pcbnew.Edge_Cuts:
                fp.Remove(g)
    x, y, rot = P[ref]
    fp.SetPosition(mm(x, y))
    fp.SetOrientationDegrees(rot)
    for pad in fp.Pads():
        n = padnet.get((ref, pad.GetNumber()))
        if n:
            pad.SetNet(nets[n])
    fp.Value().SetVisible(False)
    board.Add(fp)

for i, (x, y) in enumerate([(3.5, 3.5), (W - 3.5, 3.5), (3.5, H - 3.5), (W - 3.5, H - 3.5)]):
    fp = pcbnew.FootprintLoad(f"{KI}/MountingHole.pretty", "MountingHole_3.2mm_M3")
    fp.SetReference(f"H{i + 1}")
    fp.SetPosition(mm(x, y))
    fp.Value().SetVisible(False)
    fp.SetBoardOnly(True)
    fp.SetExcludedFromBOM(True)
    fp.SetExcludedFromPosFiles(True)
    board.Add(fp)


def rect(x1, y1, x2, y2, layer=pcbnew.Edge_Cuts, width=0.1):
    r = pcbnew.PCB_SHAPE(board)
    r.SetShape(pcbnew.SHAPE_T_RECT)
    r.SetStart(mm(x1, y1))
    r.SetEnd(mm(x2, y2))
    r.SetLayer(layer)
    r.SetWidth(pcbnew.FromMM(width))
    board.Add(r)


rect(0, 0, W, H)
# Ranhuras fresadas na barreira, fora dos corpos dos isoladores.
for y1, y2 in ((3, 21.5), (34.5, 57.5), (70.5, H - 3)):
    rect(XB - SLOT, y1, XB + SLOT, y2)


def poly_zone(layer, net, pts, prio=0):
    zn = pcbnew.ZONE(board)
    zn.SetLayer(layer)
    zn.SetNetCode(nets[net].GetNetCode())
    zn.SetAssignedPriority(prio)
    zn.SetMinThickness(pcbnew.FromMM(0.2))
    zn.SetLocalClearance(pcbnew.FromMM(0.3))
    zn.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    zn.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    ol = zn.Outline()
    ol.NewOutline()
    for x, y in pts:
        p = mm(x, y)
        ol.Append(p.x, p.y)
    board.Add(zn)


ISO = [(0.5, 0.5), (XB - BAR, 0.5), (XB - BAR, H - 0.5), (0.5, H - 0.5)]
SYSR = [(XB + BAR, 0.5), (W - 0.5, 0.5), (W - 0.5, H - 0.5), (XB + BAR, H - 0.5)]
board.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)
board.SetLayerType(pcbnew.In2_Cu, pcbnew.LT_POWER)
poly_zone(pcbnew.In1_Cu, "/GND_ISO", ISO)
poly_zone(pcbnew.In1_Cu, "GND", SYSR)
poly_zone(pcbnew.In2_Cu, "/VISO", ISO)
poly_zone(pcbnew.In2_Cu, "/+3V3", SYSR)

# Faixa da barreira: nada de cobre, trilha ou via em nenhuma camada.
ka = pcbnew.ZONE(board)
ka.SetIsRuleArea(True)
ka.SetDoNotAllowTracks(True)
ka.SetDoNotAllowVias(True)
ka.SetDoNotAllowZoneFills(True)
ka.SetDoNotAllowPads(False)
ka.SetDoNotAllowFootprints(False)
ka.SetZoneName("barreira de isolação")
ls = pcbnew.LSET()
for layer in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu):
    ls.AddLayer(layer)
ka.SetLayerSet(ls)
ol = ka.Outline()
ol.NewOutline()
for x, y in [(XB - BAR, 0), (XB + BAR, 0), (XB + BAR, H), (XB - BAR, H)]:
    p = mm(x, y)
    ol.Append(p.x, p.y)
board.Add(ka)

txt = pcbnew.PCB_TEXT(board)
txt.SetText("PERIGO: LADO DA REDE (ISOLADO) — não tocar com a placa energizada")
txt.SetPosition(mm(38, H - 2.5))
txt.SetLayer(pcbnew.F_SilkS)
txt.SetTextSize(pcbnew.VECTOR2I_MM(1.0, 1.0))
board.Add(txt)

pcbnew.SaveBoard(PCB, board)
if len(sys.argv) > 3:
    print("DSN", pcbnew.ExportSpecctraDSN(board, sys.argv[3]))
print("ok", len(comps), "componentes,", len(netnames), "redes")
