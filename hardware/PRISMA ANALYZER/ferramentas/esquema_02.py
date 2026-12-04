"""Esquema da placa 02 — Medição (2× ADS131M04 sincronizados, tensão isolada).

    python esquema_02.py <saida.kicad_sch>

ATENÇÃO: gera o esquema do zero. Não aponte para o esquema do projeto se ele tiver
edições feitas à mão no KiCad: elas se perdem.
"""
import sys

import sch_lib
from sch_lib import *  # noqa: F401,F403

sch_lib.start("02_medição", "6a1d3c52-8f0b-4c7e-9d2a-3b5e7f1a0c94")

C1206 = "Capacitor_SMD:C_1206_3216Metric"
R1206 = "Resistor_SMD:R_1206_3216Metric"
FB0603 = "Inductor_SMD:L_0603_1608Metric"
cnt.update({"JP": 0, "X": 0, "FB": 0})

text("PRISMA ANALYZER — 02 Medição (rev A)", 15.24, 12.7, 2.54, True)
text("Dois ADS131M04 (24 bits, amostragem simultânea) com o MESMO clock de 8,192 MHz e o MESMO ~SYNC: tensão e corrente amostradas no mesmo instante.\n"
     "Tensões num domínio ISOLADO referenciado ao neutro (GND_ISO = N), correntes no domínio do sistema (GND). Barreira: ADuM5402 (isoPower + SPI) e ADuM1400.\n"
     "ATENÇÃO: tudo à esquerda da barreira fica no potencial da rede. Isolação básica de 2,5 kV nos ADuM540x/14xx: para CAT III 600 V use isoladores reforçados (ver LEIAME).", 15.24, 19.05)

# ============ 1. Entradas de tensão (domínio isolado) ============
text("1 · Entradas de tensão — domínio ISOLADO (GND_ISO = N)", 15.24, 40.64, 1.8, True)
text("Divisor 6×330k (1206, alta tensão/pulso) / 2,10k: 600 V rms -> 0,90 V pico (FS ±1,2 V, ganho 1). Filtro 1k+1k/10nF (fc ≈ 8 kHz), como no datasheet.", 15.24, 45.72)
place("Connector_Generic", "Conn_01x01", nref("J"), "N (borne 4 mm, azul)", 22.86, 58.42,
      {"1": "GND_ISO"}, "Connector:Banana_Jack_1Pin")
pwr_flag("GND_ISO", 40.64, 53.34)

vch = [("L1", "vermelho"), ("L2", "preto"), ("L3", "cinza"), ("PE", "verde/amarelo")]
for k, (ph, cor) in enumerate(vch):
    y = 76.2 + k * 33.02
    place("Connector_Generic", "Conn_01x01", nref("J"), f"{ph} (borne 4 mm, {cor})", 22.86, y,
          {"1": f"{ph}_IN"}, "Connector:Banana_Jack_1Pin")
    prev = f"{ph}_IN"
    for i in range(6):
        nxt = f"{ph}_H{i+1}" if i < 5 else f"{ph}_DIV"
        R("330k 1% HV", prev, nxt, 40.64 + i * 12.7, y, R1206)
        prev = nxt
    R("2.10k 0.1%", f"{ph}_DIV", "GND_ISO", 119.38, y)
    R("1k", f"{ph}_DIV", f"V{k}_P", 134.62, y)
    R("1k", "GND_ISO", f"V{k}_N", 147.32, y)
    C("10nF C0G", f"V{k}_P", f"V{k}_N", 160.02, y)

# ============ 2. ADC de tensão (isolado) ============
text("2 · ADC de tensão (isolado)", 187.96, 40.64, 1.8, True)
place("Analog_ADC", "ADS131M04xPW", nref("U"), "ADS131M04IPWR", 208.28, 101.6, {
    "AIN0P": "V0_P", "AIN0N": "V0_N", "AIN1P": "V1_P", "AIN1N": "V1_N",
    "AIN2P": "V2_P", "AIN2N": "V2_N", "AIN3P": "V3_P", "AIN3N": "V3_N",
    "AVDD": "AVDD_ISO", "DVDD": "VISO", "AGND": "GND_ISO", "DGND": "GND_ISO", "CAP": "CAP_V",
    "CLKIN": "CLKIN_ISO", "SCLK": "SCLK_ISO", "DIN": "DIN_ISO", "DOUT": "DOUT_ISO",
    "~{CS}": "CS_ISO", "~{DRDY}": "DRDY_ISO", "~{SYNC}/~{RESET}": "SYNC_ISO"})
place("Device", "FerriteBead_Small", nref("FB"), "600R@100MHz", 190.5, 147.32, {"1": "VISO", "2": "AVDD_ISO"}, FB0603)
C("1uF 10V", "AVDD_ISO", "GND_ISO", 200.66, 147.32)
C("100nF", "AVDD_ISO", "GND_ISO", 210.82, 147.32)
C("1uF 10V", "VISO", "GND_ISO", 220.98, 147.32)
C("220nF", "CAP_V", "GND_ISO", 231.14, 147.32)
pwr_flag("VISO", 241.3, 142.24)
pwr_flag("AVDD_ISO", 251.46, 142.24)

# ============ 3. Barreira de isolação ============
text("3 · Barreira de isolação", 264.16, 40.64, 1.8, True)
text("<<< lado da rede (GND_ISO)          lado do sistema (GND) >>>", 254.0, 50.8)
place("Isolator", "ADuM5402", nref("U"), "ADuM5402CRWZ", 289.56, 81.28, {
    "VDD1": "+3V3", "GND1": "GND", "VIA": "SCLK", "VIB": "MOSI", "VOC": "MISO_V", "VOD": "DRDY_V",
    "RCOUT": "NC", "GNDISO": "GND_ISO", "VSEL": "GND_ISO", "VID": "DRDY_ISO", "VIC": "DOUT_ISO",
    "VOB": "DIN_ISO", "VOA": "SCLK_ISO", "VISO": "VISO"})
text("ADuM5402: lado 1 à esquerda do símbolo é o SISTEMA.\nVSEL em GNDISO -> VISO 3,3 V (conferir no datasheet)", 271.78, 106.68)
C("10uF 10V", "+3V3", "GND", 271.78, 124.46, C1206)
C("100nF", "+3V3", "GND", 281.94, 124.46)
C("10uF 10V", "VISO", "GND_ISO", 297.18, 124.46, C1206)
C("100nF", "VISO", "GND_ISO", 307.34, 124.46)

place("Isolator", "ADuM1400xRW", nref("U"), "ADuM1400CRWZ (90 Mbps)", 289.56, 165.1, {
    "VDD1": "+3V3", "GND1": "GND", "VIA": "CS_V", "VIB": "CLK_8M", "VIC": "~{SYNC}", "VID": "GND",
    "NC": "NC", "GND2": "GND_ISO", "VE2": "VISO", "VOD": "NC", "VOC": "SYNC_ISO", "VOB": "CLKIN_ISO",
    "VOA": "CS_ISO", "VDD2": "VISO"})
C("100nF", "+3V3", "GND", 271.78, 190.5)
C("100nF", "VISO", "GND_ISO", 307.34, 190.5)

# ============ 4. Entradas de corrente (domínio do sistema) ============
text("4 · Entradas de corrente — TC (saída em tensão ou em corrente) ou Rogowski, domínio do sistema (GND)", 15.24, 218.44, 1.8, True)
text("Jumper JPx FECHADO = TC com saída em corrente (carga 27 Ω: TC 100 A:50 mA -> 1,35 V rms). ABERTO = TC com saída em tensão (até 1 V rms) ou Rogowski (ganho do PGA até 128, integração no software).\n"
     "Atenuador ÷2 (1k/1k por perna) + filtro 1k/10nF. Ponta = sinal +, corpo = sinal −.", 15.24, 223.52)
ich = ["IA", "IB", "IC", "IN"]
for k, ph in enumerate(ich):
    y = 248.92 + k * 38.1
    place("Connector_Audio", "AudioJack3", nref("J"), f"{ph} (P2 3,5 mm)", 22.86, y,
          {"T": f"{ph}_P", "S": f"{ph}_M", "R": "NC"}, "Connector_Audio:Jack_3.5mm_CUI_SJ1-3523N_Horizontal")
    R("27 1% 0.25W", f"{ph}_P", f"{ph}_B", 40.64, y, R1206)
    place("Jumper", "SolderJumper_2_Open", nref("JP"), "TC corrente", 55.88, y + 10.16,
          {"A": f"{ph}_B", "B": f"{ph}_M"}, "Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm")
    place("Device", "D_TVS", nref("D"), "SMAJ5.0CA", 76.2, y - 5.08, {"1": f"{ph}_P", "2": "GND"}, "Diode_SMD:D_SMA")
    place("Device", "D_TVS", nref("D"), "SMAJ5.0CA", 76.2, y + 7.62, {"1": f"{ph}_M", "2": "GND"}, "Diode_SMD:D_SMA")
    R("1k 0.1%", f"{ph}_P", f"{ph}_PD", 93.98, y)
    R("1k 0.1%", f"{ph}_PD", "GND", 106.68, y)
    R("1k 0.1%", f"{ph}_M", f"{ph}_MD", 119.38, y)
    R("1k 0.1%", f"{ph}_MD", "GND", 132.08, y)
    R("1k", f"{ph}_PD", f"I{k}_P", 144.78, y)
    R("1k", f"{ph}_MD", f"I{k}_N", 157.48, y)
    C("10nF C0G", f"I{k}_P", f"I{k}_N", 170.18, y)

# ============ 5. ADC de corrente, clock e conector do host ============
text("5 · ADC de corrente, clock e host (ESP32-S3)", 187.96, 218.44, 1.8, True)
place("Analog_ADC", "ADS131M04xPW", nref("U"), "ADS131M04IPWR", 208.28, 284.48, {
    "AIN0P": "I0_P", "AIN0N": "I0_N", "AIN1P": "I1_P", "AIN1N": "I1_N",
    "AIN2P": "I2_P", "AIN2N": "I2_N", "AIN3P": "I3_P", "AIN3N": "I3_N",
    "AVDD": "AVDD_I", "DVDD": "+3V3", "AGND": "GND", "DGND": "GND", "CAP": "CAP_I",
    "CLKIN": "CLK_8M", "SCLK": "SCLK", "DIN": "MOSI", "DOUT": "MISO_I",
    "~{CS}": "CS_I", "~{DRDY}": "DRDY_I", "~{SYNC}/~{RESET}": "~{SYNC}"})
place("Device", "FerriteBead_Small", nref("FB"), "600R@100MHz", 190.5, 330.2, {"1": "+3V3", "2": "AVDD_I"}, FB0603)
C("1uF 10V", "AVDD_I", "GND", 200.66, 330.2)
C("100nF", "AVDD_I", "GND", 210.82, 330.2)
C("1uF 10V", "+3V3", "GND", 220.98, 330.2)
C("220nF", "CAP_I", "GND", 231.14, 330.2)
pwr_flag("AVDD_I", 241.3, 325.12)

place("Oscillator", "ASE-xxxMHz", nref("X"), "8.192MHz (ASE-8.192MHZ)", 279.4, 248.92,
      {"EN": "+3V3", "GND": "GND", "OUT": "CLK_8M_SRC", "Vdd": "+3V3"})
R("33", "CLK_8M_SRC", "CLK_8M", 297.18, 248.92)
C("100nF", "+3V3", "GND", 264.16, 261.62)
text("Um só oscilador: CLKIN direto no ADC de corrente\ne pela barreira (ADuM1400) no ADC de tensão.", 256.54, 271.78)

place("Connector_Generic", "Conn_02x06_Odd_Even", nref("J"), "HOST ESP32-S3 (SPI)", 279.4, 307.34, {
    "1": "+3V3", "2": "GND", "3": "SCLK", "4": "MOSI", "5": "MISO_I", "6": "MISO_V",
    "7": "CS_I", "8": "CS_V", "9": "DRDY_I", "10": "DRDY_V", "11": "~{SYNC}", "12": "GND"},
      "Connector_PinHeader_2.54mm:PinHeader_2x06_P2.54mm_Vertical")
R("10k", "+3V3", "CS_I", 304.8, 330.2)
R("10k", "+3V3", "CS_V", 314.96, 330.2)
R("10k", "+3V3", "~{SYNC}", 325.12, 330.2)
R("10k", "+3V3", "DRDY_I", 335.28, 330.2)
text("MISO separado por ADC: a saída do isolador não fica em alta impedância.\nLer o ADC de corrente no ~DRDY_I; o de tensão está sincronizado (mesmo clock e ~SYNC).\n"
     "+3V3 vem da placa 01 (J8). Pulso em ~SYNC após configurar os dois ADCs.", 256.54, 347.98)
pwr_flag("+3V3", 345.44, 299.72)
power("power:PWR_FLAG", 355.6, 299.72, "PWR_FLAG"); wire(355.6, 299.72, 355.6, 302.26); power("power:GND", 355.6, 302.26, "GND")

sch_lib.write(sys.argv[1], "A2", "PRISMA ANALYZER — Medição", "2026-12-02", "A",
              "2x ADS131M04 sincronizados — tensão isolada (divisor resistivo), corrente TC/Rogowski")
