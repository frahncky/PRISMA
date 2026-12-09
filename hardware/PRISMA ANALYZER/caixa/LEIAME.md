# Caixa do PRISMA ANALYZER (impressa em 3D)

**Decisão do usuário (2026-12-06):** a caixa inteira é impressa em 3D, numa **Bambu Lab P2S** (volume de 256 × 256 × 256 mm), em **PLA**. Ela substitui a OKW CARRYTEC L (B4213208). A tela continua sendo a de 10,1".

O modelo paramétrico está em [caixa.scad](caixa.scad) (OpenSCAD 2021.01). As peças prontas para fatiar estão em [stl/](stl/), e as vistas em [img/](img/).

```sh
openscad -D 'peca="bacia"' -o stl/bacia.stl caixa.scad
openscad -D 'peca="tampa"' -o stl/tampa.stl caixa.scad
openscad -D 'peca="teste"' -o stl/teste_furos.stl caixa.scad
openscad caixa.scad                      # montagem com tela, Pi, placas e conectores (só visualização)
```

## Como vai ficar

As placas da rev B em 3D (modelos do KiCad) dentro da caixa atual. A tela, o Raspberry Pi, os bornes, os M8 e o pack são volumes aproximados. As imagens saem de [vitrine.scad](vitrine.scad), por `python ferramentas/vitrine.py`.

| Por fora | Pela frente, sem a tela e com a caixa transparente |
|---|---|
| ![frente](img/vitrine_frente.png) | ![dentro, pela frente](img/vitrine_dentro_frente.png) |
| **Por trás, sem a tampa** | **Por trás, fechada** |
| ![trás, aberta](img/vitrine_tras_aberta.png) | ![trás, fechada](img/vitrine_tras_fechada.png) |

As placas: [01 rev B](../01_alimentação/revB_3d.png), [02 rev B](../02_medição/revB_3d.png) e [03](../03_adaptador_m8/3d.png). A [placa 04](../04_audio/LEIAME.md) (áudio) e o alto-falante saíram da caixa em 2026-12-08.

## Peças

| Peça | Medidas | Como imprimir |
| --- | --- | --- |
| **Bacia**: frente, janela da tela e as 4 paredes | 254 × 207 × 82,5 mm | frente na mesa, sem suporte |
| **Tampa**: traseira, colunas das placas e nervura isolante | 254 × 207 × 32,5 mm | face de fora na mesa, sem suporte |

A caixa fechada mede 254 × 207 × 85 mm, com paredes de 2,5 mm e cantos de raio 6 mm. A largura de 254 mm é o limite que a mesa de 256 mm permite.

A altura de 207 mm é o mínimo com a placa 02 onde está: ela desce até y = 195 mm, e a coluna de fechamento de baixo à esquerda (Ø 8 mm, centro em y = 201) fica logo abaixo, com 2 mm de folga para a borda da placa. Para baixar mais, seria preciso tirar essa coluna (a caixa iria a ≈ 200 mm) ou subir a placa 02, o que mexe nos bornes e na chapa V-0.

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
   ┌────○───○───○───○──○─────────────┬───────────────┐
   │ ┌───────────────────────────────────────────┐   │
 I1○ │            tela 10,1" (janela de           │  ◻ USB-C
 I2○ │            217,6 × 136,4 mm)               │  ○ 12 V
 I3○ │                                            │  ○ liga/desliga
 IN○ └───────────────────────────────────────────┘   │
   │                                                   │
   └───────────────────────────────────────────────────┘
```

- **Tela:** Raspberry Pi Touch Display 2 de 10,1". Contorno de 248,1 × 166,9 mm e 15,55 mm de espessura, conforme o product brief da Raspberry ("Physical specification").
  - O vidro apoia por dentro da frente, centrado na caixa nos dois sentidos, entre um batente embaixo e outro em cima. A área visível fica com bordas de ≈ 35 mm em cima e embaixo e ≈ 18 mm dos lados (decisão de 2026-12-08).
  - Ele é preso com fita VHB na borda preta (≈ 15 mm em volta da área visível).
- **Raspberry Pi 5:** nas costas da tela, na furação própria (M2,5, 49 × 58 mm).
- **Placa 02 (medição, 160 × 120 mm):** girada 90° no sentido horário, na coluna da esquerda (x 4–124, y 35–195 mm). Fica com o lado dos bornes para cima e os JST J6–J9 para a esquerda. É presa em 4 colunas da tampa, com insertos M3.
- **Placa 01 (alimentação, 120 × 90 mm):** girada 180°, em cima à direita (x 129–249, y 14–104 mm). O USB-C (J1) e o jack (J2) ficam junto da lateral direita, e o XT30 para dentro.
- **Bateria 1S2P (2 × 18650):** decisão de 2026-12-06, ver [AUTONOMIA.md](../01_alimentação/AUTONOMIA.md).
  - Fica num berço da tampa, embaixo da placa 01: vão de 80 × 44 mm, parede de 8 mm, 1,5 mm de folga para as colunas da placa 01.
  - O pack (suporte de 2 vias ou células soldadas, ≤ 20 mm de espessura) apoia em 3 trilhos de 2,5 mm. Duas abraçadeiras passam por baixo dele, entre os trilhos, e saem pelos vãos de 6 mm das paredes.
  - Os rasgos de ventilação da tampa começam abaixo do berço.
- **Face de cima:** 5 furos de 12,2 mm para os bornes Hirschmann SEB 2610 (L1, L2, L3, N, PE), com passo de 19 mm. A parede tem um reforço de 4 mm em volta de cada furo, e o borne aceita painel de até 6 mm.
- **Lateral esquerda:** 4 furos em "D" para os M8 Phoenix 1694376 (Ø 12,2 mm com chato a 10 mm, conforme o datasheet), na frente dos JST: I1, I2, I3 e IN. A parede fica com 3,5 mm nesse ponto, abaixo do máximo de 4,0 mm do conector. O conector entra por dentro, e a porca chata aperta por fora.
- **Lateral direita:**
  - recorte de 10 × 4 mm para o USB-C;
  - furo de 9 mm para o jack de 12 V;
  - furo de 12,2 mm para um botão de painel, ligado por fio ao QON.
- **Faixa de baixo da frente:** lisa, sem furos. A [placa 04](../04_audio/LEIAME.md) (áudio), o alto-falante, a grade dele e o furo do microfone saíram em 2026-12-08, e a caixa baixou de 210 para 207 mm.
- **Ventilação:** só na metade direita (em cima, embaixo e na tampa), sobre o Pi, a placa 01 e a bateria. Não há rasgos do lado da rede.
- **Fechamento:** 6 parafusos M3 escareados pela tampa, em insertos térmicos nas colunas da bacia. A tampa tem um degrau que encaixa por dentro das paredes.
  - Com a tela centrada, todas as colunas ficam acima ou abaixo dela e descem até a frente. Uma coluna que caísse atrás da tela começaria em `z_fecho`, com mão-francesa de 45° para imprimir sem suporte.

**Conferência de montagem:** as caixas envolventes da tela, do Pi, das placas, da chapa V-0 e da bateria foram cruzadas com as colunas, a nervura, os berços e o degrau, sem choque. As folgas para as paredes são:

- tela: 0,45 mm;
- placa 02: 1,5 mm;
- placa 01: 2,5 mm;
- placa 02 até a coluna de fechamento de baixo à esquerda: 2 mm (e 1,6 mm entre essa coluna e a coluna da tampa que segura o canto da placa).

O volume do Pi com o cooler (22 mm) e a altura dos componentes (20 mm na placa 02, 15 mm na placa 01) são estimativas **[conferir]**.

## Material e segurança: PLA serve para protótipo de bancada, não para campo

O PLA comum é **HB** (UL 94) e amolece por volta de 55–60 °C. A IEC 61010-1 pede invólucro contra fogo para circuitos ligados à rede, e o aparelho vai trabalhar em CAT III 300 V. Por isso:

1. **Chapa V-0 sobre a placa 02:** policarbonato V-0 ou FR4 sem cobre, com 1,5 mm de espessura, do tamanho da placa. Ela vai na frente dos componentes e é presa nos mesmos parafusos da placa, com espaçadores de cerca de 20 mm. Ela tem um recorte de 26 × 70 mm no canto de baixo à esquerda, na metade do sistema, para os fios dos M8 ([chicotes.md](chicotes.md)). Junto com a nervura da tampa, ela fecha a região da rede.
2. Usar a caixa em PLA **só na bancada, sob supervisão**, sem deixar o aparelho ligado na rede dentro de painel fechado ou ao sol.
3. **Para uso em campo**, reimprimir as mesmas peças num material com classificação de chama, como ASA ou PC-ABS V-0, ou PETG FR. É preciso conferir se a P2S imprime o material escolhido (bico, câmara e temperatura).
4. Nenhum metal acessível por fora: os parafusos da tampa ficam rebaixados no escareado, e os insertos ficam por dentro.
5. Marcar "CAT III 300 V" junto dos bornes, que já são de segurança, com proteção contra toque e furo justo.

Entre a parte da rede e um metal acessível, a isolação tem de ser reforçada. Para CAT III 300 V, isso dá de 5,5 a 6,5 mm nas fontes secundárias ([REV_B.md](../02_medição/REV_B.md#isolação-o-que-a-cat-iii-600-v-pede-2026-12-06)). Use 6,5 mm, o valor maior, até conferir no texto da norma. Hoje:

- **Coluna de canto mais próxima até o corpo do borne L1:** cerca de 13 mm.
- **Placa 03 (M8, lado do sistema) até o cobre da rede na placa 02:** pelo menos 7,4 mm na altura, fora a distância em profundidade.

## Pendências

- [ ] Medir na peça e ajustar no `caixa.scad`:
  - altura do centro do USB-C e do jack em relação à placa 01;
  - Pi 5 com o cooler;
  - pack 1S2P (cabe em 80 × 44 × 20 mm?);
  - botão de painel.
- [ ] Imprimir a faixa de teste (abaixo) e passar as medidas que deram certo para o `caixa.scad`.
- [x] Chicotes (pinagem, cores, cortes e fio PTFE de 600 V): [chicotes.md](chicotes.md). Falta decidir como ligar os fios aos pinos do M8 (ver chicotes.md).
- [ ] Material de campo (V-0) e confirmação das distâncias na IEC 61010-1.
