"""Placa principal, rev H: monta a PCB (4 camadas) a partir da netlist de esquema_principal.py.

Rodar com o Python do KiCad (gerar_pcb.py faz isso):
    python.exe placa_principal.py <netlist> <pcb> [<dsn>]

A placa é a única placa própria do aparelho e fica atrás da tela CrowPanel Advance 7" P4
(placa_principal/REV_F.md):
  * 176,9 × 104 mm, cantos de raio 3 mm: o mesmo contorno e os mesmos quatro furos M3 da placa
    da CrowPanel (lidos do .brd da Elecrow), presos nela com espaçadores;
  * coordenadas desta placa: vista pela face dos componentes, que olha para a tampa traseira.
    A face de baixo olha para as costas da CrowPanel. Como as duas placas são vistas do mesmo
    lado, os pontos da CrowPanel caem aqui em x igual e y = 104 − y_Eagle.

Isolação: ilha da rede no canto de baixo à esquerda (decisão de 2026-12-12)
  A rede fica numa ilha cercada por um fosso contínuo de 7,2 mm sem cobre em todas as camadas,
  em L, com o canto arredondado (raio 5 mm por dentro, 12,2 mm por fora): a distância é a mesma
  em todo o contorno. Não há ranhura nem corte na placa (a ranhura da rev C deixava a placa
  frágil). Os pads dos isoladores começam a 3,625 mm do centro do fosso; a tabela mais
  conservadora pede 6,5 mm para isolação reforçada a 300 V. Margem extra, fora da placa
  (REV_F.md): verniz isolante na ilha, parede na tampa e folha de poliimida entre as placas.
  rota.py copia para as faces externas os contornos de GND e GND_ISO da In1 que este script
  desenha; assim o fosso vale para o cobre de fora também.

Disposição:
  * ilha (x < 78,4, y > 42): ADC de tensão (U1) e isoladores com o arranjo da rev B (rede à
    esquerda, sem giro), 23 mm mais abaixo. Rev H (REV_H.md): 4 bornes Cliff FCR7370 (L1, L2, L3, N;
    sem o PE) soldados na borda ESQUERDA da ilha, na face de baixo (a da CrowPanel), em y 97, 81, 65 e
    49: a gola sai pela face esquerda da caixa. Cada divisor é uma fileira à direita do borne da fase;
    a referência (ADR4525, LT5400) fica no alto da ilha, à direita do borne do N;
  * ESP32-S3-WROOM-1 com a antena na borda de cima (rádio desligado no produto; a área sem
    cobre fica para o desenvolvimento);
  * medição de corrente no canto de baixo à direita: o bloco da rev C girado 180°, com o ADC de
    corrente (U5) acima das proteções. Rev H: os M8 saíram para a placa de sensores (face direita da
    caixa); o J6 (IDC 2 × 8, face de baixo, perto da borda direita) recebe o cabo plano dela;
  * alimentação no canto de cima à direita: USB-C na borda de cima, BQ25895, boost da tela,
    buck-boost de 3,3 V, conectores da bateria, do NTC e do botão na borda direita;
  * relógio (DS3231 e pilha) à esquerda do ESP;
  * HMI: J10 (UART0_OUT) no canto de cima à esquerda, junto do J2 da CrowPanel; J11 (5 V) na
    borda direita;
  * nada de cobre sobre a antena do ESP32-C6 da CrowPanel (x 0–24, y 14–40), em camada nenhuma.

Alta tensão (revisão de 2026-12-09, REVISAO_PCB.md): nenhum plano ou área de cobre a menos de
HV_FOLGA dos pads de fase e dos nós H1–H3 dos divisores, em camada nenhuma (surto de 4 kV da
CAT III 300 V: 3,0 mm no ar pela IEC 60664-1, Tabela F.2). O vão dentro de cada MELF (2,8 mm,
≈ ¼ do surto) fica como está; a classe HV de gerar_pcb.py afasta as trilhas das outras redes.
Desde a rev G a placa não tem o furo da ilha (H3): o borne do L1 ocupa o canto.
"""
import math, re, sys
import pcbnew

from kicad_env import FOOTPRINTS as KI
NET, PCB = sys.argv[1], sys.argv[2]
W, H = 176.9, 104.0    # placa da CrowPanel Advance 7" V2.0
OX, OY = 50.0, 50.0
R_BORDA = 3.0          # raio dos cantos da placa
FUROS = [(3.0, 3.0), (W - 3.0, 3.0), (3.0, H - 3.0), (W - 3.0, H - 3.0)]   # M3, os mesmos da CrowPanel
BAR = 3.6              # meia largura do fosso sem cobre (pads dos isoladores começam em 3,625)
XB = 82.0              # centro do trecho vertical do fosso (isoladores)
YB = 38.4              # centro do trecho horizontal (rev G: 10 mm mais acima, para os bornes na borda)
XI, YI = XB - BAR, YB + BAR    # ilha: x < XI e y > YI
XL, YL = XB + BAR, YB - BAR    # baixa tensão: x > XL ou y < YL
R_ILHA = 5.0           # raio do canto da ilha; o lado de fora do fosso tem raio R_ILHA + 2·BAR
HV_FOLGA = 3.0         # pads de fase e nós H1–H3 até qualquer plano ou área de cobre
ESP = (100.0, 12.75)   # centro do ESP32-S3-WROOM-1 (18 × 25,5 mm); antena na borda y = 0
ANTENA_C6 = (0.0, 14.0, 24.0, 40.0)   # ESP32-C6-MINI da CrowPanel (IC1 em x 10,9, y 26,7)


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


def girar(bloco, cx, cy):
    """Copia um bloco para P girado 180° em volta de (cx, cy)."""
    for ref, (x, y, rot) in bloco.items():
        P[ref] = (2 * cx - x, 2 * cy - y, (rot + 180) % 360)


# --- ilha: ADC de tensão, referência e isoladores com as posições da rev B, DY mais abaixo ---
# Na rev B a rede também ficava à esquerda do fosso (x = 82), então nada gira: ficam as
# distâncias que vieram dos datasheets (desacoplamento do ISOW7741 a < 1 mm dos pinos, filtros
# junto dos pinos do ADC). Com DY = 23, o primeiro pino do U3 do lado da ilha fica dentro do
# canto arredondado dela.
DY = 23.0
B = {}
B["U1"] = (66, 50, 0)
filtro_h("R6", "R7", "C1", 59, 38, B)              # V0 (pinos 29–30)
filtro_h("R13", "R14", "C2", 65, 38, B)            # V1 (31–32)
filtro_h("R20", "R21", "C3", 56, 43, B)            # V2 (1–2)
# V3 (PE–N até a rev G): sem filtro, as entradas vão ao GND_ISO.
filtro_h("R32", "R33", "C12", 56, 50.6, B)         # V4 = referência
filtro_h("R35", "R36", "C13", 56, 54.4, B)         # V5 = NTC
B["C6"] = (68, 55.6, 0)                            # AVDD 100 nF
B["C44"] = (64.5, 55.6, 0)                         # REFIN (pino 14) 100 nF
B["C5"] = (68, 58, 0)                              # AVDD 10 µF
B["FB1"] = (64, 58, 0)
B["C8"] = (67.25, 44.2, 90)                        # VISO (DVDD, pino 26) 100 nF
B["C7"] = (74.4, 38.55, 180)                       # VISO 1 µF no pino 14 do U3 (VISO), ao lado do GND_ISO (15)
B["C9"] = (72.5, 48, 90)                           # CAP
B["U3"] = (82, 40, 180)                            # ISOW7741: lado 1 (sistema) à direita
B["U4"] = (82, 54, 180)                            # ISO7762 (rev G: 6 mm acima, longe do borne N)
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
B["C21"] = (74, 57, 90)                            # ISO7762 lado 2
B["C39"] = (88.8, 34.9, 90)                        # 10 nF VDD (9) / GND1 (10)
B["C18"] = (90.6, 34.9, 90)                        # 1 µF VDD
B["C17"] = (92.6, 34.9, 90)                        # 10 µF VDD
B["C40"] = (88.8, 45.2, 90)                        # 10 nF VIO (1)
B["C19"] = (90.6, 45.2, 90)                        # 1 µF VIO
B["R37"] = (90.6, 38.5, 90)                        # pull-up do EN/FLT
B["C20"] = (90, 57, 90)                            # ISO7762 lado 1
for ref, (x, y, rot) in B.items():
    P[ref] = (x, y + DY, rot)
assert P["U3"][0] == XB and P["U4"][0] == XB
# Pinos 11 (GND2) e 12 (VISOOUT) do U3: em cima, do lado da ilha.
ISOW_ZONA = (XI - 9.5, P["U3"][1] - 9.0, XI, P["U3"][1] - 1.7)

# --- bornes (rev H): Cliff FCR7370 na face de baixo, junto da borda esquerda da ilha; passo de 16 mm:
# 3,8 mm entre pads de bornes vizinhos. De cima para baixo na vista de frente (y do KiCad decrescente):
# L1, L2, L3, N. O N fica junto do fosso: os pads dele (GND_ISO) começam em y 42,9, dentro da ilha. Os pads
# do L1 vão até y 103,1 (borda: 104).
# Embutidos: o flange fica 12,5 mm para dentro da borda da placa (BORNE_DENTRO), e a ponta da gola (14 mm à
# frente do flange) fica 1 mm para dentro da face de fora da caixa: o plugue entra na caixa, nada fica saltado.
BORNE_DENTRO = 12.5
BORNE_X = -0.6 + BORNE_DENTRO                      # nível X do datasheet (face da frente do flange)
BORNES = {"J2": 97, "J3": 81, "J4": 65, "J1": 49}  # L1, L2, L3, N
for ref, yb in BORNES.items():
    P[ref] = (BORNE_X, yb, 90)                     # 90° e o espelho da face de baixo: a gola aponta para −x
FACE_B = set(BORNES) | {"J6"}                      # peças na face de baixo, viradas para a CrowPanel

# --- divisores: uma fileira por fase, à direita do borne; o MELF 1 (fase) junto do borne ---
# Com os bornes embutidos, a fileira em linha (34,5 mm) entraria nos filtros do ADC (x 54,5). A fileira fica
# em U: MELF 1 (IN–H1) e 4 (H3–DIV) deitados numa linha a yr ∓ 2,45 (s = −1: em cima; s = +1: embaixo), e
# MELF 2 (H1–H2) e 3 (H2–H3) em pé, com o H2 do outro lado. Pads de redes diferentes ficam a ≥ 2,75 mm (a
# folga da classe HV), e a perna baixa (2,10 kΩ) fica em pé junto do DIV, longe da linha. No L2 a linha fica
# embaixo, para a perna não cair nos filtros do ADC (x 54,5, y 76,7–80). As fileiras ficam a 16 mm.
for k, (yr, s) in enumerate(((97, -1), (81, 1), (65, -1))):  # L1, L2, L3
    b = 1 + 7 * k                                  # R1–R7 (L1), R8–R14 (L2), R15–R21 (L3)
    yl = yr + 2.45 * s                             # a linha dos MELF deitados
    P[f"R{b}"] = (35.8, yl, 0)                     # MELF 1: pino 1 (IN) à esquerda, junto do pad grande do borne
    P[f"R{b + 1}"] = (41.8, yr, 270 if s < 0 else 90)  # MELF 2: pino 1 (H1) do lado da linha
    P[f"R{b + 2}"] = (47.3, yr, 90 if s < 0 else 270)  # MELF 3: pino 2 (H3) do lado da linha
    P[f"R{b + 3}"] = (53.3, yl, 0)                 # MELF 4: pino 1 (H3) à esquerda
    P[f"R{b + 4}"] = (55.75, yl + 3.7 * s, 90 if s < 0 else 270)  # perna: pino 1 (DIV) junto do pad DIV
# Referência (ADR4525 e LT5400) e NTC no alto da ilha, à direita do borne do N e abaixo da fileira do L3.
P["U2"] = (42.5, 47, 0)
P["C10"] = (37, 48, 90)
P["C11"] = (48.5, 47, 90)
P["RN1"] = (45.9, 52.4, 0)
P["R34"] = (47.5, 55.6, 0)                         # 47 kΩ do NTC
P["TH1"] = (53.5, 55.6, 0)                         # NTC da tensão, junto da referência

# --- oscilador: embaixo do ISO7762, junto do pino 2 (CLK) dele ---
P["X1"] = (92, 92.5, 0)
P["C35"] = (92, 96.4, 0)
P["R62"] = (88.5, 91, 90)

# --- medição de corrente: o bloco da rev C, girado 180° para o canto de baixo à direita ---
# Rev H: os M8 (J6–J9 até a rev G) foram para a placa de sensores; as proteções ficam onde estavam.
CI = {}
for k, xp in enumerate((54, 42, 30, 18)):          # IA (AIN0), IB, IC, IN (AIN3)
    for i in range(3):                             # ESD dos pinos 1 (+), 2 (−) e 3 (ID)
        CI[f"D{1 + 3 * k + i}"] = (xp - 2 * i, 24.5, 90)
    CI[f"R{38 + 4 * k}"] = (xp, 27.6, 90)          # 100 kΩ das duas pernas
    CI[f"R{39 + 4 * k}"] = (xp - 2, 27.6, 90)
CI["TH2"] = (22, 27.6, 90)                         # NTC da corrente entre as entradas
CI["U5"] = (36, 42, 0)                             # ADC de corrente: entradas em cima e à esquerda, SPI à direita
filtro_v("R44", "R45", "C23", 31.6, 31.2, CI)      # I1 (pinos 31–32, em cima)
filtro_v("R40", "R41", "C22", 35.6, 31.2, CI)      # I0 (29–30)
filtro_h("R48", "R49", "C24", 26, 37.5, CI)        # I2 (1–2, à esquerda)
filtro_h("R52", "R53", "C25", 26, 41.2, CI)        # I3
filtro_h("R57", "R58", "C33", 26, 44.9, CI)        # I4 = referência
filtro_h("R60", "R61", "C34", 26, 48.6, CI)        # I5 = NTC
CI["C28"] = (39.6, 35.4, 90)                       # +3V3 (DVDD, pino 26) 1 µF
CI["C29"] = (41.4, 35.4, 90)                       # +3V3 100 nF
CI["C30"] = (42.4, 39.6, 90)                       # CAP (pino 24)
CI["C45"] = (35.5, 48.6, 0)                        # REFIN (pino 14) 100 nF
CI["C27"] = (38.6, 48.6, 90)                       # AVDD (pino 15) 100 nF
CI["C26"] = (40.6, 48.6, 90)                       # AVDD 10 µF
CI["FB3"] = (40.6, 52.6, 90)
CI["U6"] = (16, 51, 0)                             # ADR4525 da corrente
CI["C31"] = (16, 46.6, 0)                          # entrada (AVDD_I) 100 nF
CI["C32"] = (21.2, 51, 90)                         # saída (REF_I) 1 µF
CI["RN2"] = (16, 57, 0)                            # LT5400 da corrente
CI["R59"] = (21.4, 57, 90)                         # 47 kΩ do NTC
# Identificação dos sensores: multiplexador junto dos M8, mestre 1-Wire e expansor ao lado.
CI["U9"] = (64, 28, 0)                             # TMUX1108
CI["C38"] = (64, 23.6, 0)
CI["R69"] = (59, 28, 90)                           # pull-down do EN do multiplexador
CI["U7"] = (72, 24, 0)                             # DS2484
CI["C36"] = (72, 20.6, 0)
CI["U8"] = (72, 33, 0)                             # PCA9536
CI["C37"] = (72, 37.6, 0)
girar(CI, 84.0, 52.5)                              # proteções em y 80,5 (x 114–154); U5 em (132, 63)
# Cabo da placa de sensores: IDC 2 × 8 de pé na face de baixo, fora do pack (x 112–149 na caixa) e do berço.
# Na caixa, o plugue desce até z ≈ 22, acima do braço do berço (z 16,5–20,5).
P["J6"] = (154, 88, 0)                             # comprido em y; o plugue fica sobre a parede do berço

# --- ESP32-S3: antena na borda de cima; SPI pela esquerda, UART e I2C pela direita ---
P["U10"] = (ESP[0], ESP[1], 0)
xe, xd = ESP[0] - 12.6, ESP[0] + 12.6              # colunas de passivos dos dois lados do módulo
P["C48"] = (xe, 8.8, 180)                          # 22 µF no 3V3 (pino 2); 180°: o pad do 3V3 de frente para o pino
P["C49"] = (xe, 10.9, 180)                         # 100 nF
P["R70"] = (xe, 12.7, 0)                           # EN: 10 kΩ + 1 µF
P["C50"] = (xe, 14.5, 0)
P["SW1"] = (ESP[0] - 17.6, 9.6, 0)                 # EN
for i, ref in enumerate(("R63", "R64", "R65", "R66")):
    P[ref] = (xe, 16.4 + 1.8 * i, 0)               # pull-ups do CS_I, CS_V, ~SYNC e ~DRDY_I
for i, ref in enumerate(("R67", "R68", "R72", "R73")):
    P[ref] = (xd, 8.6 + 1.8 * i, 0)                # pull-ups do I2C; 100 Ω da UART com a HMI
P["R71"] = (xd, 22.6, 0)                           # IO0: 10 kΩ ao +3V3
P["SW2"] = (ESP[0] + 13.6, 28.6, 0)                # BOOT
# Pull-ups dos GPIOs da borda de baixo do módulo (IO14, IO13, IO47, IO48).
for i, ref in enumerate(("R86", "R82", "R90", "R83")):
    P[ref] = (ESP[0] - 5 + 2.5 * i, 29.5, 90)      # HMI_EN, CHG_INT, RTC_SQW, BTN_PWR

# --- relógio: à esquerda do ESP, fora da antena do C6 da CrowPanel ---
P["U15"] = (64, 16, 0)                             # DS3231SN
P["C68"] = (71.5, 9.4, 0)
P["BT1"] = (40, 27, 0)                             # CR1220 (Keystone 3000), acima do fosso da rev G

# --- HMI: J10 junto do J2 (UART0_OUT) da CrowPanel; J11 na borda direita ---
# O J10 abre para a borda: o cabo dá a volta na borda (folga de baixo da caixa) até o J2 da CrowPanel.
# Na borda direita, os conectores de 90° (J11, J13, J14, J15) abrem para DENTRO da placa: a caixa não tem
# folga à direita. Na frente de cada um fica uma faixa de 10 mm sem peças, para o plugue e a dobra dos fios.
P["J10"] = (21, 7.3, 180)                          # UART0_OUT: pinos 1–4 em x 21, 19, 17, 15
P["J11"] = (174, 56.5, 270)                        # UART_5V_IN (só +5V_HMI e GND); pinos 1–4 em y 56,5–64
P["C47"] = (168, 51.5, 0)                          # 22 µF no +5V_HMI

# --- USB-C na borda de cima ---
P["J12"] = (134, 4.3, 180)
P["U11"] = (134, 12.5, 0)                          # USBLC6
for i, ref in enumerate(("R74", "R75", "R76", "R77")):
    P[ref] = (128.5 + 2.5 * i, 16.5, 90)           # Rd 5,1 kΩ e 10 kΩ até o ADC

# --- carregador BQ25895 e bateria ---
P["U12"] = (149.5, 16, 0)
P["L1"] = (159.2, 15, 0)                           # CHG_SW -> SYS
P["C51"] = (144.6, 11.6, 90)                       # VBUS 1 µF
P["C52"] = (144.6, 15.6, 90)                       # PMID 10 µF
P["C54"] = (144.6, 19.6, 90)                       # REGN 4,7 µF
P["C53"] = (149.5, 11.4, 0)                        # BTST 47 nF
P["R78"] = (149.5, 20.6, 0)                        # ILIM 120 Ω
P["R79"] = (147, 23.0, 0)                          # TS: 5,23 kΩ e 30,1 kΩ
P["R80"] = (147, 24.8, 0)
P["C57"] = (154.4, 10.6, 90)                       # VBAT 10 µF
P["C55"] = (166, 14, 90)                           # SYS 10 µF
P["C56"] = (168.6, 14, 90)
P["D13"] = (141, 23.5, 0)                          # LED de carga
P["R81"] = (141, 25.5, 0)
P["J14"] = (174, 21.5, 270)                        # pack 1S2P (XH 4 vias): VBAT em y 21,5 e 24, GND em 26,5 e 29
P["J15"] = (175, 72, 270)                          # NTC do pack (PH 2)
P["J13"] = (175, 80, 270)                          # botão do painel (PH 2)
P["D14"] = (166, 39, 0)                            # BAT54W: o ESP lê o botão
P["SW3"] = (166, 43, 0)                            # LIGA

# --- boost de 5,1 V da tela e chave ---
P["U13"] = (148, 34, 0)
P["L2"] = (141, 36, 0)                             # SYS -> BST_SW
P["C61"] = (141, 29.6, 0)                          # SYS 10 µF
for i, ref in enumerate(("C58", "C59", "C60")):
    P[ref] = (153, 30.4 + 2.8 * i, 0)              # +5V_BST 22 µF
P["R84"] = (148, 38.4, 0)                          # FB 750 kΩ / 100 kΩ
P["R85"] = (148, 40.2, 0)
P["Q1"] = (159, 34, 0)                             # AO3401A
P["C62"] = (159, 37.8, 0)
P["R87"] = (159, 39.6, 0)
P["R88"] = (159, 41.4, 0)
P["Q2"] = (153, 41, 0)                             # 2N7002

# --- buck-boost de 3,3 V ---
P["U14"] = (128, 32, 0)
P["L3"] = (128, 26.5, 0)
P["C64"] = (123.5, 30.5, 90)                       # SYS 10 µF
P["C63"] = (123.5, 34.5, 90)                       # SYS_A 100 nF
P["R89"] = (123.5, 38, 90)                         # SYS -> SYS_A 100 Ω
P["C65"] = (132.5, 30.5, 90)                       # +3V3 22 µF
P["C66"] = (132.5, 34.5, 90)
P["C67"] = (128, 36.5, 0)                          # +3V3 100 nF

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
    libpath = str(__import__("pathlib").Path(NET).parent / "PRISMA.pretty") if lib == "PRISMA" else f"{KI}/{lib}.pretty"
    fp = pcbnew.FootprintLoad(libpath, name)
    assert fp is not None, c["fp"]
    fp.SetReference(ref)
    fp.SetValue(c["value"])
    fp.SetFPIDAsString(c["fp"])
    fp.SetPath(pcbnew.KIID_PATH("/" + c["tstamp"]))
    fp.SetExcludedFromBOM(False)  # todo símbolo está na lista de material, os bornes também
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
    if ref in FACE_B:                              # bornes e cabo na face de baixo, virados para a CrowPanel
        fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)

# Rev H: os 6 pads de cada borne (todos na mesma rede) ligados entre si já aqui, por trilhas na face de
# baixo (árvore geradora mínima entre os centros). Na borda esquerda, o Freerouting deixava sem ligar os
# pads do canto do L1, junto da borda.
for fp in board.GetFootprints():
    if fp.GetReference() not in BORNES:
        continue
    pts = [p.GetPosition() for p in fp.Pads()]
    dentro, fora = [pts[0]], pts[1:]
    while fora:
        a, b = min(((a, b) for a in dentro for b in fora), key=lambda ab: (ab[0] - ab[1]).EuclideanNorm())
        tr = pcbnew.PCB_TRACK(board)
        tr.SetStart(a)
        tr.SetEnd(b)
        tr.SetWidth(pcbnew.FromMM(0.5))
        tr.SetLayer(pcbnew.B_Cu)
        tr.SetNet(fp.Pads()[0].GetNet())
        board.Add(tr)
        dentro.append(b)
        fora.remove(b)

# Rev H: os divisores em U ligados já aqui, na face de cima: os pads vizinhos da mesma rede (fase,
# H1–H3, DIV) dos MELF, da perna baixa e do borne, por trilhas curtas (até 8 mm), sem passar por outros pads.
fps = {fp.GetReference(): fp for fp in board.GetFootprints()}
for k, fase in enumerate(("L1", "L2", "L3")):
    b = 1 + 7 * k
    pads = [pd for i in range(5) for pd in fps[f"R{b + i}"].Pads()]
    borne = [pd for pd in fps[{"L1": "J2", "L2": "J3", "L3": "J4"}[fase]].Pads()]
    for rede in ("IN", "H1", "H2", "H3", "DIV"):
        nome = f"/{fase}_{rede}"
        grupo = [pd for pd in pads if pd.GetNetname() == nome]
        if rede == "IN":                           # só o pad do borne mais perto do MELF 1
            alvo = grupo[0].GetPosition()
            grupo.append(min(borne, key=lambda pd: (pd.GetPosition() - alvo).EuclideanNorm()))
        dentro, fora = [grupo[0]], grupo[1:]
        while fora:
            a, c = min(((a, c) for a in dentro for c in fora),
                       key=lambda ac: (ac[0].GetPosition() - ac[1].GetPosition()).EuclideanNorm())
            assert (a.GetPosition() - c.GetPosition()).EuclideanNorm() < pcbnew.FromMM(8), (nome, a, c)
            tr = pcbnew.PCB_TRACK(board)
            tr.SetStart(a.GetPosition())
            tr.SetEnd(c.GetPosition())
            tr.SetWidth(pcbnew.FromMM(0.5))
            tr.SetLayer(pcbnew.F_Cu)
            tr.SetNet(a.GetNet())
            board.Add(tr)
            dentro.append(c)
            fora.remove(c)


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


for i, (x, y) in enumerate(FUROS):
    if i != 2:                                     # rev G: o furo da ilha (H3) saiu, o borne do L1 ocupa o canto
        furo(f"H{i + 1}", "MountingHole_3.2mm_M3", x, y)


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


# Contorno com cantos de raio R_BORDA, como a placa da CrowPanel.
r, k = R_BORDA, R_BORDA * (1 - math.sqrt(0.5))
for a, b in (((r, 0), (W - r, 0)), ((W, r), (W, H - r)), ((W - r, H), (r, H)), ((0, H - r), (0, r))):
    borda(pcbnew.SHAPE_T_SEGMENT, a, b)
for ini, meio, fim in (((0, r), (k, k), (r, 0)), ((W - r, 0), (W - k, k), (W, r)),
                       ((W, H - r), (W - k, H - k), (W - r, H)), ((r, H), (k, H - k), (0, H - r))):
    borda(pcbnew.SHAPE_T_ARC, ini, meio, fim)


def arco(cx, cy, raio, a0, a1, n=12):
    """Pontos de um arco (graus; y para baixo: −90 é para cima)."""
    return [(cx + raio * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + raio * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


# Ilha e o resto da placa; o fosso fica entre os dois contornos. O preenchimento corta o que
# passar da borda da placa.
CANTO = (XI - R_ILHA, YI + R_ILHA)                 # centro dos dois arcos do canto
ILHA = [(0.5, YI)] + arco(*CANTO, R_ILHA, -90, 0) + [(XI, H - 0.5), (0.5, H - 0.5)]
SISTEMA = ([(0.5, 0.5), (W - 0.5, 0.5), (W - 0.5, H - 0.5), (XL, H - 0.5)]
           + arco(*CANTO, R_ILHA + 2 * BAR, 0, -90) + [(0.5, YL)])
FOSSO = ([(0, YL)] + arco(*CANTO, R_ILHA + 2 * BAR, -90, 0) + [(XL, H), (XI, H)]
         + arco(*CANTO, R_ILHA, 0, -90) + [(0, YI)])


def contorno(zn, pts):
    ol = zn.Outline()
    ol.NewOutline()
    for x, y in pts:
        p = mm(x, y)
        ol.Append(p.x, p.y)


def poly_zone(layer, net, pts, prio=0):
    zn = pcbnew.ZONE(board)
    zn.SetLayer(layer)
    zn.SetNetCode(nets[net].GetNetCode())
    zn.SetAssignedPriority(prio)
    zn.SetMinThickness(pcbnew.FromMM(0.2))
    zn.SetLocalClearance(pcbnew.FromMM(0.3))
    zn.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    zn.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    contorno(zn, pts)
    board.Add(zn)


board.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)
board.SetLayerType(pcbnew.In2_Cu, pcbnew.LT_POWER)
poly_zone(pcbnew.In1_Cu, "/GND_ISO", ILHA)
poly_zone(pcbnew.In1_Cu, "GND", SISTEMA)
poly_zone(pcbnew.In2_Cu, "/VISO", ILHA)
poly_zone(pcbnew.In2_Cu, "/+3V3", SISTEMA)

COBRE = (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)


def regra(nome, pts, layers=COBRE, trilhas=True):
    """Área de regra sem plano nem via; sem trilha também, se trilhas=True.
    pts: lista de pontos ou retângulo (x1, y1, x2, y2)."""
    if len(pts) == 4 and not isinstance(pts[0], tuple):
        x1, y1, x2, y2 = pts
        pts = [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]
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
    contorno(ka, pts)
    board.Add(ka)


# Fosso: nada de cobre, trilha ou via em nenhuma camada (rota.py procura este nome).
regra("barreira de isolação", FOSSO)
# ISOW7741: nenhum metal a menos de 4 mm dos pinos 11 (GND2) e 12 (VISOOUT), fora o
# desacoplamento (datasheet, 12.1). Sem plano nem via em camada nenhuma; trilha só em
# F.Cu, que é onde ficam as ligações do C41/C42/C14 e das ferrites.
regra("ISOW7741 sem plano", ISOW_ZONA, trilhas=False)
regra("ISOW7741 sem trilha interna", ISOW_ZONA, layers=COBRE[1:])
# Antena do ESP32-S3: sem cobre embaixo dela nem dos lados (o courtyard do footprint marca 15 mm).
regra("antena do ESP32-S3", (ESP[0] - 24, 0, ESP[0] + 24, ESP[1] - 6.75))
# Antena do ESP32-C6 da CrowPanel, 10–12 mm abaixo desta placa: nada de cobre por cima dela.
regra("antena do C6 da CrowPanel", ANTENA_C6)
# Rev H: faixa de 0,7 mm junto da borda sem trilha nas faces (o Freerouting não conhece a folga até a borda).
for faixa in ((0, 0, W, 0.7), (0, H - 0.7, W, H), (0, 0, 0.7, H), (W - 0.7, 0, W, H)):
    regra("borda", faixa, layers=(pcbnew.F_Cu, pcbnew.B_Cu))


def pads_hv(fileira, prefixo):
    """Contorno dos pads de alta tensão de uma fase (L*_IN/L*_H1–H3) nos footprints cuja
    referência começa com prefixo: "J" para o borne, "R" para o divisor."""
    xs, ys = [], []
    for fp in board.GetFootprints():
        if not fp.GetReference().startswith(prefixo):
            continue
        for pad in fp.Pads():
            n = pad.GetNetname()
            if n == f"/{fileira}_IN" or re.fullmatch(rf"/{fileira}_H\d", n):
                bb = pad.GetBoundingBox()
                xs += [pcbnew.ToMM(bb.GetLeft()) - OX, pcbnew.ToMM(bb.GetRight()) - OX]
                ys += [pcbnew.ToMM(bb.GetTop()) - OY, pcbnew.ToMM(bb.GetBottom()) - OY]
    assert xs, fileira
    return min(xs), min(ys), max(xs), max(ys)


# Divisores: sem plano nem área de cobre a menos de HV_FOLGA dos pads de alta tensão, em
# todas as camadas. As trilhas da fase passam (trilhas=False); as vias não. Um retângulo
# para o borne e outro para o divisor.
for fase in ("L1", "L2", "L3"):
    for parte, prefixo in (("borne", "J"), ("divisor", "R")):
        x1, y1, x2, y2 = pads_hv(fase, prefixo)
        regra(f"alta tensão {fase} {parte}",
              (max(0, x1 - HV_FOLGA), y1 - HV_FOLGA, x2 + HV_FOLGA, min(H, y2 + HV_FOLGA)), trilhas=False)

txt = pcbnew.PCB_TEXT(board)
txt.SetText("PERIGO: LADO DA REDE — não tocar com a placa energizada")
txt.SetPosition(mm(5, 73))                         # na ilha, em pé, sobre as golas dos bornes (sem pads na face de cima)
txt.SetTextAngleDegrees(90)
txt.SetLayer(pcbnew.F_SilkS)
txt.SetTextSize(pcbnew.VECTOR2I_MM(1.0, 1.0))
board.Add(txt)

pcbnew.SaveBoard(PCB, board)
if len(sys.argv) > 3:
    print("DSN", pcbnew.ExportSpecctraDSN(board, sys.argv[3]))
print("ok", len(comps), "componentes,", len(netnames), "redes")
