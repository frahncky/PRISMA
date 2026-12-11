# Caixa do PRISMA ANALYZER (impressa em 3D)

> [!IMPORTANT]
> **2026-12-10:** a tela passa a ser a Touch Display 2 de **7"**, e o aparelho fica com uma placa própria só, a de medição, encaixada no Pi 5. A placa de medição já foi refeita para isso ([02 rev C](../02_medição/LEIAME.md)); esta caixa (10,1", placas 01 e 02) ainda não. O estudo da caixa nova, com as medidas da rev C, está em [conceito_hat_7.md](conceito_hat_7.md).

**Decisão do usuário (2026-12-06):** a caixa inteira é impressa em 3D, numa **Bambu Lab P2S** (volume de 256 × 256 × 256 mm), em **PLA**. Ela substitui a OKW CARRYTEC L (B4213208). A tela continua sendo a de 10,1".

O modelo paramétrico está em [caixa.scad](caixa.scad) (OpenSCAD 2021.01). As peças prontas para fatiar estão em [stl/](stl/), e as vistas em [img/](img/).

```sh
openscad -D 'peca="bacia"' -o stl/bacia.stl caixa.scad
openscad -D 'peca="tampa"' -o stl/tampa.stl caixa.scad
openscad -D 'peca="teste"' -o stl/teste_furos.stl caixa.scad
openscad caixa.scad                      # montagem com tela, Pi, placas e conectores (só visualização)
```

## Como vai ficar

As placas da rev B em 3D (modelos do KiCad) dentro da caixa atual. A tela, o Raspberry Pi, o DevKit do ESP32 (encaixado na placa 01), os bornes, os M8 e o pack são volumes aproximados. As imagens saíram de [vitrine.scad](vitrine.scad), pelo `ferramentas/vitrine.py` até o commit `0bc2844`; desde que a placa 01 foi arquivada (2026-12-11), o script só faz o render das placas.

| Por fora | Pela frente, sem a tela e com a caixa transparente |
|---|---|
| ![frente](img/vitrine_frente.png) | ![dentro, pela frente](img/vitrine_dentro_frente.png) |
| **Por trás, sem a tampa** | **Por trás, fechada** |
| ![trás, aberta](img/vitrine_tras_aberta.png) | ![trás, fechada](img/vitrine_tras_fechada.png) |

As placas: [01 rev B](../../../arquivo/analyzer_placa_01/01_alimentação/3d.png) (arquivada), 02 rev B (no histórico; a pasta [02_medição](../02_medição/3d.png) já tem a rev C) e [03](../03_adaptador_m8/3d.png). A [placa 04](../04_audio/LEIAME.md) (áudio) e o alto-falante saíram da caixa em 2026-12-08.

## Peças

| Peça | Medidas | Como imprimir |
| --- | --- | --- |
| **Bacia**: frente, janela da tela e as 4 paredes | 254 × 173 × 65,5 mm | frente na mesa, sem suporte |
| **Tampa**: traseira, colunas das placas, nervura isolante e berço do pack | 254 × 173 × 21,6 mm | face de fora na mesa, sem suporte |

A caixa fechada mede 254 × 173 × 68 mm, com paredes de 2,5 mm e cantos de raio 3,5 mm por fora e 1 mm por dentro. Os dois raios são concêntricos, então a parede tem 2,5 mm também nos cantos. O de dentro é pequeno para os cantos do vidro caberem. A largura de 254 mm é o limite que a mesa de 256 mm permite.

A altura de 173 mm sai da tela: o vidro, de 166,9 mm, fica com ≈ 0,5 mm de folga em cima e embaixo, a mesma dos lados. Assim a área visível fica com bordas de ≈ 18 mm nos quatro lados (decisão de 2026-12-08; antes eram 207 mm, com ≈ 35 mm em cima e embaixo). Para caber nessa altura:

- a placa 02 subiu para y 6,5–166,5;
- os bornes vieram para a frente da chapa V-0 (z = 38 mm);
- os M8 e a placa 03 desceram para y 101–155;
- as 2 colunas de fechamento da esquerda passaram para os furos da placa 02 (ver **Fechamento**).

A profundidade caiu de 85 para 68 mm em 2026-12-10, com as ligações entre as placas feitas por conectores de 90° (pinos paralelos à placa, na borda) e não mais verticais:

- o ESP32-S3-DevKitC-1 encaixa num soquete da placa 01 (J5), fora da sombra do Pi;
- o J10 da placa 02 e o J8 da placa 01 são barras 2×8 de 90°, ligadas por um cabo pino a pino ([chicotes.md](chicotes.md));
- o XT30, o NTC e o botão de painel também entram pela borda da placa 01, com plugues de 90°;
- a chapa V-0 desceu para 8 mm da placa 02, porque o componente mais alto embaixo dela agora é o J10 (5,1 mm), e fica 1,35 mm atrás do Pi.

Os JST J6–J9 da placa 02 (cabos dos M8) continuam verticais: eles ficam de frente para a placa 03, que está em pé na parede da esquerda, e de 90° não cabem nem virados para a parede nem para dentro da placa, onde estão os D1–D12 e os R38–R53.

**Sugestão de fatiamento:**

- 0,2 mm de camada, 4 perímetros, 15 % de giroide.
- Brim nos cantos da bacia: a peça é grande, e o PLA pode descolar.
- Os furos de 12 mm nas paredes ficam na vertical durante a impressão e fecham em ponte. A P2S faz isso sem suporte.

## Faixa de teste dos furos

Antes da caixa inteira (cerca de 10 h de impressão), imprima [stl/teste_furos.stl](stl/teste_furos.stl): 130 × 25 × 46 mm, cerca de 15 g de PLA e menos de 1 h, com os mesmos ajustes de fatiamento da caixa. Ela é um pedaço de parede de 2,5 mm, impresso **em pé** como as paredes da bacia, com o pé na mesa. Assim os furos saem com a mesma ponte e a mesma deformação da caixa. Cada furo tem a medida gravada embaixo, em mm.

![faixa de teste](img/teste_furos.png)

| Furo | Medidas | O que conferir |
|---|---|---|
| Borne SEB 2610 (B) | 12,0 · **12,2** · 12,4 | entra sem forçar, a porca aperta e o borne não gira; reforço de 1,5 mm por dentro, parede de 4 mm como na caixa |
| M8 Phoenix 1694376 (M8) | furo em "D": 12,0 · **12,2** · 12,4, chato a 10 mm (10,2 no maior) | a rosca M12 × 1 passa, o chato impede o giro e a porca chata aperta; reforço de 1,0 mm, parede de 3,5 mm (o datasheet aceita até 4,0) |
| Jack de 12 V (J) | 9 | o corpo do jack da placa 01 passa com folga |
| Botão (BT) | 12,2 | o botão de painel escolhido entra e trava |
| USB-C | 10 × 4 | o plugue entra até o fim (o recorte fica na frente do conector da placa) |
| Coluna com inserto (no pé) | furo de 4,2 × 6 mm | o inserto M3 entra reto com o ferro e segura o parafuso sem girar |
| Furo escareado (no pé) | 3,4 mm, cabeça de 6,6 mm | o parafuso M3 escareado fica rente à face de baixo |

As medidas em negrito são as usadas hoje. Se outra medida servir melhor, troque `borne_d`, `m8_d`, `botao_d` ou `ins_d` no começo do `caixa.scad` e gere os STLs de novo. A faixa de teste usa os mesmos parâmetros.

## Disposição (vista de frente)

```text
        L1  L2  L3  N  PE                ventilação
   ┌────○───○───○───○──○──────────────────────────┐
   │┌────────────────────────────────────────────┐│
   ││         tela 10,1" (janela de              ││
   ││         217,6 × 136,4 mm)                  ││○ 12 V
   ││                                            ││◻ USB-C
 I1○│                                            ││
 I2○│                                            ││
 I3○│                                            ││○ liga/desliga
 IN○└────────────────────────────────────────────┘│
   └──────────────────────────────────────────────┘
```

- **Tela:** Raspberry Pi Touch Display 2 de 10,1". Contorno de 248,1 × 166,9 mm e 15,55 mm de espessura, conforme o product brief da Raspberry ("Physical specification").
  - O vidro apoia por dentro da frente, centrado na caixa, com ≈ 0,5 mm de folga para as 4 paredes, que o seguram; não há batentes. Os cantos de dentro têm raio de 1 mm para os cantos do vidro caberem. A área visível fica com bordas de ≈ 18 mm nos quatro lados (decisão de 2026-12-08).
  - Ele é preso com fita VHB na borda preta (≈ 15 mm em volta da área visível).
- **Raspberry Pi 5:** nas costas da tela, na furação própria (M2,5, 49 × 58 mm).
- **Placa 02 (medição, 160 × 120 mm):** girada 90° no sentido horário, na coluna da esquerda (x 4–124, y 6,5–166,5 mm), centrada na altura. Fica com o lado dos bornes para cima e os JST J6–J9 para a esquerda. É presa em 4 colunas da tampa: as 2 da direita com insertos M3; as 2 da esquerda têm furo passante, porque os parafusos delas também fecham a caixa (ver **Fechamento**). Os dois furos de cima ficam do lado da rede da placa, então os dois parafusos de cima são de **náilon**: o de fechamento e também o da direita, que entra no inserto (M3 de náilon, cabeça cilíndrica). A placa não tem cobre em volta desses furos ([revisão das PCBs](../REVISAO_PCB.md), 2026-12-09).
- **Placa 01 (alimentação, 120 × 90 mm):** girada 180°, em cima à direita (x 129–249, y 14–104 mm). O USB-C (J1) e o jack (J2) ficam junto da lateral direita. O XT30 (J3), o NTC (J4), o cabo da placa 02 (J8) e o botão de painel (J9) são de 90° e ficam na borda de baixo, de frente para a bateria. O ESP32-S3-DevKitC-1 fica encaixado nela (J5, x 189,5–214,9 mm), com a antena para cima, 5,85 mm além da borda da placa e longe de metal.
- **Bateria 1S2P (2 × 18650):** decisão de 2026-12-06, ver [AUTONOMIA.md](../../../arquivo/analyzer_placa_01/01_alimentação/AUTONOMIA.md) (placa 01, arquivada).
  - Fica num berço da tampa, embaixo da placa 01: vão de 74 × 40 mm (x 155–229, y 128–168), parede de 8 mm, até 0,5 mm da parede de baixo.
  - O pack é de células **soldadas por ponto**, com a placa de proteção (≈ 70 × 38 × 19 mm). O suporte de 2 vias (≈ 78 × 42 mm) não cabe mais desde 2026-12-10: o berço desceu para deixar 7 mm entre o plugue do XT30 e o pack, para dobrar os fios, e saiu do caminho do chicote J10–J8 (x < 153).
  - O pack apoia em 3 trilhos de 2,5 mm. Duas abraçadeiras passam por baixo dele, entre os trilhos, e saem pelos vãos de 6 mm das paredes.
  - Os rasgos de ventilação da tampa ficam entre a placa 01 e o berço, atrás dos plugues (y 109–115).
- **Face de cima:** 5 furos de 12,2 mm para os bornes Hirschmann SEB 2610 (L1, L2, L3, N, PE), com passo de 19 mm. A parede tem um reforço de 4 mm em volta de cada furo, e o borne aceita painel de até 6 mm. Os bornes ficam a z = 38 mm, na frente da chapa V-0 (z = 46,4), porque a placa 02 vai até 4 mm da parede de cima.
- **Lateral esquerda:** 4 furos em "D" para os M8 Phoenix 1694376 (Ø 12,2 mm com chato a 10 mm, conforme o datasheet), na frente dos JST: I1, I2, I3 e IN, em y = 101, 119, 137 e 155 mm. A parede fica com 3,5 mm nesse ponto, abaixo do máximo de 4,0 mm do conector. O conector entra por dentro, e a porca chata aperta por fora.
- **Lateral direita:**
  - recorte de 10 × 4 mm para o USB-C;
  - furo de 9 mm para o jack de 12 V;
  - furo de 12,2 mm para um botão de painel, ligado por 2 fios ao J9 da placa 01 (QON).
- **Frente:** só a janela da tela, sem furos. A [placa 04](../04_audio/LEIAME.md) (áudio), o alto-falante, a grade dele e o furo do microfone saíram em 2026-12-08.
- **Ventilação:** só na metade direita (em cima, embaixo e na tampa), sobre o Pi, a placa 01 e a bateria. Não há rasgos do lado da rede.
- **Fechamento:** 6 parafusos M3 escareados pela tampa, em insertos térmicos nas colunas da bacia. A tampa tem um degrau que encaixa por dentro das paredes.
  - 4 colunas vão até a tampa: em cima no x 185 e no canto da direita, embaixo no x 130 e no canto da direita.
  - A placa 02 ocupa a altura toda do lado esquerdo. Por isso as 2 colunas desse lado ficam nos furos da esquerda da placa, e o parafuso passa pela tampa, pela coluna da tampa e pela placa 02 até o inserto da coluna da bacia.
    - **Em cima (lado da rede):** a coluna para na chapa V-0, que fica presa entre ela e um espaçador liso de 8 mm. O parafuso (M3 × 30) e o espaçador são de **náilon**, porque o furo fica do lado da rede da placa e a cabeça do parafuso fica na tampa, por fora.
    - **Embaixo (lado do sistema):** o furo fica no recorte da chapa V-0, então a coluna vai até a placa 02. O parafuso é de aço, M3 × 20. A coluna começa atrás dos M8 (z ≥ 47).
  - As colunas ficam atrás da tela e começam em `z_fecho` ou mais atrás, com mão-francesa de 45° para imprimir sem suporte. O furo do inserto tem 4 mm a mais para a ponta do parafuso.

**Conferência de montagem (2026-12-10):** as caixas envolventes da tela, do Pi, das placas com os componentes, do ESP32, da chapa V-0, da bateria e dos plugues dos conectores de 90° foram cruzadas entre si e com a bacia e a tampa (interseção no OpenSCAD). Entraram também dois vãos que têm de ficar livres: o da dobra dos fios do XT30 e o do chicote J10–J8. Não há choque. Os únicos contatos são os de projeto: as colunas da tampa nas placas, os trilhos no pack e a coluna de baixo à esquerda no furo da placa 02. As menores folgas são:

- Pi até a chapa V-0 e a nervura: 1,35 mm em profundidade;
- placas 01 e 02 e chapa V-0 até a nervura: 1,7 mm;
- chapa V-0 até os plugues dos JST J6–J9 (no recorte): 1,0 mm;
- plugue do XT30 até o pack: 7 mm, para dobrar os fios;
- tela: 0,45 mm dos lados e 0,55 mm em cima e embaixo;
- placa 02: 1,5 mm do lado e 4 mm em cima e embaixo;
- placa 01: 2,5 mm;
- placa 02 até a coluna de fechamento de baixo no x 130: 2 mm;
- corpo do M8 de baixo até a mão-francesa da coluna de baixo à esquerda: ≈ 1 mm.

O volume do Pi com o cooler (22 mm) é estimativa **[conferir]**. As alturas dos componentes saem dos modelos 3D do KiCad: na placa 02, o mais alto sob a chapa V-0 é o J10 (5,1 mm); na placa 01, 7 mm, fora o ESP32 no soquete (15,8 mm), os bornes de 5 V (13,8 mm) e o jack (10,7 mm). Os plugues dos conectores de 90° são estimados pelo catálogo **[conferir]**.

## Material e segurança: PLA serve para protótipo de bancada, não para campo

O PLA comum é **HB** (UL 94) e amolece por volta de 55–60 °C. A IEC 61010-1 pede invólucro contra fogo para circuitos ligados à rede, e o aparelho vai trabalhar em CAT III 300 V. Por isso:

1. **Chapa V-0 sobre a placa 02:** policarbonato V-0 ou FR4 sem cobre, com 1,5 mm de espessura, do tamanho da placa. Ela vai na frente dos componentes e é presa nos mesmos parafusos da placa, com espaçadores de 8 mm. Ela tem um recorte de 26 × 70 mm no canto de baixo à esquerda, na metade do sistema, para os fios dos M8 ([chicotes.md](chicotes.md)). Junto com a nervura da tampa, ela fecha a região da rede.
2. Usar a caixa em PLA **só na bancada, sob supervisão**, sem deixar o aparelho ligado na rede dentro de painel fechado ou ao sol.
3. **Para uso em campo**, reimprimir as mesmas peças num material com classificação de chama, como ASA ou PC-ABS V-0, ou PETG FR. É preciso conferir se a P2S imprime o material escolhido (bico, câmara e temperatura).
4. Nenhum metal acessível por fora: os parafusos da tampa ficam rebaixados no escareado, e os insertos ficam por dentro.
5. Marcar "CAT III 300 V" junto dos bornes, que já são de segurança, com proteção contra toque e furo justo.

Entre a parte da rede e um metal acessível, a isolação tem de ser reforçada. Para CAT III 300 V, isso dá de 5,5 a 6,5 mm nas fontes secundárias ([LEIAME da placa 02](../02_medição/LEIAME.md#isolação-o-que-a-cat-iii-600-v-pede-2026-12-06)). Use 6,5 mm, o valor maior, até conferir no texto da norma. Hoje:

- **Parafuso de aço mais próximo dos bornes:** o de cima no x 185, a ≈ 75 mm do borne PE. O parafuso de cima à esquerda, que passa pelo furo da placa 02 do lado da rede, é de náilon, e o inserto de latão dele fica por dentro.
- **Placa 03 (M8, lado do sistema) até o cobre da rede na placa 02:** pelo menos 7,9 mm na altura, fora a distância em profundidade.

## Pendências

- [ ] Medir na peça e ajustar no `caixa.scad`:
  - altura do centro do USB-C e do jack em relação à placa 01;
  - Pi 5 com o cooler;
  - pack 1S2P de células soldadas (cabe em 74 × 40 × 20 mm?);
  - plugues de 90° (2×8 crimpado, XT30 com os fios, JST PH) além da borda das placas;
  - botão de painel.
- [ ] Imprimir a faixa de teste (abaixo) e passar as medidas que deram certo para o `caixa.scad`.
- [x] Chicotes (pinagem, cores, cortes e fio PTFE de 600 V): [chicotes.md](chicotes.md). Falta decidir como ligar os fios aos pinos do M8 (ver chicotes.md).
- [ ] Material de campo (V-0) e confirmação das distâncias na IEC 61010-1.
- [ ] Comprar o parafuso M3 × 30 escareado e o espaçador liso de 8 mm, os dois de náilon, para o fechamento de cima à esquerda.
- [ ] Comprar o parafuso M3 de náilon para o furo de cima à direita da placa 02 (lado da rede, no inserto); o comprimento depende dos espaçadores da chapa V-0.
- [ ] Conferir na montagem se os fios dos bornes passam na fresta de 4 mm entre a placa 02 (com a chapa V-0) e a parede de cima.
