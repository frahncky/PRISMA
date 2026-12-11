# PRISMA ANALYZER · placa 01 (arquivada)

Esta é a placa de alimentação da rev B do PRISMA ANALYZER. Ela tem:

- o carregador BQ25798, com bateria 1S2P de 18650;
- dois boosts TPS61089: +5V_HMI para o Pi e a tela, e +5V_AUX;
- o LDO de 3,3 V;
- o RTC DS3231SN com CR2032;
- o soquete do ESP32-S3-DevKitC-1.

Foi arquivada em 2026-12-11. Desde então o aparelho tem uma placa própria só, a [02 medição rev C](../../hardware/PRISMA%20ANALYZER/02_medição/LEIAME.md), encaixada no Raspberry Pi 5 com o ESP32-S3 soldado. Um UPS comprado substitui esta placa. Com o ESP na placa 02, o soquete J5 e o cabo J8 daqui não teriam uso.

A placa fica guardada como estava, para consulta, e não recebe mais desenvolvimento. O DRC estava limpo em 2026-12-10.

| Pasta | Conteúdo |
|---|---|
| `01_alimentação/` | esquema, PDF, PCB, render 3D, [LEIAME](01_alimentação/LEIAME.md), [AUTONOMIA.md](01_alimentação/AUTONOMIA.md) (consumo e escolha do pack) e o footprint do soquete do DevKit em `PRISMA.pretty` |
| `ferramentas/` | os scripts que só esta placa usava: `esquema_01.py` e `placa_01.py`; `cobre_fixo_01.py` (cobre de potência desenhado antes do Freerouting); `alargar.py` e `ajustes.py` (largura das trilhas de potência); `lacos_boost.py` (mede os laços dos boosts) |

## Gerar de novo

Os scripts não rodam nesta pasta. Eles usam o `sch_lib.py`, o `kicad_env.py`, o `gerar_pcb.py` e as etapas (`rota.py`, `potencia.py`, …) de `hardware/PRISMA ANALYZER/ferramentas/`, que já não têm o suporte à placa 01. Para gerar de novo, use o commit `0bc2844`, o último com a placa 01 nas ferramentas:

```powershell
git worktree add ..\PRISMA-placa01 0bc2844
cd "..\PRISMA-placa01\hardware\PRISMA ANALYZER\ferramentas"
python gerar_pcb.py 01
```

## O que ainda fala desta placa fora daqui

- **Firmware:** `ANALYZER_CHARGER` (BQ25798) e `ANALYZER_RTC` (DS3231) são desta placa ([README do firmware](../../firmware/analyzer_esp32s3/README.md)). Eles saem ou mudam no firmware da rev C.
- **Caixa da rev B:** `caixa.scad`, `vitrine.scad` e `chicotes.md`, em `hardware/PRISMA ANALYZER/caixa/`, ainda desenham esta placa. A caixa nova está no estudo `conceito_hat_7`.
- **Revisão das PCBs de 2026-12-09:** [REVISAO_PCB.md](../../hardware/PRISMA%20ANALYZER/REVISAO_PCB.md) traz a revisão de potência desta placa.
