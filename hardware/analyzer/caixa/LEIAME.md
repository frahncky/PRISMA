# Caixa do PRISMA ANALYZER (CrowPanel P4 + placa principal)

**Pedido do usuário (2026-12-12):** refazer a caixa para a CrowPanel Advance 7" ESP32-P4, com a [placa principal](../placa_principal/LEIAME.md) (rev F) presa atrás dela. Continuam valendo as regras de antes:

- caixa inteira impressa numa Bambu Lab P2S (mesa de 256 × 256 mm);
- PLA só no protótipo de bancada;
- tela de 7";
- caixa o menor possível.

**Bordas rentes à tela (pedido do usuário, 2026-12-12):** todas as bordas da frente ficam próximas da tela. Por isso, a faixa de 41 mm que havia em cima, com os bornes e o pack, saiu. Os bornes e o pack foram para o vão entre a CrowPanel e a placa principal, num **berço** impresso à parte. A janela agora mostra o vidro inteiro.

O preço é a profundidade: o vão entre as placas passou de 15 para 32 mm, e a caixa, de 37,6 para 54,6 mm. O volume ficou quase igual (1,16 L contra 1,09 L).

Uma placa separada para os M8 (o usuário aceita, "se for necessário, e somente se for") **não foi necessária**: a tampa continua a 8 mm da placa principal, e os M8 soldados nela saem pela tampa como antes.

O modelo paramétrico é o [caixa.scad](caixa.scad) (OpenSCAD 2021.01). As peças para fatiar ficam em [stl/](stl/) e as vistas em [img/](img/).

```sh
openscad -D 'peca="frente"' -o stl/frente.stl caixa.scad
openscad -D 'peca="berco"'  -o stl/berco.stl  caixa.scad
openscad -D 'peca="tampa"'  -o stl/tampa.stl  caixa.scad
openscad -D 'peca="teste"'  -o stl/teste.stl  caixa.scad
openscad caixa.scad                                         # montagem com as placas, só para ver
openscad -D 'peca="conferencia"' -o x.stl caixa.scad        # interferências com as placas: tem de sair vazio
openscad -D 'peca="conferencia_pecas"' -o x.stl caixa.scad  # berço contra a frente e a tampa: tem de sair vazio
```

| De frente | Por trás, sem a tampa | Por trás, fechada |
|---|---|---|
| ![frente](img/frente.png) | ![trás, aberta](img/tras_aberta.png) | ![trás, fechada](img/tras_fechada.png) |
| **Frente por dentro** | **Berço (lado da placa principal)** | **Tampa por dentro** |
| ![frente por dentro](img/frente_dentro.png) | ![berço](img/berco.png) | ![tampa por dentro](img/tampa_dentro.png) |

## Medidas

| Peça | Medidas | Como imprimir |
|---|---|---|
| **Frente**: janela do vidro, as 4 paredes, os furos dos bornes, do botão e do USB-C | 184 × 115,6 × 54,6 mm | frente na mesa, sem suporte |
| **Berço**: compartimento da rede (bornes) e berço do pack, entre as placas | 178,4 × 73,8 × 25,5 mm | piso na mesa, sem suporte (o tampo da faixa é uma ponte de 38 mm) |
| **Tampa**: entra por dentro das paredes; nervura sobre o fosso da ilha e furos dos M8 | 178,4 × 110 × 12,3 mm (placa de 2,5 mm) | face de fora na mesa, sem suporte |

Na caixa fechada, o aparelho mede **184 × 115,6 × 54,6 mm**. As paredes têm 2,5 mm, e os cantos têm raio de 4 mm por fora.

**Bordas da frente**, da beira da caixa até a borda do vidro (a janela é o vidro menos uma aba de 1,5 mm):

| Lado | Até o vidro | Até a janela | O que limita |
|---|---|---|---|
| Em cima | 5,1 mm | 6,6 mm | parede de 2,5 mm e folga de 0,6 mm |
| Esquerda | 9,1 mm | 10,6 mm | placa da CrowPanel, 6 mm além do vidro |
| Direita | 10,0 mm | 11,5 mm | placa da CrowPanel e a USB-C dela |
| Embaixo | 10,5 mm | 12,0 mm | plugue do J10 da placa principal (folga de 6 mm) |

A CrowPanel é 6 mm mais larga que o vidro de cada lado, e ela fica dentro da caixa: menos que isso nas laterais não dá.

## Pilha, da frente para trás

| z (mm) | O que é |
|---|---|
| 0–2,5 | frente, com a janela do vidro (161,9 × 97 mm, chanfro de 1,5 mm por fora) |
| 2,8–8,8 | vidro e LCD da CrowPanel (164,9 × 100 mm); 0,3 mm de folga para uma fita de espuma de 0,5 mm na borda |
| 8,8–10,5 | placa da CrowPanel (176,9 × 104 mm), apoiada em 4 ressaltos da frente, nos furos M3 dela |
| 10,5–42,5 | vão de 32 mm |
| 16,5–42 | berço: piso de 16,5 a 18, bornes em z = 29,25, pack de 20 a 38,5, tampo da faixa de 40,5 a 42 |
| 42,5–44,1 | placa principal, com os componentes virados para trás |
| 44,1–52,1 | componentes da placa principal (os mais altos são o J11 e o J14, XH de 90° com 6,2 mm) e espaçadores M-F M3 × 8 |
| 52,1–54,6 | tampa |

Medidas tiradas dos modelos 3D:

- **CrowPanel:** o [STEP oficial da Elecrow](https://github.com/Elecrow-RD/CrowPanel-Advanced-7inch-ESP32-P4-HMI-AI-Display-1024x600-IPS-Touch-Screen) (pasta `3D file`), conferido com o `.brd`.
  - O vidro tem 1,5 mm e o LCD 3,5 mm.
  - Da frente do vidro até a frente da placa são 6,0 mm.
  - A peça mais alta nas costas da placa tem 8,1 mm: o J2 HY2.0, conector UART0_OUT. Sob o berço, a mais alta tem 5,5 mm.
- **Placa principal:** o modelo do KiCad.

**Por que o vão tem 32 mm:** o berço precisa de 6 mm sobre as costas da CrowPanel, 1,5 mm de piso, 1,5 mm de tampo e 0,5 mm até a placa principal. No meio ficam os bornes, e a junta da parede do berço com a parede da frente precisa de 6,5 mm além da borda do furo de 12,2 mm, para baixo (até o piso) e para cima (até o tampo): 2 × (6,1 + 6,5) = 25,2 mm. O pack, de 18,5 mm, cabe nessa mesma altura.

## Disposição (vista de frente)

O aparelho fica **girado 180°** em relação à vista do KiCad:

- a ilha da rede, que no KiCad fica embaixo à esquerda, vai para cima à esquerda, logo abaixo dos bornes;
- a USB-C vai para baixo;
- **a imagem da tela gira por software:** 180° no LVGL, com o toque junto (opção `PRISMA HMI → Tela girada 180 graus` do [firmware da HMI](../../../firmware/hmi_esp32p4/README.md), ligada por padrão) [conferir na placa].

```text
         L1   L2   L3   N    PE         ║║║║║║║  ventilação (saída)
  ┌──────○────○────○────○────○──────────────────────────┐
  │ ┌──────────────────────────────────────────────────┐ │
  │ │   atrás da tela, no vão entre as placas:          │ │
  │ │   ░ berço: rede ░░░░░░░░░░ │ pack │               │ │
  │ │   ░ (ilha + faixa N/PE) ░░ │ 1S2P │               │ I/O  ← botão na face direita
  │ │   ░░░░░░░░░░░░░░░░░░░░░░░░ └──────┘               │ │
  │ │            vidro 164,9 × 100                      │ │
  │ └──────────────────────────────────────────────────┘ │
  │                  PRISMA ANALYZER                     │
  └──────────────────────────────◻───║║║║────║║║║────────┘
                               USB-C  ventilação (entrada)
                  (M8 IA IB IC IN saem pela tampa, em cima à direita)
```

### Face de cima

- **5 bornes** Hirschmann SEB 2610 (furo de 12,2 mm), na ordem L1, L2, L3, N e PE, em x = 17, 37, 57, 77 e 97 mm, com passo de 20 mm (19 mm fazia as porcas se tocarem). O L1 fica a 7 mm do espaçador do furo da ilha.
  - O borne atravessa a parede da frente (2,5 mm) e a parede do berço (2 mm): 4,5 mm de painel, e o borne aceita até 6 mm. A porca aperta uma contra a outra e é ela que segura o berço.
  - Ficam a z = 29,25 mm, no meio do vão entre as placas.
- **Gravações:** L1…PE na frente de cada borne e "CAT III 300 V" ao lado, todas legíveis de cima.
- **Ventilação de saída** sobre o pack, só do lado da baixa tensão.

### Face direita

- **Botão liga/desliga de 8 mm** (furo de 8,2 mm), ligado por 2 fios ao J13 (QON) [conferir o botão]. A frente tem "I/O" gravado na mesma altura.
  - Fica no meio do vão entre as placas (z = 26,5 mm), entre as duas USB-C da CrowPanel (y = 46–58 mm).

### Berço (entre as placas)

É uma peça só, presa por dois lados:

- pelas **5 porcas dos bornes**, que apertam a parede dele contra a parede de cima da frente;
- por **2 orelhas** de 6 mm nos furos de cima das placas, entre os espaçadores (ver "Fixação").

**Compartimento da rede** (esquerda), fechado em todos os lados menos o da ilha:

- piso do lado da CrowPanel;
- paredes na linha de centro do fosso da ilha, até 0,5 mm da placa principal, como a nervura da tampa do outro lado da placa;
- os bornes N e PE passam da ilha (x > 82 mm): ficam numa faixa com **tampo** sob a placa principal, que nesse lugar é baixa tensão;
- só fica aberto para a ilha. Os fios dos bornes chegam aos furos J1–J5, que na vista de frente ficam na borda de cima da ilha, em x = 15–47 mm, na ordem PE, L3, L2, L1, N. Eles entram pelo lado da CrowPanel e são soldados por trás.

**Berço do pack** (direita):

- o pack 1S2P (estimado em 37 × 70 × 18,5 mm [conferir]) fica em pé, ao lado da faixa da rede, separado dela pela parede do compartimento;
- apoia em 3 trilhos de 2 mm, entre paredes de 10 mm, e é preso por duas abraçadeiras, que passam pelos vãos das paredes;
- os fios do pack (J14) e do NTC (J15) dão a volta pela borda de baixo da placa principal (ver "Caminho dos fios").

### Parede de baixo

- **Abertura de 13 × 8 mm para o plugue USB-C** do J12 [conferir com o cabo].
  - A borda da placa fica 6 mm para dentro da parede, por causa do plugue do J10.
  - Por isso a capa do plugue entra ≈ 2,5 mm na caixa.
  - Cabos com capa maior que 13 × 8 mm não entram.
- **Ventilação de entrada**, só do lado da baixa tensão.

### Tampa

- **Os 4 M8 (J6–J9)** saem por furos redondos de 12,4 mm.
  - O furo é redondo porque o conector já é soldado na placa, que o segura.
  - A porca chata M12 × 1 fica por fora.
  - A tampa tem 2,5 mm; o máximo do conector é 4,0 mm.
- **4 parafusos M3 escareados**, nos furos das placas.
- É uma placa lisa: sem a faixa de cima, não precisa mais da borda encaixada nem das canaletas.

### Folgas laterais

- **Esquerda e em cima: 0,6 mm.** Os ressaltos dos furos M3 encostam na parede.
- **Direita: 1,5 mm.** A USB-C da CrowPanel passa 1 mm da borda da placa. Os conectores de 90° da borda direita da placa principal (J11, J13, J14, J15) abrem para dentro, e os plugues ficam sobre a placa.
- **Embaixo: 6 mm.** O plugue do J10 vai até 3 mm da borda e dá a volta até o J2 da CrowPanel [conferir a dobra dos fios]. Essa folga também é a passagem dos fios do pack, do botão e da tela.

## Fixação

Em cada um dos 4 furos M3 das placas, a pilha é:

| Furos de cima (com orelha do berço) | Furos de baixo |
|---|---|
| ressalto da frente (furo-piloto de 2,6 mm) | ressalto da frente |
| CrowPanel | CrowPanel |
| espaçador **M-F M3 × 6** | espaçador **M-F M3 × 12** |
| orelha do berço (6 mm) | espaçador **M-F M3 × 20** |
| espaçador **M-F M3 × 20** | |
| placa principal | placa principal |
| espaçador **M-F M3 × 8** | espaçador **M-F M3 × 8** |
| tampa, com parafuso **M3 × 6 escareado** | tampa, com parafuso **M3 × 6 escareado** |

A rosca macho de cada espaçador atravessa a peça de cima (placa ou orelha) e entra no espaçador de baixo. A do primeiro entra no ressalto.

Detalhes da fixação:

- **Ressaltos da frente.** Cada um tem um chato do lado do vidro, porque o furo fica a só 3 mm da borda do vidro. Por isso não há inserto ali: a rosca macho do espaçador forma rosca no PLA.
- **Ordem de montagem.** CrowPanel na frente, espaçadores de 6 e 12 mm, berço (as orelhas nos furos de cima e a parede dele contra a parede de cima), bornes com as porcas, espaçadores de 20 mm, fios dos bornes nos furos J1–J5, placa principal, espaçadores de 8 mm, tampa.
- **Porcas dos M8.** As 4 porcas também prendem a tampa.

**Furo da ilha** (em cima à esquerda, na vista de frente):

- os espaçadores de 6, 20 e 8 mm e o parafuso são **de náilon**, como pede a [REV_F](../placa_principal/REV_F.md);
- assim, nenhuma peça de metal liga a ilha à face de fora.

**Lista de compra (além das placas, dos bornes e dos M8):**

- 1 espaçador M-F M3 × 6 de latão e 1 de náilon;
- 2 espaçadores M-F M3 × 12 de latão;
- 3 espaçadores M-F M3 × 20 de latão e 1 de náilon;
- 3 espaçadores M-F M3 × 8 de latão e 1 de náilon;
- 3 parafusos M3 × 6 escareados de aço e 1 de náilon;
- chapa V-0 de 1,5 mm (PC V-0 ou FR4 sem cobre);
- 1 botão de 8 mm (porca de até 13 mm nos cantos);
- fita de espuma de 0,5 mm;
- 2 abraçadeiras;
- folha de poliimida.

## Separação da rede (CAT III 300 V)

Para isolação reforçada valem **6,5 mm no ar** (o valor mais conservador das fontes, ver o [LEIAME da placa](../placa_principal/LEIAME.md)). A rede fica fechada dos dois lados da placa principal:

1. **Na frente da placa (berço).** O compartimento da rede tem piso do lado da CrowPanel, paredes na linha de centro do fosso, até 0,5 mm da placa, e tampo sobre a faixa dos bornes N e PE, onde a placa acima é baixa tensão.
   - A borda do tampo fica sobre a linha de centro do fosso. Pela face de baixo da placa, o caminho da ilha até o cobre de baixa tensão continua sendo o fosso inteiro, de 7,2 mm.
   - **Junta com a parede da frente.** Os bornes atravessam as duas paredes. Pela junta entre elas, o caminho da borda do furo até o piso e até o tampo tem 6,6 mm.
   - Pela junta, o caminho até o pack, à direita do PE, tem 6,9 mm.
   - Abaixo do piso ainda há 6 mm até as costas da CrowPanel.
2. **Atrás da placa (tampa).** A tampa tem uma nervura de 2 mm em L sobre o fosso de 7,2 mm, na linha de centro dele, a 0,5 mm da placa.
   - Sobre os isoladores, que atravessam o fosso, a nervura tem um rebaixo, calculado automaticamente a partir dos volumes da placa.
3. **Entre a ilha e a CrowPanel.** Há o piso do berço, 6 mm de ar e a folha de poliimida (REV_F).
4. **Chapa V-0 sobre a ilha** (só no protótipo em PLA). É uma chapa de 1,5 mm, de PC V-0 ou FR4 sem cobre, com cerca de 80 × 54 mm.
   - Fica colada na tampa, entre a nervura e as paredes, com recorte no espaçador de náilon.
   - A `peca="conferencia_v0"` confirma que ela não encosta em nenhuma peça da placa.

A ventilação fica só do lado da baixa tensão. Nenhum metal acessível por fora fica ligado à rede: os parafusos de aço vão em espaçadores do lado do sistema, e os do furo da ilha são de náilon.

## Conferência de interferências

O [volumes.py](volumes.py) gera o [volumes.scad](volumes.scad), com as caixas envolventes das peças das duas placas:

- **CrowPanel:** 55 volumes, tirados do STEP da Elecrow;
- **placa principal:** 287 volumes, exportados do KiCad.

O STEP da Elecrow não vai para o repositório; o `volumes.py` diz onde baixá-lo. Ele precisa do `cadquery-ocp`, só para ler os STEP. Rode-o de novo sempre que a placa mudar.

O `peca="conferencia"` cruza a frente, o berço e a tampa com esses volumes. Também cruza:

- os plugues dos conectores;
- o pack;
- os M8;
- os bornes, com as porcas;
- o botão, na face direita;
- os espaçadores;
- a própria placa.

O `peca="conferencia_pecas"` cruza o berço com a frente e com a tampa.

**Resultado (2026-12-12, bordas rentes à tela): vazio, sem interferência** (2 min 19 s); a `conferencia_pecas` e a `conferencia_v0` também. A `conferencia_pecas` achou primeiro as orelhas do berço nos cantos arredondados da caixa, e o berço passou a ser cortado pelo contorno de dentro dela.

Os contatos de projeto ficam fora da conta, porque os volumes são encolhidos 0,05 mm:

- a placa da CrowPanel nos ressaltos;
- as flanges dos M8 e os espaçadores na tampa e nas orelhas;
- as porcas nas paredes.

## O que a caixa pede da montagem e da placa

- **Caminho dos fios.** Os plugues do J11, J13, J14 e J15 entram pela esquerda (vista de frente), sobre a placa principal, e os fios dobram para cima, sobre as peças baixas. Na placa há uma faixa de 10 mm sem peças na frente de cada conector.
  - Sem a faixa de cima, a passagem entre as costas da placa principal e o vão é a **folga de baixo** (6 mm). Em cima e à direita a folga é de 0,6 e 1,5 mm e não passa fio.
  - J11 → J10 da CrowPanel: pelas costas da placa até a borda de baixo, volta pelo vão, à direita do berço do pack, e sobe até o J10 (y ≈ 14–26 mm) [conferir o comprimento].
  - J13 → botão: o mesmo caminho até a face direita.
  - J14 e J15 → pack: pela borda de baixo e pelo vão até a ponta de baixo do pack.
- **J14 (pack) XH de 90° com 4 vias**, 2 contatos por polo. O VH de 90° tem 8,7 mm de altura e não cabe sob a tampa, que fica a 8 mm da placa.
- **Pinos dos M8.** O corpo fica 3,5 mm acima da placa, então os pinos passam ≈ 7 mm por baixo dela. **Corte-os a 2 mm depois de soldar:** embaixo de três deles fica o pack, a 4 mm da placa.
- **microSD da CrowPanel.** Coloque o cartão antes de montar: com a caixa montada, ele fica sem acesso.
- **USB-C da CrowPanel (gravação do P4).** Fica 0,5 mm da parede direita: só se alcança desmontando a pilha. Grave o P4 antes de montar; em uso, ele se atualiza pelo C6.
- **Conectores de alto-falante da CrowPanel.** Ficam sob o berço ou ao lado dele, sem lugar para alto-falante. A voz pede outro estudo.
- **Câmera opcional da CrowPanel:** fica de fora.

## Faixa de teste

Antes da caixa (cerca de 10 h de impressão), imprima o `stl/teste.stl`, com os mesmos ajustes de fatiamento. Ele tem:

- um pedaço de parede com o furo do borne e o do botão;
- o furo do M8;
- um ressalto com o furo-piloto do espaçador;
- a abertura do USB-C.

Se outra medida servir melhor, troque `borne_d`, `botao`, `m8_d`, `piloto` ou `usb` no começo do `caixa.scad` e gere os STL de novo.

**Fatiamento sugerido:**

- camada de 0,2 mm, 4 perímetros e 15 % de giroide;
- brim nos cantos da frente.

## Material e segurança

O PLA comum é HB (UL 94) e amolece por volta de 55–60 °C. A CrowPanel dissipa até 10 W. Por isso:

1. Use a caixa em PLA **só na bancada, sob supervisão**, e nunca ao sol nem dentro de painel fechado.
2. Para uso em campo, imprima as mesmas peças em material V-0 (ASA ou PC-ABS V-0, PETG FR) e confira se a P2S imprime o material escolhido. Isso vale também para o berço, que separa a rede da CrowPanel.
3. Marque "CAT III 300 V" junto dos bornes. A face de cima já vem gravada com isso.

## Pendências [conferir]

- **Janela e borda do vidro.** A janela mostra o vidro inteiro; conferir na CrowPanel comprada se a borda preta do vidro é uniforme em volta da área ativa, e a espessura real da pilha vidro + LCD (6,0 mm no STEP).
- **Pack.** Medidas do pack com o BMS e a saída dos fios.
- **Bornes SEB 2610.** Comprimento do corpo por dentro e medida da porca. O modelo usa Ø 19,5 mm × 4 mm e corpo de 34 mm.
- **Porcas dos M8.** Medida da porca M12 × 1: com passo de 16 mm, porcas de mais de 16 mm entre faces se tocam. Se for o caso, gire as porcas para que fiquem de face uma para a outra.
- **Plugues de 90°.** O comprimento real dos plugues do J11, J13, J14, J15 e J10 e a dobra dos fios sob a tampa (8 mm). A folga de baixo (6 mm) depende do J10 e dos fios que passam por ela.
- **Botão de 8 mm.** Medida da porca e comprimento do corpo (o modelo usa Ø 13 mm de envelope e 20 mm).
- **Ponte do tampo do berço.** 38 mm em y: imprimir a peça e ver se o tampo sai sem cair; se cair, imprimir o berço em pé, sobre a parede dos bornes.
- **Pé e apoio.** Os M8 saem por trás, então o aparelho não deita de costas com os cabos ligados. Falta um pé de apoio dobrável ou uma alça.
- **Imagem girada.** Conferir na CrowPanel a imagem e o toque girados em 180° pelo firmware da HMI.
