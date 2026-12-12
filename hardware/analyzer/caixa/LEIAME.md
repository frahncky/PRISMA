# Caixa do PRISMA ANALYZER (CrowPanel P4 + placa principal)

**Pedido do usuário (2026-12-12):** refazer a caixa para a CrowPanel Advance 7" ESP32-P4, com a [placa principal](../placa_principal/LEIAME.md) (rev F) presa atrás dela. Continuam valendo as regras de antes:

- caixa inteira impressa numa Bambu Lab P2S (mesa de 256 × 256 mm);
- PLA só no protótipo de bancada;
- tela de 7";
- caixa o menor possível.

O modelo paramétrico é o [caixa.scad](caixa.scad) (OpenSCAD 2021.01). As peças para fatiar ficam em [stl/](stl/) e as vistas em [img/](img/).

```sh
openscad -D 'peca="frente"' -o stl/frente.stl caixa.scad
openscad -D 'peca="tampa"'  -o stl/tampa.stl  caixa.scad
openscad -D 'peca="teste"'  -o stl/teste.stl  caixa.scad
openscad caixa.scad                                   # montagem com as placas, só para ver
openscad -D 'peca="conferencia"' -o x.stl caixa.scad  # interferências: tem de sair vazio
```

| De frente | Por trás, sem a tampa | Por trás, fechada |
|---|---|---|
| ![frente](img/frente.png) | ![trás, aberta](img/tras_aberta.png) | ![trás, fechada](img/tras_fechada.png) |
| **Frente por dentro** | **Tampa por dentro** | |
| ![frente por dentro](img/frente_dentro.png) | ![tampa por dentro](img/tampa_dentro.png) | |

## Medidas

| Peça | Medidas | Como imprimir |
|---|---|---|
| **Frente**: janela da tela, as 4 paredes, a faixa de cima com os bornes e o pack, as paredes da rede | 184 × 158 × 37,6 mm | frente na mesa, sem suporte |
| **Tampa**: entra por dentro das paredes; nervura sobre o fosso da ilha e furos dos M8 | 178,4 × 152,4 × 12,3 mm (placa de 2,5 mm) | face de fora na mesa, sem suporte |

Na caixa fechada, o aparelho mede **184 × 158 × 37,6 mm**. As paredes têm 2,5 mm, e os cantos têm raio de 4 mm por fora.

## Pilha, da frente para trás

| z (mm) | O que é |
|---|---|
| 0–2,5 | frente, com a janela da área ativa (157 × 89 mm, chanfro de 1,5 mm por fora) |
| 2,8–8,8 | vidro e LCD da CrowPanel (164,9 × 100 mm); 0,3 mm de folga para uma fita de espuma de 0,5 mm na borda |
| 8,8–10,5 | placa da CrowPanel (176,9 × 104 mm), apoiada em 4 ressaltos da frente, nos furos M3 dela |
| 10,5–25,5 | vão de 15 mm, com espaçadores M-F M3 × 15 |
| 25,5–27,1 | placa principal, com os componentes virados para trás |
| 27,1–35,1 | componentes da placa principal (os mais altos são o J11 e o J14, XH de 90° com 6,2 mm) e espaçadores M-F M3 × 8 |
| 35,1–37,6 | tampa |

Medidas tiradas dos modelos 3D:

- **CrowPanel:** o [STEP oficial da Elecrow](https://github.com/Elecrow-RD/CrowPanel-Advanced-7inch-ESP32-P4-HMI-AI-Display-1024x600-IPS-Touch-Screen) (pasta `3D file`), conferido com o `.brd`.
  - O vidro tem 1,5 mm e o LCD 3,5 mm.
  - Da frente do vidro até a frente da placa são 6,0 mm.
  - A peça mais alta nas costas da placa tem 8,1 mm: o J2 HY2.0, conector UART0_OUT.
- **Placa principal:** o modelo do KiCad.

**Por que o vão tem 15 mm:**

- O J2 (UART) e o J10 (5 V) da CrowPanel são **verticais** e abrem para trás, na direção da placa principal. O plugue chega a ≈ 10 mm das costas da CrowPanel.
- Os fios precisam de espaço para dobrar e chegar ao J10 e ao J11 da placa principal (ver "Caminho dos fios").
- Com 12 mm não daria.

## Disposição (vista de frente)

O aparelho fica **girado 180°** em relação à vista do KiCad:

- a ilha da rede, que no KiCad fica embaixo à esquerda, vai para cima à esquerda, logo abaixo dos bornes;
- a USB-C vai para baixo;
- **a imagem da tela gira por software:** 180° no LVGL, com o toque junto (opção `PRISMA HMI → Tela girada 180 graus` do [firmware da HMI](../../../firmware/hmi_esp32p4/README.md), ligada por padrão) [conferir na placa].

```text
       L1   L2   L3   N   PE
  ┌────○────○────○────○────○──────────────────────┐
  │ ░ bornes (rede) ░░░░░░░░░ │  pack 1S2P         │  faixa de 41 mm
  │ ░░░░░░░░░░░░░░░░░░░░░░░░░ │  (2 × 18650 + BMS) │
  │──parede da rede──────────┘                     │
  │ ┌──────────────────────────────────────────┐   │
  │ │                                          │ I/O  ← botão na face direita
  │ │      tela 7" (janela de 157 × 89)        │   │
  │ │                                          │   │
  │ └──────────────────────────────────────────┘   │
  └─────────────────────────────◻───║║║║────║║║║───┘
                              USB-C  ventilação
                  (M8 IA IB IC IN saem pela tampa, em cima à direita)
```

### Face de cima

- **5 bornes** Hirschmann SEB 2610 (furo de 12,2 mm), na ordem L1, L2, L3, N e PE, com passo de 20 mm (19 mm fazia as porcas se tocarem).
  - A parede tem 4 mm em volta de cada furo.
  - O borne aceita painel de até 6 mm.

### Face direita

- **Botão liga/desliga de 8 mm** (furo de 8,2 mm), ligado por 2 fios ao J13 (QON) [conferir o botão]. A frente tem "I/O" gravado na mesma altura.
  - Fica no vão entre as placas (z = 18 mm), entre as duas USB-C da CrowPanel (y = 46–58 mm). O envelope da porca (Ø 13 mm) cabe nos 15 mm do vão, com 1 mm de cada lado.
  - Com a caixa estreita não sobra lugar na faixa ao lado do pack, nem para um botão de 10 mm no vão (a porca de 13 mm entre faces passa de 15 mm nos cantos).

### Faixa de cima, compartimento dos bornes

- Os fios dos bornes descem até os furos J1–J5 da ilha. Na vista de frente eles ficam na borda de cima da placa, em x = 15–47 mm, na ordem PE, L3, L2, L1, N.
- Os fios se cruzam no compartimento, que é todo da rede.

### Faixa de cima, compartimento do pack

- O pack 1S2P (estimado em 70 × 37 × 18,5 mm [conferir]) fica deitado num berço com 3 trilhos e paredes de 10 mm.
- É preso por duas abraçadeiras, que passam pelos vãos do berço.
- Os fios do pack (J14) e do NTC (J15) passam da faixa para as costas da placa principal pela borda de cima dela, entre a placa e o berço do pack.
- A tampa tem ventilação no alto deste compartimento.

### Parede de baixo

- **Abertura de 13 × 8 mm para o plugue USB-C** do J12 [conferir com o cabo].
  - A borda da placa fica 8 mm para dentro da parede, por causa do plugue do J10.
  - Por isso a capa do plugue entra ≈ 4,5 mm na caixa.
  - Cabos com capa maior que 13 × 8 mm não entram.
- **Ventilação de entrada**, só do lado da baixa tensão.

### Tampa

- **Os 4 M8 (J6–J9)** saem por furos redondos de 12,4 mm.
  - O furo é redondo porque o conector já é soldado na placa, que o segura.
  - A porca chata M12 × 1 fica por fora.
  - A tampa tem 2,5 mm; o máximo do conector é 4,0 mm.
- **4 parafusos M3 escareados**, nos furos das placas.

### Folgas laterais

- **Esquerda: 0,6 mm.** Os ressaltos dos furos M3 da esquerda encostam na parede.
- **Direita: 1,5 mm.** A USB-C da CrowPanel passa 1 mm da borda da placa. Os conectores de 90° da borda direita da placa principal (J11, J13, J14, J15) abrem para dentro, e os plugues ficam sobre a placa.
  - Assim, a borda da frente até a janela fica quase igual dos dois lados: ≈ 11,5 mm à esquerda e ≈ 12,5 mm à direita.
- **Embaixo: 8 mm.** O plugue do J10 dá a volta na borda até o J2 da CrowPanel.

## Fixação

Em cada um dos 4 furos M3 das placas, a pilha é:

1. ressalto da frente (furo-piloto de 2,6 mm);
2. espaçador **M-F M3 × 15**, com a rosca macho atravessando a placa da CrowPanel e entrando no ressalto;
3. placa principal;
4. espaçador **M-F M3 × 8**, com a rosca macho atravessando a placa principal e entrando no primeiro espaçador;
5. tampa, com parafuso **M3 × 6 escareado**.

Detalhes da fixação:

- **Ressaltos da frente.** Cada um tem um chato do lado do vidro, porque o furo fica a só 3 mm da borda do vidro. Por isso não há inserto ali: a rosca macho do espaçador forma rosca no PLA.
- **Sem coluna na faixa.** Com a caixa estreita, o pack ocupa toda a largura do compartimento. A faixa da tampa fica presa pela borda de cima (abaixo), pelos parafusos dos furos de cima da placa, a 3 mm da faixa, e pela parede da rede, que vai até a tampa.
- **Borda de cima da tampa.** A tampa tem 1 mm de espessura numa faixa de 1,5 mm ao longo da borda de cima, e essa faixa entra por baixo de uma borda de 1,2 mm da parede de cima. Na montagem, encaixe primeiro essa borda e depois abaixe a tampa. Assim o canto da rede não precisa de parafuso.
- **Porcas dos M8.** As 4 porcas também prendem a tampa.

**Furo da ilha** (em cima à esquerda, na vista de frente):

- o espaçador de 15 mm, o de 8 mm e o parafuso são **de náilon**, como pede a [REV_F](../placa_principal/REV_F.md);
- assim, nenhuma peça de metal liga a ilha à face de fora.

**Lista de compra (além das placas, dos bornes e dos M8):**

- 3 espaçadores M-F M3 × 15 de latão e 1 de náilon;
- 3 espaçadores M-F M3 × 8 de latão e 1 de náilon;
- 3 parafusos M3 × 6 escareados de aço e 1 de náilon;
- chapa V-0 de 1,5 mm (PC V-0 ou FR4 sem cobre);
- 1 botão de 8 mm (porca de até 13 mm nos cantos);
- fita de espuma de 0,5 mm;
- 2 abraçadeiras;
- folha de poliimida.

## Separação da rede (CAT III 300 V)

Para isolação reforçada valem **6,5 mm no ar** (o valor mais conservador das fontes, ver o [LEIAME da placa](../placa_principal/LEIAME.md)). A caixa fecha a parte da rede em três lugares:

1. **Faixa de cima.** Uma parede da frente até a tampa separa o compartimento dos bornes do compartimento do pack (x = 101–103 mm). Outra separa os bornes da borda de cima da CrowPanel (y = −3,5 a −1,5 mm, até 0,5 mm abaixo da placa principal).
   - Na junta com a tampa, a parede entra numa canaleta dupla da tampa, com 3 mm de altura.
   - Assim, o caminho pela superfície da junta passa de 6,5 mm.
2. **Fosso da ilha.** A tampa tem uma nervura de 2 mm em L sobre o fosso de 7,2 mm, na linha de centro dele, a 0,5 mm da placa.
   - Sobre os isoladores, que atravessam o fosso, a nervura tem um rebaixo, calculado automaticamente a partir dos volumes da placa.
   - A nervura continua até a parede da faixa.
3. **Entre a ilha e a CrowPanel.** Há 15 mm de ar e a folha de poliimida (REV_F).
4. **Chapa V-0 sobre a ilha** (só no protótipo em PLA). É uma chapa de 1,5 mm, de PC V-0 ou FR4 sem cobre, com cerca de 80 × 54 mm.
   - Fica colada na tampa, entre a nervura e as paredes, com recorte no espaçador de náilon.
   - A `peca="conferencia_v0"` confirma que ela não encosta em nenhuma peça da placa.

A ventilação fica só do lado da baixa tensão. Nenhum metal acessível por fora fica ligado à rede: os parafusos de aço vão em espaçadores do lado do sistema, e o da ilha é de náilon.

## Conferência de interferências

O [volumes.py](volumes.py) gera o [volumes.scad](volumes.scad), com as caixas envolventes das peças das duas placas:

- **CrowPanel:** 55 volumes, tirados do STEP da Elecrow;
- **placa principal:** 287 volumes, exportados do KiCad.

O STEP da Elecrow não vai para o repositório; o `volumes.py` diz onde baixá-lo. Ele precisa do `cadquery-ocp`, só para ler os STEP. Rode-o de novo sempre que a placa mudar.

O `peca="conferencia"` cruza a frente e a tampa com esses volumes. Também cruza:

- os plugues dos conectores;
- o pack;
- os M8;
- os bornes;
- o botão, na face direita;
- a própria placa.

**Resultado (2026-12-12, caixa estreita): vazio, sem interferência** (4 min 15 s); a `conferencia_v0` também. Prova de controle: com a folga da direita em 0,5 mm, a USB-C da CrowPanel bate na parede e a conferência acusa.

Os contatos de projeto ficam fora da conta, porque os volumes são encolhidos 0,05 mm:

- a placa da CrowPanel nos ressaltos;
- as flanges dos M8 e os espaçadores na tampa;
- as porcas nas paredes.

## O que a caixa pede da montagem e da placa

- **Caminho dos fios.** Os plugues do J11, J13, J14 e J15 entram pela esquerda (vista de frente), sobre a placa principal, e os fios dobram para cima, sobre as peças baixas. Na placa há uma faixa de 10 mm sem peças na frente de cada conector.
  - J11 → J10 da CrowPanel: pelas costas da placa até a borda de cima, desce entre a placa e o berço do pack e volta pelo vão até o J10 (≈ 15 mm abaixo da borda).
  - J13 → botão: o mesmo caminho pela borda de cima e, no vão, até o botão da face direita.
  - J14 e J15 → pack: pela borda de cima, direto para a faixa.
- **J14 (pack) XH de 90° com 4 vias**, 2 contatos por polo. O VH de 90° tem 8,7 mm de altura e não cabe sob a tampa, que fica a 8 mm da placa.
- **Pinos dos M8.** O corpo fica 3,5 mm acima da placa, então os pinos passam ≈ 7 mm por baixo dela. Corte-os a 2 mm depois de soldar: embaixo estão as costas da CrowPanel.
- **microSD da CrowPanel.** Coloque o cartão antes de montar. A abertura dele dá para a parede da rede e fica sem acesso com a caixa montada.
- **USB-C da CrowPanel (gravação do P4).** Fica 0,5 mm da parede direita: só se alcança desmontando a pilha. Grave o P4 antes de montar; em uso, ele se atualiza pelo C6.
- **Conectores de alto-falante da CrowPanel.** O J4 fica atrás da parede da rede. O J6 dá para o compartimento do pack, mas não sobra lugar para alto-falante. A voz pede outro estudo.
- **Câmera opcional da CrowPanel:** fica de fora.

## Faixa de teste

Antes da caixa (cerca de 8 h de impressão), imprima o `stl/teste.stl`, com os mesmos ajustes de fatiamento. Ele tem:

- um pedaço de parede com o furo do borne, já com o reforço, e o do botão;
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
2. Para uso em campo, imprima as mesmas peças em material V-0 (ASA ou PC-ABS V-0, PETG FR) e confira se a P2S imprime o material escolhido.
3. Marque "CAT III 300 V" junto dos bornes. A frente já vem gravada com isso.

## Pendências [conferir]

- **Janela.** A posição da área ativa no vidro (aqui suposta no centro) e a espessura real da pilha vidro + LCD (6,0 mm no STEP). Meça a CrowPanel comprada.
- **Pack.** Medidas do pack com o BMS e a saída dos fios.
- **Bornes SEB 2610.** Comprimento do corpo por dentro e medida da porca. O modelo usa Ø 19,5 mm × 4 mm e corpo de 34 mm.
- **Porcas dos M8.** Medida da porca M12 × 1: com passo de 16 mm, porcas de mais de 16 mm entre faces se tocam. Se for o caso, gire as porcas para que fiquem de face uma para a outra.
- **Plugues de 90°.** O comprimento real dos plugues do J11, J13, J14, J15 e J10 e a dobra dos fios sob a tampa (8 mm). A folga de baixo (8 mm) depende do J10.
- **Botão de 8 mm.** Medida da porca e comprimento do corpo (o modelo usa Ø 13 mm de envelope e 20 mm).
- **Pé e apoio.** Os M8 saem por trás, então o aparelho não deita de costas com os cabos ligados. Falta um pé de apoio dobrável ou uma alça.
- **Imagem girada.** Conferir na CrowPanel a imagem e o toque girados em 180° pelo firmware da HMI.
