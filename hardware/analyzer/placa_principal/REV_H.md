# Revisão H — bornes na lateral esquerda, sensores na lateral direita

**Pedido do usuário (2026-12-16):** abas de proteção nas pontas da fileira de bornes e os bornes na
**lateral** da caixa, não em cima: tensão de um lado e corrente do outro. Decisões tomadas na conversa:

- **Tensão na face esquerda, com 4 bornes:** L1, L2, L3 e N. **Sai o PE.** A borda esquerda da ilha tem
  ≈ 50 mm úteis (entre o fosso e o canto da placa), e 5 bornes a 16 mm pedem 76 mm.
- **Corrente na face direita:** os 4 M8 vão numa **placa de sensores** separada, de pé no vão entre as
  placas, ligada à principal por um **cabo plano**. Um M8 de 90° soldado na placa principal ficou de
  fora: o desenho do Phoenix 1526169 (SACC-DSIV-M8FS-4CON-L90) não pôde ser lido daqui, e a placa
  separada usa o mesmo M8 de pinos retos da rev G, com o footprint já conferido.
- **Botão liga/desliga na face de cima.**

O que **não** muda: a ilha, o fosso e a barreira reforçada, o ADC de tensão e os isoladores, as proteções e
filtros das entradas de corrente, a alimentação, as bordas da frente e a profundidade da caixa (47,6 mm).

## Placa principal

Coordenadas da placa (vista pela face dos componentes, como no `placa_principal.py`). Na caixa (vista F),
x é o mesmo e y = 104 − y da placa.

### Bornes

| Borne | y na placa (mm) | y na caixa (mm) | Rede |
|---|---|---|---|
| J2 — L1 | 97 | 7 | `/L1_IN` |
| J3 — L2 | 81 | 23 | `/L2_IN` |
| J4 — L3 | 65 | 39 | `/L3_IN` |
| J1 — N | 49 | 55 | `/GND_ISO` |

- Mesmo borne da rev G (Cliff FCR7370), na **face de baixo**, com o flange 0,6 mm além da borda
  esquerda (x = −0,6) e a gola para fora: girado 90° e espelhado pela face de baixo. Os pads ficam em
  x 6,5–17,9.
- **Passo de 16 mm:** 3,8 mm entre os pads de bornes vizinhos, como na rev G.
- **Limites da borda:** o N fica junto do fosso, com os pads a partir de y 42,9, dentro da ilha (y > 42). Os
  pads do L1 vão até y 103,1 (borda em 104; folga mínima de cobre até a borda: 0,4 mm).
- **Furo da ilha (H3):** continua fora; o borne do L1 ocupa o canto.

### Divisores e referência

- Cada divisor é uma **fileira** à direita do borne da fase, na altura do eixo dele: MELF 1 a 4 em
  x 23,5–46,3 (passo de 7,6 mm) e a perna baixa de 2,10 kΩ em linha, em x 52,5. As fileiras ficam a
  16 mm umas das outras: entre elas cabem as áreas sem plano (3 mm de cada lado dos pads de alta tensão).
- A fileira do L3 (y 65) termina a 2,2 mm dos filtros do U1 (x 56), que ficam como estavam.
- A referência (U2, RN1, R34, C10, C11) fica onde estava na rev G, em x 24–37 e y 47–56, à direita do
  borne do N; o NTC (TH1) foi para (41; 55,6), junto dela.
- **Áreas de alta tensão:** um retângulo para o borne e outro para o divisor de cada fase (L1, L2, L3).

### Canal 3 do ADC de tensão

Sem o PE, o canal 3 fica **em curto** (AIN3P e AIN3N no GND_ISO), como os canais 6 e 7. Saem o borne J5 e as
peças do divisor e do filtro do PE: R22–R28 e C4. A numeração pula essas referências, para as outras peças
manterem as suas.

### Entradas de corrente

Os M8 J6–J9 saem da placa. No lugar deles entra o **J6**: conector de 2 × 8 pinos de 1,27 mm (padrão do Samtec
FTSH-108-01-L-DV-K, com chave), SMD, na **face de baixo**, em (154, 88), comprido em y. Na caixa, o plugue do
cabo fica acima da parede do berço (z ≥ 24,5) e fora do pack. As proteções (ESD), a polarização de 100 kΩ e
os filtros continuam onde estavam. J7–J9 ficam sem uso na numeração.

Pinos do cabo (iguais nas duas pontas):

| Pinos | Sensor | 1.º / 2.º / 3.º / 4.º pino |
|---|---|---|
| 1–4 | IA | `IA_P`, `IA_M`, `ID1`, GND |
| 5–8 | IB | `IB_P`, `IB_M`, `ID2`, GND |
| 9–12 | IC | `IC_P`, `IC_M`, `ID3`, GND |
| 13–16 | IN | `IN_P`, `IN_M`, `ID4`, GND |

Num cabo plano, o fio *n* é o pino *n*: o + e o − de cada sensor ficam lado a lado e o GND separa um
sensor do outro.

## Placa de sensores (nova)

Pasta [`../placa_sensores/`](../placa_sensores/), scripts `esquema_sensores.py` e `placa_sensores.py`.

- **64 × 16 mm, 2 camadas**, GND nas duas faces. Fica de pé no vão, paralela à parede direita, com os M8
  (face F) virados para a parede.
- **M8:** os mesmos da rev G (Phoenix SACC-DSI-M8FS-4CON-L180, código A, montagem por trás). Ficam a cada
  16 mm, com IA em cima e IN embaixo. A **porca** de cada um prende a placa na parede; a placa não tem furos.
- **J5:** o mesmo conector de 1,27 mm, na face B, entre os pinos do IB e do IC. Os pinos de GND dele ficam
  numa fileira entre pinos de sinal, onde o plano não entra: cada um tem uma trilha curta e uma via aos
  planos.
- **Cabo:** plano, de 1,27 mm, com IDC nas duas pontas, pino a pino (Samtec FFSD-08-D, ≈ 100 mm).

## Caixa

- **Face esquerda:** 4 rasgos de 11,5 mm para as golas, abertos para trás e fechados pelas linguetas da tampa
  (a gola de 14 mm não entraria num furo redondo com a placa descendo reta; a rev G tinha o mesmo defeito), com as gravações L1, L2, L3, N e "CAT III 300 V".
  **Abas de proteção** nas duas pontas da fileira: paredes de 2,5 mm, de pé, da frente até a tampa, que
  passam 1,4 mm além da ponta das golas. A de cima continua a face de cima; a de baixo fica 2 mm abaixo da
  gola do N.
- **Face direita:** 4 furos de 12,4 mm para os M8, em y 35, 51, 67 e 83 e z 24,5, com as gravações IA, IB, IC
  e IN. A placa de sensores fica a 8 mm da parede.
- **Face de cima:** o botão (furo de 8,2 mm) em x 164, z 27,5. Fica fora do plugue do cabo, acima do braço
  do berço e a 0,3 mm do espaçador do furo de cima à direita.
- **Tampa:** sem os furos dos M8; 4 linguetas fecham os rasgos dos bornes.
- **Berço:** o braço de baixo desce pela parede da direita e passa abaixo da placa de sensores (y ≥ 92,5).

## Firmware e app

- **Firmware:** não muda. O canal 3 de tensão continua com o nome `VPE` no protocolo; em curto, ele lê só o
  offset. Ficou anotado em `pq_core.h` e `analyzer_acq.h`.
- **App:** saiu o aviso de tensão neutro–terra (`wire.pe`) do `analyzer_diagnostics.py`, que não tem mais o
  que medir.

## Pendências [conferir]

- Pinagem e altura do Samtec FTSH-108-01-L-DV-K contra o footprint `PinHeader_2x08_P1.27mm_Vertical_SMD`, e
  que o cabo FFSD-08-D escolhido liga pino 1 com pino 1.
- Corpo do M8 entre a placa de sensores e a parede (8 mm, o mesmo da tampa na rev G) e o aperto da porca na
  parede de 2,5 mm.
- O fio do botão: o J13 fica na face de cima da placa principal, na borda direita, e o botão no vão.
- As pendências da rev G sobre o FCR7370 (desenho em escala, distância entre bornes, cores).

## Estado

Feito em 2026-12-16:

- **Placa principal:** gerada e instalada; 202 peças, ERC só com avisos de biblioteca, DRC sem erros, tudo
  conectado e em paridade com o esquema (sobram os 2 avisos de serigrafia do ESP32-S3, como na rev G). A rota
  precisa do Freerouting 2.6.0: com o 2.5.0 ficam 107 ligações sem rota.
- **Placa de sensores:** gerada e instalada; 64 × 16 mm, 2 camadas, DRC sem erros nem avisos.
- **Caixa:** `volumes.scad` refeito (280 volumes da placa); `conferencia`, `conferencia_pecas` e
  `conferencia_v0` vazias na primeira rodada; STLs e imagens refeitos, com as duas faces laterais.
- **Firmware e app:** comentários do VPE e o aviso `wire.pe` retirado; os 18 testes do diagnóstico passam.

Falta o que é físico: o conector Samtec e o cabo, a amostra do borne, imprimir a faixa de teste e a caixa.
