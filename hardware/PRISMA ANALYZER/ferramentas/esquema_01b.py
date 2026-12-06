"""Esquema da placa 01 — Alimentação, rev B (proposta): a rev A mais o RTC com bateria.

    python esquema_01b.py saida/01_alimentação_revB/01_alimentação.kicad_sch

Blocos 1 a 7 iguais à rev A (esquema_01.desenhar). O bloco 8 acrescenta:
  * DS3231SN (RTC com TCXO, ±2 ppm de 0 a 40 °C) no I2C do J5, endereço 0x68;
  * CR2032 em suporte SMD no VBAT, para a hora sobreviver com o aparelho desligado.
O firmware 0.11 (ANALYZER_RTC=1) já lê e acerta este RTC (01_alimentação/LEIAME.md).

ATENÇÃO: gera o esquema do zero. Grave em ferramentas/saida/, não sobre o esquema do projeto.
"""
import sys

import sch_lib
from sch_lib import *  # noqa: F401,F403
import esquema_01

esquema_01.desenhar("B")
cnt.update({"BT": 0})

# ---- Bloco 8: RTC com bateria ----
text("8 · RTC com bateria (DS3231SN, I2C 0x68)", 325.12, 213.36, 1.8, True)
# Símbolo do DS3231M (mesma pinagem do DS3231SN: 5–12 e 13 ao GND, 14 VBAT, 15 SDA, 16 SCL).
place("Timer_RTC", "DS3231M", nref("U"), "DS3231SN#", 345.44, 238.76, {
    "VCC": "+3V3", "VBAT": "VBAT_RTC", "SDA": "SDA", "SCL": "SCL", "GND": "GND",
    "32KHZ": "NC", "~{INT}/SQW": "NC", "~{RST}": "NC"},
      "Package_SO:SOIC-16W_7.5x10.3mm_P1.27mm",
      {"Description": "RTC I2C com TCXO, ±2 ppm 0–40 °C (DS3231SN, não o DS3231M de MEMS)"},
      ref_at=(350.52, 223.52))
C("100nF", "+3V3", "GND", 370.84, 233.68, C0402)
C("100nF", "VBAT_RTC", "GND", 381.0, 233.68, C0402)
place("Device", "Battery_Cell", nref("BT"), "CR2032", 393.7, 233.68, {"+": "VBAT_RTC", "-": "GND"},
      "Battery:BatteryHolder_Keystone_3034_1x20mm")
pwr_flag("VBAT_RTC", 406.4, 223.52)  # a pilha é passiva no símbolo
text("Pull-ups de SDA/SCL: bloco 4. 32kHz, ~INT/SQW\n"
     "e ~RST abertos. CR2032 direto no VBAT, sem\n"
     "diodo: ≈ 3 µA, > 5 anos. Suporte na borda.", 360.68, 248.92)

sch_lib.write(sys.argv[1], "A3", "PRISMA ANALYZER — Alimentação (rev B)", "2026-12-06", "B",
              "BQ25798 + 2x TPS61089 + TLV75733 + RTC DS3231SN — 1S, USB-C + 12 V")
