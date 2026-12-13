# Revisão F — placa principal com a HMI CrowPanel P4

**Estado (2026-12-12):** o esquema sai de `ferramentas/esquema_principal.py` (blocos 9–11
novos) e a PCB de `ferramentas/placa_principal.py`, refeita para a rev F (contorno da
CrowPanel e ilha isolada; ver "Placa e isolação" abaixo).

**Decisões do usuário (2026-12-12):** autonomia de cerca de 2 h com pack
**1S2P**; a placa fica **atrás da CrowPanel**, presa em espaçadores nos furos M3
dela, com o mesmo contorno (**176,9 × 104 mm**, cantos de raio 3 mm, lido do
`.brd` da Elecrow). A barreira com ranhura da rev C foi recusada ("feia", com
risco de quebrar a placa): vale a **ilha isolada**, sem corte nenhum.

A HMI do produto passou a ser a **Elecrow CrowPanel Advance 7" ESP32-P4,
V2.0** ([decisão](../../../docs/analyzer/decisao-baixo-custo.md)). O Pi, o
CM5, o HAT de UPS e a Touch Display 2 saem do aparelho. A placa principal continua
sendo a **única placa própria**. Ela passa a reunir a medição, o ESP32-S3, a
bateria e a alimentação da tela.

```text
bornes L1 L2 L3 PE N ──┐
M8 IA IB IC IN ────────┤
                       ▼
             ┌───────────────── placa principal rev F ─────────────────┐
             │ 2×ADS131M08 + barreira (blocos 1–8, sem mudança)             │
             │ ESP32-S3-WROOM-1 ── USB-C (gravação, PC, carga)              │
             │ BQ25895 ── pack 1S2P 18650 (NTC)                             │
             │   SYS ─┬─ boost 5 V ── chave ── J_HMI_PWR ──► CrowPanel 5 V │
             │        └─ 3,3 V ── ESP, ADCs, isoPower, identificação, RTC   │
             │ DS3231SN + CR1220                                            │
             │ J_HMI_UART (3,3 V) ◄────────────────────────► CrowPanel UART │
             └──────────────────────────────────────────────────────────────┘
```

## O que sai

| Bloco da rev C/D | Motivo |
|---|---|
| J10, barra de 40 pinos do Pi | Não há mais Pi |
| U12, EEPROM do HAT+ (e TP1) | Só fazia sentido no Pi |
| R71, R73: EN e IO0 comandados pelo Pi | A gravação passa a ser pela USB nativa do S3 |
| J11, cabo da Touch Display 2 | A tela é outra |
| Áudio (MAX98357A, ICS-43434, J12) | A CrowPanel V2.0 já tem microfones (ES7210), codec (ES8311) e saída de alto-falante. A voz, quando voltar, fica na HMI |

As placas 03 (adaptador M8) e 04 (áudio) deixam de ser usadas. Os M8 já estão
na placa desde a rev D.

## Sensores de corrente: pinças OEM com alavanca (2026-12-12)

O usuário decidiu usar **pinças de corrente com alavanca** (aperta para abrir,
como a garra de um alicate amperímetro), compradas **direto de fabricante OEM**
com cabo e conector nossos. O pedido de cotação está em
[`../sensores/RFQ_clamp_OEM.md`](../sensores/RFQ_clamp_OEM.md).

- **Saída de 333 mV rms** no fundo de escala, com resistor de carga dentro da
  pinça. Com 120 % de In, o pico fica em cerca de 0,57 V, dentro dos ±1,2 V do
  ADS131M08 com ganho 1. **As entradas da placa não mudam.**
- **Cabo com M8 macho de 4 pinos** (1 = sinal +, 2 = sinal −, 3 = 1-Wire, 4 =
  GND/blindagem), compatível com o Phoenix 1694376 da placa.
- **DS28E07 dentro do corpo da pinça,** gravado por nós na calibração com o
  modelo, a escala e as correções de relação e fase. O DS2484 da placa lê esse
  chip.
- **Modelos pedidos:** 100 A (garra de 20 mm ou mais), 1000 A (garra de 50 mm
  ou mais) e, como opção, 5 A. Precisão de 0,5 % e fase de 0,5°, com relatório
  de ensaio por unidade.
- O Rogowski continua aceito pela placa. Esta decisão não o tirou.

## O que fica

- Blocos 1–8: as entradas de tensão, os dois ADS131M08, a barreira reforçada,
  as entradas de corrente M8, a identificação 1-Wire e o autoteste. Nada muda
  na metrologia nem na isolação.
- ESP32-S3-WROOM-1-N8R8 com os mesmos GPIOs dos SPI e do I2C (o firmware não
  muda nessa parte). Os botões EN e BOOT continuam na placa.

## O que entra

### Ligação com a CrowPanel (conferido no esquema V2.0 da Elecrow)

Esquema: `Eagle_SCH&PCB/2.0/ESP32-P4 Display 7.0 inch V2.0.pdf` no
[repositório da Elecrow](https://github.com/Elecrow-RD/CrowPanel-Advanced-7inch-ESP32-P4-HMI-AI-Display-1024x600-IPS-Touch-Screen).

| Conector da CrowPanel | Sinais (ordem do desenho) | Uso no PRISMA |
|---|---|---|
| **UART_5V_IN**, J10, XH2.54-4P | GND, +5V_IN, UART_IN_RXD3, UART_IN_TXD3 | **Só GND e +5 V**: alimentação da tela. A UART desse conector é de 5 V (pull-up de 4,7 kΩ no +5V_IN, BSS138 até o P4); não ligar ao S3 |
| **UART0_OUT**, J2, HY2.0-4P | GND, VDD_3V3, TXD1, RXD1 | **Dados**: UART de 3,3 V até o S3. O VDD_3V3 da tela fica sem ligação na nossa placa |
| BAT, J3, PH2.0-2P | VBAT | **Sem uso**. O TP4059 dela carrega a cerca de 500 mA e liga a bateria direto no barramento de 5 V por MOSFET, sem boost |

- O +5V_IN entra na CrowPanel por um Schottky DSS34 (cerca de 0,4 V de queda) e
  passa pela chave liga/desliga SW1 da própria tela. A chave da CrowPanel fica
  sempre ligada; quem liga e desliga a tela é a nossa chave de carga.
- **[conferir]** Qual pino é o 1 em cada conector: a marca do desenho é
  ambígua. Medir na placa comprada antes de fazer o cabo.
- **[conferir]** Os GPIOs do P4 ligados a TXD1/RXD1 (a wiki fala em IO47/IO48).

### UART com a HMI

UART0 do S3 (GPIO43/44), com 100 Ω em série nas duas linhas, até um conector
HY2.0-4P (o mesmo da CrowPanel, para usar cabo pronto). Em caso de falha, a
HMI atualiza o S3 pela própria UART, com OTA no aplicativo. A UART0 do S3
também solta as mensagens do ROM na partida; o leitor da HMI já se
resincroniza pela quebra de linha.

### USB-C do aparelho

- D+/D− na USB nativa do S3 (GPIO19/20): gravação, monitor e ligação com o PC.
- VBUS entra no BQ25895. Os CC têm Rd de 5,1 kΩ ao GND, que funcionam mesmo
  com a bateria morta. O S3 lê a tensão do CC ativo no ADC1 (IO9/IO10, com
  10 kΩ em série) e ajusta o IINLIM do carregador pelo I2C: 0,25–0,61 V é USB
  padrão, 0,70–1,16 V é 1,5 A e 1,31–2,04 V é 3 A. O TUSB320 ficou de fora:
  dependia de I2C e de alimentação para apresentar o Rd.
- As linhas D+/D− do BQ25895 ficam sem ligação, porque as da USB-C são do S3.
  Sem a detecção BC1.2, o BQ25895 parte com 500 mA, um valor seguro.
- ESD nas linhas da USB: USBLC6-2SC6. ILIM de 120 Ω: no máximo cerca de 3 A
  de entrada, seja qual for o registro.

### Bateria e alimentação

- **BQ25895** (I2C 0x6A, mesmo barramento do DS2484/PCA9536): 1S, NVDC, carga
  até 5 A. O SYS alimenta tudo, com ou sem USB.
- **Pack 1S2P 18650** fora da placa, com proteção própria (BMS) e NTC até o
  pino TS do BQ25895. Conector do pack: JST XH de 90° com 4 vias (J14), 2
  contatos por polo (2 × 3 A para o pico de ≈ 4 A). O VH de 90° tem 8,7 mm de
  altura e não cabe sob a tampa, a 8 mm da placa. O NTC vai num PH de 2 pinos
  (J15).
- **Boost para os 5 V da tela:** TPS61022 (chave de 8 A), saída de 5,1 V para
  compensar o Schottky da CrowPanel. Meta: 2 A contínuos com a bateria em
  3,0 V. **[conferir]** a corrente de saída real nessa condição, no datasheet e
  em bancada.
- **Chave da tela** depois do boost: P-MOSFET AO3401A no lado alto, comandado
  por 2N7002, com partida suave pelo capacitor de Miller. O boost fica sem
  desconexão de carga e, desligado, deixa passar o SYS menos um diodo; por isso
  a chave é necessária. O HMI_EN (IO14) fica **alto por padrão**, por pull-up:
  a tela liga mesmo sem firmware no S3 e pode regravá-lo. Desligar a tela não
  para a medição.
- **3,3 V:** buck-boost TPS63001 (3,3 V fixo) a partir do SYS, porque o SYS vai
  de 3,0 a 4,4 V e um LDO não segura 3,3 V com a bateria baixa. O PS/SYNC fica
  alto, em PWM fixo, para reduzir o ruído nos ADCs. Carga de cerca de 0,6 W
  (S3, ADCs, isoPower e identificação).
- O S3 lê pelo BQ25895 a tensão do pack, a corrente de carga e as falhas (INT
  no IO13).
- **Liga/desliga:** um botão no QON do BQ25895 (na placa e num conector para o
  painel) tira o carregador do modo de transporte. O S3 lê o mesmo botão no
  IO48, por um BAT54W, e num toque longo põe o BQ25895 em modo de transporte.

### Relógio

**DS3231SN** (TCXO, ±2 ppm, I2C 0x68) com pilha CR1220, como pedia a decisão
anterior. O esquema usa o símbolo do DS3231M, que tem a mesma pinagem SOIC-16
(pinos 5–12 ao GND, como pede o datasheet do DS3231). O SQW em 1 Hz vai ao
IO47. A CrowPanel V2.0 tem um PCF8563, mas a hora metrológica fica no lado da
medição.

### GPIOs do ESP32-S3 na rev F

| GPIO | Uso |
|---|---|
| 4, 5, 6, 15, 17 | SPI e DRDY do ADC de corrente (sem mudança) |
| 12, 11, 7, 16, 18 | SPI e DRDY do ADC de tensão (sem mudança) |
| 8 | ~SYNC dos dois ADCs |
| 1, 2 | I2C (identificação, BQ25895, DS3231) |
| 21 | EN/FLT do ISOW7741 |
| 43, 44 | UART0 até a CrowPanel |
| 19, 20 | USB nativa (USB-C) |
| 9, 10 | CC1 e CC2 (ADC1) |
| 13 | INT do BQ25895 |
| 14 | HMI_EN (boost e chave da tela) |
| 47 | 1 Hz do DS3231 |
| 48 | Botão liga/desliga |
| 0 | BOOT; 3, 45, 46 são strapping, sem uso |

## Placa e isolação (2026-12-12)

A placa tem o contorno e os furos da CrowPanel: 176,9 × 104 mm, M3 em (3, 3),
(173,9, 3), (3, 101) e (173,9, 101), vista pela face dos componentes (que olha
para a tampa traseira). Os pontos da CrowPanel caem nela em x igual e
y = 104 − y do Eagle.

**Ilha isolada.** A rede fica numa ilha no canto de baixo à esquerda
(x < 78,4 mm, y > 52 mm). Um fosso contínuo de **7,2 mm sem cobre em todas as
camadas** separa a ilha do resto da placa. O fosso tem forma de L e canto
arredondado: raio de 5 mm por dentro e de 12,2 mm por fora, com a mesma largura
em todo o contorno. Não há ranhura nem corte.

- Os isoladores (ISOW7741, ISO7762) atravessam o trecho vertical do fosso. Os
  pads deles ficam a 7,25 mm um do outro. A tabela mais conservadora pede
  6,5 mm para isolação reforçada a 300 V, e a ranhura não é exigida.
- Planos: GND_ISO e VISO na ilha, GND e +3V3 no resto, nas camadas internas. O
  `rota.py` copia os mesmos contornos para as faces de fora.
- Alta tensão: nada de cobre a menos de 3,0 mm dos pads de fase e dos nós dos
  divisores, como na rev C.
- O furo da ilha (canto de baixo à esquerda) fica sem plano nem via num quadrado de
  20 mm. Isso dá 7,2 mm até um espaçador metálico de 5,5 mm. Mesmo assim, use
  **parafuso e espaçador de náilon** nesse furo.
- Margem extra, fora da placa:
  - verniz isolante (conformal coating) na ilha e no fosso;
  - parede na tampa traseira sobre o fosso;
  - folha de poliimida entre a ilha e as costas da CrowPanel;
  - laminado com CTI ≥ 600 no pedido da placa, se o fabricante tiver.

**Disposição:**

| Região | O que tem |
|---|---|
| Ilha, canto de baixo à esquerda | U1, ADR4525, isoladores; divisores em colunas (PE, L3, L2, L1, N), com os fios dos bornes na borda de baixo |
| Canto de cima à esquerda | J10 (UART0_OUT), junto do J2 da CrowPanel |
| Esquerda, x 0–24, y 14–40 | sem cobre: antena do ESP32-C6 da CrowPanel, embaixo |
| Em cima, ao centro | ESP32-S3 com a antena na borda; DS3231 e CR1220 à esquerda dele |
| Canto de cima à direita | USB-C na borda de cima, BQ25895, boost da tela, TPS63001; J14 (pack) na borda direita, y 21,5–29 |
| Borda direita | J11 (5 V da tela, y 56,5–64), J15 (NTC, y 72) e J13 (botão, y 80) |
| Canto de baixo à direita | medição de corrente: os quatro M8 em fila (IA, IB, IC, IN, vistos pela tampa), ADC U5 e identificação |

## Orçamento de energia (hipótese, medir na bancada)

| Carga | Potência |
|---|---|
| CrowPanel (o fabricante cita 8 a 10 W) | 10 W de pico |
| S3, ADCs, isoPower, identificação | cerca de 0,6 W |
| Perdas do boost e do 3,3 V (cerca de 90 %) | cerca de 1,2 W |
| **Total de pico** | **cerca de 12 W** |

Pack 1S2P de 3 Ah: 21,6 Wh nominais, cerca de 1,6 h no pico e mais com o
brilho reduzido. A corrente do pack no pico é de cerca de 4 A em 3,0 V. O
BQ25895 aguenta (BATFET de até 9 A), mas o BMS e o conector do pack também
precisam aguentar.

## Pendências

- [ ] Medir o consumo da CrowPanel comprada (brilho máximo e mínimo, Wi-Fi
      ligado e desligado).
- [ ] Ordem dos pinos dos dois conectores da CrowPanel (multímetro).
- [ ] Conferir na placa comprada a furação M3 tirada do `.brd` e a altura das
      peças nas costas da tela, para escolher os espaçadores (10–12 mm
      previstos).
- [x] Áreas de cobre de potência (2026-12-12): o `potencia.py` cobre as rotas de
      VBAT, SYS, VBUS, PMID, CHG_SW, BST_SW, +5V_BST e +5V_HMI com zonas nas duas
      faces (as trilhas infladas 1 a 2 mm de cada lado, até onde a folga deixa) e põe
      vias em paralelo onde essas redes trocam de face. Resultado: o VBAT vai largo do
      BQ25895 ao J14 pela face F; o SYS desce largo pela face B até o boost e troca de
      face em grupos de 3 a 5 vias; o +5V_HMI tem 4 a 5 vias em cada ponta. Só os
      tocos junto aos pinos de 0,5 mm (BQ25895, TPS61022, TPS63001) ficam estreitos.
      DRC limpo.
- [ ] Medir na bancada o aquecimento do caminho de potência (pack no pico de ~4 A,
      boost em 2 A, carga) antes de subir os limites do firmware, que seguem em
      960 mA de carga e 1,5 A de entrada (IINLIM).
- [ ] Atualizar a especificação de autonomia. A caixa já foi refeita ([caixa](../caixa/LEIAME.md)).
- [x] Firmware do S3 para a rev F (ambiente `analyzer_revf`, firmware 0.18): BQ25895 com
      carga de 960 mA e entrada até 1,5 A pelo CC lido no ADC, DS3231, UART0 até a
      CrowPanel ao lado da USB do PC e falha do isoPower. Compila; carregador testado no PC
      com o chip simulado ([firmware](../../../firmware/analyzer_esp32s3/README.md#rev-f-placa-principal-atrás-da-crowpanel-p4)).
      Firmware 0.20: modo de transporte pelo botão (IO48, toque longo) e pelo comando
      `power`, INT (IO13) e chave da tela (HMI_EN) pelo comando `hmi`, testados no PC.
      Falta o teste na placa, com os bits do REG09 e os tempos do QON.
- [x] Conectores de 90° da borda direita (J11, J13, J14, J15) com a abertura
      para dentro da placa e uma faixa de 10 mm sem peças na frente de cada um,
      para o plugue e a dobra dos fios: a caixa ficou sem folga à direita. O J14
      virou XH de 90° com 4 vias (o vertical não cabia sob a tampa).
