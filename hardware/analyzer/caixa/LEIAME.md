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
| **Frente**: janela da tela, as 4 paredes, a faixa de cima com os bornes e o pack, as paredes da rede | 194,5 × 158 × 37,6 mm | frente na mesa, sem suporte |
| **Tampa**: entra por dentro das paredes; nervura sobre o fosso da ilha e furos dos M8 | 188,9 × 152,4 × 12,3 mm (placa de 2,5 mm) | face de fora na mesa, sem suporte |

Na caixa fechada, o aparelho mede **194,5 × 158 × 37,6 mm**. As paredes têm 2,5 mm, e os cantos têm raio de 4 mm por fora.

## Pilha, da frente para trás

| z (mm) | O que é |
|---|---|
| 0–2,5 | frente, com a janela da área ativa (157 × 89 mm, chanfro de 1,5 mm por fora) |
| 2,8–8,8 | vidro e LCD da CrowPanel (164,9 × 100 mm); 0,3 mm de folga para uma fita de espuma de 0,5 mm na borda |
| 8,8–10,5 | placa da CrowPanel (176,9 × 104 mm), apoiada em 4 ressaltos da frente, nos furos M3 dela |
| 10,5–25,5 | vão de 15 mm, com espaçadores M-F M3 × 15 |
| 25,5–27,1 | placa principal, com os componentes virados para trás |
| 27,1–35,1 | componentes da placa principal (o mais alto é o J11, com 6,2 mm) e espaçadores M-F M3 × 8 |
| 35,1–37,6 | tampa |

Medidas tiradas dos modelos 3D:

- **CrowPanel:** o [STEP oficial da Elecrow](https://github.com/Elecrow-RD/CrowPanel-Advanced-7inch-ESP32-P4-HMI-AI-Display-1024x600-IPS-Touch-Screen) (pasta `3D file`), conferido com o `.brd`.
  - O vidro tem 1,5 mm e o LCD 3,5 mm.
  - Da frente do vidro até a frente da placa são 6,0 mm.
  - A peça mais alta nas costas da placa tem 8,1 mm: o J2 HY2.0, conector UART0_OUT.
- **Placa principal:** o modelo do KiCad.

**Por que o vão tem 15 mm:**

- O J2 (UART) e o J10 (5 V) da CrowPanel são **verticais** e abrem para trás, na direção da placa principal. O plugue chega a ≈ 10 mm das costas da CrowPanel.
- Os fios precisam de espaço para dobrar e contornar a borda da placa até o J10 e o J11 dela.
- Com 12 mm não daria.

## Disposição (vista de frente)

O aparelho fica **girado 180°** em relação à vista do KiCad:

- a ilha da rede, que no KiCad fica embaixo à esquerda, vai para cima à esquerda, logo abaixo dos bornes;
- a USB-C vai para baixo;
- **a imagem da tela gira por software:** 180° no LVGL ou na PPA do P4 [pendente no firmware].

```text
       L1   L2   L3   N   PE                       I/O
  ┌────○────○────○────○────○───────────────────────○──┐
  │ ░ bornes (rede) ░░░░░░░░░ │  pack 1S2P           │  faixa de 41 mm
  │ ░░░░░░░░░░░░░░░░░░░░░░░░░ │  (2 × 18650 + BMS)   │
  │──parede da rede──────────┘                       │
  │  ┌──────────────────────────────────────────┐    │
  │  │                                          │    │
  │  │      tela 7" (janela de 157 × 89)        │    │  ← plugues do J11,
  │  │                                          │    │    J13 e J15 (12 mm)
  │  └──────────────────────────────────────────┘    │
  └──────────────────────────────◻───║║║║────║║║║────┘
                               USB-C  ventilação
                  (M8 IA IB IC IN saem pela tampa, em cima à direita)
```

### Face de cima

- **5 bornes** Hirschmann SEB 2610 (furo de 12,2 mm), na ordem L1, L2, L3, N e PE, com passo de 20 mm (19 mm fazia as porcas se tocarem).
  - A parede tem 4 mm em volta de cada furo.
  - O borne aceita painel de até 6 mm.
- **Botão liga/desliga de 10 mm** à direita (furo de 10,2 mm), ligado por 2 fios ao J13 (QON) [conferir o botão]. Um botão de 12 mm não cabe ao lado do pack.

### Faixa de cima, compartimento dos bornes

- Os fios dos bornes descem até os furos J1–J5 da ilha. Na vista de frente eles ficam na borda de cima da placa, em x = 15–47 mm, na ordem PE, L3, L2, L1, N.
- Os fios se cruzam no compartimento, que é todo da rede.

### Faixa de cima, compartimento do pack

- O pack 1S2P (estimado em 70 × 37 × 18,5 mm [conferir]) fica deitado num berço com 3 trilhos e paredes de 10 mm.
- É preso por duas abraçadeiras, que passam pelos vãos do berço.
- Os fios do pack e do botão descem pela folga da direita até o J14 e o J13.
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
- **5 parafusos M3 escareados.**

### Folgas laterais

- **Esquerda: 0,6 mm.** Os ressaltos dos furos M3 da esquerda encostam na parede.
- **Direita: 12 mm.** É onde ficam os plugues de 90° do J11 (5 V da tela), do J13 (botão) e do J15 (NTC), que passam da borda da placa.
  - Por isso a borda da tela fica mais larga à direita (≈ 23 mm) que à esquerda (≈ 11 mm).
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
- **Coluna da faixa.** No compartimento do pack há uma 5ª coluna, com inserto M3 de latão (4,2 × 6 mm) e o 5º parafuso.
- **Borda de cima da tampa.** A tampa tem 1 mm de espessura numa faixa de 1,5 mm ao longo da borda de cima, e essa faixa entra por baixo de uma borda de 1,2 mm da parede de cima. Na montagem, encaixe primeiro essa borda e depois abaixe a tampa. Assim o canto da rede não precisa de parafuso.
- **Porcas dos M8.** As 4 porcas também prendem a tampa.

**Furo da ilha** (em cima à esquerda, na vista de frente):

- o espaçador de 15 mm, o de 8 mm e o parafuso são **de náilon**, como pede a [REV_F](../placa_principal/REV_F.md);
- assim, nenhuma peça de metal liga a ilha à face de fora.

**Lista de compra (além das placas, dos bornes e dos M8):**

- 3 espaçadores M-F M3 × 15 de latão e 1 de náilon;
- 3 espaçadores M-F M3 × 8 de latão e 1 de náilon;
- 4 parafusos M3 × 6 escareados de aço e 1 de náilon;
- 1 inserto M3 × 6;
- chapa V-0 de 1,5 mm (PC V-0 ou FR4 sem cobre);
- 1 botão de 10 mm;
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
- **placa principal:** 286 volumes, exportados do KiCad.

O STEP da Elecrow não vai para o repositório; o `volumes.py` diz onde baixá-lo. Ele precisa do `cadquery-ocp`, só para ler os STEP. Rode-o de novo sempre que a placa mudar.

O `peca="conferencia"` cruza a frente e a tampa com esses volumes. Também cruza:

- os plugues dos conectores;
- o pack;
- os M8;
- os bornes;
- o botão;
- a própria placa.

**Resultado (2026-12-12): vazio, sem interferência** (4 min 40 s). Prova de controle: com a folga da direita em 5 mm, o plugue do J11 bate na parede e a conferência acusa.

Os contatos de projeto ficam fora da conta, porque os volumes são encolhidos 0,05 mm:

- a placa da CrowPanel nos ressaltos;
- as flanges dos M8 e os espaçadores na tampa;
- as porcas nas paredes.

## O que a caixa pede da montagem e da placa

- **J14 (pack) sem o header.** O B2P-VH vertical tem 9,4 mm (16,5 mm com o plugue) e não cabe sob a tampa, que fica a 8 mm da placa.
  - No protótipo, os fios do pack vão **soldados direto nos furos do J14**.
  - Na próxima revisão da placa, trocar por um VH horizontal (B2PS-VH), com o plugue na folga da direita.
- **Pinos dos M8.** O corpo fica 3,5 mm acima da placa, então os pinos passam ≈ 7 mm por baixo dela. Corte-os a 2 mm depois de soldar: embaixo estão as costas da CrowPanel.
- **microSD da CrowPanel.** Coloque o cartão antes de montar. A abertura dele dá para a parede da rede e fica sem acesso com a caixa montada.
- **USB-C da CrowPanel (gravação do P4).** Só se alcança com a tampa aberta, pela folga da direita. Em uso, o P4 se atualiza pelo C6.
- **Conectores de alto-falante da CrowPanel.** O J4 fica atrás da parede da rede. O J6 dá para o compartimento do pack, mas não sobra lugar para alto-falante. A voz pede outro estudo.
- **Câmera opcional da CrowPanel:** fica de fora.

## Faixa de teste

Antes da caixa (cerca de 8 h de impressão), imprima o `stl/teste.stl`, com os mesmos ajustes de fatiamento. Ele tem:

- um pedaço de parede com os furos do borne e do botão, já com o reforço;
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
- **Plugues de 90°.** O comprimento real dos plugues do J11, J13, J15 e J10. A folga da direita (12 mm) e a de baixo (8 mm) dependem disso.
- **Pé e apoio.** Os M8 saem por trás, então o aparelho não deita de costas com os cabos ligados. Falta um pé de apoio dobrável ou uma alça.
- **Imagem girada.** Girar a imagem em 180° no firmware da HMI.
