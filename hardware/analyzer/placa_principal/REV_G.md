# Revisão G — bornes de tensão soldados na borda da ilha

**Pedido do usuário (2026-12-13):** planejar a rev G com o borne **Cliff FCR7370** soldado na borda da
ilha, no lugar dos fios dos bornes de painel (Hirschmann SEB 2610). Execução: esquema e PCB em
andamento (ver [Estado](#estado)); a caixa continua na rev F até a placa fechar.

**Por quê:** a caixa com as bordas rentes à tela ([caixa](../caixa/LEIAME.md)) pôs os bornes SEB 2610
no vão entre as placas. Eles têm um corpo de 34 mm, e para fechar a rede em volta deles o vão foi de
15 para 32 mm. Com bornes soldados na placa, o corpo fica com 19 mm atrás do flange, os fios dos bornes
somem e a rede fica toda na ilha. O vão cai para 25 mm, e a caixa, de 54,6 para **47,6 mm**.

O que **não** muda: as bordas da frente (a gola continua saindo pela face de cima), a metrologia, a
barreira reforçada, os M8, a alimentação e o firmware.

## O borne: Cliff FCR7370 (S16N-2PC)

Fonte: [datasheet S16N-2PC](https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/7531/S16N-2PC.pdf) (Cliff, 09/2025).

| Item | Valor |
|---|---|
| Tipo | borne de segurança de 4 mm com gola, para placa, em ângulo reto |
| Valores nominais | 1 kV CAT III, 10 A; contato dourado; −10 a +60 °C |
| Cores | FCR7370B preto, R vermelho, G verde, L azul |
| Comprimento total | 33 mm |
| Gola (passa pelo furo da caixa) | Ø 11 mm × 14 mm à frente do flange ("nível X") |
| Flange | 12 × 12,3 mm (largura × altura) |
| Eixo sobre a placa | 6,3 mm |
| Pinos de fixação | 4 (0,84 × 0,80 mm) num quadrado de 10,16 mm, a 7,14 e 17,30 mm do nível X; furo Ø 1,2 |
| Pinos de contato | 2 lâminas (1,8 × 0,5 mm) no eixo, a 13,5 e 18,5 mm do nível X; furo Ø 2,2 |
| Contato | duas meias-luas isoladas (uma em cada lâmina), ligadas uma à outra quando o plugue entra (função de chave) |

- **Corrente:** 10 A basta: nas entradas de tensão passam microampères (divisor de 2 MΩ).
- **Contato em duas metades:** a rev G liga as duas metades juntas na placa e não usa a função de
  chave. Detectar o cabo ligado exigiria um circuito do lado da rede; fica como opção.
- **Pinos:** medidos no desenho do datasheet renderizado a 600 dpi. São 6: as duas lâminas no eixo
  (as meias-luas) e os 4 de fixação nos cantos. Os 4 de fixação são metálicos e soldados; por
  segurança, **todos os 6 pads vão na rede da fase** e contam como alta tensão. O footprint
  `Cliff_FCR7370_S16N-2PC` tem a origem no nível X e todos os pads com o número 1. **[conferir]** na
  amostra antes de fabricar.
- **Cores:** para fazer L1, L2, L3, N e PE com as cores da NBR 5410 (marrom, preto, cinza, azul e
  verde-amarelo) só há preto, vermelho, verde e azul. No esquema: L1, L2 e L3 pretos (FCR7370B), PE
  verde (G), N azul (L), com a gravação na caixa. **[decidir]** se o usuário quiser outra combinação.

## Na placa

Coordenadas da placa (vista pela face dos componentes, como no `placa_principal.py`): a ilha fica em
x < 78,4 e y > 42 (na rev F, y > 52), e a borda dos bornes é a de baixo (y = 104). Na caixa, essa borda fica em cima
(vista F: y = 104 − y da placa).

### Posição dos bornes

| Borne | x (mm) | Rede |
|---|---|---|
| J2 — L1 | 8 | `/L1_IN` |
| J3 — L2 | 24 | `/L2_IN` |
| J4 — L3 | 40 | `/L3_IN` |
| J5 — PE | 56 | `/PE_IN` |
| J1 — N | 72 | `/GND_ISO` |

- **Face:** os bornes ficam na **face de baixo** (a que olha para a CrowPanel), com o eixo 6,3 mm abaixo
  da placa. Na face dos componentes não cabem: o corpo chega a 12,3 mm, e a tampa fica a 8 mm da placa
  por causa dos M8.
- **Flange:** fica rente à borda da placa (passa 0,6 mm, até a parede de dentro da caixa). Os pads
  ocupam a faixa de y ≈ 85 a 98,5, e o corpo vai até y ≈ 85,6.
- **Passo de 16 mm:** com pads de ≈ 2 mm, sobram ≈ 3,8 mm entre pads de fases vizinhas, acima dos
  3,0 mm do `HV_FOLGA` (surto de 4 kV da CAT III 300 V).
- **Último borne:** o N termina em x = 78 mm, dentro da ilha. Do pad mais à direita (x 78,1) até o cobre
  de baixa tensão (x 85,6) ficam 7,5 mm, acima dos 6,5 mm da isolação reforçada.
- **Ordem:** L1, L2, L3, PE e N da esquerda para a direita, na ordem de quem olha a caixa de frente. O
  plano dizia N antes do PE, mas a coluna do divisor do PE não cabe sobre x 56–72, onde fica o bloco
  do U1; com o PE em x 56, a coluna dele vai para x 49, entre o L3 e o U1. Na rev F a ordem na placa
  era PE, L3, L2, L1, N, e os fios se cruzavam no berço.

### Furo da ilha

O L1 ocupa o canto do furo da ilha, (3, 101). Por isso, **não há espaçador nesse furo**:

- a placa principal fica em 3 espaçadores e nos 5 bornes, que atravessam a parede da caixa;
- a CrowPanel, nesse canto, vai presa na frente com um parafuso M3 curto, que fica do lado dela, a
  ≈ 10 mm do corpo do L1;
- some o parafuso de náilon. A área "furo da ilha" sem plano saiu: o furo, sem nada nele, fica dentro
  das áreas de alta tensão do L1.

### O que muda na ilha

Os bornes ocupam uma faixa de ≈ 20 mm ao longo da borda, em toda a largura da ilha. Hoje, nessa faixa,
estão o fim das colunas dos divisores (MELF até y ≈ 96), os pads dos fios (J1–J5, y 98,5) e a
referência (U2, RN1, R34, C10 e C11, em x 54–66, y 90–98,5). Os pinos passantes dos bornes batem nos
pads dessas peças. Por isso:

1. **Divisores:** sobe para y ≈ 55–82 a coluna de cada fase (4 MELF 0207 a 7,6 mm e a perna baixa de
   2,10 kΩ, ≈ 31 mm). Ela não cabe mais em pé: as opções são duas fileiras de 2 MELF por fase, ou as
   colunas na diagonal. Cada coluna fica em cima do seu borne (x 8, 24, 40, 72), para a trilha da fase ser
   curta e não cruzar outra fase.
2. **Referência e NTC:** U2, RN1, R34, C10, C11 e o TH1 vão para cima, junto do U1.
3. **U1 e filtros:** o ADC de tensão pode descer até y ≈ 75. Fica o arranjo da rev B junto dos
   isoladores (U3 e U4, sem mudança, no fosso).
4. **Áreas de alta tensão:** `pads_hv()` passa a pegar os pads dos bornes (as redes `*_IN`). Hoje ele
   pega o pad do fio. As áreas "alta tensão L1…PE" crescem até a borda da placa.
5. **Classe HV:** os pads dos bornes de fases diferentes ficam a ≥ 3,0 mm (passo de 16 mm). O DRC
   confere isso pela classe HV do `gerar_pcb.py`.
6. **Texto de perigo:** vai para a nova área livre.

Se não couber, a saída é **ampliar a ilha** para cima (YB menor). Isso desloca U3 e U4 e o fosso
horizontal, e o ESP, mais acima, tem folga para isso.

### Esquema

- J1–J5 (`Conn_01x01`, fio do borne SEB 2610) viram o símbolo do FCR7370, com os pinos elétricos na
  mesma rede (L1_IN, L2_IN, L3_IN, GND_ISO e PE_IN).
- Valor e referência na lista de material: FCR7370 com a cor de cada um.
- Footprint novo em `PRISMA.pretty`: `Cliff_FCR7370_S16N-2PC`, com os 5 furos, o contorno do flange e da
  gola na F.Fab e o courtyard até a frente da gola. A gola fica fora da placa: o footprint marca a borda
  ("nível X").

## Na caixa

| Item | Rev F (SEB 2610) | Rev G (FCR7370) |
|---|---|---|
| Vão entre as placas | 32 mm | **25 mm** (M-F M3 × 25 nos 3 furos) |
| Profundidade | 54,6 mm | **47,6 mm** |
| Bornes, posição na face de cima | x 17, 37, 57, 77, 97 | x 8, 24, 40, 56, 72 |
| Furo na parede | Ø 12,2 mm, porca por dentro | Ø 11,5 mm, sem porca; o borne fica preso na placa |
| Gola para fora | ≈ 12 mm | ≈ 11,5 mm (14 mm − parede de 2,5 mm) |
| Berço | compartimento da rede (piso, paredes no fosso, tampo) + pack | **só o pack**, com orelhas nos furos de cima (M-F 6 + orelha 4 + M-F 15) |

- **Bornes no vão:** o eixo fica a z = 29,2 mm (vão de 10,5 a 35,5). O corpo desce até z = 23,2 mm. Embaixo, na faixa dos bornes, a peça mais
  alta das costas da CrowPanel chega a 16,0 mm (5,5 mm sobre a placa dela). Sobram **7,2 mm de ar**,
  acima dos 6,5 mm, sem piso de berço. A folha de poliimida da rev F fica.
- **Rede:** fica toda na placa. Do lado de trás, a nervura da tampa e a chapa V-0 continuam como estão.
  Do lado da CrowPanel, a ilha só tem os corpos isolantes dos bornes, sem metal exposto: os pinos são
  soldados na face dos componentes.
- **Força de encaixe:** o plugue empurra o borne para dentro, contra a solda. A Cliff diz que o ângulo
  reto reduz esse esforço. Ainda assim, a caixa ganha um **apoio atrás de cada flange**: nervuras do
  berço que encostam no flange pelo lado de dentro. **[conferir]** na amostra.
- **Pack:** no vão de 25 mm, ele fica sobre a parte lisa das costas da CrowPanel (y 11–83 na vista F),
  com trilhos de 1 mm. Fica 1 mm abaixo dos pinos dos M8 cortados a 2 mm. **[conferir]** com o pack
  comprado; se faltar, vão de 27 mm (M-F 12 + 15).
- **Embutido:** para a gola ficar rente à caixa, como num multímetro, a parede em volta teria de ter
  ≈ 14 mm. Isso afasta a placa da face de cima e alarga a borda de cima em ≈ 11 mm, contra a decisão
  das bordas rentes. Fica de fora; a proteção da fileira pode ser feita com duas abas nas pontas.

## Estado

**2026-12-13: esquema e PCB da rev G gerados e instalados.** `gerar_pcb.py --instalar`: 214 peças, 183 redes,
1556 trilhas e 303 vias. DRC final com 0 erros, 0 sem conexão e paridade 0. Sobram os 2 avisos de serigrafia do
ESP32-S3 que já havia na rev F. O `fabricar.py` gera os arquivos (rascunho enquanto houver [conferir]).

O que a execução mudou em relação ao plano:

- **Ilha 10 mm maior:** `YB` passou de 48,4 para 38,4 (ilha em y > 42). Os divisores não cabiam fora das colunas
  em pé, mas cabem em pé com a coluna inteira 12,4 mm mais acima (MELF em y 57,7–80,5). A perna de 2,10 kΩ
  fica ao lado do MELF 4. A referência (U2, RN1, R34, C10, C11) ocupa a faixa nova, em y 47–56, e o TH1
  fica entre as colunas do L2 e do L3.
- **Colunas:** x 8, 24 e 40 (sobre os bornes do L1, L2 e L3) e x 49 para o PE, entre o L3 e os filtros do U1.
- **Peças que saíram do fosso novo:** U4 subiu 6 mm (y 83 → 77) e ficou longe do pad de canto do borne do N; C20 e
  C21 foram junto. BT1 foi para (40, 27), U15 para (64, 16) e C68 para (71,5; 9,4).
- **Áreas de alta tensão:** um retângulo para o borne e outro para o divisor de cada fase. Um só, no PE,
  cobriria os filtros do U1, que precisam de vias.
- **Furo da ilha (H3):** saiu da placa (o courtyard do borne do L1 o cobria). A placa principal fica em 3
  espaçadores; a CrowPanel, nesse canto, vai presa por um parafuso curto.
- **Texto de perigo:** em (38; 43,2), entre o fosso e a referência.

Falta: a caixa (vão de 25 mm, furos de 11,5 mm, berço só do pack) e os documentos da placa e da caixa.

**Caixa, onde parou (2026-12-13):** o `caixa.scad` já tem os parâmetros da rev G (vão 25, bornes FCR7370 com a
gola de Ø 11 pelos furos de 11,5 mm, berço só do pack com orelhas nos 2 furos da direita, fosso em y 65,6, sem
espaçador no furo da ilha); o berço renderiza como peça única. O `volumes.py` ganhou `--so-placa`, que refaz só
os volumes da placa e mantém os da CrowPanel; roda com
`uv run --no-project --python 3.12 --with cadquery-ocp python volumes.py --so-placa`. Próximos passos: gerar os
volumes, rodar `conferencia`, `conferencia_pecas` e `conferencia_v0` (têm de sair vazias), refazer imagens e
STLs, e atualizar o LEIAME da caixa. O apoio atrás do flange de cada borne fica para depois da amostra.

## Ordem de execução

1. **Amostras e desenho em escala** da Cliff: pinos elétricos, posição do pino central, altura real
   do flange. Sem isso, o footprint é provisório.
2. Footprint `Cliff_FCR7370_S16N-2PC` e símbolo no `PRISMA.kicad_sym`.
3. `esquema_principal.py`: J1–J5 com o FCR7370. ERC.
4. `placa_principal.py`: bornes em x 8–72; divisores, referência e U1 reorganizados; `pads_hv` com os
   pads dos bornes; nada de espaçador no furo da ilha.
5. `gerar_pcb.py`: rota, potência, serigrafia, DRC (0 erros, paridade), `fabricar.py`.
6. `volumes.py` → `volumes.scad` com a placa nova, e `caixa.scad` com vão de 25 mm, furos de 11,5 mm,
   berço só do pack e apoio dos flanges. Rodar de novo a conferência e a `conferencia_pecas`.
7. Documentos: LEIAME e REV da placa, LEIAME da caixa (fixação, lista de compra), roadmap.

**Firmware:** não muda. O mapa de canais é o mesmo (canais 0–3: L1–N, L2–N, L3–N, PE–N).

## Pendências [conferir]

- Desenho em escala do FCR7370 (pinos elétricos, pino central, nível X até os pinos).
- Se o "1 kV CAT III" da Cliff vale para o conjunto montado na placa, e qual distância a Cliff pede
  entre bornes vizinhos.
- Cores: só há quatro (preto, vermelho, verde, azul).
- Força de encaixe e de retirada sobre a solda, com o apoio da caixa.
