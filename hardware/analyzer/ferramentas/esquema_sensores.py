"""Esquema da placa de sensores (rev H): os 4 M8 das pinças de corrente, na face direita da caixa.

    python esquema_sensores.py saida/placa_sensores/placa_sensores.kicad_sch      # gerar_pcb.py faz isso

Placa passiva de 2 camadas, de pé no vão entre a CrowPanel e a placa principal, com os M8 virados para
a parede direita. Os M8 são os mesmos da rev G (Phoenix SACC-DSI-M8FS-4CON-L180, de montagem por trás),
embutidos num rebaixo da caixa e sem a porca: a placa fica presa em duas guias da caixa. O J5 (2 × 8, 1,27 mm, no verso, entre os pinos dos
M8) leva os 16 sinais ao J6 da placa principal por um cabo plano de 1,27 mm com IDC nas duas pontas
(Samtec FFSD-08-D), pino a pino. Proteção (ESD), polarização e filtros continuam na placa principal
(placa_principal/REV_H.md).
"""
import os
import shutil
import sys

import sch_lib
from sch_lib import *  # noqa: F401,F403

sch_lib.start("placa_sensores", "3f7c2a9e-5b1d-4e8a-a6c4-9d2e1b7f0a53")

CONN_SENSOR = "PRISMA:Phoenix_SACC-DSI-M8FS-4CON-L180"
CONN_CABO = "Connector_PinHeader_1.27mm:PinHeader_2x08_P1.27mm_Vertical_SMD"  # Samtec FTSH-108-01-L-DV-K [conferir]
_original_fp_ok = sch_lib.fp_ok
sch_lib.fp_ok = lambda fp: fp == CONN_SENSOR or _original_fp_ok(fp)

text("PRISMA ANALYZER — Placa de sensores (rev H)", 15.24, 12.7, 2.54, True)
text("M8 4 pinos com trava, código A: 1 = sinal +, 2 = sinal −, 3 = ID (EEPROM 1-Wire DS28E07 no plugue da pinça), "
     "4 = GND/blindagem.\n"
     "J5: cabo plano de 16 vias até o J6 da placa principal, pino a pino (4 por sensor: +, −, ID, GND; o GND separa "
     "os sensores).\n"
     "Sem peças ativas: ESD, polarização de 100k e filtros ficam na placa principal.", 15.24, 19.05)

ich = ["IA", "IB", "IC", "IN"]
cabo = {}
for k, ph in enumerate(ich):
    place("Connector_Generic", "Conn_01x04", nref("J"), f"{ph} (M8)", 40.64, 50.8 + k * 25.4,
          {"1": f"{ph}_P", "2": f"{ph}_M", "3": f"ID{k+1}", "4": "GND"}, CONN_SENSOR)
    cabo.update({str(4 * k + 1): f"{ph}_P", str(4 * k + 2): f"{ph}_M", str(4 * k + 3): f"ID{k+1}", str(4 * k + 4): "GND"})
place("Connector_Generic", "Conn_02x08_Odd_Even", nref("J"), "FTSH-108-01-L-DV-K (cabo até a placa principal)", 101.6, 88.9,
      cabo, CONN_CABO)
power("power:PWR_FLAG", 127.0, 139.7, "PWR_FLAG"); wire(127.0, 139.7, 127.0, 142.24); power("power:GND", 127.0, 142.24, "GND")

sch_lib.write(sys.argv[1], "A4", "PRISMA ANALYZER — Placa de sensores (rev H)", "2026-12-16", "H",
              "4 M8 das pinças de corrente e o cabo plano até a placa principal")

# Footprint do M8 (PRISMA.pretty) ao lado do esquema, com a fp-lib-table.
pasta = os.path.dirname(os.path.abspath(sys.argv[1]))
origem_fp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "PRISMA.pretty")
shutil.copytree(origem_fp, os.path.join(pasta, "PRISMA.pretty"), dirs_exist_ok=True)
with open(os.path.join(pasta, "fp-lib-table"), "w", encoding="utf-8") as f:
    f.write('(fp_lib_table\n\t(version 7)\n\t(lib (name "PRISMA")(type "KiCad")(uri "${KIPRJMOD}/PRISMA.pretty")'
            '(options "")(descr "Footprints do PRISMA ANALYZER"))\n)\n')
