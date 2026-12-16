"""Esquema da placa principal, rev H (a placa única do aparelho, atrás da HMI CrowPanel P4).

    python esquema_principal.py saida/placa_principal/placa_principal.kicad_sch      # gerar_pcb.py faz isso

O que mudou em relação às revisões anteriores e por quê: ver placa_principal/LEIAME.md. As revisões
anteriores estão no histórico do Git (rev A: tag placas-rev-a).
Resumo:
  * ADS131M08 nos dois domínios: canais 0–3 medem, 4 = referência externa (ADR4525)
    para acompanhar a deriva de ganho, 5 = NTC (temperatura), 6–7 em curto (offset e ruído).
  * Isolação reforçada: ISOW7741 (alimentação + SPI) e ISO7762 (clock, ~SYNC, ~DRDY).
  * Divisor de tensão em MELF 0207 HV (Vishay MMB 0207 HV, Umax 1000 V), perna baixa com TCR baixo.
  * Entradas de corrente só em TENSÃO (TC com carga no sensor, TC 333 mV ou Rogowski):
    sem carga nem jumper na placa. O modo de cada canal vem da identificação do sensor
    (EEPROM 1-Wire no conector), lida por DS2484 + TMUX1108 + PCA9536 no I2C.
  * ESP32-S3 (módulo WROOM-1) soldado na placa; os dois SPI vão direto do módulo aos ADCs.
  * Rev F (2026-12-12, placa_principal/REV_F.md): a HMI é a Elecrow CrowPanel Advance 7" P4. Saíram
    o Pi 5, a EEPROM do HAT e o áudio. Entraram a USB-C (USB nativa do ESP e carga), a UART e
    os 5 V da CrowPanel (bloco 9), o BQ25895 com pack 1S2P, o boost TPS61022 com chave para a
    tela e o buck-boost TPS63001 de 3,3 V (bloco 10) e o DS3231SN (bloco 11).
  * Rev G (2026-12-13, placa_principal/REV_G.md): os bornes de tensão (Cliff FCR7370) vão soldados na
    borda da ilha; saem os fios dos bornes de painel SEB 2610.
  * Rev H (2026-12-16, placa_principal/REV_H.md): 4 bornes (L1, L2, L3, N) na borda esquerda da ilha,
    para a face esquerda da caixa; sai o borne do PE e o divisor dele (o canal 3 do ADC de tensão fica em
    curto, como o 6 e o 7). Os M8 saem da placa: vão numa placa de sensores na face direita da caixa
    (esquema_sensores.py), ligada a esta pelo J6 (cabo plano de 16 vias).

ATENÇÃO: gera o esquema do zero. Grave em ferramentas/saida/, não sobre o esquema do projeto.
"""
import os
import re
import sys

import sch_lib
from sch_lib import *  # noqa: F401,F403

sch_lib.start("placa_principal", "6a1d3c52-8f0b-4c7e-9d2a-3b5e7f1a0c94")

MELF = "Resistor_SMD:R_MELF_MMB-0207"
R0805 = "Resistor_SMD:R_0805_2012Metric"
FB0603 = "Inductor_SMD:L_0603_1608Metric"
FB0402 = "Inductor_SMD:L_0402_1005Metric"
SOIC8 = "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm"
MSOP8EP = "Package_SO:MSOP-8-1EP_3x3mm_P0.65mm_EP1.68x1.88mm"  # LT5400 (MS8E): pad exposto 1,88 × 1,68 mm
# Rev H: os M8 ficam na placa de sensores; aqui, o conector do cabo plano até ela (2 × 8, 1,27 mm, com
# guia e chave; SMD na face de baixo). A ordem dos pinos é a mesma nas duas pontas: o cabo liga pino a pino.
CONN_CABO = "Connector_PinHeader_1.27mm:PinHeader_2x08_P1.27mm_Vertical_SMD"  # Samtec FTSH-108-01-L-DV-K [conferir]
_original_fp_ok = sch_lib.fp_ok
# Rev G: bornes de 4 mm com gola soldados na borda da ilha (Cliff FCR7370, 1 kV CAT III), na face de baixo.
# Todos os pads do footprint são o pino 1: as duas meias-luas do contato e as pernas do suporte.
BORNE = "PRISMA:Cliff_FCR7370_S16N-2PC"
sch_lib.fp_ok = lambda fp: fp == BORNE or _original_fp_ok(fp)
cnt.update({"JP": 0, "X": 0, "FB": 0, "RN": 0, "TP": 0, "BT": 0})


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


text("PRISMA ANALYZER — Placa principal (rev H)", 15.24, 12.7, 2.54, True)
text("Dois ADS131M08 com o MESMO clock de 8,192 MHz e o MESMO ~SYNC. Canais 0–3 medem (na tensão, 0–2: desde a rev H o 3 fica em curto, sem o PE); "
     "4 = referência externa ADR4525 (deriva de ganho em tempo real), 5 = NTC (temperatura), 6–7 em curto (offset e ruído).\n"
     "Tensões no domínio ISOLADO (GND_ISO = N), correntes no domínio do sistema (GND). Barreira REFORÇADA: ISOW7741 (isoPower + SPI) e ISO7762 (clock, ~SYNC, ~DRDY).\n"
     "Antes de fabricar: conferir os itens [conferir] de placa_principal/LEIAME.md (escoamento da IEC 61010-1, VSEL do ISOW7741, REFIN do ADS131M08).", 15.24, 19.05)

# ============ 1. Entradas de tensão (domínio isolado) ============
text("1 · Entradas de tensão — domínio ISOLADO (GND_ISO = N)", 15.24, 40.64, 1.8, True)
text("Divisor 4 × 499k MMB 0207 HV (1 %, 50 ppm/°C, Umax 1000 V) / 2,10k 0,1 % 10 ppm/°C: razão 951,5:1. 600 V rms -> 0,89 V pico (FS ±1,2 V, ganho 1).\n"
     "Filtro 470 + 470 / 2,2 nF C0G: com a perna baixa do divisor em série, fc ≈ 24 kHz (rev A: ≈ 3,9 kHz). Até 3 kHz o RC é um atraso fixo de ≈ 6,7 µs,\n"
     "compensado pelo atraso do canal na calibração; queda de 0,8 % na 50ª harmônica a 60 Hz.", 15.24, 45.72)
place("Connector_Generic", "Conn_01x01", nref("J"), "N (borne FCR7370L, azul)", 22.86, 58.42,
      {"1": "GND_ISO"}, BORNE)
# GND_ISO vem do GND2 do ISOW7741 pela ferrite do bloco 8: o PWR_FLAG fica lá

# A Cliff só faz o FCR7370 em preto (B), vermelho (R), verde (G) e azul (L).
# Rev H: sem o borne do PE. A numeração pula as peças dele (J5, R22–R28, C4): a placa mantém as referências.
vch = [("L1", "FCR7370B, preto"), ("L2", "FCR7370B, preto"), ("L3", "FCR7370B, preto")]
for k, (ph, cor) in enumerate(vch):
    y = 76.2 + k * 33.02
    place("Connector_Generic", "Conn_01x01", nref("J"), f"{ph} (borne {cor})", 22.86, y,
          {"1": f"{ph}_IN"}, BORNE)
    prev = f"{ph}_IN"
    for i in range(4):
        nxt = f"{ph}_H{i+1}" if i < 3 else f"{ph}_DIV"
        R("499k 1% MMB0207 HV", prev, nxt, 40.64 + i * 15.24, y, MELF)
        prev = nxt
    R("2.10k 0.1% 10ppm", f"{ph}_DIV", "GND_ISO", 109.22, y, R0805)
    R("470 0.1%", f"{ph}_DIV", f"V{k}_P", 124.46, y)
    R("470 0.1%", "GND_ISO", f"V{k}_N", 137.16, y)
    C("2.2nF C0G", f"V{k}_P", f"V{k}_N", 149.86, y)
cnt["J"] += 1
cnt["R"] += 7
cnt["C"] += 1
text("Canal 3 (PE–N até a rev G): entradas em curto no GND_ISO, como as dos canais 6 e 7.", 22.86, 175.26)

# ============ 2. ADC de tensão (isolado) ============
text("2 · ADC de tensão (isolado) e autoteste", 195.58, 40.64, 1.8, True)
adc("V", "GND_ISO", "AVDD_ISO", "VISO", "CAP_V", {
    "XTAL1/CLKIN": "CLKIN_ISO", "SCLK": "SCLK_ISO", "DIN": "DIN_ISO", "DOUT": "DOUT_ISO",
    "~{CS}": "CS_ISO", "~{DRDY}": "DRDY_ISO", "~{SYNC}/~{RESET}": "SYNC_ISO",
    "AIN3P": "GND_ISO", "AIN3N": "GND_ISO"}, 238.76, 106.68)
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
     "EN/FLT com pull-up de 10k: conversor sempre ligado; o ESP lê a falha (nível baixo) no IO21 (bloco 9).", 320.04, 152.4)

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
text("Rev H: os M8 (4 pinos com trava: 1 = sinal +, 2 = sinal −, 3 = ID, EEPROM 1-Wire DS28E07 no sensor; 4 = GND/blindagem) ficam\n"
     "na placa de sensores, na face direita da caixa. J6: cabo plano de 16 vias até ela, 4 por sensor (+, −, ID, GND), o GND entre os sensores.\n"
     "Sem carga nem jumper: TC com saída em corrente usa a carga DENTRO do plugue (nunca abre o secundário). Rogowski passivo: PGA 8–128 e integração digital no ESP.\n"
     "Polarização 100k por perna ao GND; filtro 470 + 470 / 2,2 nF C0G (fc ≈ 77 kHz). O modo (TC, 333 mV, Rogowski), o ganho e os coeficientes vêm da EEPROM do sensor.", 15.24, 259.08)
ich = ["IA", "IB", "IC", "IN"]
cabo = {}
for k, ph in enumerate(ich):
    cabo.update({str(4 * k + 1): f"{ph}_P", str(4 * k + 2): f"{ph}_M", str(4 * k + 3): f"ID{k+1}", str(4 * k + 4): "GND"})
place("Connector_Generic", "Conn_02x08_Odd_Even", nref("J"), "FTSH-108-01-L-DV-K (cabo da placa de sensores)", 12.7, 342.9,
      cabo, CONN_CABO)
cnt["J"] += 3                                         # J7–J9 eram os outros M8: a placa mantém as referências
for k, ph in enumerate(ich):
    y = 289.56 + k * 38.1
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

text("6 · Clock e ligação ao ESP32-S3", 330.2, 254.0, 1.8, True)
place("Oscillator", "ASE-xxxMHz", nref("X"), "8.192MHz (ASE-8.192MHZ)", 345.44, 274.32,
      {"EN": "+3V3", "GND": "GND", "OUT": "CLK_8M_SRC", "Vdd": "+3V3"})
R("33", "CLK_8M_SRC", "CLK_8M", 368.3, 274.32)
C("100nF", "+3V3", "GND", 330.2, 287.02)
text("Um só oscilador: CLKIN direto no ADC de corrente e pela\nbarreira (ISO7762) no de tensão.", 322.58, 297.18)

# Rev C: o J10 (2×8 até o ESP na placa 01) saiu; o ESP está no bloco 9 e as redes abaixo vão direto a ele.
R("10k", "+3V3", "CS_I", 325.12, 360.68)
R("10k", "+3V3", "CS_V", 335.28, 360.68)
R("10k", "+3V3", "~{SYNC}", 345.44, 360.68)
R("10k", "+3V3", "DRDY_I", 355.6, 360.68)
R("2.2k", "+3V3", "SDA", 365.76, 360.68)
R("2.2k", "+3V3", "SCL", 375.92, 360.68)
text("Dois SPI (SPI2 e SPI3 do ESP32-S3): cada ADC tem 10 palavras de 24 bits por amostra;\n"
     "lidos em paralelo a 8 MHz levam ~32 µs dos 62,5 µs (em série seriam ~64 µs: não cabe).\n"
     "+3V3 vem do buck-boost TPS63001 (bloco 10). Pulso em ~SYNC depois de configurar os dois ADCs.", 322.58, 378.46)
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
# placa_principal.py continuam valendo.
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

# ============ 9. ESP32-S3, USB-C e ligação com a HMI (rev F, 2026-12-12) ============
# No fim do script, como o bloco 8: as referências dos blocos 1–8 não mudam.
text("9 · ESP32-S3, USB-C e ligação com a HMI CrowPanel", 571.5, 40.64, 1.8, True)
text("Rev F: a HMI é a Elecrow CrowPanel Advance 7\" ESP32-P4 V2.0 (placa_principal/REV_F.md). Saíram o Pi 5, a EEPROM do HAT e o áudio\n"
     "(a CrowPanel V2.0 já tem microfones ES7210, codec ES8311 e saída de alto-falante).\n"
     "Dados: UART0 do ESP (GPIO43/44) até o UART0_OUT da CrowPanel (HY2.0-4P, 3,3 V). Alimentação da tela: +5V_HMI até o UART_5V_IN\n"
     "(XH2.54-4P); a UART desse conector é de 5 V e fica sem ligação. Gravação e PC: USB nativa do ESP (GPIO19/20) no USB-C do aparelho.", 571.5, 60.96)

J_HMI_UART = "Connector_JST:JST_PH_S4B-PH-K_1x04_P2.00mm_Horizontal"   # HY2.0 tem o mesmo passo do PH
J_HMI_PWR = "Connector_JST:JST_XH_S4B-XH-A_1x04_P2.50mm_Horizontal"
place("Connector_Generic", "Conn_01x04", nref("J"), "CrowPanel UART0_OUT (HY2.0-4P)", 609.6, 96.52,
      {"1": "GND", "2": "NC", "3": "HMI_TXD", "4": "HMI_RXD"}, J_HMI_UART)
place("Connector_Generic", "Conn_01x04", nref("J"), "CrowPanel UART_5V_IN (XH2.54-4P)", 609.6, 127.0,
      {"1": "GND", "2": "+5V_HMI", "3": "NC", "4": "NC"}, J_HMI_PWR)
C("22uF 10V", "+5V_HMI", "GND", 635.0, 127.0, C0805)
text("Ordem do desenho da Elecrow (esquema V2.0): UART0_OUT = GND, VDD_3V3, TXD1, RXD1; UART_5V_IN = GND, +5V_IN, RXD3, TXD3.\n"
     "[conferir] o pino 1 dos dois conectores na placa comprada antes de fazer os cabos. O VDD_3V3 da tela não se liga aqui.", 571.5, 147.32)

# ESP32-S3-WROOM-1-N8R8: GPIO 35–37 são da PSRAM octal. Strapping (0, 3, 45, 46) sem uso externo.
place("RF_Module", "ESP32-S3-WROOM-1", nref("U"), "ESP32-S3-WROOM-1-N8R8", 736.6, 114.3, {
    "GND": "GND", "3V3": "+3V3", "EN": "ESP_EN",
    "IO4": "SCLK_I", "IO5": "MOSI_I", "IO6": "MISO_I", "IO15": "CS_I", "IO17": "DRDY_I",
    "IO12": "SCLK_V", "IO11": "MOSI_V", "IO7": "MISO_V", "IO16": "CS_V", "IO18": "DRDY_V",
    "IO8": "~{SYNC}", "IO1": "SDA", "IO2": "SCL", "IO21": "ISOW_EN",
    "IO0": "ESP_IO0", "RXD0": "ESP_RXD", "TXD0": "ESP_TXD",
    "USB_D-": "USB_DN", "USB_D+": "USB_DP",
    "IO9": "CC1_ADC", "IO10": "CC2_ADC", "IO13": "CHG_INT", "IO14": "HMI_EN", "IO47": "RTC_SQW", "IO48": "BTN_PWR",
    "IO3": "NC", "IO46": "NC", "IO45": "NC", "IO35": "NC", "IO36": "NC", "IO37": "NC",
    "IO38": "NC", "IO39": "NC", "IO40": "NC", "IO41": "NC", "IO42": "NC"})
C("22uF 10V", "+3V3", "GND", 787.4, 96.52, C0805)               # 3V3 do módulo (pino 2)
C("100nF", "+3V3", "GND", 797.56, 96.52)
R("10k", "+3V3", "ESP_EN", 787.4, 124.46)                      # EN, com o RC da Espressif
C("1uF", "ESP_EN", "GND", 797.56, 124.46)
place("Switch", "SW_Push", nref("SW"), "EN (reset)", 797.56, 147.32, {"1": "ESP_EN", "2": "GND"},
      "Button_Switch_SMD:SW_Push_1P1T_NO_CK_KMR2")
R("10k", "+3V3", "ESP_IO0", 787.4, 170.18)                     # IO0 em alto = partida normal
place("Switch", "SW_Push", nref("SW"), "BOOT (IO0)", 797.56, 193.04, {"1": "ESP_IO0", "2": "GND"},
      "Button_Switch_SMD:SW_Push_1P1T_NO_CK_KMR2")
R("100", "HMI_TXD", "ESP_RXD", 762.0, 170.18)                  # TXD1 da CrowPanel -> RXD0 do ESP
R("100", "ESP_TXD", "HMI_RXD", 762.0, 193.04)                  # TXD0 do ESP -> RXD1 da CrowPanel
text("UART0 (GPIO43/44) = ligação com a HMI; a HMI atualiza o ESP por OTA nessa UART.\n"
     "IO9/IO10 = CC1/CC2 (ADC1), IO13 = INT do BQ25895, IO14 = HMI_EN,\n"
     "IO47 = 1 Hz do DS3231, IO48 = botão liga/desliga (lido pelo D).", 736.6, 210.82)

# USB-C do aparelho: carga (VBUS -> BQ25895) e USB nativa do ESP.
place("Connector", "USB_C_Receptacle_USB2.0_16P", nref("J"), "USB4105-GF-A", 609.6, 190.5, {
    "VBUS": "VBUS", "CC1": "CC1", "CC2": "CC2", "D+": "USB_DP", "D-": "USB_DN",
    "SBU1": "NC", "SBU2": "NC", "GND": "GND", "SHIELD": "GND"},
      "Connector_USB:USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal")
place("Power_Protection", "USBLC6-2SC6", nref("U"), "USBLC6-2SC6", 650.24, 177.8,
      {"I/O1": "USB_DP", "I/O2": "USB_DN", "VBUS": "VBUS", "GND": "GND"})
R("5.1k 1%", "CC1", "GND", 660.4, 203.2)                        # Rd: o aparelho é só consumidor
R("5.1k 1%", "CC2", "GND", 670.56, 203.2)
R("10k", "CC1", "CC1_ADC", 680.72, 203.2)
R("10k", "CC2", "CC2_ADC", 690.88, 203.2)
pwr_flag("VBUS", 701.04, 177.8)
text("CC com Rd de 5,1 kΩ (funciona com a bateria morta). O ESP lê a tensão do CC ativo e ajusta o IINLIM do BQ25895:\n"
     "0,25–0,61 V = USB padrão, 0,70–1,16 V = 1,5 A, 1,31–2,04 V = 3 A. D+/D− do BQ25895 sem ligação (as linhas são do ESP).", 571.5, 228.6)

# ============ 10. Bateria e alimentação (rev F) ============
text("10 · Bateria 1S2P e alimentação (BQ25895, boost de 5 V da tela, 3,3 V)", 571.5, 266.7, 1.8, True)
place("Battery_Management", "BQ25895RTW", nref("U"), "BQ25895RTWR", 609.6, 320.04, {
    "VBUS": "VBUS", "D+": "NC", "D-": "NC", "STAT": "CHG_STAT", "SCL": "SCL", "SDA": "SDA",
    "~{INT}": "CHG_INT", "OTG": "GND", "~{CE}": "GND", "ILIM": "ILIM", "TS": "TS", "~{QON}": "QON",
    "BAT": "VBAT", "SYS": "SYS", "PGND": "GND", "SW": "CHG_SW", "BTST": "CHG_BTST", "REGN": "REGN",
    "PMID": "PMID", "DSEL": "NC"})
place("Device", "L", nref("L"), "1uH XAL6030", 650.24, 304.8, {"1": "CHG_SW", "2": "SYS"},
      "Inductor_SMD:L_Coilcraft_XAL6030-XXX")
for i, (val, top, bot, fp) in enumerate([
        ("1uF 25V", "VBUS", "GND", C0603), ("10uF 25V", "PMID", "GND", C0805),
        ("47nF", "CHG_BTST", "CHG_SW", C0603), ("4.7uF 10V", "REGN", "GND", C0805),
        ("10uF 10V", "SYS", "GND", C0805), ("10uF 10V", "SYS", "GND", C0805),
        ("10uF 10V", "VBAT", "GND", C0805)]):
    C(val, top, bot, 571.5 + i * 10.16, 365.76, fp)
R("120 1%", "ILIM", "GND", 642.62, 365.76)                     # ILIM: 355 / 120 Ω ≈ 3 A no máximo
R("5.23k 1%", "REGN", "TS", 652.78, 365.76)                    # TS: divisor do datasheet para NTC 10k
R("30.1k 1%", "TS", "GND", 662.94, 365.76)
R("2.2k", "REGN", "CHG_LED", 571.5, 391.16)
place("Device", "LED", nref("D"), "verde (carregando)", 586.74, 391.16, {"A": "CHG_LED", "K": "CHG_STAT"},
      "LED_SMD:LED_0603_1608Metric")
R("10k", "+3V3", "CHG_INT", 601.98, 391.16)
place("Switch", "SW_Push", nref("SW"), "LIGA (QON)", 617.22, 391.16, {"1": "QON", "2": "GND"},
      "Button_Switch_SMD:SW_Push_1P1T_NO_CK_KMR2")
place("Connector_Generic", "Conn_01x02", nref("J"), "botão do painel (QON, GND)", 640.08, 391.16,
      {"1": "QON", "2": "GND"}, "Connector_JST:JST_PH_S2B-PH-K_1x02_P2.00mm_Horizontal")
place("Diode", "BAT54W", nref("D"), "BAT54W", 660.4, 391.16, {"A": "BTN_PWR", "K": "QON", "NC": "NC"})
R("10k", "+3V3", "BTN_PWR", 675.64, 391.16)
# Pack: XH de 90° com 2 contatos por polo (2 × 3 A). O VH de 90° tem 8,7 mm de altura e não cabe sob a
# tampa, a 8 mm da placa; o pico é de ≈ 3,8 A (tela com 2 A pelo boost e a bateria em 3,0 V).
place("Connector_Generic", "Conn_01x04", nref("J"), "pack 1S2P 18650 com BMS (BAT+ ×2, BAT− ×2)", 581.66, 416.56,
      {"1": "VBAT", "2": "VBAT", "3": "GND", "4": "GND"}, J_HMI_PWR)
place("Connector_Generic", "Conn_01x02", nref("J"), "NTC do pack (10k B3435)", 627.38, 416.56,
      {"1": "TS", "2": "GND"}, "Connector_JST:JST_PH_S2B-PH-K_1x02_P2.00mm_Horizontal")
pwr_flag("SYS", 632.46, 281.94)
text("BQ25895: NVDC, carga até 5 A, BATFET de até 9 A; I2C 0x6A no mesmo barramento do DS2484 (0x18), PCA9536 (0x41) e DS3231 (0x68).\n"
     "SYS alimenta tudo, com ou sem USB. ILIM de 120 Ω limita a entrada a ≈ 3 A; o ESP baixa o IINLIM conforme o CC.\n"
     "QON: o botão tira o BQ25895 do modo de transporte (liga). O ESP lê o mesmo botão pelo D (IO48) e, num toque longo,\n"
     "põe o BQ25895 em modo de transporte (desliga). [conferir] valores de L, C e TS no datasheet SLUSC88 antes de fabricar.", 571.5, 444.5)

# Boost dos 5 V da tela: 5,1 V para compensar o Schottky DSS34 da entrada da CrowPanel.
place("Converter_DCDC", "TPS61022", nref("U"), "TPS61022RWUR", 698.5, 314.96, {
    "VIN": "SYS", "SW": "BST_SW", "VOUT": "+5V_BST", "FB": "BST_FB", "EN": "HMI_EN", "MODE": "GND", "GND": "GND"})
place("Device", "L", nref("L"), "1uH XAL6030", 685.8, 287.02, {"1": "SYS", "2": "BST_SW"},
      "Inductor_SMD:L_Coilcraft_XAL6030-XXX")
R("750k 1%", "+5V_BST", "BST_FB", 680.72, 340.36)              # 0,6 V × (1 + 750/100) = 5,1 V
R("100k 1%", "BST_FB", "GND", 690.88, 340.36)
C("22uF 10V", "+5V_BST", "GND", 701.04, 340.36, C1206)
C("22uF 10V", "+5V_BST", "GND", 711.2, 340.36, C1206)
C("22uF 10V", "+5V_BST", "GND", 721.36, 340.36, C1206)
C("10uF 10V", "SYS", "GND", 731.52, 340.36, C0805)
R("100k", "+3V3", "HMI_EN", 741.68, 340.36)                    # tela ligada por padrão

# Chave da tela: AO3401A no lado alto, comandada pelo 2N7002.
place("Transistor_FET", "AO3401A", nref("Q"), "AO3401A", 767.08, 312.42,
      {"G": "HMI_GATE", "S": "+5V_BST", "D": "+5V_HMI"})
place("Transistor_FET", "2N7002", nref("Q"), "2N7002", 767.08, 337.82,
      {"G": "HMI_EN", "S": "GND", "D": "HMI_PD"})
R("47k", "+5V_BST", "HMI_GATE", 787.4, 355.6)
R("10k", "HMI_GATE", "HMI_PD", 797.56, 355.6)                  # Vgs ≈ −4,2 V com o 2N7002 ligado
C("100nF", "HMI_GATE", "+5V_HMI", 807.72, 355.6)               # partida suave (Miller)
text("HMI_EN alto (padrão, pull-up): boost ligado e AO3401A conduzindo.\n"
     "Assim a tela liga mesmo sem firmware no ESP e pode regravá-lo.\n"
     "HMI_EN baixo: desliga a tela sem parar a medição.\n"
     "[conferir] 2 A contínuos com a bateria em 3,0 V (TPS61022) e a partida suave.", 680.72, 368.3)

# 3,3 V: buck-boost a partir do SYS (3,0–4,4 V).
place("Regulator_Switching", "TPS63001", nref("U"), "TPS63001DRCR (3,3 V)", 698.5, 401.32, {
    "VIN": "SYS", "VINA": "SYS_A", "EN": "SYS", "PS/SYNC": "SYS_A", "L1": "BB_L1", "L2": "BB_L2",
    "VOUT": "+3V3", "FB": "+3V3", "GND": "GND", "PGND": "GND"})
place("Device", "L", nref("L"), "2.2uH XAL4020", 660.4, 401.32, {"1": "BB_L1", "2": "BB_L2"},
      "Inductor_SMD:L_Coilcraft_XAL4020-XXX")
R("100", "SYS", "SYS_A", 680.72, 431.8)
C("100nF", "SYS_A", "GND", 690.88, 431.8)
C("10uF 10V", "SYS", "GND", 701.04, 431.8, C0805)
C("22uF 10V", "+3V3", "GND", 711.2, 431.8, C0805)
C("22uF 10V", "+3V3", "GND", 721.36, 431.8, C0805)
C("100nF", "+3V3", "GND", 731.52, 431.8)
pwr_flag("SYS_A", 744.22, 424.18)                             # VINA: SYS pelo filtro RC
text("TPS63001: PS/SYNC alto = PWM fixo (menos ruído para os ADCs). Carga ≈ 180 mA, picos de ≈ 450 mA no Wi-Fi do ESP.\n"
     "Indutores (saturação mínima): carregador 1 µH ≥ 7 A; boost 1 µH ≥ 10 A; buck-boost 2,2 µH ≥ 3 A.", 571.5, 474.98)

# ============ 11. Relógio ============
text("11 · Relógio (hora metrológica)", 762.0, 383.54, 1.8, True)
place("Timer_RTC", "DS3231M", nref("U"), "DS3231SN# (TCXO, ±2 ppm)", 787.4, 406.4, {
    "32KHZ": "NC", "VCC": "+3V3", "~{INT}/SQW": "RTC_SQW", "~{RST}": "NC", "GND": "GND", "VBAT": "RTC_VBAT",
    "SDA": "SDA", "SCL": "SCL"})
place("Device", "Battery_Cell", nref("BT"), "CR1220", 820.42, 406.4, {"+": "RTC_VBAT", "-": "GND"},
      "Battery:BatteryHolder_Keystone_3000_1x12mm")
pwr_flag("RTC_VBAT", 833.12, 391.16)                          # pilha do relógio
C("100nF", "+3V3", "GND", 777.24, 431.8)
R("10k", "+3V3", "RTC_SQW", 787.4, 431.8)
text("Símbolo do DS3231M: mesma pinagem SOIC-16\n"
     "do DS3231SN (pinos 5–12 ao GND, como pede\n"
     "o datasheet). SQW em 1 Hz no IO47.", 762.0, 457.2)

sch_lib.write(sys.argv[1], "A1", "PRISMA ANALYZER — Placa principal (rev H)", "2026-12-16", "H",
              "2x ADS131M08, barreira reforçada, sensores identificados, ESP32-S3, bateria 1S2P, HMI CrowPanel P4")

# Biblioteca do projeto com o LT5400, para o ERC achar o símbolo (o mesmo texto embutido no esquema).
pasta = os.path.dirname(os.path.abspath(sys.argv[1]))
simbolo = sch_lib.lib_syms["PRISMA:LT5400"].replace('(symbol "PRISMA:LT5400"', '(symbol "LT5400"', 1)
with open(os.path.join(pasta, "PRISMA.kicad_sym"), "w", encoding="utf-8") as f:
    f.write('(kicad_symbol_lib\n\t(version 20251024)\n\t(generator "esquema_principal.py")\n\t(generator_version "10.0")\n\t'
            + simbolo + "\n)\n")
with open(os.path.join(pasta, "sym-lib-table"), "w", encoding="utf-8") as f:
    f.write('(sym_lib_table\n\t(version 7)\n\t(lib (name "PRISMA")(type "KiCad")(uri "${KIPRJMOD}/PRISMA.kicad_sym")'
            '(options "")(descr "Símbolos do PRISMA ANALYZER (gerados)"))\n)\n')

# Footprints do projeto (o borne Cliff FCR7370; o M8 Phoenix vai para a placa de sensores): a fonte
# fica em ferramentas/PRISMA.pretty e vai para o lado do esquema, com a fp-lib-table.
import shutil
origem_fp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "PRISMA.pretty")
shutil.copytree(origem_fp, os.path.join(pasta, "PRISMA.pretty"), dirs_exist_ok=True)
with open(os.path.join(pasta, "fp-lib-table"), "w", encoding="utf-8") as f:
    f.write('(fp_lib_table\n\t(version 7)\n\t(lib (name "PRISMA")(type "KiCad")(uri "${KIPRJMOD}/PRISMA.pretty")'
            '(options "")(descr "Footprints do PRISMA ANALYZER"))\n)\n')
