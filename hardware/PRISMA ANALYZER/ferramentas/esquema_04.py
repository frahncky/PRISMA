"""Esquema da placa 04 — áudio do PRISMA ANALYZER (alto-falante e microfone do Raspberry Pi 5).

    python esquema_04.py saida/04_audio/04_audio.kicad_sch

O Pi 5 não tem saída de áudio analógica. Esta placa fica atrás da faixa de baixo da frente
da caixa, entre a coluna de fechamento e o alto-falante, e liga ao Pi por um cabo de 8 vias
(JST PH na placa, Dupont no conector de 40 pinos do Pi), no I2S do Pi (GPIO 18–21). O GND vai
no pino 39, junto dos sinais, e o +5V no pino 2 ou 4: o cabo de alimentação da tela usa um 5 V e
um GND do mesmo conector.

- U1 MAX98357A: amplificador classe D mono de 3 W, entrada I2S, sem MCLK, direto no
  alto-falante de 28 mm (J2). Ganho de 6 dB (GAIN_SLOT no VDD): o volume fica no Pi.
  ~SD_MODE pelo GPIO 16 com 680 kΩ: com o pull-down interno de 100 kΩ, 3,3 V viram 0,42 V,
  na faixa de 0,16–0,77 V que soma os dois canais ((L+R)/2); GPIO em 0 (ou solto na
  partida) desliga o amplificador. [conferir] a faixa e o pull-down no datasheet (19-7267).
- U2 ICS-43434: microfone MEMS I2S de 24 bits, porta embaixo: o furo de 0,5 mm do
  footprint atravessa a placa até o furo da frente da caixa. LR no GND = canal esquerdo.
  100 kΩ no SD, como no datasheet (a saída fica em alta impedância no outro canal).

É o arranjo do Google AIY Voice HAT (MAX98357A + microfone ICS no mesmo I2S, ~SD_MODE no
GPIO 16): no Pi, dtoverlay=googlevoicehat-soundcard [conferir no Pi 5].
"""
import sys

import sch_lib
from sch_lib import *  # noqa: F401,F403

sch_lib.start("04_audio", "7c1e5d2a-9b3f-4a6e-8d2c-5f4b3a2e1d0c")

JST8 = "Connector_JST:JST_PH_S8B-PH-K_1x08_P2.00mm_Horizontal"   # 90° (2026-12-10): o cabo sai pela borda
JST2 = "Connector_JST:JST_PH_S2B-PH-K_1x02_P2.00mm_Horizontal"

text("Placa 04 — áudio do Raspberry Pi 5 (I2S). J1: cabo de 8 vias até o conector de 40 pinos do Pi:\n"
     "1 = +5V (pino 2 ou 4: o que o cabo da tela deixar livre), 2 = GND (pino 39), 3 = +3V3 (pino 1), 4 = BCLK (GPIO18, pino 12), 5 = LRCLK (GPIO19, pino 35),\n"
     "6 = DIN do amplificador (GPIO21, pino 40), 7 = SD do microfone (GPIO20, pino 38), 8 = AMP_SD (GPIO16, pino 36).\n"
     "No Pi: dtoverlay=googlevoicehat-soundcard [conferir no Pi 5]. Alto-falante de 28 mm, 8 Ω, ≥ 2 W, em J2 (o U1 dá ≈ 1,8 W em 8 Ω a 5 V).",
     15.24, 17.78)

place("Connector_Generic", "Conn_01x08", nref("J"), "Pi 5 (I2S) JST PH 8", 25.4, 60.96,
      {"1": "+5V", "2": "GND", "3": "+3V3", "4": "BCLK", "5": "LRCLK", "6": "I2S_DIN", "7": "I2S_DOUT",
       "8": "AMP_SD"}, JST8)

# Amplificador
place("Audio", "MAX98357A", nref("U"), "MAX98357AETE+", 88.9, 60.96,
      {"DIN": "I2S_DIN", "GAIN_SLOT": "+5V", "3": "GND", "11": "GND", "15": "GND", "PAD": "GND",
       "~{SD_MODE}": "SD_MODE", "5": "NC", "6": "NC", "12": "NC", "13": "NC", "7": "+5V", "8": "+5V",
       "OUTP": "SPK_P", "OUTN": "SPK_N", "LRCLK": "LRCLK", "BCLK": "BCLK"})
# O pad térmico vem como "unspecified" na biblioteca: no GND, o ERC avisaria pino de tipo
# indefinido ligado a entrada de alimentação. Na cópia do símbolo no esquema ele vira passivo.
lid = "Audio:MAX98357A"
sch_lib.lib_syms[lid] = sch_lib.lib_syms[lid].replace("(pin unspecified line", "(pin passive line")
R("680k", "AMP_SD", "SD_MODE", 63.5, 83.82)
C("10u", "+5V", "GND", 76.2, 88.9, C0805)
C("100n", "+5V", "GND", 88.9, 88.9)
place("Connector_Generic", "Conn_01x02", nref("J"), "alto-falante 28 mm 8 Ω", 132.08, 60.96,
      {"1": "SPK_P", "2": "SPK_N"}, JST2)

# Microfone
place("Sensor_Audio", "ICS-43434", nref("U"), "ICS-43434", 88.9, 116.84,
      {"WS": "LRCLK", "LR": "GND", "GND": "GND", "SCK": "BCLK", "VDD": "+3V3", "SD": "I2S_DOUT"})
C("100n", "+3V3", "GND", 114.3, 116.84)
R("100k", "I2S_DOUT", "GND", 127.0, 116.84)

for k, net in enumerate(("+5V", "+3V3")):
    pwr_flag(net, 152.4 + k * 10.16, 101.6)
power("power:PWR_FLAG", 172.72, 101.6, "PWR_FLAG")
wire(172.72, 101.6, 172.72, 104.14)
power("power:GND", 172.72, 104.14, "GND")

sch_lib.write(sys.argv[1], "A4", "PRISMA ANALYZER — Áudio", "2026-12-08", "A",
              "MAX98357A (alto-falante) e ICS-43434 (microfone) no I2S do Raspberry Pi 5")
