# Caixa do PRISMA ANALYZER (CrowPanel P4 + placa principal)

**Pedido do usuário (2026-12-12):** refazer a caixa para a CrowPanel Advance 7" ESP32-P4, com a [placa principal](../placa_principal/LEIAME.md) presa atrás dela. Continuam valendo as regras de antes:

- caixa inteira impressa numa Bambu Lab P2S (mesa de 256 × 256 mm);
- PLA só no protótipo de bancada;
- tela de 7";
- caixa o menor possível.

**Bordas rentes à tela (pedido do usuário, 2026-12-12):** todas as bordas da frente ficam próximas da tela. A faixa de 41 mm que havia em cima, com os bornes e o pack, saiu. O pack foi para o vão entre a CrowPanel e a placa principal, num **berço** impresso à parte, e a janela mostra o vidro inteiro.

**Rev G da placa (2026-12-13, [REV_G](../placa_principal/REV_G.md)):** os bornes de tensão são Cliff FCR7370 soldados na face de baixo da placa principal, na borda da ilha, e a gola deles passa pela parede de cima. Com isso:

- saíram os fios dos bornes e o compartimento da rede do berço, que ficou só com o pack;
- a rede fica toda na placa;
- o vão entre as placas caiu de 32 para **25 mm**, e a caixa, de 54,6 para **47,6 mm** de profundidade (1,01 L, contra 1,16 L na rev F).

Uma placa separada para os M8 (o usuário aceita, "se for necessário, e somente se for") **não foi necessária**: a tampa continua a 8 mm da placa principal, e os M8 soldados nela saem pela tampa.

O modelo paramétrico é o [caixa.scad](caixa.scad) (OpenSCAD 2021.01). As peças para fatiar ficam em [stl/](stl/) e as vistas em [img/](img/).

```sh
openscad -D 'peca="frente"' -o stl/frente.stl caixa.scad
openscad -D 'peca="berco"'  -o stl/berco.stl  caixa.scad
openscad -D 'peca="tampa"'  -o stl/tampa.stl  caixa.scad
openscad -D 'peca="teste"'  -o stl/teste.stl  caixa.scad
openscad caixa.scad                                         # montagem com as placas, só para ver
openscad -D 'peca="conferencia"' -o x.stl caixa.scad        # interferências com as placas: tem de sair vazio
openscad -D 'peca="conferencia_pecas"' -o x.stl caixa.scad  # berço contra a frente e a tampa: tem de sair vazio
openscad -D 'peca="conferencia_v0"' -o x.stl caixa.scad     # chapa V-0 contra as peças da placa: tem de sair vazio
```

As vistas de [img/](img/) saem com `--colorscheme=Tomorrow`:

```sh
openscad -D 'vista="frente"' -D alfa_frente=1 --camera=88.4,-50,-24,0,0,0,560 --projection=o --imgsize=1400,1000 -o img/frente.png caixa.scad
openscad -D 'mostrar_tampa=false' --camera=88,52,24,55,0,20,470 --imgsize=800,575 -o img/tras_aberta.png caixa.scad
openscad -D alfa_tampa=1          --camera=88,52,24,55,0,20,470 --imgsize=800,575 -o img/tras_fechada.png caixa.scad
openscad -D 'peca="frente"'       --camera=88,52,24,55,0,20,470 --imgsize=800,650 -o img/frente_dentro.png caixa.scad
openscad -D 'peca="berco"' --camera=143.8,52.3,17,55,0,20,230 --imgsize=1124,642 -o img/berco.png caixa.scad
openscad -D 'peca="tampa"' --camera=0,0,0,150,0,200,0 --autocenter --viewall --imgsize=1266,872 -o img/tampa_dentro.png caixa.scad
```

| De frente | Por trás, sem a tampa | Por trás, fechada |
|---|---|---|
| ![frente](img/frente.png) | ![trás, aberta](img/tras_aberta.png) | ![trás, fechada](img/tras_fechada.png) |
| **Frente por dentro** | **Berço do pack** | **Tampa por dentro** |
| ![frente por dentro](img/frente_dentro.png) | ![berço](img/berco.png) | ![tampa por dentro](img/tampa_dentro.png) |

## Medidas

| Peça | Medidas | Como imprimir |
|---|---|---|
| **Frente**: janela do vidro, as 4 paredes, os furos dos bornes, do botão e do USB-C | 184 × 115,6 × 47,6 mm | frente na mesa, sem suporte |
| **Berço**: berço do pack, com 2 braços até as orelhas, entre as placas | 68,6 × 105,3 × 11,5 mm | piso na mesa, **com suporte só sob os braços das orelhas** (ficam 3,5 mm acima do piso, em balanço) |
| **Tampa**: entra por dentro das paredes; nervura sobre o fosso da ilha e furos dos M8 | 178,4 × 110 × 12,3 mm (placa de 2,5 mm) | face de fora na mesa, sem suporte |

Na caixa fechada, o aparelho mede **184 × 115,6 × 47,6 mm**. As paredes têm 2,5 mm, e os cantos têm raio de 4 mm por fora.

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
| 10,5–35,5 | vão de 25 mm |
| 11,5–23 | berço: piso de 11,5 a 13, pack de 14 a 32,5, orelhas de 16,5 a 20,5 |
| 23,2–35,5 | corpo dos bornes, sob a placa principal; eixo em z = 29,2 |
| 35,5–37,1 | placa principal, com os componentes virados para trás |
| 37,1–45,1 | componentes da placa principal (os mais altos são o J11 e o J14, XH de 90° com 6,2 mm) e espaçadores M-F M3 × 8 |
| 45,1–47,6 | tampa |

Medidas tiradas dos modelos 3D:

- **CrowPanel:** o [STEP oficial da Elecrow](https://github.com/Elecrow-RD/CrowPanel-Advanced-7inch-ESP32-P4-HMI-AI-Display-1024x600-IPS-Touch-Screen) (pasta `3D file`), conferido com o `.brd`.
  - O vidro tem 1,5 mm e o LCD 3,5 mm.
  - Da frente do vidro até a frente da placa são 6,0 mm.
  - A peça mais alta nas costas da placa tem 8,1 mm: o J2 HY2.0, conector UART0_OUT. Sob o pack, as costas são lisas (só o cabo flexível, 0,2 mm), entre y ≈ 11 e 83.
- **Placa principal:** o modelo do KiCad.
- **Bornes:** o desenho do [datasheet S16N-2PC](https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/7531/S16N-2PC.pdf) (ver [REV_G](../placa_principal/REV_G.md#o-borne-cliff-fcr7370-s16n-2pc)).

**Por que o vão tem 25 mm.** Duas contas dão quase o mesmo número:

- **Bornes:** o corpo tem 12,3 mm sob a placa. Na faixa dos bornes, a peça mais alta das costas da CrowPanel chega a 5,5 mm. Com 25 mm, sobram **7,2 mm de ar** entre as duas, acima dos 6,5 mm da isolação reforçada.
- **Pack:** 1 mm de ar sobre as costas da CrowPanel, piso de 1,5 mm, trilhos de 1 mm, pack de 18,5 mm e 3 mm até a placa principal, por onde passam os pinos dos M8 cortados a 2 mm: 25 mm. Se o pack comprado for mais grosso, o vão vai para 27 mm (M-F 12 + 15 nos furos da direita).

## Disposição (vista de frente)

O aparelho fica **girado 180°** em relação à vista do KiCad:

- a ilha da rede, que no KiCad fica embaixo à esquerda, vai para cima à esquerda, junto dos bornes;
- a USB-C vai para baixo;
- **a imagem da tela gira por software:** 180° no LVGL, com o toque junto (opção `PRISMA HMI → Tela girada 180 graus` do [firmware da HMI](../../../firmware/hmi_esp32p4/README.md), ligada por padrão) [conferir na placa].

```text
     L1   L2   L3   PE   N                  ║║║║║║║  ventilação (saída)
  ┌───○────○────○────○────○─────────────────────────────┐
  │ ┌──────────────────────────────────────────────────┐ │
  │ │   atrás da tela, no vão entre as placas:          │ │
  │ │   bornes soldados na placa   │ pack │             │ │
  │ │   (ilha da rede)             │ 1S2P │             │ I/O  ← botão na face direita
  │ │                              └──────┘             │ │
  │ │            vidro 164,9 × 100                      │ │
  │ └──────────────────────────────────────────────────┘ │
  │                  PRISMA ANALYZER                     │
  └──────────────────────────────◻───║║║║────║║║║────────┘
                               USB-C  ventilação (entrada)
                  (M8 IA IB IC IN saem pela tampa, em cima à direita)
```

### Face de cima

- **5 bornes** Cliff FCR7370 (furo de 11,5 mm para a gola de Ø 11), na ordem L1, L2, L3, PE e N, em x = 8, 24, 40, 56 e 72 mm, com passo de 16 mm.
  - O borne é soldado na placa principal, que o segura: não há porca. O flange encosta na parede por dentro.
  - A gola sai ≈ 11,5 mm para fora (14 mm menos a parede de 2,5 mm).
  - O eixo fica a z = 29,2 mm, 6,3 mm abaixo da placa principal.
  - Cores: L1, L2 e L3 pretos (FCR7370B), PE verde (G), N azul (L), com a gravação na caixa ([REV_G](../placa_principal/REV_G.md), [decidir]).
- **Gravações:** L1…N na frente de cada borne e "CAT III 300 V" ao lado, todas legíveis de cima.
- **Ventilação de saída** sobre o pack, só do lado da baixa tensão.

### Face direita

- **Botão liga/desliga de 8 mm** (furo de 8,2 mm), ligado por 2 fios ao J13 (QON) [conferir o botão]. A frente tem "I/O" gravado na mesma altura.
  - Fica no meio do vão entre as placas (z = 23 mm), entre as duas USB-C da CrowPanel (y = 46–58 mm).

### Berço do pack (entre as placas)

É uma peça só, presa por **2 orelhas** de 4 mm nos furos da direita, entre os espaçadores (ver "Fixação").

- O pack 1S2P (estimado em 37 × 70 × 18,5 mm [conferir]) fica deitado sobre a parte lisa das costas da CrowPanel, em x 112–149 e y 12–82.
- Apoia em 3 trilhos de 1 mm, entre paredes de 10 mm, e é preso por duas abraçadeiras, que passam pelos vãos das paredes.
- As pontas do piso e das paredes passam sobre duas peças da CrowPanel (x 141–149, até 5,5 mm). Essas peças viram rebaixos com 0,5 mm de folga, calculados a partir dos volumes da CrowPanel.
- O berço é cortado pelo contorno de dentro da caixa, para as orelhas não entrarem nos cantos arredondados.
- Os fios do pack (J14) e do NTC (J15) dão a volta pela borda de baixo da placa principal (ver "Caminho dos fios").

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
- **3 parafusos M3 escareados**, nos furos da placa principal. No canto da ilha não há furo.
- É uma placa lisa, com a nervura sobre o fosso da ilha.

### Folgas laterais

- **Esquerda e em cima: 0,6 mm.** Os ressaltos dos furos M3 e o flange dos bornes encostam na parede.
- **Direita: 1,5 mm.** A USB-C da CrowPanel passa 1 mm da borda da placa. Os conectores de 90° da borda direita da placa principal (J11, J13, J14, J15) abrem para dentro, e os plugues ficam sobre a placa.
- **Embaixo: 6 mm.** O plugue do J10 vai até 3 mm da borda e dá a volta até o J2 da CrowPanel [conferir a dobra dos fios]. Essa folga também é a passagem dos fios do pack, do botão e da tela.

## Fixação

A placa principal da rev G tem **3 furos M3**: o do canto da ilha (em cima à esquerda, na vista de frente) saiu, porque o borne do L1 ocupa o canto. Ali, a placa principal fica presa pelos 5 bornes, que atravessam a parede de cima.

| Furos da direita (com orelha do berço) | Furo de baixo à esquerda | Canto da ilha |
|---|---|---|
| ressalto da frente (furo-piloto de 2,6 mm) | ressalto da frente | ressalto da frente |
| CrowPanel | CrowPanel | CrowPanel, presa por um **parafuso M3 × 6** por trás |
| espaçador **M-F M3 × 6** | espaçador **M-F M3 × 25** | — |
| orelha do berço (4 mm) | | |
| espaçador **M-F M3 × 15** | | |
| placa principal | placa principal | (bornes) |
| espaçador **M-F M3 × 8** | espaçador **M-F M3 × 8** | |
| tampa, com parafuso **M3 × 6 escareado** | tampa, com parafuso **M3 × 6 escareado** | |

A rosca macho de cada espaçador atravessa a peça de cima (placa ou orelha) e entra no espaçador de baixo. A do primeiro entra no ressalto.

Detalhes da fixação:

- **Ressaltos da frente.** Cada um tem um chato do lado do vidro, porque o furo fica a só 3 mm da borda do vidro. Por isso não há inserto ali: a rosca macho do espaçador (ou o parafuso, no canto da ilha) forma rosca no PLA.
- **Parafuso do canto da ilha.** Fica a ≈ 10 mm do corpo do borne do L1, do lado da CrowPanel, sem tocar na ilha. Use náilon, para nenhum metal ficar perto da rede.
- **Ordem de montagem.** CrowPanel na frente, com o parafuso do canto da ilha; espaçadores de 6 mm e de 25 mm; berço com o pack (orelhas nos furos da direita); espaçadores de 15 mm; placa principal, com os bornes entrando pelos furos da parede de cima; espaçadores de 8 mm; tampa.
- **Porcas dos M8.** As 4 porcas também prendem a tampa.

**Lista de compra (além das placas, dos M8 e do pack):**

- 5 bornes Cliff FCR7370: 3 FCR7370B (preto), 1 FCR7370G (verde) e 1 FCR7370L (azul);
- 2 espaçadores M-F M3 × 6 de latão;
- 2 espaçadores M-F M3 × 15 de latão;
- 1 espaçador M-F M3 × 25 de latão;
- 3 espaçadores M-F M3 × 8 de latão;
- 3 parafusos M3 × 6 escareados de aço;
- 1 parafuso M3 × 6 de náilon, de cabeça cilíndrica (canto da ilha);
- chapa V-0 de 1,5 mm (PC V-0 ou FR4 sem cobre);
- 1 botão de 8 mm (porca de até 13 mm nos cantos);
- fita de espuma de 0,5 mm;
- 2 abraçadeiras;
- folha de poliimida.

**Acessórios de medição (vão com o aparelho):**

- **5 cabos de tensão** (L1, L2, L3, N e PE), de 1,5 a 2 m, com o conjunto montado de categoria **CAT III 600 V ou mais** (o mínimo é CAT III 300 V, a categoria do aparelho):
  - de um lado, plugue banana de 4 mm com proteção (luva retrátil ou fixa), para os bornes FCR7370;
  - do outro, garra jacaré isolada; para barramento, garra tipo "dolphin" (ou ponta de prova com a garra encaixável);
  - cores como as dos bornes: 3 pretos (L1, L2, L3), 1 azul (N) e 1 verde ou verde-amarelo (PE), com anilhas L1/L2/L3 nos pretos. Kits prontos de 5 cabos para analisadores de energia servem;
  - **a categoria exigida é a do conjunto montado** (cabo com a garra ou a ponta, do jeito que vai ser usado), declarada pelo fabricante para essa combinação (IEC 61010-031). Não se deduz das peças: a menor categoria entre elas é só um teto, e a montagem pode limitar mais (uma ponta, por exemplo, pode ser CAT III só com a capa). Prefira kits vendidos como conjunto, com a categoria marcada [conferir a marcação de cada peça e a do conjunto];
- **4 pinças de corrente** com conector M8 e memória DS28E07 (IA, IB, IC e IN): ver o [RFQ das pinças OEM](../sensores/RFQ_clamp_OEM.md).

## Separação da rede (CAT III 300 V)

Para isolação reforçada valem **6,5 mm no ar** (o valor mais conservador das fontes, ver o [LEIAME da placa](../placa_principal/LEIAME.md)). Na rev G, a rede fica toda na placa principal:

1. **Na frente da placa (lado da CrowPanel).** Só ficam ali os corpos isolantes dos bornes, sem metal exposto: os pinos são soldados na face dos componentes.
   - Do corpo dos bornes até a peça mais alta das costas da CrowPanel na faixa deles: **7,2 mm de ar**.
   - A folha de poliimida da REV_F continua entre a ilha e a CrowPanel.
   - Pela face de baixo da placa, o caminho da ilha até o cobre de baixa tensão é o fosso inteiro, de 7,2 mm.
2. **Atrás da placa (tampa).** A tampa tem uma nervura de 2 mm em L sobre o fosso de 7,2 mm, na linha de centro dele, a 0,5 mm da placa.
   - Sobre os isoladores, que atravessam o fosso, a nervura tem um rebaixo, calculado automaticamente a partir dos volumes da placa.
3. **Chapa V-0 sobre a ilha** (só no protótipo em PLA). É uma chapa de 1,5 mm, de PC V-0 ou FR4 sem cobre, com cerca de 81 × 64 mm.
   - Fica colada na tampa, entre a nervura e as paredes.
   - A `peca="conferencia_v0"` confirma que ela não encosta em nenhuma peça da placa.
4. **Furos dos bornes.** A gola isolante passa pela parede; o contato fica no fundo dela, como em qualquer borne de segurança de 4 mm.

A ventilação fica só do lado da baixa tensão. Nenhum metal acessível por fora fica ligado à rede: os parafusos de aço vão em espaçadores do lado do sistema, e o do canto da ilha é de náilon.

## Conferência de interferências

O [volumes.py](volumes.py) gera o [volumes.scad](volumes.scad), com as caixas envolventes das peças das duas placas:

- **CrowPanel:** 55 volumes, tirados do STEP da Elecrow;
- **placa principal:** 287 volumes, exportados do KiCad (rev G). Os bornes não têm modelo 3D na placa; o `caixa.scad` os desenha pelo datasheet.

O STEP da Elecrow não vai para o repositório; o `volumes.py` diz onde baixá-lo. Ele precisa do `cadquery-ocp`, só para ler os STEP. Rode-o de novo sempre que a placa mudar. Quando só a placa principal mudou, `--so-placa` mantém os volumes da CrowPanel que já estão no `volumes.scad`:

```sh
uv run --no-project --python 3.12 --with cadquery-ocp python volumes.py --so-placa
```

O `peca="conferencia"` cruza a frente, o berço e a tampa com esses volumes. Também cruza:

- os plugues dos conectores;
- o pack;
- os M8;
- os bornes, com a gola e o corpo;
- o botão, na face direita;
- os espaçadores e o parafuso do canto da ilha;
- a própria placa.

O `peca="conferencia_pecas"` cruza o berço com a frente e com a tampa.

**Resultado (2026-12-15, rev G): vazio, sem interferência**; a `conferencia_pecas` e a `conferencia_v0` também. Na primeira rodada:

- a `conferencia` achou as pontas do berço sobre duas peças das costas da CrowPanel (x 141–149, 5,0 e 5,5 mm), fora da faixa lisa; elas viraram rebaixos no berço;
- a `conferencia_pecas` achou a orelha de cima no canto arredondado da caixa; o berço voltou a ser cortado pelo contorno de dentro dela, como na rev F.

Os contatos de projeto ficam fora da conta, porque os volumes são encolhidos 0,05 mm:

- a placa da CrowPanel nos ressaltos;
- as flanges dos M8 e os espaçadores na tampa e nas orelhas;
- o flange dos bornes na parede de dentro.

## O que a caixa pede da montagem e da placa

- **Caminho dos fios.** Os plugues do J11, J13, J14 e J15 entram pela esquerda (vista de frente), sobre a placa principal, e os fios dobram para cima, sobre as peças baixas. Na placa há uma faixa de 10 mm sem peças na frente de cada conector.
  - A passagem entre as costas da placa principal e o vão é a **folga de baixo** (6 mm). Em cima e à direita a folga é de 0,6 e 1,5 mm e não passa fio.
  - J11 → J10 da CrowPanel: pelas costas da placa até a borda de baixo, volta pelo vão, à direita do berço do pack, e sobe até o J10 (y ≈ 14–26 mm) [conferir o comprimento].
  - J13 → botão: o mesmo caminho até a face direita.
  - J14 e J15 → pack: pela borda de baixo e pelo vão até a ponta de baixo do pack.
- **J14 (pack) XH de 90° com 4 vias**, 2 contatos por polo. O VH de 90° tem 8,7 mm de altura e não cabe sob a tampa, que fica a 8 mm da placa.
- **Pinos dos M8.** O corpo fica 3,5 mm acima da placa, então os pinos passam ≈ 7 mm por baixo dela. **Corte-os a 2 mm depois de soldar:** embaixo de três deles fica o pack, a 3 mm da placa (1 mm de ar depois do corte).
- **Bornes.** Solde os bornes antes de montar, com a placa num gabarito que alinhe as golas (passo de 16 mm, flange rente à borda). Na montagem, as golas entram nos furos da parede de cima e a placa desce até os espaçadores.
- **microSD da CrowPanel.** Coloque o cartão antes de montar: com a caixa montada, ele fica sem acesso.
- **USB-C da CrowPanel (gravação do P4).** Fica 0,5 mm da parede direita: só se alcança desmontando a pilha. Grave o P4 antes de montar; em uso, ele se atualiza pelo C6.
- **Conectores de alto-falante da CrowPanel.** Ficam sob o berço ou ao lado dele, sem lugar para alto-falante. A voz pede outro estudo.
- **Câmera opcional da CrowPanel:** fica de fora.

## Faixa de teste

Antes da caixa (cerca de 10 h de impressão), imprima o `stl/teste.stl`, com os mesmos ajustes de fatiamento. Ele tem:

- um pedaço de parede com o furo do borne (11,5 mm) e o do botão;
- o furo do M8;
- um ressalto com o furo-piloto do espaçador;
- a abertura do USB-C.

Se outra medida servir melhor, troque `borne_d`, `botao`, `m8_d`, `piloto` ou `usb` no começo do `caixa.scad` e gere os STL de novo.

**Fatiamento sugerido:**

- camada de 0,2 mm, 4 perímetros e 15 % de giroide;
- brim nos cantos da frente;
- no berço, suporte só sob os braços das orelhas.

## Material e segurança

O PLA comum é HB (UL 94) e amolece por volta de 55–60 °C. A CrowPanel dissipa até 10 W. Por isso:

1. Use a caixa em PLA **só na bancada, sob supervisão**, e nunca ao sol nem dentro de painel fechado.
2. Para uso em campo, imprima as mesmas peças em material V-0 (ASA ou PC-ABS V-0, PETG FR) e confira se a P2S imprime o material escolhido.
3. Marque "CAT III 300 V" junto dos bornes. A face de cima já vem gravada com isso.

## Pendências [conferir]

- **Bornes FCR7370.** Na amostra: pinos, altura do flange e se a gola de Ø 11 passa folgada no furo de 11,5 mm (imprimir a faixa de teste).
- **Apoio atrás do flange.** O plugue empurra o borne para dentro, contra a solda. O plano da rev G prevê nervuras que encostam no flange por dentro; ficam para depois da amostra, quando a força de encaixe for medida.
- **Janela e borda do vidro.** A janela mostra o vidro inteiro; conferir na CrowPanel comprada se a borda preta do vidro é uniforme em volta da área ativa, e a espessura real da pilha vidro + LCD (6,0 mm no STEP).
- **Pack.** Medidas do pack com o BMS e a saída dos fios. Com mais de 18,5 mm de espessura, o vão passa a 27 mm.
- **Porcas dos M8.** Medida da porca M12 × 1: com passo de 16 mm, porcas de mais de 16 mm entre faces se tocam. Se for o caso, gire as porcas para que fiquem de face uma para a outra.
- **Plugues de 90°.** O comprimento real dos plugues do J11, J13, J14, J15 e J10 e a dobra dos fios sob a tampa (8 mm). A folga de baixo (6 mm) depende do J10 e dos fios que passam por ela.
- **Botão de 8 mm.** Medida da porca e comprimento do corpo (o modelo usa Ø 13 mm de envelope e 20 mm).
- **Suporte do berço.** Imprimir e ver se os braços das orelhas saem limpos com o suporte; se não, imprimir o berço de cabeça para baixo, com as paredes na mesa e suporte sob o piso.
- **Pé e apoio.** Os M8 saem por trás, então o aparelho não deita de costas com os cabos ligados. Falta um pé de apoio dobrável ou uma alça.
- **Imagem girada.** Conferir na CrowPanel a imagem e o toque girados em 180° pelo firmware da HMI.
