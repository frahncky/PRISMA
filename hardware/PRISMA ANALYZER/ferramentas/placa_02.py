"""Placa 02 — Medição, rev B: monta a PCB (4 camadas) a partir da netlist de esquema_02.py.

Rodar com o Python do KiCad (gerar_pcb.py 02 faz isso):
    python.exe placa_02.py <netlist> <pcb> [<dsn>]

Lado da rede à esquerda de XB, sistema à direita, como na rev A. O que muda:
  * divisores em MELF 0207 com 3 mm entre pads vizinhos; NTC da tensão (TH1) no meio
    dos divisores, NTC da corrente (TH2) entre as entradas de corrente;
  * filtros de cada canal junto do pino do ADC (o par P/N lado a lado, mesmo comprimento);
  * ADR4525, divisor da referência e NTC de cada ADC (canais 4 e 5) ao lado do seu ADC;
  * ISOW7741 (SOIC-20W) e ISO7762 (SOIC-16W) sobre a barreira, lado 1 (sistema) à direita;
  * ADC de corrente girado 90° e perto da borda de baixo: entradas para baixo, a ~30 mm
    dos conectores (trecho sem filtro e de 100 kΩ curto, por causa do Rogowski passivo);
    SPI para cima (J10 de 90° na borda de cima, à direita: o cabo sai rente à placa);
  * identificação dos sensores (DS2484, PCA9536, TMUX1108) entre o J10 e os conectores.

Barreira: os pads dos isoladores começam a 3,625 mm do centro, então a faixa sem cobre
fica em 2 × 3,6 mm (7,2 mm entre as áreas de cobre; era 2 × 3,4 na rev A). Faixa mais
larga pede as versões extra-largas dos isoladores (ver 02_medição/LEIAME.md). rota.py lê
a faixa da área de regra "barreira de isolação" desta placa; não há constantes para
manter iguais.

Alta tensão (revisão de 2026-12-09, REVISAO_PCB.md): nenhum plano ou área de cobre a
menos de HV_FOLGA dos pads de fase e dos nós H1–H3 dos divisores, em camada nenhuma
(surto de 4 kV da CAT III 300 V: 3,0 mm no ar pela IEC 60664-1, Tabela F.2). O vão
dentro de cada MELF (2,8 mm, ≈ ¼ do surto) fica como está; a classe HV de gerar_pcb.py
afasta as trilhas das outras redes. Os furos de fixação do lado da rede ficam sem cobre
em volta, porque a cabeça do parafuso assenta na placa.
"""
import re, sys
import pcbnew

from kicad_env import FOOTPRINTS as KI
NET, PCB = sys.argv[1], sys.argv[2]
W, H = 160.0, 120.0
OX, OY = 50.0, 50.0
XB = 82.0              # centro da barreira (isoladores)
BAR = 3.6              # meia largura da faixa sem cobre (pads dos isoladores começam em 3,625)
SLOT = 0.75            # meia largura da ranhura fresada
HV_FOLGA = 3.0         # pads de fase e nós H1–H3 até qualquer plano ou área de cobre
FURO_LIVRE = 5.0       # meia largura do quadrado sem cobre em volta dos furos do lado da rede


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

# ---------- posicionamento (mm a partir do canto superior esquerdo; rotação em graus) ----------
# Rotação do KiCad: 90 leva o +x local para cima; 180 troca os lados.
P = {}


def filtro_h(rp, rn, c, x, y):
    """Filtro de um canal com o par na horizontal: R+ em cima, R− embaixo, C à direita."""
    P[rp], P[rn], P[c] = (x, y, 0), (x, y + 1.8, 0), (x + 3.2, y + 0.9, 90)


def filtro_v(rp, rn, c, x, y):
    """Filtro de um canal com o par na vertical: R+ à esquerda, R− à direita, C embaixo."""
    P[rp], P[rn], P[c] = (x, y, 90), (x + 1.8, y, 90), (x + 0.9, y + 3.2, 0)


# --- lado da rede (x < XB − BAR) ---
# Bornes na borda esquerda; cada fase numa linha: 4 MELF (3 mm entre pads), perna baixa.
for k, y in enumerate((16, 32, 48, 64)):
    b = 1 + 7 * k                                  # R1–R7 (L1), R8–R14 (L2), R15–R21 (L3), R22–R28 (PE)
    P[f"J{2 + k}"] = (8, y, 0)
    for i in range(4):
        P[f"R{b + i}"] = (19 + 9 * i, y, 0)        # 499 kΩ MELF
    P[f"R{b + 4}"] = (52, y, 0)                    # 2,10 kΩ
P["J1"] = (8, 80, 0)                               # N = GND_ISO
P["TH1"] = (32, 56, 0)                             # NTC da tensão no meio dos divisores
P["U1"] = (66, 50, 0)                              # ADC de tensão: entradas à esquerda e em cima
filtro_h("R6", "R7", "C1", 59, 38)                 # V0 (pinos 29–30, em cima)
filtro_h("R13", "R14", "C2", 65, 38)               # V1 (31–32)
filtro_h("R20", "R21", "C3", 56, 43)               # V2 (1–2, à esquerda)
filtro_h("R27", "R28", "C4", 56, 46.8)             # V3
filtro_h("R32", "R33", "C12", 56, 50.6)            # V4 = referência
filtro_h("R35", "R36", "C13", 56, 54.4)            # V5 = NTC
P["C6"] = (68, 55.6, 0)                            # AVDD 100 nF
P["C44"] = (64.5, 55.6, 0)                         # REFIN (pino 14) 100 nF
P["C5"] = (68, 58, 0)                              # AVDD 10 µF
P["FB1"] = (64, 58, 0)
P["C8"] = (67.25, 44.2, 90)                        # VISO (DVDD, pino 26) 100 nF, logo acima do pino
P["C7"] = (74.4, 38.55, 180)                       # VISO 1 µF no pino 14 do U3 (VISO), ao lado do GND_ISO (15)
P["C9"] = (72.5, 48, 90)                           # CAP
P["U2"] = (60, 67, 0)                              # ADR4525 (referência do canal 4)
P["C10"] = (54.5, 68, 90)
P["C11"] = (66, 67, 90)
P["RN1"] = (61.2, 72.8, 0)                         # LT5400: divisor casado da referência
P["R34"] = (58, 75.5, 0)                           # 47 kΩ do NTC
# Isoladores sobre a barreira: lado 1 (sistema) à direita -> rotação 180.
P["U3"] = (XB, 40, 180)                            # ISOW7741
P["U4"] = (XB, 60, 180)                            # ISO7762
# ISOW7741, como na Figura 12-1 do datasheet: 10 nF 0402 a < 1 mm dos pinos, depois
# 1 µF e 10 µF; no lado 2, ferrites no VISOOUT e no GND2 fora da área de 4 mm (ISOW_ZONA).
P["C41"] = (75.2, 34.9, 90)                        # 10 nF VISOOUT (12) / GND2 (11)
P["C46"] = (75.2, 36.8, 270)                       # 10 nF VISOOUT (12) / GND2 (13): sem ele o pino 13 só volta pela FB4
P["C42"] = (73.4, 34.9, 90)                        # 1 µF VISOOUT
P["C14"] = (71.2, 34.9, 90)                        # 10 µF VISOOUT
P["FB2"] = (67.8, 35.6, 180)                       # VISOOUT -> VISO
P["FB4"] = (67.8, 34.0, 180)                       # GND2 -> GND_ISO
P["C43"] = (75.2, 46.2, 90)                        # 10 nF VISOIN (20)
P["C15"] = (73, 51.5, 0)                           # VISO 10 µF
P["C16"] = (73, 53.5, 0)                           # VISO 1 µF
P["C21"] = (74, 64, 90)                            # ISO7762 lado 2
# --- lado do sistema ---
P["C39"] = (88.8, 34.9, 90)                        # 10 nF VDD (9) / GND1 (10)
P["C18"] = (90.6, 34.9, 90)                        # 1 µF VDD
P["C17"] = (92.6, 34.9, 90)                        # 10 µF VDD
P["C40"] = (88.8, 45.2, 90)                        # 10 nF VIO (1)
P["C19"] = (90.6, 45.2, 90)                        # 1 µF VIO
P["R37"] = (90.6, 38.5, 90)                        # pull-up do EN/FLT
P["C20"] = (90, 64, 90)                            # ISO7762 lado 1
P["X1"] = (96, 62, 0)
P["R62"] = (100.5, 62, 0)
P["C35"] = (96, 66, 0)
P["U5"] = (112, 78, 90)                            # ADC de corrente: entradas embaixo e à esquerda, SPI em cima
filtro_h("R40", "R41", "C22", 99, 75)              # I0 (pinos 29–30, à esquerda)
filtro_h("R44", "R45", "C23", 99, 79)              # I1
filtro_v("R48", "R49", "C24", 104.5, 86)           # I2 (1–2, embaixo)
filtro_v("R52", "R53", "C25", 108.5, 86)           # I3
filtro_v("R57", "R58", "C33", 112.5, 86)           # I4 = referência
filtro_v("R60", "R61", "C34", 116.5, 86)           # I5 = NTC
P["C28"] = (104.5, 76, 90)                         # +3V3 (DVDD) 1 µF
P["C29"] = (106.3, 76, 90)                         # +3V3 100 nF
P["C30"] = (109, 71.5, 90)                         # CAP
P["C27"] = (117.3, 76, 90)                         # AVDD 100 nF
P["C45"] = (117.3, 80.2, 90)                       # REFIN (pino 14) 100 nF
P["C26"] = (119.5, 76, 90)                         # AVDD 10 µF
P["FB3"] = (119.5, 72, 90)
P["U6"] = (126, 82, 0)                             # ADR4525 da corrente
P["C31"] = (121.4, 82.64, 270)                     # entrada (AVDD_I) 100 nF, entre os pinos 2 e 4 (GND)
P["C32"] = (131.0, 83.4, 270)                      # saída (REF_I) 1 µF, ao lado do pino 6
P["RN2"] = (126.2, 90.9, 0)                        # LT5400 da corrente
P["R59"] = (123, 93.5, 0)
P["TH2"] = (120, 102, 90)                          # NTC da corrente entre as entradas
# Entradas de corrente na borda de baixo: conector do chicote do M8, ESD e polarização por coluna.
for k, xc in enumerate((96, 112, 128, 144)):
    P[f"J{6 + k}"] = (xc - 3.0, H - 8, 0)          # JST PH do chicote do M8: pinos 1–4 da esquerda para a direita
    for i in range(3):                             # ESD dos pinos 1 (+), 2 (−) e 3 (ID)
        P[f"D{1 + 3 * k + i}"] = (xc - 3.81 + 2.54 * i, H - 13, 0)
    P[f"R{38 + 4 * k}"] = (xc - 2, H - 18, 90)     # 100 kΩ das duas pernas
    P[f"R{39 + 4 * k}"] = (xc + 2, H - 18, 90)
# Identificação dos sensores e host.
P["U7"] = (138, 80, 0)                             # DS2484
P["C36"] = (138, 75.5, 0)
P["U8"] = (148, 80, 0)                             # PCA9536
P["C37"] = (148, 75.5, 0)
P["U9"] = (140, 90, 0)                             # TMUX1108
P["C38"] = (146, 90, 90)
P["R69"] = (134, 90, 90)                           # pull-down do EN do multiplexador
# J10 de 90° (2026-12-10): corpo encostado na borda y = 0 e os pinos 6 mm para fora dela. Na caixa
# essa borda fica de frente para o vão entre a placa 02 e a bateria; o pino 1 em x = 123 põe o plugue
# (≈ 25 mm) todo abaixo do fim da nervura isolante da tampa (caixa.scad).
P["J10"] = (123, 6.6, 90)
for i, ref in enumerate(("R63", "R64", "R65", "R66", "R67", "R68")):
    P[ref] = (124.5 + 3.0 * i, 11.5, 90)          # pull-ups do CS, ~SYNC, ~DRDY e I2C, logo abaixo do J10

missing = sorted(set(comps) - set(P))
assert not missing, missing
extra = sorted(set(P) - set(comps))
assert not extra, extra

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
    fp.SetExcludedFromBOM(False)  # todo símbolo está na lista de material (a ilha de fio dos bornes vem marcada fora)
    if c["ds"]:
        fp.GetField(pcbnew.FIELD_T_DATASHEET).SetText(c["ds"])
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
# Ranhuras fresadas na barreira, fora dos corpos dos isoladores (U3: 40 ± 6,4; U4: 60 ± 5,2).
for y1, y2 in ((3, 32.5), (47.5, 53.8), (66.2, H - 3)):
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

COBRE = (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)


def regra(nome, x1, y1, x2, y2, layers=COBRE, trilhas=True):
    """Área de regra sem plano nem via; sem trilha também, se trilhas=True."""
    ka = pcbnew.ZONE(board)
    ka.SetIsRuleArea(True)
    ka.SetDoNotAllowTracks(trilhas)
    ka.SetDoNotAllowVias(True)
    ka.SetDoNotAllowZoneFills(True)
    ka.SetDoNotAllowPads(False)
    ka.SetDoNotAllowFootprints(False)
    ka.SetZoneName(nome)
    ls = pcbnew.LSET()
    for layer in layers:
        ls.AddLayer(layer)
    ka.SetLayerSet(ls)
    ol = ka.Outline()
    ol.NewOutline()
    for x, y in [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]:
        p = mm(x, y)
        ol.Append(p.x, p.y)
    board.Add(ka)


# Faixa da barreira: nada de cobre, trilha ou via em nenhuma camada.
regra("barreira de isolação", XB - BAR, 0, XB + BAR, H)
# ISOW7741: nenhum metal a menos de 4 mm dos pinos 11 (GND2) e 12 (VISOOUT), fora o
# desacoplamento (datasheet, 12.1). Sem plano nem via em camada nenhuma; trilha só em
# F.Cu, que é onde ficam as ligações do C41/C42/C14 e das ferrites.
ISOW_ZONA = (68.9, 31.0, XB - BAR, 38.3)
regra("ISOW7741 sem plano", *ISOW_ZONA, trilhas=False)
regra("ISOW7741 sem trilha interna", *ISOW_ZONA, layers=COBRE[1:])


def pads_hv(fileira):
    """Contorno dos pads de alta tensão de uma fase: o borne e os pads L*_IN/L*_H1–H3."""
    xs, ys = [], []
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            n = pad.GetNetname()
            if n == f"/{fileira}_IN" or re.fullmatch(rf"/{fileira}_H\d", n):
                bb = pad.GetBoundingBox()
                xs += [pcbnew.ToMM(bb.GetLeft()) - OX, pcbnew.ToMM(bb.GetRight()) - OX]
                ys += [pcbnew.ToMM(bb.GetTop()) - OY, pcbnew.ToMM(bb.GetBottom()) - OY]
    assert xs, fileira
    return min(xs), min(ys), max(xs), max(ys)


# Divisores: sem plano nem área de cobre a menos de HV_FOLGA dos pads de alta tensão, em
# todas as camadas. As trilhas da fase passam (trilhas=False); as vias não.
for fase in ("L1", "L2", "L3", "PE"):
    x1, y1, x2, y2 = pads_hv(fase)
    regra(f"alta tensão {fase}", max(0.0, x1 - HV_FOLGA), y1 - HV_FOLGA, x2 + HV_FOLGA, y2 + HV_FOLGA,
          trilhas=False)
# Furos de fixação do lado da rede (H1, H3): a cabeça do parafuso fica sobre a placa.
for x, y in ((3.5, 3.5), (3.5, H - 3.5)):
    regra("furo do lado da rede", max(0.0, x - FURO_LIVRE), max(0.0, y - FURO_LIVRE),
          x + FURO_LIVRE, min(H, y + FURO_LIVRE))

txt = pcbnew.PCB_TEXT(board)
txt.SetText("PERIGO: LADO DA REDE (ISOLADO) — não tocar com a placa energizada")
txt.SetPosition(mm(40, H - 2.5))
txt.SetLayer(pcbnew.F_SilkS)
txt.SetTextSize(pcbnew.VECTOR2I_MM(1.0, 1.0))
board.Add(txt)

pcbnew.SaveBoard(PCB, board)
if len(sys.argv) > 3:
    print("DSN", pcbnew.ExportSpecctraDSN(board, sys.argv[3]))
print("ok", len(comps), "componentes,", len(netnames), "redes")
