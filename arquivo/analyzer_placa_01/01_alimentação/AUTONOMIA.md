# PRISMA ANALYZER · Consumo e autonomia (estimativa, 2026-12-06)

> Estudo da placa 01 rev B, arquivada em 2026-12-11 ([README do arquivo](../README.md)). Na rev C, a bateria é de um UPS comprado, ainda por escolher. O consumo do Pi 5 e da tela de 7" abaixo continua valendo para essa escolha.

Estimativa para escolher o pack. **Nada aqui foi medido no aparelho.** Os números vêm de medições publicadas do Pi 5 e da Touch Display 2 de 7". A Raspberry não publica o consumo da tela de 10". Confira tudo com um medidor USB na bancada (ver "Medir" no fim).

## Consumo por bloco (na saída de 5 V)

| Bloco | Leve | Típico | Pico | Base |
|---|---|---|---|---|
| Raspberry Pi 5 com o app PRISMA | 3,0 W | 4,5 W | 10 W | ocioso 2,5–3,6 W; até 12 W em carga ([Tom's Hardware][th], [raspberry.tips][rt], [IEEE Spectrum][ieee]) |
| Tela 10,1" (400 cd/m²) | 2,0 W | 3,5 W | 5 W | a de 7" soma 2,7 W ao Pi ([Tom's Hardware][th]); a de 10" tem o dobro da área: **estimado** |
| ESP32-S3 com Wi-Fi e MQTT | 0,4 W | 0,5 W | 1,0 W | rádio ligado o tempo todo |
| Placa 02 (ADCs, isoPower, 1-Wire) | 0,5 W | 0,6 W | 0,7 W | o ISOW7741 tem rendimento baixo: **estimado** |
| **Soma em 5 V** | **5,9 W** | **9,1 W** | **16,7 W** | |
| **Na bateria** (boosts e BATFET, ~90 %) | **6,6 W** | **10 W** | **18,5 W** | |

- **Leve:** tela com metade do brilho, app parado em uma tela.
- **Típico:** brilho alto e gráficos atualizando 5 vezes por segundo.
- **Pico:** partida do Pi ou reconhecimento de voz. Dura segundos e não pesa na autonomia, mas pesa na **corrente**: 18,5 W com a célula em 3,0 V são **6,2 A**.

## Autonomia por pack (1S, energia útil = 90 % da nominal)

| Pack | Células | Energia útil | Leve | Típico | Corrente por célula no pico |
|---|---|---|---|---|---|
| 1S1P 18650 | 1 × 3,5 Ah | 11 Wh | 1,7 h | **1,1 h** | 6,2 A |
| **1S2P 18650** | 2 × 3,5 Ah | 23 Wh | 3,4 h | **2,3 h** | 3,1 A |
| 1S3P 18650 | 3 × 3,5 Ah | 34 Wh | 5,1 h | **3,4 h** | 2,1 A |
| 1S2P 21700 | 2 × 5,0 Ah | 32 Wh | 4,9 h | **3,2 h** | 3,1 A |

**Só o ESP medindo, com o Pi e a tela desligados:** ~1,2 W na bateria. O ESP continua publicando por MQTT. Com 1S2P, isso dá **~19 h**. Esse seria um "modo registrador", que ainda não existe:
- o ESP teria de mandar o Pi desligar e religar (GPIO no EN do boost +5V_HMI);
- e teria de guardar as agregações se a rede cair (não há SD).

## Decisão: 1S2P de 18650 (usuário, 2026-12-06)

1. **~2,3 h de uso típico e ~3,4 h com a tela mais fraca.** É o suficiente para uma inspeção. Para campanhas longas, o uso é na tomada, ou no modo registrador quando existir.
2. **A corrente por célula cai à metade.** No pico ficam 3,1 A por célula, folgado para células de capacidade alta, que não são as de alta descarga: 3,5 Ah e 10 A de descarga contínua bastam.
3. **A placa 01 já foi pensada para isso.** O LEIAME prevê 1S2P com ICHG de 2–3 A, e o BATFET do BQ25798 aguenta 6 A RMS.
4. **Cabe na caixa** como pack de 2 células lado a lado, soldadas por ponto, com a proteção (≈ 70 × 38 × 19 mm), no berço de 74 × 40 mm da tampa, embaixo da placa 01. Desde 2026-12-10, com a caixa de 68 mm de profundidade, o suporte de 2 vias (~78 × 42 × 20 mm) não cabe: o berço ficou menor para deixar espaço aos plugues de 90° da placa 01 ([caixa](../../../hardware/PRISMA%20ANALYZER/caixa/LEIAME.md)).

Um 1S3P ou 1S2P de 21700 dá ~3,3 h, mas pede um suporte maior e pesa ~45–50 g a mais que o 1S2P de 18650. Fica como alternativa se 2,3 h não bastarem.

### Células candidatas (18650, ~3,5 Ah, ≥ 10 A)

- **LG INR18650-MJ1:** 3,5 Ah, 10 A.
- **Samsung INR18650-35E:** 3,4 Ah, 8 A. Serve no 2P: 3,1 A por célula no pico.

Use as duas células **iguais, do mesmo lote**, soldadas por ponto (não em suporte com mola; o suporte de 2 vias não cabe mais na caixa). Compre de distribuidor com rastreio: há muita 18650 falsificada com capacidade inflada.

### BMS 1S

- Proteção de sobretensão (4,25–4,3 V), subtensão (2,5–2,8 V), sobrecorrente (≥ 8 A, acima dos 6,2 A de pico) e curto.
- **NTC 10 kΩ (103AT) colado nas células**, ligado ao TS do BQ25798, que já tem a janela de 0–60 °C. O BMS não precisa de NTC próprio.
- Conector XT30 (já previsto na placa 01).

### Carga

- **Corrente de carga (ICHG):** 2,5 A, ou 0,36 C no 1S2P. Carga completa em ~3 h.
- **No jack de 12 V em uso típico** (10 W), sobram ~8 W do conversor para carregar: ~2 A.
- **No USB-C sem PD (15 W),** em uso típico, a carga fica lenta (~1 A).
- O firmware do ESP precisa programar ICHG e IINDPM pelo I2C (ver o LEIAME, "O que o firmware do ESP32-S3 precisa fazer").

## O que muda no projeto

- [ ] Placa 01: nada no esquema. ICHG de 2,5 A vem pelo I2C.
- [x] Caixa: berço de 74 × 40 mm na tampa, com trilhos e vãos para 2 abraçadeiras (`caixa.scad`, `bat`), para o pack de células soldadas (era 80 × 44 mm até 2026-12-10).
- [x] Firmware do ESP: driver do BQ25798 (watchdog, ICHG, IINDPM, leitura de VBAT/IBAT/TS), bateria na linha de estado e aviso ao app. Firmware 0.16 com `ANALYZER_CHARGER=1` ([README do firmware](../../../firmware/analyzer_esp32s3/README.md#carregador-e-bateria-libanalyzer_acqbq25798-firmware-016)); testado no PC com o chip simulado, falta a bancada.
- [x] App: indicador de bateria no painel, avisos no diagnóstico e desligamento controlado do Pi a 5 % sem fonte (quiosque com `--desligar-bateria`, [docs/quiosque.md](../../../docs/quiosque.md#bateria-do-analyzer)).
- [ ] App: brilho da tela automático (o maior ganho de autonomia). Depende da tela escolhida: muitas telas HDMI de 10" não deixam o Pi controlar a luz de fundo.

## Medir (quando houver peças)

1. Pi 5 + tela 10" + app, num medidor USB-C em linha: ocioso, gráficos e voz, com o brilho em 100 % e em 50 %.
2. ESP32-S3 + placa 02 no +5V_AUX.
3. Com esses números, refazer a tabela de autonomia.

[th]: https://www.tomshardware.com/raspberry-pi/raspberry-pi-touch-display-2-review-a-touch-of-class
[rt]: https://raspberry.tips/en/faq/raspberry-pi-power-consumption-update-2026-all-models-compared
[ieee]: https://spectrum.ieee.org/raspberry-pi-5
