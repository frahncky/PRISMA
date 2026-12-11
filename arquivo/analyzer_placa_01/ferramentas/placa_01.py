"""Placa 01 — Alimentação: monta a PCB (4 camadas) a partir da netlist do esquema.

Rodar com o Python do KiCad (gerar_pcb.py faz isso):
    python.exe placa_01.py <netlist> <pcb> [<dsn>]

Carrega os footprints, liga as redes aos pads, posiciona (tabela P), desenha o
contorno e os planos internos (In1 = GND, In2 = SYS) e exporta o DSN do Freerouting.
O soquete do ESP32-S3-DevKitC-1 vem da biblioteca do projeto (PRISMA.pretty, gravada por
esquema_01.py ao lado do esquema, que é a pasta da PCB).

Na caixa (caixa/caixa.scad) a placa fica girada 180°: a borda de cima daqui (y = 0) é a de
baixo lá, de frente para a bateria; a de baixo daqui (y = 90) fica junto da parede de cima.
"""
import math, os, re, sys
import pcbnew

from kicad_env import FOOTPRINTS as KI
import cobre_fixo_01
NET, PCB = sys.argv[1], sys.argv[2]
W, H = 120.0, 90.0          # contorno da placa (mm)
OX, OY = 50.0, 50.0         # origem do contorno na folha
LOCAL = os.path.join(os.path.dirname(os.path.abspath(PCB)), "PRISMA.pretty")
U3_DX = cobre_fixo_01.U3_DX  # o boost +5V_AUX (U3 e vizinhos) abriu espaço para o ESP32 (2026-12-10)

# ---------- netlist (S-expression simples) ----------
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
        if find(f, "name") and find(f, "name")[0][1] == "Datasheet" and len(f) > 2 and isinstance(f[2], str):
            ds = f[2]
    comps[ref] = dict(value=find(comp, "value")[0][1], fp=find(comp, "footprint")[0][1],
                      tstamp=find(comp, "tstamps")[0][1], ds=ds)
padnet = {}
netnames = []
for net in find(find(root, "nets")[0], "net"):
    name = find(net, "name")[0][1]
    netnames.append(name)
    for node in find(net, "node"):
        padnet[(find(node, "ref")[0][1], find(node, "pin")[0][1])] = name

# ---------- posicionamento (mm a partir do canto superior esquerdo; rot em graus) ----------
P = {
    # entradas
    "J1": (4.5, 14, 270), "R1": (15, 8, 0), "R2": (15, 11, 0), "D1": (18, 18, 270),
    "J2": (12, 40, 0), "F1": (24, 34, 0), "D2": (25, 40.3, 270),
    "Q3": (32, 15, 180), "Q4": (40, 15, 0), "Q1": (32, 29, 180), "Q2": (40, 29, 0),
    # carregador
    "U1": (56, 25, 0),
    "C5": (44.6, 25.5, 0), "C6": (44.6, 28.6, 0), "C7": (44.1, 31.3, 0),
    "C8": (51.0, 19.9, 90), "C9": (48.7, 19.9, 90), "C10": (46.4, 19.9, 90), "C11": (54.35, 20.95, 90),
    "L1": (57, 15, 0), "C1": (51.4, 15.0, 90), "C2": (61.2, 20.9, 90),
    "C3": (52.2, 27.3, 90), "C4": (60.5, 27.5, 0),
    "C12": (64.7, 18.5, 90), "C13": (67.2, 18.5, 90), "C14": (69.7, 18.5, 90), "C15": (72.2, 18.5, 90),
    "C16": (74.7, 18.5, 90), "C17": (62.8, 18.6, 90), "C18": (63.3, 22.1, 90), "C19": (65.9, 22.1, 90),
    "R3": (63, 27.5, 90), "R4": (65.5, 27.5, 90), "R5": (65.5, 30.5, 90), "R6": (68, 27.5, 90), "R7": (68, 30.5, 90),
    # bateria: XT30 (J3) e NTC (J4) de 90° na borda y = 0, de frente para a bateria na caixa; o
    # BAT_PACK vai do J3 ao F2 por uma área de cobre (cobre_fixo_01.py) e o R8 sente junto do J3
    "J3": (84, 11.5, 0), "F2": (97, 18, 270), "R8": (89, 15.3, 0), "J4": (71.4, 5.3, 180),
    # host e estado. J5: soquete do ESP32-S3-DevKitC-1 (origem no J1-1), girado 180°: a antena passa
    # 5,8 mm da borda y = 90 (sem cobre sob ela) e a USB do DevKit fica para y = 26,6. Entre as barras
    # (x 37 a 56) cabe o que tiver menos de 11 mm de altura.
    "J5": (58.23, 88.0, 180), "R9": (103, 47, 90), "R10": (105.5, 47, 90), "R11": (108, 47, 90),
    "R12": (103, 52, 90), "R13": (95, 42, 90), "D3": (95, 47, 90), "SW1": (97, 56, 0),
    # 90°, na borda y = 0: J8 (cabo 2×8 até o J10 da placa 02; o corpo encosta na borda e os pinos
    # passam 6 mm dela) e J9 (botão de painel, QON)
    "J8": (90.6, 6.6, 90), "J9": (21.5, 5.3, 180),
    # boost +5V_HMI (U2)
    "U2": (26, 62, 0), "L2": (26, 53, 270), "C20": (29.2, 59.4, 90), "R14": (22.8, 59.1, 90),
    "C21": (22.7, 61.45, 180), "R15": (19.4, 61.6, 90), "R16": (19.4, 65.0, 90), "R17": (17.4, 61.6, 90),
    "C22": (17.4, 65.0, 90), "R18": (32.6, 63.4, 90),
    "C23": (18.2, 50.5, 180), "C24": (18.2, 54.0, 180), "C25": (30.8, 63.4, 90),
    "C26": (24.2, 68.0, 90), "C27": (27.8, 68.0, 90), "C28": (24.2, 73.2, 90), "C29": (27.8, 73.2, 90), "C30": (26, 64.6, 180),
    # J6/J7 (bornes de 13,8 mm) à esquerda do soquete do ESP32, entre o furo H3 e a barra J3 do DevKit
    "J6": (10.3, 84, 0), "J7": (21.8, 84, 0),
    # boost +5V_AUX (U3): posições da rev B deslocadas de U3_DX para a direita, longe da barra J1 do DevKit
    **{r: (x + U3_DX, y, a) for r, (x, y, a) in {
        "U3": (64, 62, 0), "L3": (64, 53, 270), "C31": (67.2, 59.4, 90), "R19": (60.8, 59.1, 90),
        "C32": (60.7, 61.45, 180), "R20": (57.4, 61.6, 90), "R21": (57.4, 65.0, 90), "R22": (55.4, 61.6, 90),
        "C33": (55.4, 65.0, 90), "R23": (70.6, 63.4, 90),
        "C34": (56.2, 50.5, 180), "C35": (56.2, 54.0, 180), "C36": (68.8, 63.4, 90),
        "C37": (62.2, 68.0, 90), "C38": (65.8, 68.0, 90), "C39": (62.2, 73.2, 90), "C40": (64, 64.6, 0)}.items()},
    # liga/desliga, LDO, saídas auxiliares
    "SW2": (98, 72, 0), "R24": (92, 72, 90),
    "U4": (86, 62, 0), "C41": (83.1, 61.22, 270), "C42": (88.9, 61.83, 270), "R25": (95, 62, 90), "D4": (95, 66, 90),
    # rev B: RTC com bateria (bloco 8 do esquema_01.py). O DS3231 longe dos indutores e do BQ25798
    # (o TCXO compensa pela temperatura do próprio chip); a pilha no único vão de 24 × 21 mm.
    "BT1": (82, 37.5, 0), "U5": (102, 34, 0), "C43": (95.2, 30.8, 90), "C44": (108.8, 32.1, 90),
}
missing = sorted(set(comps) - set(P))
assert not missing, missing

board = pcbnew.LoadBoard(PCB)
for fp in list(board.GetFootprints()):
    board.Remove(fp)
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
    fp = pcbnew.FootprintLoad(LOCAL if lib == "PRISMA" else f"{KI}/{lib}.pretty", name)
    assert fp is not None, c["fp"]
    fp.SetReference(ref)
    fp.SetValue(c["value"])
    fp.SetFPIDAsString(c["fp"])
    fp.SetPath(pcbnew.KIID_PATH("/" + c["tstamp"]))
    if c["ds"]:
        fp.GetField(pcbnew.FIELD_T_DATASHEET).SetText(c["ds"])
    x, y, rot = P[ref]
    fp.SetPosition(mm(x, y))
    fp.SetOrientationDegrees(rot)
    for pad in fp.Pads():
        n = padnet.get((ref, pad.GetNumber()))
        if n:
            pad.SetNet(nets[n])
    if ref == "BT1":
        # Os dois pads "+" do suporte são o mesmo clipe: ligados por dentro, sem trilha.
        fp.SetDuplicatePadNumbersAreJumpers(True)
    if ref.startswith("Q"):
        # O footprint VSON NexFET traz folga local de 0,15 mm, mas seus pads S/G ficam a
        # 0,14 mm entre si: 0,12 mm só neste footprint (fabricantes aceitam >= 0,1 mm).
        fp.SetLocalClearance(pcbnew.FromMM(0.12))
    fp.Value().SetVisible(False)
    board.Add(fp)

# furos de fixação M3 nos cantos
for i, (x, y) in enumerate([(3.5, 3.5), (W - 3.5, 3.5), (3.5, H - 3.5), (W - 3.5, H - 3.5)]):
    fp = pcbnew.FootprintLoad(f"{KI}/MountingHole.pretty", "MountingHole_3.2mm_M3")
    fp.SetReference(f"H{i + 1}")
    fp.SetPosition(mm(x, y))
    fp.Value().SetVisible(False)
    fp.SetBoardOnly(True)
    fp.SetExcludedFromBOM(True)
    fp.SetExcludedFromPosFiles(True)
    board.Add(fp)

# contorno
rect = pcbnew.PCB_SHAPE(board)
rect.SetShape(pcbnew.SHAPE_T_RECT)
rect.SetStart(mm(0, 0))
rect.SetEnd(mm(W, H))
rect.SetLayer(pcbnew.Edge_Cuts)
rect.SetWidth(pcbnew.FromMM(0.1))
board.Add(rect)

def zone(layer, net, prio, margin=0.5):
    zn = pcbnew.ZONE(board)
    zn.SetLayer(layer)
    zn.SetNetCode(nets[net].GetNetCode())
    zn.SetAssignedPriority(prio)
    zn.SetMinThickness(pcbnew.FromMM(0.2))
    zn.SetLocalClearance(pcbnew.FromMM(0.3))
    zn.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    ol = zn.Outline()
    ol.NewOutline()
    for x, y in [(margin, margin), (W - margin, margin), (W - margin, H - margin), (margin, H - margin)]:
        p = mm(x, y)
        ol.Append(p.x, p.y)
    board.Add(zn)
    return zn

def keepout_pilha(ref, raio, lado):
    """Sem trilha nem via em F.Cu sob a pilha: a face de baixo da CR2032 é o "−" e só a
    máscara a separaria das trilhas. O miolo já é o pad "−" (quadrado de lado 2·lado, GND);
    faltam as quatro faixas entre os lados do quadrado e a borda da pilha. São quatro
    segmentos de círculo: o Freerouting descarta a área proibida que contém o centro de um
    pad SMD, e nenhum segmento contém (os pads "+" ficam fora do raio). O GND pode encher."""
    pos = board.FindFootprintByReference(ref).GetPosition()
    meio = math.acos(lado / raio)            # meia abertura do segmento
    for k in range(4):
        zn = pcbnew.ZONE(board)
        zn.SetIsRuleArea(True)
        zn.SetLayer(pcbnew.F_Cu)
        zn.SetDoNotAllowTracks(True)
        zn.SetDoNotAllowVias(True)
        zn.SetDoNotAllowPads(False)
        zn.SetDoNotAllowFootprints(False)
        zn.SetDoNotAllowZoneFills(False)
        ol = zn.Outline()
        ol.NewOutline()
        eixo = k * math.pi / 2
        for i in range(13):                  # arco da borda da pilha; a corda fecha no lado do pad
            a = eixo - meio + 2 * meio * i / 12
            ol.Append(pos.x + pcbnew.FromMM(raio * math.cos(a)), pos.y + pcbnew.FromMM(raio * math.sin(a)))
        board.Add(zn)

if "BT1" in comps:
    keepout_pilha("BT1", 10.3, 8.95)  # CR2032 Ø 20 mm + 0,3 mm; pad "−" de 17,8 mm (corda 0,05 mm fora)


def keepout_corpo(ref, meia_x, meia_y):
    """Sem trilha nem via em F.Cu sob o corpo do CI (entre as fileiras de pads). DS3231:
    "Avoid running signal traces under the package, unless a ground plane is placed
    between the package and the signal line" (datasheet 19-5170, Rev 10). Em B.Cu a In1
    (GND) fica no meio, então lá pode. O retângulo não contém pad: o Freerouting o respeita."""
    fp = board.FindFootprintByReference(ref)
    pos, rot = fp.GetPosition(), fp.GetOrientationDegrees() % 180
    hx, hy = (meia_x, meia_y) if rot == 0 else (meia_y, meia_x)
    zn = pcbnew.ZONE(board)
    zn.SetIsRuleArea(True)
    zn.SetLayer(pcbnew.F_Cu)
    zn.SetDoNotAllowTracks(True)
    zn.SetDoNotAllowVias(True)
    zn.SetDoNotAllowPads(False)
    zn.SetDoNotAllowFootprints(False)
    zn.SetDoNotAllowZoneFills(False)   # o GND de F.Cu pode encher: é plano, não sinal
    zn.SetZoneName(f"sem sinal sob o {ref}")
    ol = zn.Outline()
    ol.NewOutline()
    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        ol.Append(pos.x + pcbnew.FromMM(sx * hx), pos.y + pcbnew.FromMM(sy * hy))
    board.Add(zn)


if "U5" in comps and comps["U5"]["fp"].endswith("SOIC-16W_7.5x10.3mm_P1.27mm"):
    keepout_corpo("U5", 3.4, 5.15)    # DS3231SN: pads a partir de 3,625 mm do centro; corpo 10,3 mm

# planos: In1 = GND inteiro; In2 = SYS (barramento de 3,5-4,2 V que alimenta os dois boosts)
board.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)
board.SetLayerType(pcbnew.In2_Cu, pcbnew.LT_POWER)
zone(pcbnew.In1_Cu, "GND", 0)
zone(pcbnew.In2_Cu, "/SYS", 0)
# cobre de potência fixo (zonas e vias travadas) antes do Freerouting: cobre_fixo_01.py
cobre_fixo_01.aplicar(board)
pcbnew.SaveBoard(PCB, board)
if len(sys.argv) > 3:
    print("DSN", pcbnew.ExportSpecctraDSN(board, sys.argv[3]))
print("ok", len(comps), "componentes,", len(netnames), "redes")
