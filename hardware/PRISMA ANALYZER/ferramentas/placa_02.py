"""Placa 02 — Medição, rev C: monta a PCB (4 camadas) a partir da netlist de esquema_02.py.

Rodar com o Python do KiCad (gerar_pcb.py 02 faz isso):
    python.exe placa_02.py <netlist> <pcb> [<dsn>]

A placa é a única placa própria do aparelho e encaixa no Raspberry Pi 5 como HAT
(caixa/conceito_hat_7.md). As medidas saem do estudo da caixa:
  * 186 × 118 mm; o Pi fica embaixo, parafusado na tela, e a placa nos quatro furos dele
    (M2,5, 58 × 49 mm). A barra fêmea de 40 pinos (J10) fica na face de BAIXO.
  * Coordenadas desta placa: vista pela face dos componentes, que olha para a tampa de trás.
    É o espelho da vista de frente do estudo: x_placa = 191 − x_frente, y_placa = y_frente − 4,5.
  * O Pi ocupa x 28,7–116,7 e y 31–87 (com a Ethernet). A barreira começa na borda dele
    (x 116,7) e o lado da rede vai até a borda direita: 62 mm (na rev B eram 78,6).

Disposição:
  * lado da rede: ADC de tensão (U1), ADR4525 e isoladores no alto, com a mesma disposição
    da rev B girada 180° em volta do U1 (lá a rede ficava à esquerda); divisores em quatro
    colunas verticais (L1, L2, L3, PE), com a perna baixa em cima, perto do ADC, e o fio do
    borne embaixo, na folga entre os bornes N e PE da parede da caixa;
  * ESP32-S3-WROOM-1 no alto, com a antena na borda de cima, entre a medição de corrente e
    os isoladores; nada de cobre embaixo nem dos lados da antena (área de regra);
  * medição de corrente no canto de cima à esquerda, fora do Pi: JST de 90° na borda de cima
    (os M8 ficam na parede de cima da caixa), ESD e polarização logo abaixo de cada JST e o
    ADC de corrente (U5) com os filtros juntos dos pinos;
  * embaixo da barra de 40 pinos: regulador de 3,3 V, EEPROM do HAT e o conector da tela.
  Nenhuma peça de furo passante sobre o Pi (os pinos sairiam embaixo, a 2 mm do cooler e das
  USB): só a própria barra J10.

Barreira: os pads dos isoladores começam a 3,625 mm do centro, então a faixa sem cobre
fica em 2 × 3,6 mm (7,2 mm entre as áreas de cobre). rota.py lê a faixa da área de regra
"barreira de isolação" desta placa e acha de que lado fica o GND_ISO.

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
W, H = 186.0, 118.0
OX, OY = 50.0, 50.0
# Pi 5 (desenho RP-008347) nesta placa: furos de 58 × 49 mm e barra de 40 pinos centrada entre
# os furos de baixo. Pino 1 do lado da borda direita do Pi; fileira dos pares (5 V) para fora.
PI_FUROS = [(55.21, 34.5), (113.21, 34.5), (55.21, 83.5), (113.21, 83.5)]
PI_BORDA = 116.71      # borda do Pi do lado da rede
PINO1 = (108.34, 82.23)
XB = PI_BORDA + 3.6    # centro da barreira (isoladores), encostada no Pi
BAR = 3.6              # meia largura da faixa sem cobre (pads dos isoladores começam em 3,625)
SLOT = 0.75            # meia largura da ranhura fresada
HV_FOLGA = 3.0         # pads de fase e nós H1–H3 até qualquer plano ou área de cobre
FURO_LIVRE = 5.0       # meia largura do quadrado sem cobre em volta dos furos do lado da rede
ESP = (90.0, 12.75)    # centro do ESP32-S3-WROOM-1 (18 × 25,5 mm); antena na borda y = 0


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


def filtro_h(rp, rn, c, x, y, d=None):
    """Filtro de um canal com o par na horizontal: R+ em cima, R− embaixo, C à direita."""
    d = P if d is None else d
    d[rp], d[rn], d[c] = (x, y, 0), (x, y + 1.8, 0), (x + 3.2, y + 0.9, 90)


def filtro_v(rp, rn, c, x, y, d=None):
    """Filtro de um canal com o par na vertical: R+ à esquerda, R− à direita, C embaixo."""
    d = P if d is None else d
    d[rp], d[rn], d[c] = (x, y, 90), (x + 1.8, y, 90), (x + 0.9, y + 3.2, 0)


# --- ADC de tensão, referência e isoladores: posições da rev B, giradas 180° em volta do U1 ---
# Na rev B o U1 ficava em (66, 50) com a barreira à direita (x = 82); aqui ela fica à esquerda,
# 16 mm antes do U1, como lá. O giro mantém as distâncias que vieram dos datasheets (desacoplamento
# do ISOW7741 a < 1 mm dos pinos, filtros junto dos pinos do ADC).
U1_REV_B, U1 = (66.0, 50.0), (XB + 16.0, 35.0)
B = {}
B["U1"] = (66, 50, 0)
filtro_h("R6", "R7", "C1", 59, 38, B)              # V0 (pinos 29–30)
filtro_h("R13", "R14", "C2", 65, 38, B)            # V1 (31–32)
filtro_h("R20", "R21", "C3", 56, 43, B)            # V2 (1–2)
filtro_h("R27", "R28", "C4", 56, 46.8, B)          # V3
filtro_h("R32", "R33", "C12", 56, 50.6, B)         # V4 = referência
filtro_h("R35", "R36", "C13", 56, 54.4, B)         # V5 = NTC
B["C6"] = (68, 55.6, 0)                            # AVDD 100 nF
B["C44"] = (64.5, 55.6, 0)                         # REFIN (pino 14) 100 nF
B["C5"] = (68, 58, 0)                              # AVDD 10 µF
B["FB1"] = (64, 58, 0)
B["C8"] = (67.25, 44.2, 90)                        # VISO (DVDD, pino 26) 100 nF
B["C7"] = (74.4, 38.55, 180)                       # VISO 1 µF no pino 14 do U3 (VISO), ao lado do GND_ISO (15)
B["C9"] = (72.5, 48, 90)                           # CAP
B["U2"] = (60, 67, 0)                              # ADR4525 (referência do canal 4)
B["C10"] = (54.5, 68, 90)
B["C11"] = (66, 67, 90)
B["RN1"] = (61.2, 72.8, 0)                         # LT5400: divisor casado da referência
B["R34"] = (58, 75.5, 0)                           # 47 kΩ do NTC
B["U3"] = (82, 40, 180)                            # ISOW7741 (aqui: rotação 0, lado 1 = sistema à esquerda)
B["U4"] = (82, 60, 180)                            # ISO7762
# ISOW7741, como na Figura 12-1 do datasheet: 10 nF 0402 a < 1 mm dos pinos, depois
# 1 µF e 10 µF; no lado 2, ferrites no VISOOUT e no GND2 fora da área de 4 mm (ISOW_ZONA).
B["C41"] = (75.2, 34.9, 90)                        # 10 nF VISOOUT (12) / GND2 (11)
B["C46"] = (75.2, 36.8, 270)                       # 10 nF VISOOUT (12) / GND2 (13)
B["C42"] = (73.4, 34.9, 90)                        # 1 µF VISOOUT
B["C14"] = (71.2, 34.9, 90)                        # 10 µF VISOOUT
B["FB2"] = (67.8, 35.6, 180)                       # VISOOUT -> VISO
B["FB4"] = (67.8, 34.0, 180)                       # GND2 -> GND_ISO
B["C43"] = (75.2, 46.2, 90)                        # 10 nF VISOIN (20)
B["C15"] = (73, 51.5, 0)                           # VISO 10 µF
B["C16"] = (73, 53.5, 0)                           # VISO 1 µF
B["C21"] = (74, 64, 90)                            # ISO7762 lado 2
B["C39"] = (88.8, 34.9, 90)                        # 10 nF VDD (9) / GND1 (10)
B["C18"] = (90.6, 34.9, 90)                        # 1 µF VDD
B["C17"] = (92.6, 34.9, 90)                        # 10 µF VDD
B["C40"] = (88.8, 45.2, 90)                        # 10 nF VIO (1)
B["C19"] = (90.6, 45.2, 90)                        # 1 µF VIO
B["R37"] = (90.6, 38.5, 90)                        # pull-up do EN/FLT
B["C20"] = (90, 64, 90)                            # ISO7762 lado 1
for ref, (x, y, rot) in B.items():
    P[ref] = (U1[0] + U1_REV_B[0] - x, U1[1] + U1_REV_B[1] - y, (rot + 180) % 360)
assert abs(P["U3"][0] - XB) < 1e-6 and abs(P["U4"][0] - XB) < 1e-6
ISOW_ZONA = (XB + BAR, P["U3"][1] + 1.7, XB + BAR + 9.5, P["U3"][1] + 9.0)   # pinos 11 e 12 do U3

# --- divisores: quatro colunas; perna baixa (2,10 kΩ) em cima, fio do borne embaixo ---
# Na coluna, de cima para baixo: 2,10 kΩ, MELF 4 (DIV–H3), 3, 2, 1 (H1–IN) e o fio do borne.
# MELF a 7,6 mm (os pads vizinhos são da mesma rede); colunas a 8 mm: 5,4 mm entre fases.
for k, xc in enumerate((155, 163, 171, 179)):      # L1, L2, L3, PE
    b = 1 + 7 * k                                  # R1–R7 (L1), R8–R14 (L2), R15–R21 (L3), R22–R28 (PE)
    P[f"R{b + 4}"] = (xc, 53.5, 90)                # 2,10 kΩ: pino 1 (DIV) embaixo
    for i in range(4):
        P[f"R{b + i}"] = (xc, 81.9 - 7.6 * i, 90)  # 499 kΩ MELF: pino 1 (lado da fase) embaixo
    P[f"J{2 + k}"] = (xc, 87.5, 0)                 # fio do borne, na folga entre os bornes N e PE
P["J1"] = (147, 87.5, 0)                           # N = GND_ISO
P["TH1"] = (167, 49, 0)                            # NTC da tensão, entre as colunas, acima das pernas baixas

# --- oscilador: entre o ESP e o ISO7762 ---
P["X1"] = (109, 15, 0)
P["C35"] = (109, 11.5, 0)
P["R62"] = (110, 19.5, 0)

# --- medição de corrente (canto de cima à esquerda, fora do Pi) ---
# JST de 90° com a abertura para a borda de cima: pino 1 (+) à direita, 4 (GND) à esquerda.
# Da esquerda para a direita IN, IC, IB, IA (na vista de frente da caixa fica IA, IB, IC, IN).
for k, xp in enumerate((54, 42, 30, 18)):          # J6 = IA (AIN0), J7 = IB, J8 = IC, J9 = IN (AIN3)
    P[f"J{6 + k}"] = (56 - 16 * k, 10, 0)  # M8 direto: passo 16 mm
    for i in range(3):                             # ESD dos pinos 1 (+), 2 (−) e 3 (ID)
        P[f"D{1 + 3 * k + i}"] = (xp - 2 * i, 24.5, 90)
    P[f"R{38 + 4 * k}"] = (xp, 27.6, 90)           # 100 kΩ das duas pernas
    P[f"R{39 + 4 * k}"] = (xp - 2, 27.6, 90)
P["TH2"] = (22, 27.6, 90)                          # NTC da corrente entre as entradas
P["U5"] = (36, 42, 0)                              # ADC de corrente: entradas em cima e à esquerda, SPI à direita
filtro_v("R44", "R45", "C23", 31.6, 31.2)          # I1 (pinos 31–32, em cima)
filtro_v("R40", "R41", "C22", 35.6, 31.2)          # I0 (29–30)
filtro_h("R48", "R49", "C24", 26, 37.5)            # I2 (1–2, à esquerda)
filtro_h("R52", "R53", "C25", 26, 41.2)            # I3
filtro_h("R57", "R58", "C33", 26, 44.9)            # I4 = referência
filtro_h("R60", "R61", "C34", 26, 48.6)            # I5 = NTC
P["C28"] = (39.6, 35.4, 90)                        # +3V3 (DVDD, pino 26) 1 µF
P["C29"] = (41.4, 35.4, 90)                        # +3V3 100 nF
P["C30"] = (42.4, 39.6, 90)                        # CAP (pino 24)
P["C45"] = (35.5, 48.6, 0)                         # REFIN (pino 14) 100 nF
P["C27"] = (38.6, 48.6, 90)                        # AVDD (pino 15) 100 nF
P["C26"] = (40.6, 48.6, 90)                        # AVDD 10 µF
P["FB3"] = (40.6, 52.6, 90)
P["U6"] = (16, 51, 0)                              # ADR4525 da corrente
P["C31"] = (16, 46.6, 0)                           # entrada (AVDD_I) 100 nF
P["C32"] = (21.2, 51, 90)                          # saída (REF_I) 1 µF
P["RN2"] = (16, 57, 0)                             # LT5400 da corrente
P["R59"] = (21.4, 57, 90)                          # 47 kΩ do NTC
# Identificação dos sensores: multiplexador junto dos JST, mestre 1-Wire e expansor ao lado.
P["U9"] = (64, 28, 0)                              # TMUX1108
P["C38"] = (64, 23.6, 0)
P["R69"] = (59, 28, 90)                            # pull-down do EN do multiplexador
P["U7"] = (72, 24, 0)                              # DS2484
P["C36"] = (72, 20.6, 0)
P["U8"] = (72, 33, 0)                              # PCA9536
P["C37"] = (72, 37.6, 0)

# --- ESP32-S3: antena na borda de cima; SPI da corrente pela esquerda, UART e I2C pela direita ---
P["U10"] = (ESP[0], ESP[1], 0)
P["C47"] = (77.4, 8.8, 180)                        # 22 µF no 3V3 (pino 2); 180°: o pad do 3V3 de frente para o pino
P["C48"] = (77.4, 10.9, 180)                       # 100 nF
P["R70"] = (77.4, 12.7, 0)                         # EN: 10 kΩ + 1 µF
P["C49"] = (77.4, 14.5, 0)
P["R71"] = (73.4, 13.6, 0)                         # 1 kΩ do GPIO4 do Pi
P["SW1"] = (72.4, 9.6, 0)                          # EN
for i, ref in enumerate(("R63", "R64", "R65", "R66")):
    P[ref] = (77.4, 16.4 + 1.8 * i, 0)             # pull-ups do CS_I, CS_V, ~SYNC e ~DRDY_I
for i, ref in enumerate(("R67", "R68", "R75", "R74")):
    P[ref] = (102.6, 8.6 + 1.8 * i, 0)             # pull-ups do I2C; 100 Ω da UART
P["R72"] = (102.6, 22.6, 0)                        # IO0: 10 kΩ ao +3V3 e 1 kΩ do GPIO5 do Pi
P["R73"] = (102.6, 24.4, 0)
P["SW2"] = (103.6, 28.6, 0)                        # BOOT

# --- embaixo da barra de 40 pinos: regulador, EEPROM do HAT e conector da tela ---
P["U11"] = (100, 96, 0)                            # BD33FC0WEFJ: 5 V do Pi -> +3V3
P["C53"] = (106.4, 90.6, 0)                        # 5 V junto dos pinos 2 e 4
P["C50"] = (105.6, 94.6, 90)                       # entrada
P["R76"] = (105.6, 99.4, 90)                       # pull-down do EN
P["C51"] = (94.4, 94.6, 90)                        # saída 22 µF
P["C52"] = (94.4, 98.8, 90)                        # saída 100 nF
P["U12"] = (75, 95, 0)                             # 24LC32: EEPROM do HAT+
P["C54"] = (75, 100.4, 0)
P["R77"] = (68.6, 94, 90)                          # 3,9 kΩ ID_SD
P["R78"] = (70.4, 94, 90)                          # 3,9 kΩ ID_SC
P["R79"] = (81.4, 94, 90)                          # WP ao 3,3 V do Pi
P["TP1"] = (81.4, 99, 0)                           # WP ao GND para gravar
P["J11"] = (90, 106, 270)                          # tela: pinos de 90°, cabo para a borda de baixo

# --- barra de 40 pinos do Pi (face de baixo): posição pelo pino 1, conferida pelos pinos 2 e 3 ---
P["J10"] = PINO1 + (0,)

# Áudio no canto inferior esquerdo, distante dos ADCs e da barreira.
P.update({"U13": (28, 101, 0), "U14": (12, 106, 0),
          "R80": (34, 101, 90), "R81": (17, 106, 90),
          "C55": (28, 96, 0), "C56": (32, 96, 0),
          "C57": (12, 101, 0), "J12": (28, 114, 0)})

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


def barra_do_pi(fp):
    """Vira a barra fêmea para a face de baixo e acha a rotação em que os pinos casam com os do Pi:
    o pino 2 (5 V) fica para fora da placa do Pi (+y) e o pino 3 na direção do pino 39 (−x)."""
    fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    for rot in (0, 90, 180, 270):
        fp.SetOrientationDegrees(rot)
        pad = {p.GetNumber(): p.GetPosition() for p in fp.Pads()}
        d2, d3 = pad["2"] - pad["1"], pad["3"] - pad["1"]
        if (abs(d2.x), d2.y > 0, abs(d3.y), d3.x < 0) == (0, True, 0, True):
            break
    else:
        raise SystemExit("barra do Pi: nenhuma rotação casa com a pinagem")
    fp.SetPosition(fp.GetPosition() + mm(*PINO1) - pad["1"])
    p39 = [p for p in fp.Pads() if p.GetNumber() == "39"][0].GetPosition()
    assert abs(pcbnew.ToMM(p39.x) - OX - (PINO1[0] - 19 * 2.54)) < 0.01


for ref, c in sorted(comps.items()):
    lib, name = c["fp"].split(":")
    libpath = str(__import__("pathlib").Path(NET).parent / "PRISMA.pretty") if lib == "PRISMA" else f"{KI}/{lib}.pretty"
    fp = pcbnew.FootprintLoad(libpath, name)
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
    if ref == "J10":
        barra_do_pi(fp)


def furo(ref, nome, x, y):
    fp = pcbnew.FootprintLoad(f"{KI}/MountingHole.pretty", nome)
    fp.SetReference(ref)
    fp.SetPosition(mm(x, y))
    fp.Value().SetVisible(False)
    fp.Reference().SetVisible(False)   # furo não precisa de nome na serigrafia (serigrafia.py não o desvia)
    fp.SetBoardOnly(True)
    fp.SetExcludedFromBOM(True)
    fp.SetExcludedFromPosFiles(True)
    board.Add(fp)


# M3 nos cantos (caixa) e M2,5 nos furos do Pi (espaçadores entre o Pi e esta placa).
CANTOS = [(3.5, 3.5), (W - 3.5, 3.5), (3.5, H - 3.5), (W - 3.5, H - 3.5)]
for i, (x, y) in enumerate(CANTOS):
    furo(f"H{i + 1}", "MountingHole_3.2mm_M3", x, y)
for i, (x, y) in enumerate(PI_FUROS):
    furo(f"H{i + 5}", "MountingHole_2.7mm_M2.5", x, y)


def rect(x1, y1, x2, y2, layer=pcbnew.Edge_Cuts, width=0.1):
    r = pcbnew.PCB_SHAPE(board)
    r.SetShape(pcbnew.SHAPE_T_RECT)
    r.SetStart(mm(x1, y1))
    r.SetEnd(mm(x2, y2))
    r.SetLayer(layer)
    r.SetWidth(pcbnew.FromMM(width))
    board.Add(r)


rect(0, 0, W, H)
# Ranhuras fresadas na barreira, fora dos corpos dos isoladores (U4: ± 5,2; U3: ± 6,4).
y3, y4 = P["U3"][1], P["U4"][1]
for y1, y2 in ((3, y4 - 5.7), (y4 + 5.7, y3 - 6.9), (y3 + 6.9, H - 3)):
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


SYSL = [(0.5, 0.5), (XB - BAR, 0.5), (XB - BAR, H - 0.5), (0.5, H - 0.5)]
ISO = [(XB + BAR, 0.5), (W - 0.5, 0.5), (W - 0.5, H - 0.5), (XB + BAR, H - 0.5)]
board.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)
board.SetLayerType(pcbnew.In2_Cu, pcbnew.LT_POWER)
poly_zone(pcbnew.In1_Cu, "/GND_ISO", ISO)
poly_zone(pcbnew.In1_Cu, "GND", SYSL)
poly_zone(pcbnew.In2_Cu, "/VISO", ISO)
poly_zone(pcbnew.In2_Cu, "/+3V3", SYSL)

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
regra("ISOW7741 sem plano", *ISOW_ZONA, trilhas=False)
regra("ISOW7741 sem trilha interna", *ISOW_ZONA, layers=COBRE[1:])
# Antena do ESP32-S3: sem cobre embaixo dela nem dos lados (o courtyard do footprint marca 15 mm),
# em camada nenhuma: a antena fica na borda de cima da placa.
regra("antena do ESP32-S3", ESP[0] - 24, 0, ESP[0] + 24, ESP[1] - 6.75)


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
    regra(f"alta tensão {fase}", x1 - HV_FOLGA, y1 - HV_FOLGA, min(W, x2 + HV_FOLGA), y2 + HV_FOLGA,
          trilhas=False)
# Furos de fixação do lado da rede (H2, H4): a cabeça do parafuso fica sobre a placa.
for x, y in ((W - 3.5, 3.5), (W - 3.5, H - 3.5)):
    regra("furo do lado da rede", x - FURO_LIVRE, max(0.0, y - FURO_LIVRE),
          min(W, x + FURO_LIVRE), min(H, y + FURO_LIVRE))

txt = pcbnew.PCB_TEXT(board)
txt.SetText("PERIGO: LADO DA REDE (ISOLADO) — não tocar com a placa energizada")
txt.SetPosition(mm(XB + BAR + (W - XB - BAR) / 2, H - 10))   # embaixo das colunas, longe do furo H4
txt.SetLayer(pcbnew.F_SilkS)
txt.SetTextSize(pcbnew.VECTOR2I_MM(1.0, 1.0))
board.Add(txt)

pcbnew.SaveBoard(PCB, board)
if len(sys.argv) > 3:
    print("DSN", pcbnew.ExportSpecctraDSN(board, sys.argv[3]))
print("ok", len(comps), "componentes,", len(netnames), "redes")
