"""Esquema da placa 02 — Medição, rev B.

    python esquema_02.py saida/02_medição/02_medição.kicad_sch      # gerar_pcb.py 02 faz isso

O que mudou em relação à rev A e por quê: ver 02_medição/LEIAME.md. A rev A está no histórico
do Git (tag placas-rev-a).
Resumo:
  * ADS131M08 nos dois domínios: canais 0–3 medem, 4 = referência externa (ADR4525)
    para acompanhar a deriva de ganho, 5 = NTC (temperatura), 6–7 em curto (offset e ruído).
  * Isolação reforçada: ISOW7741 (alimentação + SPI) e ISO7762 (clock, ~SYNC, ~DRDY).
  * Divisor de tensão em MELF 0207 HV (Vishay MMB 0207 HV, Umax 1000 V), perna baixa com TCR baixo.
  * Entradas de corrente só em TENSÃO (TC com carga no sensor, TC 333 mV ou Rogowski):
    sem carga nem jumper na placa. O modo de cada canal vem da identificação do sensor
    (EEPROM 1-Wire no conector), lida por DS2484 + TMUX1108 + PCA9536 no I2C.
  * Dois SPI independentes no J10 (2×8): os dois ADCs são lidos ao mesmo tempo.

ATENÇÃO: gera o esquema do zero. Grave em ferramentas/saida/, não sobre o esquema do projeto.
"""
import os
import re
import sys

import sch_lib
from sch_lib import *  # noqa: F401,F403

sch_lib.start("02_medição", "6a1d3c52-8f0b-4c7e-9d2a-3b5e7f1a0c94")

MELF = "Resistor_SMD:R_MELF_MMB-0207"
R0805 = "Resistor_SMD:R_0805_2012Metric"
FB0603 = "Inductor_SMD:L_0603_1608Metric"
FB0402 = "Inductor_SMD:L_0402_1005Metric"
SOIC8 = "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm"
MSOP8EP = "Package_SO:MSOP-8-1EP_3x3mm_P0.65mm_EP1.68x1.88mm"  # LT5400 (MS8E): pad exposto 1,88 × 1,68 mm
# M8 de painel (Phoenix SACC-DSI-M8FS-4CON-L-180, 1694376) na lateral esquerda da caixa, com chicote até a placa
# (pinagem e cortes em caixa/chicotes.md).
CONN_SENSOR = "Connector_JST:JST_PH_B4B-PH-K_1x04_P2.00mm_Vertical"
# Bornes de painel (Hirschmann SEB 2610 F4,8) na face de cima da caixa: fio de 0,5 mm² do faston até a placa.
FIO_BORNE = "Connector_Wire:SolderWire-0.5sqmm_1x01_D0.9mm_OD2.1mm"
cnt.update({"JP": 0, "X": 0, "FB": 0, "RN": 0})


def _lt5400_symbol():
    """R_Pack04 do KiCad com o pino 9 (pad exposto, isolado dos resistores): a biblioteca não tem o LT5400."""
    s = sch_lib.flat_sym("Device", "R_Pack04").replace("R_Pack04", "LT5400")
    s = s.replace('(symbol "Device:LT5400"', '(symbol "PRISMA:LT5400"', 1)
    # O pino 9 é uma cópia do pino 4 (R4.1), deslocada para a direita.
    inicios = [m.start() for m in re.finditer(r"\(pin passive", s)]
    p4 = next(b for b in inicios if '(number "4"' in sch_lib.block(s, b))
    pino4 = sch_lib.block(s, p4)
    fim = p4 + len(pino4)
    pino = re.sub(r"\(at [-\d.]+ [-\d.]+ 90\)", "(at 5.08 -5.08 90)", pino4, count=1)
    pino = pino.replace('(name "R4.1"', '(name "EP"').replace('(number "4"', '(number "9"')
    sch_lib.lib_syms["PRISMA:LT5400"] = s[:fim] + "\n\t\t\t" + pino + s[fim:]


_lt5400_symbol()


def esd(net, x, y):
    """Supressor bidirecional de baixa capacitância entre a rede e o GND do sistema."""
    place("Diode", "ESD9B5.0ST5G", nref("D"), "ESD9B5.0ST5G", x, y, {"1": net, "2": "GND"})


def monitor(side, gnd, avdd, x, y):
    """Referência de autoteste (canal 4) e NTC (canal 5) de um ADC; canais 6 e 7 em curto."""
    p = side
    place("Reference_Voltage", "ADR4525", nref("U"), "ADR4525BRZ (2,5 V, 2 ppm/°C)", x, y,
          {"IN": avdd, "GND": gnd, "OUT": f"REF_{p}", "1": "NC", "3": "NC", "5": "NC", "7": "NC", "8": "NC"}, SOIC8)
    C("100nF", avdd, gnd, x - 12.7, y + 20.32)
    C("1uF C0G/X7R", f"REF_{p}", gnd, x, y + 20.32, C0805)
    # Divisor casado 2:1 -> 0,833 V no canal 4: LT5400A (4 × 10 kΩ, 0,01 %, 0,2 ppm/°C), 3 resistores em
    # série e o 4º nos dois lados ao GND. Pinagem do datasheet: R1 = 1–8, R2 = 2–7, R3 = 3–6, R4 = 4–5.
    # Pad exposto (9) isolado dos resistores: no GND do lado, como blindagem AC (recomendação do datasheet).
    place("PRISMA", "LT5400", nref("RN"), "LT5400AIMS8E-1 4x10k 0.01%", x + 25.4, y + 20.32,
          {"1": f"REF_{p}", "8": f"REFA_{p}", "2": f"REFA_{p}", "7": f"REFD_{p}", "3": f"REFD_{p}", "6": gnd,
           "4": gnd, "5": gnd, "9": gnd}, MSOP8EP)
    cnt["R"] += 3  # os R29–R31 / R54–R56 da versão com resistores soltos: mantém a numeração da placa
    R("470 0.1%", f"REFD_{p}", f"{p}4_P", x + 45.72, y + 20.32)
    R("470 0.1%", gnd, f"{p}4_N", x + 55.88, y + 20.32)
    C("2.2nF C0G", f"{p}4_P", f"{p}4_N", x + 66.04, y + 20.32)
    # NTC 10k (B 3435) com 47k 0,1 % a partir da referência: 0,44 V a 25 °C, < 1,2 V acima de -10 °C
    R("47.0k 0.1%", f"REF_{p}", f"NTC_{p}", x + 15.24, y + 40.64)
    place("Device", "Thermistor_NTC", nref("TH"), "NTC 10k B3435 1%", x + 25.4, y + 40.64,
          {"1": f"NTC_{p}", "2": gnd}, R0603)
    R("470 0.1%", f"NTC_{p}", f"{p}5_P", x + 45.72, y + 40.64)
    R("470 0.1%", gnd, f"{p}5_N", x + 55.88, y + 40.64)
    C("2.2nF C0G", f"{p}5_P", f"{p}5_N", x + 66.04, y + 40.64)


def adc(side, gnd, avdd, dvdd, cap, pins, x, y):
    nets = {f"AIN{c}{s}": f"{side}{c}_{s}" for c in range(6) for s in "PN"}
    nets.update({"AIN6P": gnd, "AIN6N": gnd, "AIN7P": gnd, "AIN7N": gnd,
                 "AVDD": avdd, "DVDD": dvdd, "AGND": gnd, "DGND": gnd, "REFIN": f"REFIN_{side}", "CAP": cap,
                 "XTAL2": "NC"})
    nets.update(pins)
    place("Analog_ADC", "ADS131M08xPBS", nref("U"), "ADS131M08IPBSR", x, y, nets)


text("PRISMA ANALYZER — 02 Medição (rev B)", 15.24, 12.7, 2.54, True)
text("Dois ADS131M08 com o MESMO clock de 8,192 MHz e o MESMO ~SYNC. Canais 0–3 medem; 4 = referência externa ADR4525 (deriva de ganho em tempo real), "
     "5 = NTC (temperatura), 6–7 em curto (offset e ruído).\n"
     "Tensões no domínio ISOLADO (GND_ISO = N), correntes no domínio do sistema (GND). Barreira REFORÇADA: ISOW7741 (isoPower + SPI) e ISO7762 (clock, ~SYNC, ~DRDY).\n"
     "Antes de fabricar: conferir os itens [conferir] de 02_medição/LEIAME.md (escoamento da IEC 61010-1, VSEL do ISOW7741, REFIN do ADS131M08).", 15.24, 19.05)

# ============ 1. Entradas de tensão (domínio isolado) ============
text("1 · Entradas de tensão — domínio ISOLADO (GND_ISO = N)", 15.24, 40.64, 1.8, True)
text("Divisor 4 × 499k MMB 0207 HV (1 %, 50 ppm/°C, Umax 1000 V) / 2,10k 0,1 % 10 ppm/°C: razão 951,5:1. 600 V rms -> 0,89 V pico (FS ±1,2 V, ganho 1).\n"
     "Filtro 470 + 470 / 2,2 nF C0G: com a perna baixa do divisor em série, fc ≈ 24 kHz (rev A: ≈ 3,9 kHz). Até 3 kHz o RC é um atraso fixo de ≈ 6,7 µs,\n"
     "compensado pelo atraso do canal na calibração; queda de 0,8 % na 50ª harmônica a 60 Hz.", 15.24, 45.72)
place("Connector_Generic", "Conn_01x01", nref("J"), "N (fio do borne SEB 2610, azul)", 22.86, 58.42,
      {"1": "GND_ISO"}, FIO_BORNE)
# GND_ISO vem do GND2 do ISOW7741 pela ferrite do bloco 8: o PWR_FLAG fica lá

vch = [("L1", "vermelho"), ("L2", "preto"), ("L3", "cinza"), ("PE", "verde/amarelo")]
for k, (ph, cor) in enumerate(vch):
    y = 76.2 + k * 33.02
    place("Connector_Generic", "Conn_01x01", nref("J"), f"{ph} (fio do borne SEB 2610, {cor})", 22.86, y,
          {"1": f"{ph}_IN"}, FIO_BORNE)
    prev = f"{ph}_IN"
    for i in range(4):
        nxt = f"{ph}_H{i+1}" if i < 3 else f"{ph}_DIV"
        R("499k 1% MMB0207 HV", prev, nxt, 40.64 + i * 15.24, y, MELF)
        prev = nxt
    R("2.10k 0.1% 10ppm", f"{ph}_DIV", "GND_ISO", 109.22, y, R0805)
    R("470 0.1%", f"{ph}_DIV", f"V{k}_P", 124.46, y)
    R("470 0.1%", "GND_ISO", f"V{k}_N", 137.16, y)
    C("2.2nF C0G", f"V{k}_P", f"V{k}_N", 149.86, y)

# ============ 2. ADC de tensão (isolado) ============
text("2 · ADC de tensão (isolado) e autoteste", 195.58, 40.64, 1.8, True)
adc("V", "GND_ISO", "AVDD_ISO", "VISO", "CAP_V", {
    "XTAL1/CLKIN": "CLKIN_ISO", "SCLK": "SCLK_ISO", "DIN": "DIN_ISO", "DOUT": "DOUT_ISO",
    "~{CS}": "CS_ISO", "~{DRDY}": "DRDY_ISO", "~{SYNC}/~{RESET}": "SYNC_ISO"}, 238.76, 106.68)
place("Device", "FerriteBead_Small", nref("FB"), "600R@100MHz", 200.66, 162.56, {"1": "VISO", "2": "AVDD_ISO"}, FB0603)
C("10uF 10V", "AVDD_ISO", "GND_ISO", 210.82, 162.56, C0805)
C("100nF", "AVDD_ISO", "GND_ISO", 220.98, 162.56)
C("1uF 10V", "VISO", "GND_ISO", 231.14, 162.56)
C("100nF", "VISO", "GND_ISO", 241.3, 162.56)
C("220nF", "CAP_V", "GND_ISO", 251.46, 162.56)
pwr_flag("AVDD_ISO", 264.16, 157.48)
text("REFIN: referência interna (EXTREF_EN = 0); 100 nF ao AGND, como na caracterização do datasheet (bloco 8).", 200.66, 175.26)
monitor("V", "GND_ISO", "AVDD_ISO", 205.74, 193.04)

# ============ 3. Barreira de isolação reforçada ============
text("3 · Barreira REFORÇADA", 330.2, 40.64, 1.8, True)
text("<<< lado da rede (GND_ISO)          lado do sistema (GND) >>>", 320.04, 50.8)
place("Isolator", "ISOW7741", nref("U"), "ISOW7741DFMR", 358.14, 88.9, {
    "V_{DD}": "+3V3", "V_{IO}": "+3V3", "GND1": "GND", "GNDIO": "GND", "EN/FLT": "ISOW_EN",
    "EN_IO1": "+3V3", "INA": "SCLK_V", "INB": "MOSI_V", "INC": "CS_V", "OUTD": "MISO_V",
    "GND2": "GNDP_ISO", "GISOIN": "GND_ISO", "V_{ISOOUT}": "VISO_OUT", "V_{ISOIN}": "VISO",
    "VSEL": "GNDP_ISO", "EN_IO2": "VISO", "OUTA": "SCLK_ISO", "OUTB": "DIN_ISO", "OUTC": "CS_ISO",
    "IND": "DOUT_ISO"})
R("10k", "+3V3", "ISOW_EN", 391.16, 119.38)
place("Device", "FerriteBead_Small", nref("FB"), "BLM15EX331SN1", 330.2, 119.38,
      {"1": "VISO_OUT", "2": "VISO"}, FB0402)
C("10uF 10V", "VISO_OUT", "GNDP_ISO", 320.04, 132.08, C0805)
C("10uF 10V", "VISO", "GND_ISO", 330.2, 132.08, C0805)
C("1uF 10V", "VISO", "GND_ISO", 340.36, 132.08)
C("10uF 10V", "+3V3", "GND", 375.92, 132.08, C0805)
C("1uF 10V", "+3V3", "GND", 386.08, 132.08)
C("1uF 10V", "+3V3", "GND", 396.24, 132.08)
pwr_flag("VISO", 345.44, 144.78)
text("ISOW7741: VSEL em GND2 -> VISO 3,3 V com VDD 3,3 V, até 60 mA (datasheet SLLSFK1C). Lado 1 (sistema) à esquerda do símbolo.\n"
     "Desacoplamento e ferrites como na Figura 12-1 do datasheet: 10 nF 0402 a < 1 mm do VDD, do VIO, do VISOOUT e do VISOIN;\n"
     "ferrites BLM15EX331SN1 no VISOOUT e no GND2 (GNDP_ISO). Sem metal a < 4 mm dos pinos 11 e 12, fora o desacoplamento.\n"
     "EN/FLT com pull-up de 10k: conversor sempre ligado (o J10 não tem pino livre para ler a falha).", 320.04, 152.4)

place("Isolator", "ISO7762DW", nref("U"), "ISO7762DWR", 358.14, 193.04, {
    "Vcc1": "+3V3", "GND1": "GND", "INA": "CLK_8M", "INB": "~{SYNC}", "INC": "GND", "IND": "GND",
    "OUTE": "DRDY_V", "OUTF": "NC",
    "Vcc2": "VISO", "GND2": "GND_ISO", "OUTA": "CLKIN_ISO", "OUTB": "SYNC_ISO", "OUTC": "NC", "OUTD": "NC",
    "INE": "DRDY_ISO", "INF": "GND_ISO"})
C("100nF", "+3V3", "GND", 337.82, 223.52)
C("100nF", "VISO", "GND_ISO", 378.46, 223.52)
text("ISO7762: 4 canais para o lado da rede (CLK, ~SYNC, 2 reservas)\ne 2 de volta (~DRDY, 1 reserva). Lado 1 à esquerda.", 320.04, 233.68)

# ============ 4. Entradas de corrente (domínio do sistema) ============
text("4 · Entradas de corrente — sensores com saída em TENSÃO, domínio do sistema (GND)", 15.24, 254.0, 1.8, True)
text("Conector M8 4 pinos com trava: 1 = sinal +, 2 = sinal −, 3 = ID (EEPROM 1-Wire DS28E07 no sensor), 4 = GND/blindagem.\n"
     "Sem carga nem jumper: TC com saída em corrente usa a carga DENTRO do plugue (nunca abre o secundário). Rogowski passivo: PGA 8–128 e integração digital no ESP.\n"
     "Polarização 100k por perna ao GND; filtro 470 + 470 / 2,2 nF C0G (fc ≈ 77 kHz). O modo (TC, 333 mV, Rogowski), o ganho e os coeficientes vêm da EEPROM do sensor.", 15.24, 259.08)
ich = ["IA", "IB", "IC", "IN"]
for k, ph in enumerate(ich):
    y = 289.56 + k * 38.1
    place("Connector_Generic", "Conn_01x04", nref("J"), f"{ph} (chicote do M8)", 22.86, y,
          {"1": f"{ph}_P", "2": f"{ph}_M", "3": f"ID{k+1}", "4": "GND"}, CONN_SENSOR)
    esd(f"{ph}_P", 43.18, y - 7.62)
    esd(f"{ph}_M", 58.42, y - 7.62)
    esd(f"ID{k+1}", 73.66, y - 7.62)
    R("100k", f"{ph}_P", "GND", 86.36, y)
    R("100k", f"{ph}_M", "GND", 99.06, y)
    R("470 0.1%", f"{ph}_P", f"I{k}_P", 124.46, y)
    R("470 0.1%", f"{ph}_M", f"I{k}_N", 137.16, y)
    C("2.2nF C0G", f"I{k}_P", f"I{k}_N", 149.86, y)

# ============ 5. ADC de corrente, autoteste, clock e host ============
text("5 · ADC de corrente e autoteste", 195.58, 254.0, 1.8, True)
adc("I", "GND", "AVDD_I", "+3V3", "CAP_I", {
    "XTAL1/CLKIN": "CLK_8M", "SCLK": "SCLK_I", "DIN": "MOSI_I", "DOUT": "MISO_I",
    "~{CS}": "CS_I", "~{DRDY}": "DRDY_I", "~{SYNC}/~{RESET}": "~{SYNC}"}, 238.76, 322.58)
place("Device", "FerriteBead_Small", nref("FB"), "600R@100MHz", 200.66, 378.46, {"1": "+3V3", "2": "AVDD_I"}, FB0603)
C("10uF 10V", "AVDD_I", "GND", 210.82, 378.46, C0805)
C("100nF", "AVDD_I", "GND", 220.98, 378.46)
C("1uF 10V", "+3V3", "GND", 231.14, 378.46)
C("100nF", "+3V3", "GND", 241.3, 378.46)
C("220nF", "CAP_I", "GND", 251.46, 378.46)
pwr_flag("AVDD_I", 264.16, 373.38)
monitor("I", "GND", "AVDD_I", 205.74, 403.86)

text("6 · Clock e host (ESP32-S3)", 330.2, 254.0, 1.8, True)
place("Oscillator", "ASE-xxxMHz", nref("X"), "8.192MHz (ASE-8.192MHZ)", 345.44, 274.32,
      {"EN": "+3V3", "GND": "GND", "OUT": "CLK_8M_SRC", "Vdd": "+3V3"})
R("33", "CLK_8M_SRC", "CLK_8M", 368.3, 274.32)
C("100nF", "+3V3", "GND", 330.2, 287.02)
text("Um só oscilador: CLKIN direto no ADC de corrente e pela\nbarreira (ISO7762) no de tensão.", 322.58, 297.18)

place("Connector_Generic", "Conn_02x08_Odd_Even", nref("J"), "HOST ESP32-S3 (2 SPI + I2C)", 345.44, 332.74, {
    "1": "+3V3", "2": "GND", "3": "SCLK_I", "4": "SCLK_V", "5": "MOSI_I", "6": "MOSI_V",
    "7": "MISO_I", "8": "MISO_V", "9": "CS_I", "10": "CS_V", "11": "DRDY_I", "12": "DRDY_V",
    "13": "~{SYNC}", "14": "SDA", "15": "SCL", "16": "GND"},
      "Connector_PinHeader_2.54mm:PinHeader_2x08_P2.54mm_Horizontal")   # 90°: cabo pela borda até o J8 da placa 01
R("10k", "+3V3", "CS_I", 325.12, 360.68)
R("10k", "+3V3", "CS_V", 335.28, 360.68)
R("10k", "+3V3", "~{SYNC}", 345.44, 360.68)
R("10k", "+3V3", "DRDY_I", 355.6, 360.68)
R("2.2k", "+3V3", "SDA", 365.76, 360.68)
R("2.2k", "+3V3", "SCL", 375.92, 360.68)
text("Dois SPI (SPI2 e SPI3 do ESP32-S3): cada ADC tem 10 palavras de 24 bits por amostra;\n"
     "lidos em paralelo a 8 MHz levam ~32 µs dos 62,5 µs (em série seriam ~64 µs: não cabe).\n"
     "+3V3 vem da placa 01. Pulso em ~SYNC depois de configurar os dois ADCs.", 322.58, 378.46)
pwr_flag("+3V3", 401.32, 325.12)
power("power:PWR_FLAG", 411.48, 325.12, "PWR_FLAG"); wire(411.48, 325.12, 411.48, 327.66); power("power:GND", 411.48, 327.66, "GND")

# ============ 7. Identificação dos sensores ============
text("7 · Identificação dos sensores (1-Wire por conector, via I2C)", 444.5, 254.0, 1.8, True)
text("DS2484 (mestre 1-Wire, I2C 0x18) -> TMUX1108 escolhe o conector -> EEPROM DS28E07 no plugue do sensor.\n"
     "PCA9536 (I2C 0x41) comanda A0–A2 e EN do multiplexador. Pulso de presença = sensor ligado.", 444.5, 259.08)
place("Interface_Expansion", "DS2484R", nref("U"), "DS2484R+T", 464.82, 289.56, {
    "V_{CC}": "+3V3", "GND": "GND", "SDA": "SDA", "SCL": "SCL", "IO": "OW_IO", "~{SLPZ}": "+3V3"})
C("100nF", "+3V3", "GND", 464.82, 309.88)
place("Interface_Expansion", "PCA9536D", nref("U"), "PCA9536D", 464.82, 340.36, {
    "VDD": "+3V3", "VSS": "GND", "SCL": "SCL", "SDA": "SDA",
    "IO0": "MUX_A0", "IO1": "MUX_A1", "IO2": "MUX_A2", "IO3": "MUX_EN"})
C("100nF", "+3V3", "GND", 464.82, 360.68)
R("10k", "MUX_EN", "GND", 477.52, 360.68)
place("Analog_Switch", "TMUX1108PW", nref("U"), "TMUX1108PWR", 528.32, 309.88, {
    "VDD": "+3V3", "VSS": "GND", "GND": "GND", "EN": "MUX_EN", "A0": "MUX_A0", "A1": "MUX_A1", "A2": "MUX_A2",
    "D": "OW_IO", "S1": "ID1", "S2": "ID2", "S3": "ID3", "S4": "ID4",
    "S5": "NC", "S6": "NC", "S7": "NC", "S8": "NC"})
C("100nF", "+3V3", "GND", 528.32, 345.44)
text("EN com pull-down: na partida o 1-Wire fica desligado dos conectores.\nS5–S8 sem uso (A2 sempre 0 no firmware).", 444.5, 375.92)

# ============ 8. Revisão pelos datasheets (2026-12-06) ============
# No fim do script de propósito: as referências acima não mudam e as posições de
# placa_02.py continuam valendo.
text("8 · Revisão pelos datasheets (ISOW7741 Fig. 12-1; REFIN do ADS131M08)", 444.5, 40.64, 1.8, True)
C("10nF 0402", "+3V3", "GND", 444.5, 60.96, C0402)            # ISOW7741 VDD (pino 9), < 1 mm
C("10nF 0402", "+3V3", "GND", 454.66, 60.96, C0402)           # ISOW7741 VIO (pino 1), < 1 mm
C("10nF 0402", "VISO_OUT", "GNDP_ISO", 464.82, 60.96, C0402)  # VISOOUT (12) / GND2 (11), < 1 mm
C("1uF 10V", "VISO_OUT", "GNDP_ISO", 474.98, 60.96)
C("10nF 0402", "VISO", "GND_ISO", 485.14, 60.96, C0402)       # VISOIN (20), < 1 mm
place("Device", "FerriteBead_Small", nref("FB"), "BLM15EX331SN1", 495.3, 60.96,
      {"1": "GNDP_ISO", "2": "GND_ISO"}, FB0402)              # ferrite no GND2
pwr_flag("GND_ISO", 505.46, 55.88)
C("100nF", "REFIN_V", "GND_ISO", 444.5, 86.36)                # REFIN do ADC de tensão
C("100nF", "REFIN_I", "GND", 454.66, 86.36)                   # REFIN do ADC de corrente
C("10nF 0402", "VISO_OUT", "GNDP_ISO", 464.82, 86.36, C0402)  # C46: VISOOUT (12) / GND2 (13), laço curto do pino 13
text("REFIN com 100 nF: condição de teste de todas as tabelas do ADS131M08 (SBAS950B).\n"
     "Não usar o modo current-detect: o datasheet proíbe capacitor no REFIN nesse modo.", 444.5, 96.52)

sch_lib.write(sys.argv[1], "A1", "PRISMA ANALYZER — Medição (rev B)", "2026-12-04", "B",
              "2x ADS131M08 sincronizados, barreira reforçada, sensores identificados, autoteste por referência")

# Biblioteca do projeto com o LT5400, para o ERC achar o símbolo (o mesmo texto embutido no esquema).
pasta = os.path.dirname(os.path.abspath(sys.argv[1]))
simbolo = sch_lib.lib_syms["PRISMA:LT5400"].replace('(symbol "PRISMA:LT5400"', '(symbol "LT5400"', 1)
with open(os.path.join(pasta, "PRISMA.kicad_sym"), "w", encoding="utf-8") as f:
    f.write('(kicad_symbol_lib\n\t(version 20251024)\n\t(generator "esquema_02.py")\n\t(generator_version "10.0")\n\t'
            + simbolo + "\n)\n")
with open(os.path.join(pasta, "sym-lib-table"), "w", encoding="utf-8") as f:
    f.write('(sym_lib_table\n\t(version 7)\n\t(lib (name "PRISMA")(type "KiCad")(uri "${KIPRJMOD}/PRISMA.kicad_sym")'
            '(options "")(descr "Símbolos do PRISMA ANALYZER (gerados)"))\n)\n')
