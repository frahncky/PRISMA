# PRISMA ANALYZER · 02 Medição (rev A)

Placa de aquisição: amostra 4 tensões e 4 correntes ao mesmo tempo, em 24 bits, e entrega as amostras cruas ao ESP32-S3. Com isso o sistema calcula RMS, forma de onda instantânea, fasores, potências, energia e harmônicas (até a 50ª com 256 amostras/ciclo).

**Rev B proposta** (esquema e PCB gerados, ERC e DRC limpos; falta a revisão manual da PCB): [REV_B.md](REV_B.md). Ela resolve as pendências de isolação, sensor de corrente e autoteste abaixo.

Arquivos: [02_medição.kicad_sch](02_medição.kicad_sch) (ERC sem erros nem avisos) e [02_medição.pdf](02_medição.pdf). PCB em [02_medição.kicad_pcb](02_medição.kicad_pcb): rascunho roteado, DRC sem erros (ver "PCB" no fim).

## Arquitetura

```
L1 L2 L3 PE ─ divisor 1,98 MΩ / 2,10 kΩ ─ ADS131M04 (U1) ══ ADuM5402 / ADuM1400 ══╗
N ─────────── GND_ISO (domínio isolado)        ▲ CLK, ~SYNC, CS, SPI               ║  barreira
                                               │                                  ║
IA IB IC IN ─ jack P2 ─ (carga 27 Ω opc.) ─ ÷2 ─ ADS131M04 (U4) ─ SPI ─ J10 ─ ESP32-S3
                                               ▲
                                      X1 8,192 MHz (um só clock)
```

- **Por que dois ADCs:** as tensões ficam no potencial da rede, e os conectores de corrente ficam no domínio do sistema, que o usuário toca. Com um ADC só, os conectores dos TCs ficariam no potencial do neutro.
- **Sincronismo:** os dois ADCs recebem o mesmo clock de 8,192 MHz (X1) e o mesmo pulso ~SYNC. O atraso pela barreira é de dezenas de ns, desprezível perto de 1 amostra (62,5 µs a 16 kSPS). Os ADCs amostram juntos, e a fase entre V e I fica certa.
- **Canais:**
  - **U1 (isolado):** CH0 = L1–N, CH1 = L2–N, CH2 = L3–N, CH3 = PE–N.
  - **U4 (sistema):** CH0 = IA, CH1 = IB, CH2 = IC, CH3 = IN.

## Tensão

| Item | Valor |
|---|---|
| Divisor | 6 × 330 kΩ (1206, alta tensão/pulso) + 2,10 kΩ 0,1 %; razão 944:1 |
| Faixa | 600 V rms (849 V pico) → 0,90 V pico no ADC (FS ±1,2 V, ganho 1). Cobre 127/220/380/440/480 V |
| Filtro | 1 kΩ + 1 kΩ / 10 nF C0G (fc ≈ 8 kHz), recomendado no datasheet do ADS131M04 |
| Referência | GND_ISO = borne N. Em sistema sem neutro (delta), ligar N a uma fase e medir tensões de linha |

## Corrente (configurável por canal)

| Sensor | Jumper JPx | Sinal no ADC |
|---|---|---|
| TC com saída em tensão (ex.: SCT-013-xxx, 1 V rms) | aberto | 0,71 V pico após ÷2 (ganho 1) |
| TC com saída em corrente (ex.: SCT-013-000, 100 A:50 mA) | **fechado** (carga 27 Ω) | 1,35 V rms → 0,95 V pico após ÷2 |
| Bobina de Rogowski | aberto | mV: usar ganho do PGA até 128 e integrar no software |

Cada perna tem TVS bidirecional ao GND e atenuador 1k/1k (0,1 %). Só uma perna desequilibrada já desbalanceia o ganho, por isso a tolerância apertada. Mesmo assim, calibrar cada canal.

## Interface com o ESP32-S3 (J10, 2×6)

| Pino | Sinal | Pino | Sinal |
|---|---|---|---|
| 1 | +3V3 (da placa 01, J8) | 2 | GND |
| 3 | SCLK (compartilhado) | 4 | MOSI (compartilhado) |
| 5 | MISO_I | 6 | MISO_V |
| 7 | ~CS_I | 8 | ~CS_V |
| 9 | ~DRDY_I | 10 | ~DRDY_V |
| 11 | ~SYNC/~RESET | 12 | GND |

- **MISO separado:** a saída do isolador não fica em alta impedância, então cada ADC precisa da sua linha. Use dois periféricos SPI, ou um SPI com o pino MISO trocado por GPIO matrix.
- **Leitura:** a cada ~DRDY_I, ler os dois ADCs (6 palavras de 24 bits cada). A 16 kSPS e SCLK de 8 MHz, a leitura leva ~40 µs de um período de 62,5 µs. Recomendo ler por DMA, com um núcleo dedicado.
- **Sequência:** configurar os dois ADCs (taxa, ganho de cada canal) e depois dar um pulso em ~SYNC.

## Segurança — ler antes de ligar na rede

- **Isolação:** ADuM5402 e ADuM1400 têm **isolação básica de 2,5 kV rms**. Para CAT III 600 V é preciso isolação **reforçada** (ex.: ADuM6402 + isolador digital reforçado, ou ISOW7741), além de distâncias de escoamento/isolação na PCB (≥ 8 mm através da barreira, ranhura no meio) e invólucro adequado. A rev A serve para bancada com fonte de tensão limitada ou transformador isolador.
- **Componentes de alta tensão:** os resistores de 330 kΩ precisam ser de alta tensão/pulso (ex.: série HV ou MELF), dispostos em linha e com distância entre ligações.
- **Bornes:** de segurança, 4 mm, com a categoria CAT marcada.
- **Pendências:** confirmar no datasheet do ADuM5402 o nível do VSEL (GNDISO → VISO 3,3 V) e a corrente disponível em 3,3 V → 3,3 V. Não consegui baixar o datasheet da Analog Devices.

## Pendências

- [ ] Datasheet do ADuM5402: VSEL, corrente de VISO e capacitores.
- [x] Escolher isoladores reforçados para a versão de campo: ISOW7741 + ISO7762 na [rev B](REV_B.md).
- [x] Ajuste de fase e ganho por canal na calibração: escala e atraso por canal no firmware, assistente no app ([calibracao.md](../../../docs/analyzer/calibracao.md)).
- [x] Firmware ESP32-S3: driver dos dois ADS131M04 e medição no aparelho ([firmware/analyzer_esp32s3](../../../firmware/analyzer_esp32s3/README.md), [protocolo](../../../docs/analyzer/protocolo.md)).
- [x] PCB: separar fisicamente os domínios, com plano GND_ISO só do lado da rede (ver Barreira de isolação, abaixo).

## PCB (rev A, rascunho)

150 × 105 mm, 4 camadas, 4 furos M3. Montada a partir da netlist do esquema e roteada com o Freerouting. DRC (kicad-cli): **0 erros, 0 conexões faltando, placa igual ao esquema**. Sobram avisos de serigrafia e dos 4 jacks P2 (ver abaixo).

| Camada | Lado da rede (esquerda) | Lado do sistema (direita) |
|---|---|---|
| F.Cu | componentes, sinais, preenchimento GND_ISO | componentes, sinais, preenchimento GND |
| In1.GND | plano GND_ISO | plano GND |
| In2.PWR | plano VISO | plano +3V3 |
| B.Cu | sinais, preenchimento GND_ISO | sinais, preenchimento GND |

**Barreira de isolação**

- **Faixa sem cobre:** 6,8 mm (x = 72,6 a 79,4 mm), em todas as camadas: nem trilha, nem via, nem preenchimento. Os isoladores U2 (ADuM5402) e U3 (ADuM1400) atravessam a faixa, e o lado 1 (sistema) fica à direita. Entre as fileiras de pads deles a distância é de 7,25 mm.
- **Ranhuras fresadas:** 1,5 mm de largura, no meio da faixa, de cima a baixo, interrompidas só sob os corpos dos isoladores. O caminho de escoamento pela superfície precisa contornar a ranhura.
- **Verificação:** além do DRC, conferi por script que nenhuma rede tem pads nos dois lados. Em cada camada, o cobre da rede termina antes de x = 72,6 mm e o do sistema começa depois de x = 79,4 mm.
- **Divisores de tensão:** classe HV, com folga de 1,5 mm dos nós L1/L2/L3/PE até qualquer outra rede. As fileiras ficam 18 mm uma da outra.
- **Serigrafia:** aviso de perigo no lado da rede.

**Outros pontos**

- **Entradas de corrente:** uma coluna por canal (carga 27 Ω + jumper, TVS, ÷2, filtro), com o jack P2 na borda de baixo. Removi do footprint do jack o recorte de borda (Edge.Cuts) que ele traz, porque a borda aqui é reta. A frente do jack fica 1,4 mm para dentro da borda, e o DRC acusa "footprint difere da biblioteca" nesses 4 itens.
- **Vias de costura:** 11 vias de GND/GND_ISO ao lado dos capacitores, ligando-os aos planos.

**Antes de fabricar**

- [ ] **Isolação reforçada para uso em campo.** Resolvido na [rev B](REV_B.md) (CAT III 300 V). Na rev A: 6,8 mm de faixa + ranhura servem ao protótipo de bancada com isoladores básicos (2,5 kV). Para CAT III 600 V com isolação reforçada, a distância de escoamento exigida é maior: aumentar a faixa, usar isoladores reforçados (corpo mais largo) e revisar pela norma (IEC 61010-1).
- [ ] **Resistores de alta tensão.** Conferir a tensão de trabalho e de pulso dos 330 kΩ escolhidos e a distância entre seus pads (1206 → ~1,9 mm entre pads, com ~140 V de pico em cada um).
- [ ] **Bornes de 4 mm.** O footprint é genérico (Banana_Jack_1Pin). Trocar pelo do borne de segurança comprado.
- [ ] **Roteamento analógico.** Encurtar e simetrizar as trilhas P/N de cada canal até o ADC (U1 e U4), longe do clock (X1) e do SPI.
- [x] **Serigrafia e instalação.** Placa regenerada e instalada no projeto em 2026-12-06 (`gerar_pcb.py 02 --instalar`): DRC sem erros. Ficam 32 avisos de serigrafia perto da borda e 4 de footprint diferente da biblioteca (J6–J9, de propósito).
