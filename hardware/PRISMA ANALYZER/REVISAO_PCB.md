# Revisão das PCBs do PRISMA ANALYZER (2026-12-09)

> **Depois desta revisão (2026-12-10 e 11):** a placa 02 passou para a rev C (placa única, com o ESP32-S3 soldado, encaixada no Pi 5) e a placa 01 foi arquivada em [arquivo/analyzer_placa_01](../../arquivo/analyzer_placa_01/README.md), com os scripts dela. O que está abaixo vale para a rev B das duas, que fica no histórico do Git (commit `0bc2844`).

Revisão das placas que vão para fabricação:

| Placa | Arquivo | Gerada em |
|---|---|---|
| 01 alimentação rev B | [01_alimentação.kicad_pcb](../../arquivo/analyzer_placa_01/01_alimentação/01_alimentação.kicad_pcb) (arquivada) | 2026-12-06 |
| 02 medição rev B | [02_medição.kicad_pcb](02_medição/02_medição.kicad_pcb) | 2026-12-06 |
| 03 adaptador dos M8 | [03_adaptador_m8.kicad_pcb](03_adaptador_m8/03_adaptador_m8.kicad_pcb) | 2026-12-06 |
| 04 áudio | [04_audio.kicad_pcb](04_audio/04_audio.kicad_pcb) | 2026-12-08 |

Na revisão, a rev B das placas 01 e 02 ainda ficava só em `ferramentas/saida/` (comandos `gerar_pcb.py 01b` e `02b`, script `placa_02b.py`). No fim do mesmo dia, cada placa passou a ter uma pasta só, com a rev B instalada nela, e os comandos viraram `gerar_pcb.py 01` e `02` (script `placa_02.py`). Os nomes abaixo já são os novos. A rev A está no histórico do Git, na tag `placas-rev-a`.

As quatro passam no DRC (0 erros, nada sem conexão, paridade com o esquema), e os Gerbers são mais novos que as PCBs. O DRC não vê corrente, laço de comutação nem distância de isolação pela norma. A revisão foi sobre isso.

**Resultado:** na placa 01, seis caminhos de potência ficaram com trilha de 0,2–0,25 mm ou com uma via só. Na placa 02, os nós de alta tensão estavam perto demais do neutro. As duas foram **corrigidas no mesmo dia** (ver [placa 01](#correções-feitas-na-placa-01-2026-12-09) e [placa 02](#correções-feitas-na-placa-02-2026-12-09)). As placas 03 e 04 só têm itens menores.

Coordenadas em mm a partir do canto superior esquerdo da placa, como a tabela `P` dos `placa_0X.py`. No KiCad, some 50 aos dois eixos.

## Como foi medido

- **Largura do caminho de corrente:** o cobre de cada rede (trilhas, áreas e pads, nas 4 camadas, com vias e furos passantes ligando as camadas) foi rasterizado a 0,04 mm. Entre os dois pads da corrente, buscou-se o caminho de cobre mais largo; o gargalo é o ponto mais estreito dele. O primeiro 1 mm em volta de cada pino de CI não conta, porque o pino é estreito de propósito.
- **Isolação:** cobre do lado da rede contra cobre do lado do sistema, em cada camada e na projeção das camadas; e o vizinho mais próximo de cada nó de alta tensão.
- **Desacoplamento:** distância de cada pino de alimentação de CI ao capacitor mais próximo na mesma rede.
- **Imagens das camadas**, para conferir cada achado.
- **Espessura do cobre:** as PCBs não definem o stackup. Vale o padrão do fabricante: 1 oz (35 µm) nas faces e, em geral, 0,5 oz nas camadas internas de placas de 4 camadas.

Referência de corrente (IPC-2221, face externa, 1 oz): 0,25 mm ≈ 1 A, 0,6 mm ≈ 1,7 A, 1,0 mm ≈ 2,5 A e 2,0 mm ≈ 4 A, com 10 °C de aquecimento. Uma via de 0,4 mm conduz ≈ 1,5–2 A.

## Placa 01: alimentação rev B

### Críticos: corrigir antes de fabricar

| # | Rede | Corrente de projeto | O que está na placa | Onde |
|---|---|---|---|---|
| 1 | VIN_USB (J1 → D1 → Q3) | 3 A | trilha de **0,23 mm** e ≈ 40 mm em F.Cu. Aquece dezenas de graus e perde ≈ 0,25 V a 3 A. A área larga de VIN_USB em B.Cu vai ao pino 8 do U1, que é só sensor | J1 (6; 14) → D1 (16; 20) → Q3 (32; 15) |
| 2 | SW2 (U1 pino 26 → L1 pino 2) | 3–5 A (corrente do indutor) | trilha de **0,24 mm** e ≈ 4 mm, mais uma via | (56,4; 19,4) |
| 3 | SW1 (U1 pino 28 → L1 pino 1) | 3–5 A | sai do pino por **uma via**, corre em B.Cu e volta por **outra via** até o L1: duas vias simples em série no caminho do indutor | vias em (55,5; 24,2) e (55,5; 18,0) |
| 4 | SYS (U1 pino 25 → plano In2) | até 5 A (saída do conversor e BATFET) | um toco de 0,2 mm até **uma via**, mais um caminho fino pelo C17 até outra via | via em (56,9; 24,2) |
| 5 | PMID (U1 pino 29 → C8–C11) | pulsos de vários A (entrada do conversor) | gargalo de **0,23 mm**; o C11, o mais perto, fica a 4,0 mm do pino. O laço de entrada fica longo, com mais indutância, e isso dá sobretensão no chaveamento | (54,0; 21,6) |
| 6 | SYS → L2 (entrada do boost do +5V_HMI) | ≈ 5,5 A com 3,5 A na saída | o pad do L2 liga ao plano SYS por **uma via** de 0,4 mm. Os capacitores de entrada C23/C24 têm vias próprias, a 9 mm, sem cobre até o L2 | via em (26; 49,3) |

Causa comum: todas as classes roteiam a 0,2 mm (passo de 0,4 mm do BQ25798). Depois, `alargar.py` e `potencia.py` só alargam onde há folga, e em volta do U1 não há. A disposição em volta do U1 também força o SW1 a trocar de camada. Os pinos de cima do U1 são, da esquerda para a direita, PMID, SW1, GND, SW2 e SYS, e o L1 está centrado sobre eles. Assim, o cobre do SW1 (que sobe à esquerda) cruza o do PMID (que vai à esquerda).

Correção proposta, em `placa_01.py`:
- **Em volta do U1, copiar a disposição da EVM da TI (BQ25798EVM).** Capacitores do PMID à esquerda, logo abaixo do pad 1 do L1. O SW1 sobe reto do pino 28 e vira para o pad 1 por cima do cobre do PMID, sem via. O SW2 sobe reto até o pad 2. O SYS desce para um grupo de 4–6 vias junto do pino. Isso pede o L1 ≈ 1,5 mm mais alto.
- **Áreas de cobre desenhadas antes do Freerouting** (cobre fixo), em vez de alargar depois: SW1, SW2, PMID, SYS e BAT a partir da ponta dos pinos, com ≥ 1,5 mm logo depois da fileira de pinos.
- **VIN_USB, VBUS e SRC2** com ≥ 1,5 mm em F.Cu; a área de B.Cu do pino 8 pode voltar a ser trilha de sinal.
- **Vias em grupo nos pads de corrente:** ≥ 4 vias SYS no pad 1 do L2, ≥ 2 no do L3 e ≥ 4 no pino SYS do U1. Hoje `potencia.py` só põe vias de costura nos capacitores.

### Altos

| # | Rede | O que está na placa | Proposta |
|---|---|---|---|
| 7 | +5V_HMI (saída do U2 → J6/J7) | Nenhum cobre em F.Cu liga a região dos capacitores C26–C29 ao J6/J7. A corrente vai por **2 vias** de 0,4 mm e ≈ 30 mm de trilha de 1,0 mm em B.Cu até o J7, e de lá ao J6. Ao limite em 3,5 A. Os capacitores de saída ligam ao pino 6 por trilha de ≈ 0,5 mm | área contínua em F.Cu dos capacitores até J6/J7, ou ≥ 4 vias e ≥ 2 mm em B.Cu |
| 8 | VBUS (Q2/Q4 → U1 pinos 2/3) | gargalos de 0,40 mm (Q2) e 0,64 mm (Q4), para 3,3 A | ≥ 1,5 mm até a fileira de pinos |
| 9 | SRC2 (fontes de Q3/Q4) | 0,40 mm para 3 A | ≥ 1,5 mm (os dois FETs lado a lado, fonte com fonte) |
| 10 | BAT (U1 pinos 22/23) | o C18 (10 µF, o capacitor da bateria) fica a 5,6 mm dos pinos. O datasheet pede o capacitor colado no BAT | trazer o C18 para junto dos pinos 22/23 |
| 11 | Espessura do cobre | sem stackup no arquivo; o fabricante usa o padrão dele | definir no pedido: 1 oz nas faces e 1 oz nas internas (o plano SYS da In2 leva até 5 A), ou 2 oz nas faces para folga nas trilhas de potência |

### Médios e baixos

- **VIN_DC** (F1 → Q1): 1,0 mm para 3,3 A, o que esquenta ≈ 20 °C. Alargar, se couber.
- **VCC dos TPS61089** (U2/U3 pino 2): o capacitor fica a 4,4 mm. O VCC é a saída do LDO interno; aproximar o capacitor.
- **+5V_AUX:** 0,56 mm para 1,5 A. Aceitável.
- **TLV75733** (U4): os capacitores de entrada e saída ficam a 4,8–6,4 mm. Aceitável para um LDO; aproximar, se der.
- **O que está bom:** o BAT e o BAT_PACK até F2 e J3 têm ≥ 3,4 mm; os nós SW_H e SW_A dos boosts têm 2,5 mm e laço curto; os planos GND (In1) e SYS (In2) são inteiros; o RTC tem a área proibida sob o U5 e sob a pilha.

### Correções feitas na placa 01 (2026-12-09)

PCB gerada de novo (`gerar_pcb.py 01`, com 20 passadas do Freerouting) e arquivos de fabricação refeitos (`fabricar.py 01`). DRC: 0 erros, nada sem conexão, paridade 0; sobram 4 avisos de serigrafia na borda (J2/J3), de propósito.

**Como:** o cobre de potência agora é desenhado **antes** do Freerouting, em `ferramentas/cobre_fixo_01.py` (chamado por `placa_01.py`). São 20 zonas de cobre (prioridade 20, ligação sólida aos pads) e vias e trilhas travadas. Cada zona é um conjunto de retângulos, menos o cobre das outras redes inflado de 0,2 mm e os corredores de fuga dos sinais. O Freerouting recebe as zonas como planos fixos, mas **não** trata um plano de outra rede numa face como obstáculo: na primeira tentativa, passou trilhas por dentro delas. Por isso cada zona leva por baixo uma área proibida (sem trilha nem via), 0,3 mm para dentro da borda e sem os pads. O Freerouting descarta a área que contém o centro de um pad. `alargar.py` e `ajustes.py` não mexem em trilha travada. As vias de costura de `potencia.py` ficam fora das zonas fixas de outras redes.

| Item | Mudança | Medido na placa nova |
|---|---|---|
| 1 VIN_USB | zona em F.Cu de J1 ao dreno do Q3, com o D1 girado (pad de VIN_USB encostado). CC1/CC2 saem por via entre os dois pinos de VBUS do USB-C. O pino 8 do U1 (sensor) liga por trilha fina travada em B.Cu | **1,28 mm** no ponto mais estreito (era 0,23 mm), só em F.Cu |
| 2 SW2 | L1 2 mm mais alto (y = 15) e 1 mm à direita; zona do pino 26 ao pad 2 do L1 e ao C2 | **4,3–4,8 mm**; só o toco do pino tem 0,3 mm (era 0,24 mm e uma via) |
| 3 SW1 | zona do pino 28 ao pad 1 do L1 e ao C1, sem troca de camada | canal de **0,9 mm** por ≈ 2 mm entre o C11 e o SW2, depois 2,2 mm (eram duas vias em série) |
| 4 SYS | 2 × 3 vias de 0,5 mm sob o corpo do U1, até o plano In2 e a uma área de SYS em B.Cu que vai até a fileira C17, C12–C16, com uma via entre cada par de capacitores | 6 vias no pino 25 (era 1) |
| 5 PMID | C11 encostado no pino 29, no canto entre o STAT e o canal do SW1; C8–C10 logo à esquerda, numa zona só | C11 a **< 1 mm** do pino (era 4,0 mm); **1,8 mm** até C8–C10 (era 0,23 mm) |
| 6 SYS → L2 | C23/C24 girados (pad de SYS para o L2); zona de SYS dos capacitores ao pad do L2, com 5 vias encostadas no pad e 1 entre os capacitores. O mesmo no L3 | **3,0 mm** de C23 ao L2, 6 vias (era 1 via) |
| 7 +5V_HMI | C30 girado (pad de 5 V sob o pino 6); zona em F.Cu do pino 6 por entre C26–C29 até uma faixa que liga J6 e J7 | **0,72 mm** junto ao C30, 1,4 mm entre os capacitores e ≥ 6 mm até J6/J7, tudo em F.Cu (era 2 vias e 30 mm de trilha em B.Cu) |
| 8 VBUS | drenos de Q2 e Q4 numa coluna de 4,3 mm com C5–C7, e uma faixa até os pinos 2/3 | 1,4–4,3 mm; **0,68 mm** nos últimos ≈ 3 mm antes dos pinos, entre a via do STAT e a trilha do BTST1 |
| 9 SRC1/SRC2 | Q1 e Q3 girados 180°: fontes frente a frente com as de Q2/Q4. Os gates (um em cima, outro embaixo) se ligam por via e trilha travada em B.Cu | **2,6–2,7 mm** (era 0,40 mm) |
| 10 BAT | C18/C19 junto dos pinos 22/23; faixa larga até o F2, girado (pad de BAT para baixo). R8 junto do J3 | C18 a 4,4 mm dos pinos (era 5,6 mm); 1,6 mm junto dos pinos e 3,5 mm na faixa |
| 11 Espessura do cobre | `fabricar.py` grava `pedido.txt` (também dentro do zip): 4 camadas, **1 oz nas faces e nas internas** | — |
| VIN_DC / VIN_DC_J (médio) | zonas de F1 ao Q1 e ao D2 (girado), e de J2 ao F1 | **3,7 mm** e **3,3 mm** (era 1,0 mm) |
| VCC dos TPS61089 (médio) | C21/C32 girados e colados no pino 2, com o GND por via ao plano In1. O FSW sobe direto até o R14/R19 (subidos 0,3 mm) e o FB sai por baixo do capacitor. Ligações travadas em `cobre_fixo_01.py` | **1,4 mm** do pino ao capacitor, centro a centro (era 4,4 mm) |
| Capacitores do TLV75733 (médio) | C41 (entrada) à esquerda do U4 e C42 (saída) à direita, em pé, alinhados com os pinos 1/2 e 5. GND de cada um por via ao plano | **1,8–1,9 mm** (era 4,8–6,4 mm) |

Os nós SW_H/SW_A dos boosts também ganharam zona fixa (1,1 mm no ponto mais estreito, 6 mm de caminho).

**O que ainda limita:** o VBUS (0,68 mm por 3 mm) e o canal do SW1 (0,9 mm por 2 mm) ficam entre os pinos do U1 e os sinais que saem deles (STAT, BTST1, REGN). São curtos e ligados a cobre largo dos dois lados. Os próprios pinos de 0,2 mm do encapsulamento limitam mais que isso. O C18 ficou a 4,4 mm, e não colado nos pinos: o lado direito do U1 tem seis sinais saindo por baixo da faixa de BAT. As imagens 3D (`vitrine.py`) foram refeitas com as placas corrigidas.

## Placa 02: medição rev B

### Alto: distância dos nós de alta tensão ao neutro

Cada fase (J2–J5) e os três nós do meio do divisor (`*_H1..H3`) ficam a **1,46–1,50 mm** do GND_ISO, que é o neutro. Isso vale em F.Cu, e os pads passantes dos fios também ficam a essa distância nos planos internos (GND_ISO na In1, VISO na In2). É a classe HV de `gerar_pcb.py`, com folga de 1,5 mm.

O que a CAT III 300 V pede entre fase e neutro (IEC 60664-1 **[conferir]** no texto da IEC 61010-2-030):
- **No ar:** surto de 4 kV, campo não homogêneo (Tabela F.2): **3,0 mm**.
- **Na superfície:** 277 V de trabalho, grau de poluição 2, FR4 grupo III (Tabela F.4): ≈ **2,8 mm**.

Com 1,5 mm, um surto de categoria III pode abrir arco entre a fase e o neutro dentro da placa. Na CAT III, isso fecha um curto da instalação por dentro do aparelho.

O nó H1 vê ¾ do surto, o H2 ½ e o H3 ¼. Mesmo assim, há lugar de sobra na placa (o lado da rede é quase vazio), então vale usar 3 mm em todos.

**Correção:** classe HV com folga de **3,0 mm** (`CLASSES["02"]` em `gerar_pcb.py`). Ela vale também para os planos internos. Recomendado também: tirar a In1 e a In2 de baixo da fileira dos divisores, com área de regra em `placa_02.py`. Hoje há só ≈ 0,2 mm de pré-impregnado entre os pads de alta tensão e o plano.

### Médios

| # | Item | O que está na placa | Proposta |
|---|---|---|---|
| 1 | Largura da barreira | A menor distância entre o cobre dos dois lados é **6,8 mm**, em todas as camadas: são as bordas das áreas de cobre (`BAR` = 3,4 mm de cada lado). O LEIAME da placa 02 dizia "a placa tem 7,25 mm", mas isso é só entre os pads dos isoladores. Contra os 6,5 mm da tabela mais conservadora sobram 0,3 mm | `BAR` = 3,6 em `placa_02.py` (os pads começam a 3,625 mm do centro): a faixa vai a 7,2 mm sem mudar nada mais. Corrigir o número no LEIAME da placa 02 |
| 2 | Furos de fixação do lado da rede (H1, H3) | A área de GND_ISO chega a ≈ 0,5 mm do furo, e a cabeça do parafuso assenta sobre ela, só com a máscara no meio. O `caixa.scad` já usa parafuso de náilon no furo de fechamento desse lado, mas o outro furo do lado da rede tem inserto de latão e parafuso de aço, que fica no potencial da rede | parafuso de náilon também nesse furo; e anel sem cobre de Ø 10 mm em volta de H1/H3, em todas as camadas |
| 3 | Desacoplamento | DVDD do U1 (pino 26, VISO) a 6,3 mm do C8; pino 14 do U3 (VISO) a 5,8 mm do C7; ADR4525 do lado da corrente (U6) a 6,0 / 5,4 mm dos capacitores (o U2 do lado da tensão está a 3,5–3,9 mm) | aproximar |

### Baixos e o que está bom

- O barramento SPI/I2C diagonal corta a área de GND da B.Cu no lado do sistema. A In1 é um plano de GND inteiro, então não há problema.
- **Bom:** as redes não cruzam a barreira em nenhuma camada, e nenhuma via está na faixa. As ranhuras existem nos 3 trechos fora dos isoladores. Os filtros e os ADCs estão colados, e as entradas de corrente ficam longe do SPI. A área sem plano do isoPower (4 mm em volta dos pinos 11 e 12) e o C46 estão no lugar.

### Correções feitas na placa 02 (2026-12-09)

PCB gerada de novo (`gerar_pcb.py 02`) e Gerbers refeitos (`fabricar.py 02`). DRC: 0 erros, 0 avisos, nada sem conexão, paridade 0.

| Item | Mudança | Medido na placa nova |
|---|---|---|
| Alta tensão × neutro | `placa_02.py`: uma área de regra por fase, "alta tensão L1…PE", sem plano, sem área de cobre e sem via a `HV_FOLGA` = 3 mm dos pads de fase e dos nós H1–H3, nas 4 camadas. `gerar_pcb.py`: classe HV da `02b` com 2,75 mm para as trilhas (o vão interno do MELF é 2,8 mm), e um `.kicad_dru` que faz o DRC exigir 3 mm entre a classe HV e as outras. A única exceção é pad contra pad dentro dos quatro MELF que ligam H3 ao DIV (R4, R11, R18, R25), achados pela netlist: esse vão é do próprio componente. Uma rota futura abaixo de 3 mm reprova no DRC | 3,0 mm de cada fileira até qualquer outra rede, em todas as camadas (era 1,46 mm). Os planos In1/In2 saíram de baixo dos divisores |
| Barreira | `BAR` = 3,6 | 7,2 mm entre os lados, em todas as camadas (era 6,8 mm) |
| Furos do lado da rede | quadrado de 10 mm sem cobre, trilha nem via em volta de H1 e H3, nas 4 camadas | sem cobre sob a cabeça do parafuso |
| Caixa | o segundo parafuso do lado da rede passa a ser de náilon ([caixa](caixa/LEIAME.md)) | — |
| Desacoplamento (médio 3) | `placa_02.py`: C8 logo acima do pino 26 do U1; C7 ao lado dos pinos 14/15 do U3; C31 à esquerda do U6, entre os pinos 2 e 4; C32 à direita, junto do pino 6. Cada um liga direto no pino por trilha curta | do centro do pino ao do capacitor: U1-26 **1,9 mm** (era 6,3), U3-14 **2,2 mm** (era 5,8), U6 **2,2 / 2,5 mm** (era 6,0 / 5,4) |

O desacoplamento foi corrigido numa segunda rodada (DRC também limpo, 0 erros e 0 avisos).

## Placa 03: adaptador dos M8

Nada novo: 0,2 mm basta para sinais de mV, e o GND está preenchido nas duas faces. Continua valendo a pendência do LEIAME: conferir na peça a posição e a numeração dos pinos do footprint do M8 antes de fabricar.

## Placa 04: áudio

Hoje ela está fora da caixa; corrigir só se o áudio voltar.
- O MAX98357A tem os capacitores do PVDD longe: o C2 (100 nF) a 5,5–6,0 mm dos pinos 7/8 e o C1 (10 µF) a 7,8 mm do pino 2. Num classe D, esses capacitores fecham o laço de comutação e precisam ficar colados nos pinos.
- O ICS-43434 tem o C3 a 5,0 mm. Aproximar.

## Ordem sugerida

1. ~~**Placa 02:** 3 mm na alta tensão, `BAR` = 3,6 e furos da rede sem cobre.~~ Feito em 2026-12-09.
2. ~~**Placa 01:** refazer a região do BQ25798 pela EVM, com áreas de cobre fixas, e as vias em grupo (itens 1–10).~~ Feito em 2026-12-09.
3. ~~**Caixa:** parafuso de náilon no segundo furo do lado da rede da placa 02.~~ Feito em 2026-12-09 (LEIAME da caixa).
4. ~~**Pedido de fabricação:** declarar o stackup e a espessura do cobre.~~ `pedido.txt` gerado por `fabricar.py` (placas 01 e 02).
