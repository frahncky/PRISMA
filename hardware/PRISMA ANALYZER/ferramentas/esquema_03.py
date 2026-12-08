"""Esquema da placa 03 — adaptador dos M8 (entradas de corrente) do PRISMA ANALYZER.

    python esquema_03.py saida/03_adaptador_m8/03_adaptador_m8.kicad_sch

O M8 de painel escolhido (Phoenix SACC-DSI-M8FS-4CON-L180, 1694376) tem pinos de Ø 0,6 mm
para solda em placa, e não copo para fio. Esta placa recebe os 4 M8 (soldados nela e presos
na parede da caixa pelas porcas) e leva cada um a um JST PH de 4 vias. Um cabo JST–JST, pino
a pino, liga cada JST ao J6–J9 da placa 02. Pinagem igual à da placa 02: 1 = sinal +,
2 = sinal −, 3 = ID (1-Wire da EEPROM do sensor), 4 = GND/blindagem.

Também grava, na pasta do esquema, a biblioteca de footprints do projeto (PRISMA.pretty) com o
footprint do M8, tirado do desenho de furação do datasheet, e a fp-lib-table que aponta para ela.
"""
import os
import sys

import sch_lib
from sch_lib import *  # noqa: F401,F403

sch_lib.start("03_adaptador_m8", "3f6b2a1e-4c8d-4e5f-9a7b-1d2c3e4f5a6b")

M8_NOME = "Phoenix_SACC-DSI-M8FS-4CON-L180"
M8 = f"PRISMA:{M8_NOME}"
JST = "Connector_JST:JST_PH_B4B-PH-K_1x04_P2.00mm_Vertical"
_fp_ok = sch_lib.fp_ok
sch_lib.fp_ok = lambda fp: fp.startswith("PRISMA:") or _fp_ok(fp)   # o M8 vem da biblioteca do projeto

# Furação do 1694376 (datasheet, "Drilling diagram"), vista pelo lado dos componentes, centro = eixo
# do conector: par de 3,4 mm a 0,5 mm à esquerda do eixo e par de 1,95 − 0,5 = 1,45 mm à direita,
# a ±1,0 mm (medido no desenho). Furo de Ø 0,8 +0,05 para pino de Ø 0,6.
# Pinos pelo "Pin assignment, view female side": 4 e 2 em cima, 3 e 1 embaixo, 4/3 à esquerda.
# [conferir] com o multímetro na peça, antes de fabricar: qual par é o de 3,4 mm.
M8_PINOS = {"1": (1.45, 1.0), "2": (1.45, -1.0), "3": (-0.5, 1.7), "4": (-0.5, -1.7)}


def footprint_m8():
    pads = "".join(
        f'\t(pad "{n}" thru_hole {"rect" if n == "1" else "circle"}\n\t\t(at {x} {y})\n\t\t(size 1.4 1.4)\n'
        f'\t\t(drill 0.85)\n\t\t(layers "*.Cu" "*.Mask")\n\t)\n'
        for n, (x, y) in M8_PINOS.items())
    circ = lambda r, w, layer: (f'\t(fp_circle\n\t\t(center 0 0)\n\t\t(end {r} 0)\n\t\t(stroke\n\t\t\t(width {w})\n'
                                f'\t\t\t(type solid)\n\t\t)\n\t\t(fill no)\n\t\t(layer "{layer}")\n\t)\n')
    txt = lambda k, v, y, layer: (f'\t(property "{k}" "{v}"\n\t\t(at 0 {y} 0)\n\t\t(layer "{layer}")\n'
                                  f'\t\t(effects\n\t\t\t(font\n\t\t\t\t(size 1 1)\n\t\t\t\t(thickness 0.15)\n\t\t\t)\n\t\t)\n\t)\n')
    return (f'(footprint "{M8_NOME}"\n\t(version 20240108)\n\t(generator "esquema_03.py")\n\t(layer "F.Cu")\n'
            '\t(descr "Phoenix Contact 1694376, M8 fêmea de painel, 4 vias, código A, pinos para placa '
            '(furação do datasheet de 2012); flange hexagonal de 14 mm")\n'
            '\t(tags "M8 sensor Phoenix SACC-DSI")\n'
            + txt("Reference", "REF**", -8.5, "F.SilkS") + txt("Value", M8_NOME, 8.5, "F.Fab")
            + '\t(attr through_hole)\n'
            + circ(7.0, 0.1, "F.Fab") + circ(7.25, 0.05, "F.CrtYd") + pads + ")\n")


ich = ["IA", "IB", "IC", "IN"]
text("Adaptador dos M8 de painel (Phoenix 1694376) para JST PH — um cabo JST–JST, pino a pino, até J6–J9 da placa 02.\n"
     "1 = sinal +, 2 = sinal −, 3 = ID (EEPROM 1-Wire no sensor), 4 = GND/blindagem. M8 na face de cima (lado da parede),\n"
     "JST na face de baixo (para dentro da caixa). Sem componente ativo: ESD, filtro e polarização ficam na placa 02.",
     15.24, 20.32)
for k, ph in enumerate(ich):
    y = 50.8 + k * 30.48
    nets = {"1": f"{ph}_P", "2": f"{ph}_M", "3": f"ID{k + 1}", "4": "GND"}
    place("Connector_Generic", "Conn_01x04", nref("J"), f"{ph} M8 Phoenix 1694376", 30.48, y, nets, M8)
    place("Connector_Generic", "Conn_01x04", nref("J"), f"{ph} JST PH (cabo até J{6 + k} da placa 02)", 81.28, y,
          nets, JST)
power("power:PWR_FLAG", 121.92, 45.72, "PWR_FLAG")   # direto no símbolo de GND (rótulo "GND" daria aviso)
wire(121.92, 45.72, 121.92, 48.26)
power("power:GND", 121.92, 48.26, "GND")

sch_lib.write(sys.argv[1], "A4", "PRISMA ANALYZER — Adaptador dos M8", "2026-12-06", "A",
              "4 M8 de painel (Phoenix 1694376) para JST PH de 4 vias")

pasta = os.path.dirname(os.path.abspath(sys.argv[1]))
os.makedirs(os.path.join(pasta, "PRISMA.pretty"), exist_ok=True)
with open(os.path.join(pasta, "PRISMA.pretty", f"{M8_NOME}.kicad_mod"), "w", encoding="utf-8") as f:
    f.write(footprint_m8())
with open(os.path.join(pasta, "fp-lib-table"), "w", encoding="utf-8") as f:
    f.write('(fp_lib_table\n\t(version 7)\n\t(lib (name "PRISMA")(type "KiCad")(uri "${KIPRJMOD}/PRISMA.pretty")'
            '(options "")(descr "Footprints do PRISMA ANALYZER (gerados)"))\n)\n')
