"""Esquema da placa 01 — Alimentação, rev B (BQ25798 + 2× TPS61089 + TLV75733 + RTC).

    python esquema_01.py <saida.kicad_sch>      # gerar_pcb.py 01 grava em saida/01_alimentação/

Blocos 1 a 7 vêm da rev A. O bloco 8, da rev B, acrescenta:
  * DS3231SN (RTC com TCXO, ±2 ppm de 0 a 40 °C) no I2C do ESP32-S3, endereço 0x68;
  * CR2032 em suporte SMD no VBAT, para a hora sobreviver com o aparelho desligado.
O firmware 0.11 (ANALYZER_RTC=1) já lê e acerta este RTC (01_alimentação/LEIAME.md).

O bloco 9 (2026-12-10, decisão do usuário: ligações entre placas de 90°, para a caixa ficar mais
rasa) troca os conectores verticais do host:
  * J5: o ESP32-S3-DevKitC-1 encaixa na placa, em duas barras fêmea 1x22, com a antena para fora
    da borda. O footprint (PRISMA:ESP32-S3-DevKitC-1_Soquete) e o modelo 3D do DevKit saem do
    desenho da Espressif e são gravados aqui, em PRISMA.pretty, ao lado do esquema;
  * J8: 2×8 de 90° com a pinagem do J10 da placa 02 (cabo pino a pino até ela);
  * J9: JST PH de 90° para o botão de painel (QON). O J4 (NTC do pack) também passa a ser de 90°.
A rev A está no histórico do Git (tag placas-rev-a).

ATENÇÃO: gera o esquema do zero. Não aponte para o esquema do projeto se ele tiver
edições feitas à mão no KiCad: elas se perdem.
"""
import os
import sys

import sch_lib
from sch_lib import *  # noqa: F401,F403  (R, C, place, text, ... usados no desenho)

ROOT_UUID = "154d5596-94a7-4305-bf4a-8def51b98aff"

# ---- ESP32-S3-DevKitC-1 v1.1 (desenho DXF da Espressif): placa de 25,40 × 62,865 mm; barras J1 e J3
# a 22,86 mm uma da outra, passo de 2,54 mm. Vista de cima, com a antena para cima: J1 à esquerda,
# J1-1 (3V3) junto da antena, a 1,565 mm da borda; a USB na outra ponta, a 61,3 mm do J1-1. O módulo
# (18 mm de largura) passa 6,285 mm da borda da placa do DevKit, e essa é a área da antena.
DEVKIT_NOME = "ESP32-S3-DevKitC-1_Soquete"
DEVKIT = f"PRISMA:{DEVKIT_NOME}"
DEVKIT_URL = ("https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/"
              "esp32-s3-devkitc-1/user_guide_v1.1.html")
DEVKIT_WRL = "ESP32-S3-DevKitC-1_v1.1.wrl"
FILEIRAS = 22.86            # J1 -> J3
PASSO = 2.54
BORDA_ANTENA = 1.565        # J1-1 -> borda da placa do DevKit, do lado da antena
BORDA_USB = 61.3            # J1-1 -> borda do lado da USB
MODULO = (2.48, 20.48, -7.85, 17.65)   # x0, x1, y0, y1 do ESP32-S3-WROOM-1 (y para baixo, a partir do J1-1)
SOQUETE_H = 8.5             # barra fêmea 1x22 (modelo do KiCad)
BARRA_MACHO_H = 2.5         # plástico da barra macho soldada no DevKit
_fp_ok = sch_lib.fp_ok
sch_lib.fp_ok = lambda fp: fp.startswith("PRISMA:") or _fp_ok(fp)   # o soquete vem da biblioteca do projeto


def desenhar(rev="B"):
    """Blocos 1 a 7 (os da rev A) e o bloco 8, o RTC da rev B."""
    sch_lib.start("01_alimentação", ROOT_UUID)

    # ================= LAYOUT (A3 420 x 297 mm) =================
    text(f"PRISMA ANALYZER — 01 Alimentação (rev {rev})", 15.24, 12.7, 2.54, True)
    text("Entradas USB-C 5 V e jack 12 V (OR automático por FETs back-to-back do BQ25798), bateria 1S Li-ion 18650,\n"
         "+5V_HMI (Raspberry/tela, ~3,5 A) e +5V_AUX (ESP32-S3, medição, sensores, ~1,5 A) por boosts TPS61089, +3V3 por LDO.\n"
         "Limites: conversor do BQ25798 5 A em SYS; BATFET 6 A RMS. Só com bateria, o total em 5 V fica em ~3–3,5 A contínuos.", 15.24, 19.05)

    # ---- Bloco 1: entradas ----
    text("1 · Entradas", 15.24, 33.02, 1.8, True)
    place("Connector", "USB_C_Receptacle_PowerOnly_6P", nref("J"), "USB-C 5V", 25.4, 55.88,
          {"A9": "VIN_USB", "B9": "VIN_USB", "A5": "CC1", "B5": "CC2", "A12": "GND", "B12": "GND", "SH": "GND"},
          "Connector_USB:USB_C_Receptacle_GCT_USB4125-xx-x_6P_TopMnt_Horizontal")
    R("5.1k", "CC1", "GND", 55.88, 50.8)
    R("5.1k", "CC2", "GND", 63.5, 50.8)
    place("Device", "D_TVS", nref("D"), "SMBJ24CA", 76.2, 50.8, {"1": "VIN_USB", "2": "GND"}, "Diode_SMD:D_SMB")

    place("Connector", "Barrel_Jack", nref("J"), "JACK 12V", 25.4, 88.9,
          {"1": "VIN_DC_J", "2": "GND"}, "Connector_BarrelJack:BarrelJack_Horizontal")
    place("Device", "Fuse", nref("F"), "4 A rápido", 50.8, 88.9, {"1": "VIN_DC_J", "2": "VIN_DC"}, "Fuse:Fuse_1812_4532Metric")
    place("Device", "D_TVS", nref("D"), "SMBJ24CA", 66.04, 88.9, {"1": "VIN_DC", "2": "GND"}, "Diode_SMD:D_SMB")

    # FETs back-to-back: porta 1 = jack DC (prioritária), porta 2 = USB-C
    text("ACFET/RBFET (fonte comum)", 93.98, 33.02, 1.27, True)
    place("Transistor_FET", "CSD17577Q3A", nref("Q"), "CSD17577Q3A", 99.06, 48.26, {"D": "VIN_DC", "S": "SRC1", "G": "ACDRV1"})
    place("Transistor_FET", "CSD17577Q3A", nref("Q"), "CSD17577Q3A", 119.38, 48.26, {"D": "VBUS", "S": "SRC1", "G": "ACDRV1"})
    place("Transistor_FET", "CSD17577Q3A", nref("Q"), "CSD17577Q3A", 99.06, 76.2, {"D": "VIN_USB", "S": "SRC2", "G": "ACDRV2"})
    place("Transistor_FET", "CSD17577Q3A", nref("Q"), "CSD17577Q3A", 119.38, 76.2, {"D": "VBUS", "S": "SRC2", "G": "ACDRV2"})

    pwr_flag("VIN_USB", 40.64, 104.14)
    pwr_flag("VIN_DC", 50.8, 104.14)
    pwr_flag("VBUS", 60.96, 104.14)
    power("power:PWR_FLAG", 71.12, 104.14, "PWR_FLAG"); wire(71.12, 104.14, 71.12, 106.68); power("power:GND", 71.12, 106.68, "GND")

    # ---- Bloco 2: carregador BQ25798 ----
    text("2 · Carregador buck-boost NVDC BQ25798 (I2C 0x6B)", 147.32, 33.02, 1.8, True)
    place("Battery_Management", "BQ25798", nref("U"), "BQ25798", 170.18, 78.74, {
        "STAT": "STAT", "VBUS": "VBUS", "BTST1": "BTST1", "REGN": "REGN", "D+": "NC", "D-": "NC",
        "VAC2": "VIN_USB", "VAC1": "VIN_DC", "ACDRV2": "ACDRV2", "ACDRV1": "ACDRV1", "~{QON}": "~{QON}",
        "~{CE}": "~{CE}", "SCL": "SCL", "SDA": "SDA", "TS": "TS", "ILIM_HIZ": "ILIM_HIZ", "BATP": "BATP",
        "BTST2": "BTST2", "PROG": "PROG", "~{INT}": "~{INT}", "BAT": "BAT", "SDRV": "SDRV", "SYS": "SYS",
        "SW2": "SW2", "GND": "GND", "SW1": "SW1", "PMID": "PMID"})
    place("Device", "L", nref("L"), "2.2uH XAL7030-222", 213.36, 55.88, {"1": "SW1", "2": "SW2"}, LXAL)
    C("47nF 25V", "BTST1", "SW1", 228.6, 55.88)
    C("47nF 25V", "BTST2", "SW2", 243.84, 55.88)
    C("4.7uF 10V", "REGN", "GND", 259.08, 55.88)
    C("1nF 50V", "SDRV", "GND", 274.32, 55.88, C0402)
    text("SDRV: sem ship FET -> 1 nF ao GND", 213.36, 71.12)

    y = 127.0
    text("Desacoplamento VBUS / PMID / SYS / BAT (perto do CI)", 147.32, 116.84, 1.27, True)
    row_caps([("10uF 35V", "VBUS", "GND", C1206), ("10uF 35V", "VBUS", "GND", C1206), ("100nF 50V", "VBUS", "GND", C0603),
              ("10uF 35V", "PMID", "GND", C1206), ("10uF 35V", "PMID", "GND", C1206), ("10uF 35V", "PMID", "GND", C1206),
              ("100nF 50V", "PMID", "GND", C0603)], 147.32, y)
    row_caps([("10uF 10V", "SYS", "GND", C0805)] * 5 + [("100nF 25V", "SYS", "GND", C0603),
              ("10uF 10V", "BAT", "GND", C0805), ("10uF 10V", "BAT", "GND", C0805)], 147.32, y + 22.86)

    text("Configuração por pino", 251.46, 116.84, 1.27, True)
    R("4.7k 1%", "PROG", "GND", 254.0, 127.0)
    text("PROG 4,7k = 1S, 750 kHz\n(VREG 4,2 V, ICHG 1 A, VSYSMIN 3,5 V)", 251.46, 147.32)
    R("30.1k 1%", "REGN", "ILIM_HIZ", 271.78, 121.92)
    R("100k 1%", "ILIM_HIZ", "GND", 271.78, 132.08)
    text("ILIM_HIZ ≈ 3,7 V -> teto 3,3 A", 251.46, 154.94)
    R("5.23k 1%", "REGN", "TS", 289.56, 121.92)
    R("30.1k 1%", "TS", "GND", 289.56, 132.08)
    text("TS: RT1/RT2 p/ 0–60 °C\ncom NTC 103AT no pack", 251.46, 160.02)

    # ---- Bloco 3: bateria ----
    text("3 · Bateria 1S (18650 1S2P + BMS no pack)", 320.04, 33.02, 1.8, True)
    place("Connector_Generic", "Conn_01x02", nref("J"), "BATERIA 1S (XT30)", 325.12, 55.88,
          {"1": "BAT_PACK", "2": "GND"}, "Connector_AMASS:AMASS_XT30PW-M_1x02_P2.50mm_Horizontal")
    place("Device", "Fuse", nref("F"), "10 A rápido", 345.44, 55.88, {"1": "BAT_PACK", "2": "BAT"}, "Fuse:Fuse_2920_7451Metric")
    R("100", "BAT_PACK", "BATP", 358.14, 55.88)
    text("BATP: 100 Ω em série, sentido no terminal do pack", 320.04, 68.58)
    place("Connector_Generic", "Conn_01x02", nref("J"), "NTC 10k 103AT do pack", 325.12, 81.28,
          {"1": "TS", "2": "GND"}, "Connector_JST:JST_PH_S2B-PH-K_1x02_P2.00mm_Horizontal")
    pwr_flag("BAT_PACK", 375.92, 48.26)

    # ---- Bloco 4: interface com o host (ESP32-S3) ----
    text("4 · Host I2C / estado (ESP32-S3)", 320.04, 101.6, 1.8, True)
    cnt["J"] += 1   # J5: o ESP32-S3-DevKitC-1 encaixado (bloco 9); SDA, SCL, ~INT e ~CE vão direto a ele
    text("SDA, SCL, ~INT e ~CE: ESP32-S3 no J5 (bloco 9).\n~QON: SW1 e o botão de painel (J9).", 320.04, 109.22)
    R("10k", "+3V3", "SDA", 345.44, 116.84)
    R("10k", "+3V3", "SCL", 353.06, 116.84)
    R("10k", "+3V3", "~{INT}", 360.68, 116.84)
    R("10k", "~{CE}", "GND", 368.30, 116.84)
    text("~CE com pull-down: carga habilitada\nsem host; host força alto p/ parar", 345.44, 134.62)
    R("2.2k", "REGN", "LED_CHG", 381.00, 116.84)
    place("Device", "LED", nref("D"), "CHG (âmbar)", 391.16, 127.0, {"A": "LED_CHG", "K": "STAT"}, "LED_SMD:LED_0603_1608Metric")
    place("Switch", "SW_Push", nref("SW"), "QON reset", 370.84, 152.4, {"1": "~{QON}", "2": "GND"},
          "Button_Switch_SMD:SW_SPST_TL3342")

    # ---- Bloco 5: boost +5V_HMI ----
    def boost(tag, out, x, y, rilim, rcomp, ccomp, ncout, title):
        text(title, x - 15.24, y - 22.86, 1.8, True)
        sw, bt, fsw, vcc, fb, comp, cr, il = (f"SW_{tag}", f"BOOT_{tag}", f"FSW_{tag}", f"VCC_{tag}",
                                              f"FB_{tag}", f"COMP_{tag}", f"COMPRC_{tag}", f"ILIM_{tag}")
        place("Regulator_Switching", "TPS61089", nref("U"), "TPS61089RNR", x, y, {
            "FSW": fsw, "VCC": vcc, "FB": fb, "COMP": comp, "GND": "GND", "VOUT": out, "EN": "EN_5V",
            "ILIM": il, "VIN": "SYS", "BOOT": bt, "SW": sw})
        place("Device", "L", nref("L"), "2.2uH XAL7030-222", x - 30.48, y - 12.7, {"1": "SYS", "2": sw}, LXAL)
        C("100nF 16V", bt, sw, x - 30.48, y + 10.16)
        R("301k 1%", fsw, sw, x - 20.32, y + 22.86)
        C("2.2uF 10V", vcc, "GND", x + 27.94, y - 12.7)
        R("180k 1%", out, fb, x + 40.64, y - 12.7)
        R("56k 1%", fb, "GND", x + 40.64, y + 2.54)
        R(rcomp, comp, cr, x + 53.34, y - 12.7)
        C(ccomp, cr, "GND", x + 53.34, y + 2.54)
        R(rilim, il, "GND", x + 66.04, y - 12.7)
        caps = [("22uF 10V", "SYS", "GND", C1206), ("22uF 10V", "SYS", "GND", C1206), ("100nF 16V", "SYS", "GND", C0603)]
        caps += [("22uF 10V", out, "GND", C1206)] * ncout + [("100nF 16V", out, "GND", C0603)]
        row_caps(caps, x - 15.24, y + 38.1)

    boost("H", "+5V_HMI", 50.8, 190.5, "110k 1%", "8.87k", "5.6nF", 4,
          "5 · Boost +5V_HMI 5,1 V / 3,5 A (Raspberry + tela)")
    text("ILIM 110k -> 9,4 A pico; FSW 301k ≈ 500 kHz;\nVOUT = 1,212·(1+180k/56k) = 5,11 V;\ncompensação calculada p/ fc ≈ 6 kHz (ajustar em bancada)", 35.56, 251.46)
    place("Connector_Generic", "Conn_01x02", nref("J"), "5V RASPBERRY", 22.86, 274.32, {"1": "+5V_HMI", "2": "GND"},
          "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal")
    place("Connector_Generic", "Conn_01x02", nref("J"), "5V TELA", 53.34, 274.32, {"1": "+5V_HMI", "2": "GND"},
          "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal")

    boost("A", "+5V_AUX", 170.18, 190.5, "200k 1%", "14.7k", "8.2nF", 3,
          "6 · Boost +5V_AUX 5,1 V / 1,5 A (ESP32-S3, medição, sensores)")
    text("ILIM 200k -> 5,2 A pico; compensação p/ fc ≈ 10 kHz", 154.94, 251.46)

    # ---- Bloco 7: liga/desliga, LDO e saídas auxiliares ----
    text("7 · Liga/desliga, +3V3 e saídas", 284.48, 167.64, 1.8, True)
    place("Switch", "SW_SPDT", nref("SW"), "LIGA/DESLIGA", 294.64, 187.96, {"A": "EN_5V", "B": "SYS", "C": "NC"},
          "Button_Switch_SMD:SW_SPDT_PCM12")
    R("100k", "EN_5V", "GND", 312.42, 190.5)
    text("Chave só no EN dos boosts; o carregador\ncontinua ativo (carrega com a chave desligada)", 284.48, 203.2)
    place("Regulator_Linear", "TLV75733PDBV", nref("U"), "TLV75733PDBV", 350.52, 187.96,
          {"IN": "+5V_AUX", "EN": "+5V_AUX", "NC": "NC", "GND": "GND", "OUT": "+3V3"})
    C("1uF 10V", "+5V_AUX", "GND", 335.28, 200.66)
    C("2.2uF 10V", "+3V3", "GND", 368.3, 200.66)
    R("1k", "+5V_AUX", "LED_PWR", 381.0, 187.96)
    place("Device", "LED", nref("D"), "ON (verde)", 391.16, 198.12, {"A": "LED_PWR", "K": "GND"}, "LED_SMD:LED_0603_1608Metric")
    cnt["J"] += 1   # J8: o cabo 2×8 até o J10 da placa 02 (bloco 9)
    text("+5V_AUX: ESP32-S3 (pino 5V do J5). +3V3 (TLV75733, 1 A):\n"
         "placa 02 (J8-1), sensores e pull-ups I2C. Não ligar à saída\n"
         "3,3 V de outra placa (o 3V3 do DevKit fica aberto no J5).", 284.48, 261.62)

    # ---- Bloco 8 (rev B): RTC com bateria ----
    cnt.update({"BT": 0})
    text("8 · RTC com bateria (DS3231SN, I2C 0x68)", 325.12, 213.36, 1.8, True)
    # Símbolo do DS3231M (mesma pinagem do DS3231SN: 5–12 e 13 ao GND, 14 VBAT, 15 SDA, 16 SCL).
    place("Timer_RTC", "DS3231M", nref("U"), "DS3231SN#", 345.44, 238.76, {
        "VCC": "+3V3", "VBAT": "VBAT_RTC", "SDA": "SDA", "SCL": "SCL", "GND": "GND",
        "32KHZ": "NC", "~{INT}/SQW": "NC", "~{RST}": "NC"},
          "Package_SO:SOIC-16W_7.5x10.3mm_P1.27mm",
          ref_at=(350.52, 223.52))  # o valor pede o SN (TCXO, ±2 ppm), não o M (MEMS)
    C("100nF", "+3V3", "GND", 370.84, 233.68, C0402)
    C("100nF", "VBAT_RTC", "GND", 381.0, 233.68, C0402)
    place("Device", "Battery_Cell", nref("BT"), "CR2032", 393.7, 233.68, {"+": "VBAT_RTC", "-": "GND"},
          "Battery:BatteryHolder_Keystone_3034_1x20mm")
    pwr_flag("VBAT_RTC", 406.4, 223.52)  # a pilha é passiva no símbolo
    text("Pull-ups de SDA/SCL: bloco 4. 32kHz, ~INT/SQW\n"
         "e ~RST abertos. CR2032 direto no VBAT, sem\n"
         "diodo: ≈ 3 µA, > 5 anos.", 360.68, 248.92)

    # ---- Bloco 9 (2026-12-10): ESP32-S3 encaixado e ligações de 90° ----
    # Pinos do ESP pelo mapa da rev B do firmware (firmware/analyzer_esp32s3/README.md), menos o ~INT: passou
    # do GPIO21 (J3-18) ao GPIO13 (J1-19), na fileira do ~CE, para a trilha que sai do U1 não cruzar o DevKit.
    # J5 e J8 mantêm os números da rev B (os blocos 4 e 7 reservam a vez deles); o J9 é novo.
    text("9 · ESP32-S3-DevKitC-1 encaixado (J5) e conectores de 90° (J8 placa 02, J9 botão)", 431.8, 33.02, 1.8, True)
    j1 = {1: "NC", 2: "NC", 3: "NC",                           # 3V3, 3V3 (o DevKit gera o dele), RST
          4: "SCLK_I", 5: "MOSI_I", 6: "MISO_I", 7: "MISO_V",  # GPIO4, 5, 6, 7
          8: "CS_I", 9: "CS_V", 10: "DRDY_I", 11: "DRDY_V",    # GPIO15, 16, 17, 18
          12: "~{SYNC}", 13: "NC", 14: "NC", 15: "NC", 16: "NC",   # GPIO8; 3, 46 (boot), 9, 10
          17: "MOSI_V", 18: "SCLK_V", 19: "~{INT}", 20: "~{CE}",   # GPIO11, 12, 13, 14
          21: "+5V_AUX", 22: "GND"}                            # 5V, G
    j3 = {1: "GND", 2: "NC", 3: "NC", 4: "SDA", 5: "SCL",     # G, TX, RX (UART0, log), GPIO1, 2
          **{n: "NC" for n in range(6, 18)},                   # GPIO42…35, 0, 45, 48, 47
          18: "NC", 19: "NC", 20: "NC", 21: "GND", 22: "GND"}   # GPIO21; 20, 19 (USB)
    nets = {str(2 * n - 1): j1[n] for n in j1}
    nets.update({str(2 * n): j3[n] for n in j3})
    place("Connector_Generic", "Conn_02x22_Odd_Even", "J5", "ESP32-S3-DevKitC-1 (2× fêmea 1x22)", 469.9, 101.6,
          nets, DEVKIT, ds=DEVKIT_URL)
    text("Ímpares = J1 do DevKit, pares = J3 (pino n -> 2n-1 e 2n).\n"
         "3V3 e RST do DevKit abertos: ele gera o próprio 3,3 V\n"
         "do 5V (+5V_AUX). Soquete com a antena para fora da\n"
         "borda da placa (sem cobre sob ela).", 444.5, 144.78)
    place("Connector_Generic", "Conn_02x08_Odd_Even", "J8", "PLACA 02 (J10), cabo 2×8", 541.02, 76.2, {
        "1": "+3V3", "2": "GND", "3": "SCLK_I", "4": "SCLK_V", "5": "MOSI_I", "6": "MOSI_V",
        "7": "MISO_I", "8": "MISO_V", "9": "CS_I", "10": "CS_V", "11": "DRDY_I", "12": "DRDY_V",
        "13": "~{SYNC}", "14": "SDA", "15": "SCL", "16": "GND"},
          "Connector_PinHeader_2.54mm:PinHeader_2x08_P2.54mm_Horizontal")
    text("Mesma pinagem do J10 da placa 02: cabo\npino a pino. A placa 02 recebe o +3V3 daqui.", 523.24, 96.52)
    place("Connector_Generic", "Conn_01x02", nref("J"), "BOTÃO DE PAINEL (QON)", 538.48, 116.84,
          {"1": "~{QON}", "2": "GND"}, "Connector_JST:JST_PH_S2B-PH-K_1x02_P2.00mm_Horizontal")
    text("J4, J8 e J9 de 90°: os cabos saem pela\nborda, rente à placa.", 523.24, 129.54)


# ---------- biblioteca do projeto: footprint e modelo 3D do soquete do DevKit ----------
def _txt(k, v, x, y, layer, oculto=False):
    h = "\n\t\t\t(hide yes)" if oculto else ""
    return (f'\t(property "{k}" "{v}"\n\t\t(at {x} {y} 0)\n\t\t(layer "{layer}"){h}\n'
            f'\t\t(effects\n\t\t\t(font\n\t\t\t\t(size 1 1)\n\t\t\t\t(thickness 0.15)\n\t\t\t)\n\t\t)\n\t)\n')


def _ret(x0, y0, x1, y1, layer, w):
    return (f'\t(fp_rect\n\t\t(start {x0:g} {y0:g})\n\t\t(end {x1:g} {y1:g})\n\t\t(stroke\n\t\t\t(width {w})\n'
            f'\t\t\t(type solid)\n\t\t)\n\t\t(fill no)\n\t\t(layer "{layer}")\n\t)\n')


def _linha(x0, y0, x1, y1, layer, w):
    return (f'\t(fp_line\n\t\t(start {x0:g} {y0:g})\n\t\t(end {x1:g} {y1:g})\n\t\t(stroke\n\t\t\t(width {w})\n'
            f'\t\t\t(type solid)\n\t\t)\n\t\t(layer "{layer}")\n\t)\n')


def footprint_devkit():
    """Duas barras fêmea 1x22 a 22,86 mm, origem no J1-1. O pátio cobre só as barras: o DevKit fica
    11 mm acima da placa (8,5 do soquete + 2,5 da barra macho), e o que é baixo pode ir embaixo dele."""
    fim = 21 * PASSO
    pads = ""
    for n in range(1, 23):
        for k, x in ((2 * n - 1, 0.0), (2 * n, FILEIRAS)):
            forma = "rect" if k == 1 else "circle"
            pads += (f'\t(pad "{k}" thru_hole {forma}\n\t\t(at {x:g} {(n - 1) * PASSO:g})\n\t\t(size 1.7 1.7)\n'
                     f'\t\t(drill 1)\n\t\t(layers "*.Cu" "*.Mask")\n\t)\n')
    m0, m1, my0, my1 = MODULO
    corpo = (_ret(-1.33, -1.33, 1.33, fim + 1.33, "F.SilkS", 0.12)
             + _ret(FILEIRAS - 1.33, -1.33, FILEIRAS + 1.33, fim + 1.33, "F.SilkS", 0.12)
             + _linha(-1.6, -1.6, -1.6, 0.5, "F.SilkS", 0.12) + _linha(-1.6, -1.6, 0.5, -1.6, "F.SilkS", 0.12)
             + _ret(-1.27, -BORDA_ANTENA, FILEIRAS + 1.27, BORDA_USB, "F.Fab", 0.1)       # placa do DevKit
             + _ret(m0, my0, m1, my1, "F.Fab", 0.1)                                       # módulo
             + _linha(m0, -BORDA_ANTENA, m1, my0, "F.Fab", 0.1) + _linha(m0, my0, m1, -BORDA_ANTENA, "F.Fab", 0.1)
             + _ret(-1.77, -1.77, 1.77, fim + 1.77, "F.CrtYd", 0.05)
             + _ret(FILEIRAS - 1.77, -1.77, FILEIRAS + 1.77, fim + 1.77, "F.CrtYd", 0.05))
    modelo = "${KICAD10_3DMODEL_DIR}/Connector_PinSocket_2.54mm.3dshapes/PinSocket_1x22_P2.54mm_Vertical.step"
    modelos = "".join(
        f'\t(model "{m}"\n\t\t(offset\n\t\t\t(xyz {dx:g} 0 0)\n\t\t)\n\t\t(scale\n\t\t\t(xyz 1 1 1)\n\t\t)\n'
        f'\t\t(rotate\n\t\t\t(xyz 0 0 0)\n\t\t)\n\t)\n'
        for m, dx in ((modelo, 0.0), (modelo, FILEIRAS), (f"${{KIPRJMOD}}/PRISMA.pretty/{DEVKIT_WRL}", 0.0)))
    return (f'(footprint "{DEVKIT_NOME}"\n\t(version 20240108)\n\t(generator "esquema_01.py")\n\t(layer "F.Cu")\n'
            '\t(descr "Soquete para o ESP32-S3-DevKitC-1 v1.1: duas barras fêmea 1x22 de 2,54 mm a 22,86 mm '
            '(desenho DXF da Espressif). Pad 2n-1 = J1-n, pad 2n = J3-n. Pátio só nas barras: o DevKit fica a '
            '11 mm da placa. A antena passa 6,3 mm da borda do DevKit, que fica 1,565 mm depois do J1-1: com '
            'essa borda junto da borda da placa, a antena fica para fora dela")\n'
            '\t(tags "ESP32-S3 DevKitC soquete")\n'
            + _txt("Reference", "REF**", FILEIRAS / 2, fim / 2, "F.SilkS")
            + _txt("Value", DEVKIT_NOME, FILEIRAS / 2, fim / 2 + 2, "F.Fab")
            + _txt("Datasheet", DEVKIT_URL, 0, 0, "F.Fab", True)
            + '\t(attr through_hole)\n' + corpo + pads + modelos + ")\n")


def _caixa_wrl(x0, y0, x1, y1, z0, z1, cor):
    """Caixa em VRML 2.0 nas unidades do KiCad (1 = 2,54 mm), a partir de mm no footprint (y para baixo)."""
    u = lambda v: f"{v / 2.54:.4f}"
    xs, ys, zs = (x0, x1), (-y1, -y0), (z0, z1)
    pts = ", ".join(f"{u(xs[i])} {u(ys[j])} {u(zs[k])}" for k in (0, 1) for j in (0, 1) for i in (0, 1))
    faces = "0,2,3,1,-1, 4,5,7,6,-1, 0,1,5,4,-1, 2,6,7,3,-1, 0,4,6,2,-1, 1,3,7,5,-1"
    return (f"Shape {{\n  appearance Appearance {{ material Material {{ diffuseColor {cor} }} }}\n"
            f"  geometry IndexedFaceSet {{\n    solid FALSE\n    coord Coordinate {{ point [ {pts} ] }}\n"
            f"    coordIndex [ {faces} ]\n  }}\n}}\n")


def modelo_devkit():
    """ESP32-S3-DevKitC-1 encaixado: barras macho, placa, módulo e as duas USB-C (medidas aproximadas,
    para os renders e a conferência da caixa)."""
    fim = 21 * PASSO
    z_pcb = SOQUETE_H + BARRA_MACHO_H
    m0, m1, my0, my1 = MODULO
    preto, cinza, prata, escuro = "0.05 0.05 0.05", "0.15 0.15 0.18", "0.75 0.75 0.78", "0.1 0.1 0.25"
    partes = [(-1.27, -1.27, 1.27, fim + 1.27, SOQUETE_H, z_pcb, preto),
              (FILEIRAS - 1.27, -1.27, FILEIRAS + 1.27, fim + 1.27, SOQUETE_H, z_pcb, preto),
              (-1.27, -BORDA_ANTENA, FILEIRAS + 1.27, BORDA_USB, z_pcb, z_pcb + 1.6, cinza),
              (m0, my0, m1, my1, z_pcb + 1.6, z_pcb + 2.4, escuro),                 # placa do módulo e antena
              (m0 + 0.8, -1.0, m1 - 0.8, my1 - 0.7, z_pcb + 2.4, z_pcb + 4.7, prata),  # blindagem
              (2.5, BORDA_USB - 7.3, 11.5, BORDA_USB + 0.5, z_pcb + 1.6, z_pcb + 4.8, prata),   # USB-C (UART)
              (13.9, BORDA_USB - 7.3, 22.9, BORDA_USB + 0.5, z_pcb + 1.6, z_pcb + 4.8, prata)]  # USB-C (USB)
    return "#VRML V2.0 utf8\n# esquema_01.py: ESP32-S3-DevKitC-1 v1.1 sobre o soquete (aproximado)\n" + "".join(
        _caixa_wrl(*p) for p in partes)


def gravar_biblioteca(pasta):
    """PRISMA.pretty (footprint e modelo 3D) e a fp-lib-table que aponta para ela, ao lado do esquema."""
    lib = os.path.join(pasta, "PRISMA.pretty")
    os.makedirs(lib, exist_ok=True)
    with open(os.path.join(lib, f"{DEVKIT_NOME}.kicad_mod"), "w", encoding="utf-8", newline="\n") as f:
        f.write(footprint_devkit())
    with open(os.path.join(lib, DEVKIT_WRL), "w", encoding="utf-8", newline="\n") as f:
        f.write(modelo_devkit())
    with open(os.path.join(pasta, "fp-lib-table"), "w", encoding="utf-8", newline="\n") as f:
        f.write('(fp_lib_table\n\t(version 7)\n\t(lib (name "PRISMA")(type "KiCad")(uri "${KIPRJMOD}/PRISMA.pretty")'
                '(options "")(descr "Footprints do PRISMA ANALYZER (gerados)"))\n)\n')


if __name__ == "__main__":
    desenhar()
    sch_lib.write(sys.argv[1], "A2", "PRISMA ANALYZER — Alimentação (rev B)", "2026-12-10", "B",
                  "BQ25798 + 2x TPS61089 + TLV75733 + RTC DS3231SN + ESP32-S3 encaixado — 1S, USB-C + 12 V")
    gravar_biblioteca(os.path.dirname(os.path.abspath(sys.argv[1])))
