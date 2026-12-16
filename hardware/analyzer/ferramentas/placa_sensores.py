"""Placa de sensores, rev H: monta a PCB (2 camadas) a partir da netlist de esquema_sensores.py.

Rodar com o Python do KiCad (gerar_pcb.py faz isso):
    python.exe placa_sensores.py <netlist> <pcb> [<dsn>]

A placa fica de pé no vão entre a CrowPanel e a placa principal, paralela à parede direita da caixa
(placa_principal/REV_H.md):
  * 64 × 16 mm; face F (os M8) virada para a parede, face B (o J5 do cabo) para dentro;
  * coordenadas desta placa vistas pela face F: x ao longo da parede, de cima para baixo na vista de
    frente da caixa (y da vista F = 27,5 + x), e y na profundidade (z da caixa = 16,5 + y);
  * M8 a cada 16 mm, IA em cima e IN embaixo; os pinos ficam a menos de 3 mm do eixo de cada um, e o J5
    (1,27 mm) cabe entre os pinos do IB e do IC, na face B;
  * GND nas duas faces; sem furos: os M8 ficam embutidos, sem porca, e a placa desce reta em duas guias
    da caixa, com as roscas em rasgos abertos para trás (caixa/LEIAME.md, "Face direita").
"""
import re, sys
import pcbnew

from kicad_env import FOOTPRINTS as KI
NET, PCB = sys.argv[1], sys.argv[2]
W, H = 64.0, 16.0
OX, OY = 50.0, 50.0
R_BORDA = 1.0
M8_X = (7.5, 23.5, 39.5, 55.5)                     # J1–J4: IA, IB, IC, IN
M8_Y = H / 2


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
    ref = find(comp, "ref")[0][1]
    comps[ref] = dict(value=find(comp, "value")[0][1], fp=find(comp, "footprint")[0][1],
                      tstamp=find(comp, "tstamps")[0][1])
padnet, netnames = {}, []
for net in find(find(root, "nets")[0], "net"):
    name = find(net, "name")[0][1]
    netnames.append(name)
    for node in find(net, "node"):
        padnet[(find(node, "ref")[0][1], find(node, "pin")[0][1])] = name

P = {f"J{1 + k}": (x, M8_Y, 0) for k, x in enumerate(M8_X)}
P["J5"] = ((M8_X[1] + M8_X[2]) / 2, M8_Y, 90)       # entre os pinos do IB e do IC, na face B
FACE_B = {"J5"}
assert set(P) == set(comps), (sorted(P), sorted(comps))

board = pcbnew.LoadBoard(PCB)
board.SetCopperLayerCount(2)
nets = {}
for name in netnames:
    ni = pcbnew.NETINFO_ITEM(board, name)
    board.Add(ni)
    nets[name] = ni


def mm(x, y):
    return pcbnew.VECTOR2I_MM(OX + x, OY + y)


for ref, c in sorted(comps.items()):
    lib, name = c["fp"].split(":")
    libpath = str(__import__("pathlib").Path(NET).parent / "PRISMA.pretty") if lib == "PRISMA" else f"{KI}/{lib}.pretty"
    fp = pcbnew.FootprintLoad(libpath, name)
    assert fp is not None, c["fp"]
    fp.SetReference(ref)
    fp.SetValue(c["value"])
    fp.SetFPIDAsString(c["fp"])
    fp.SetPath(pcbnew.KIID_PATH("/" + c["tstamp"]))
    x, y, rot = P[ref]
    fp.SetPosition(mm(x, y))
    fp.SetOrientationDegrees(rot)
    for pad in fp.Pads():
        n = padnet.get((ref, pad.GetNumber()))
        if n:
            pad.SetNet(nets[n])
    fp.Value().SetVisible(False)
    board.Add(fp)
    if ref in FACE_B:
        fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)


def borda(shape, *pts):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(shape)
    s.SetLayer(pcbnew.Edge_Cuts)
    s.SetWidth(pcbnew.FromMM(0.1))
    if shape == pcbnew.SHAPE_T_ARC:
        s.SetArcGeometry(*(mm(*p) for p in pts))
    else:
        s.SetStart(mm(*pts[0]))
        s.SetEnd(mm(*pts[1]))
    board.Add(s)


r, k = R_BORDA, R_BORDA * (1 - 0.5 ** 0.5)
for a, b in (((r, 0), (W - r, 0)), ((W, r), (W, H - r)), ((W - r, H), (r, H)), ((0, H - r), (0, r))):
    borda(pcbnew.SHAPE_T_SEGMENT, a, b)
for ini, meio, fim in (((0, r), (k, k), (r, 0)), ((W - r, 0), (W - k, k), (W, r)),
                       ((W, H - r), (W - k, H - k), (W - r, H)), ((r, H), (k, H - k), (0, H - r))):
    borda(pcbnew.SHAPE_T_ARC, ini, meio, fim)

# GND nas duas faces, na placa inteira (o preenchimento corta o que passar da borda).
for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
    zn = pcbnew.ZONE(board)
    zn.SetLayer(layer)
    zn.SetNetCode(nets["GND"].GetNetCode())
    zn.SetMinThickness(pcbnew.FromMM(0.2))
    zn.SetLocalClearance(pcbnew.FromMM(0.3))
    zn.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    zn.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    ol = zn.Outline()
    ol.NewOutline()
    for x, y in ((0.3, 0.3), (W - 0.3, 0.3), (W - 0.3, H - 0.3), (0.3, H - 0.3)):
        p = mm(x, y)
        ol.Append(p.x, p.y)
    board.Add(zn)

# GND do J5: os pinos 4, 8, 12 e 16 ficam numa fileira entre pinos de sinal (passo de 1,27 mm), onde o plano
# não entra. Cada um ganha uma trilha curta para fora da fileira e uma via aos planos das duas faces.
j5 = next(fp for fp in board.GetFootprints() if fp.GetReference() == "J5")
cy = j5.GetPosition().y
for pad in j5.Pads():
    if pad.GetNetname() != "GND":
        continue
    pos = pad.GetPosition()
    lado = 1 if pos.y > cy else -1
    alvo = pcbnew.VECTOR2I(pos.x, pos.y + lado * (pad.GetSize(pcbnew.B_Cu).y // 2 + pcbnew.FromMM(0.75)))
    tr = pcbnew.PCB_TRACK(board)
    tr.SetStart(pos)
    tr.SetEnd(alvo)
    tr.SetWidth(pcbnew.FromMM(0.25))
    tr.SetLayer(pcbnew.B_Cu)
    tr.SetNet(nets["GND"])
    board.Add(tr)
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(alvo)
    via.SetWidth(pcbnew.FromMM(0.6))
    via.SetDrill(pcbnew.FromMM(0.3))
    via.SetNet(nets["GND"])
    board.Add(via)

# Faixa de 0,7 mm junto da borda sem trilha (o Freerouting não conhece a folga até a borda).
for x1, y1, x2, y2 in ((0, 0, W, 0.7), (0, H - 0.7, W, H), (0, 0, 0.7, H), (W - 0.7, 0, W, H)):
    ka = pcbnew.ZONE(board)
    ka.SetIsRuleArea(True)
    ka.SetDoNotAllowTracks(True)
    ka.SetDoNotAllowVias(True)
    ka.SetDoNotAllowZoneFills(False)
    ka.SetDoNotAllowPads(False)
    ka.SetDoNotAllowFootprints(False)
    ka.SetZoneName("borda")
    ls = pcbnew.LSET()
    ls.AddLayer(pcbnew.F_Cu)
    ls.AddLayer(pcbnew.B_Cu)
    ka.SetLayerSet(ls)
    ol = ka.Outline()
    ol.NewOutline()
    for x, y in ((x1, y1), (x2, y1), (x2, y2), (x1, y2)):
        p = mm(x, y)
        ol.Append(p.x, p.y)
    board.Add(ka)

for txt_, x, face in [(n, xm, pcbnew.B_SilkS) for n, xm in zip(("IA", "IB", "IC", "IN"), M8_X)]:
    t = pcbnew.PCB_TEXT(board)
    t.SetText(txt_)
    t.SetPosition(mm(x, 2.2))
    t.SetLayer(face)
    t.SetMirrored(True)
    t.SetTextSize(pcbnew.VECTOR2I_MM(1.2, 1.2))
    board.Add(t)

pcbnew.SaveBoard(PCB, board)
if len(sys.argv) > 3:
    print("DSN", pcbnew.ExportSpecctraDSN(board, sys.argv[3]))
print("ok", len(comps), "componentes,", len(netnames), "redes")
