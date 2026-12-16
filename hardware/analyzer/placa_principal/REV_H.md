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

**Depois, no mesmo dia:** "o plug deve ficar dentro e não externo no case". Os bornes e os M8 ficam **embutidos**:
o plugue entra na caixa, que continua com 184 mm de largura, sem nada saltado. As abas saíram (ver "Caixa").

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

- Mesmo borne da rev G (Cliff FCR7370), na **face de baixo**, com o flange **12,5 mm para dentro** da borda
  esquerda (x = 11,9) e a gola virada para a parede: girado 90° e espelhado pela face de baixo. Os pads ficam em
  x 19–30,4. Na caixa, a ponta da gola fica 1 mm para dentro da face de fora (`BORNE_DENTRO` no
  `placa_principal.py`, `borne_dentro` no `caixa.scad`).
- **Passo de 16 mm:** 3,8 mm entre os pads de bornes vizinhos, como na rev G.
- **Limites da borda:** o N fica junto do fosso, com os pads a partir de y 42,9, dentro da ilha (y > 42). Os
  pads do L1 vão até y 103,1 (borda em 104; folga mínima de cobre até a borda: 0,4 mm).
- **Furo da ilha (H3):** continua fora; o borne do L1 ocupa o canto.

### Divisores e referência

- Cada divisor fica à direita do borne da fase, em **U**: com o borne 12,5 mm mais para dentro, a fileira reta
  não cabia antes dos filtros do U1. O MELF 1 fica deitado, 2,45 mm acima ou abaixo do eixo (pads em
  x 33,4 e 38,3); os MELF 2 e 3, de pé no eixo, em x 41,8 e 47,3; o MELF 4, deitado como o 1 (pads em
  x 50,9 e 55,8); e a perna baixa de 2,10 kΩ, de pé em x 55,75, 3,7 mm além do MELF 4. No L2 o U é
  espelhado, com a perna embaixo, longe do R35 e do R36. Os pads de redes diferentes ficam a 2,75 mm ou
  mais.
- As trilhas do divisor (0,5 mm, na face de cima, entre os pads da mesma rede, e da entrada até o pad do
  borne) já saem do `placa_principal.py`, como as que ligam os 6 pads de cada borne na face de baixo.
- Os filtros do U1 ficam como estavam. As fileiras ficam a 16 mm umas das outras: entre elas cabem as
  áreas sem plano (3 mm de cada lado dos pads de alta tensão).
- A referência (U2, RN1, R34, C10, C11) foi 12,5 mm para a direita, com o borne do N: x 37–48,5 e
  y 47–56; o NTC (TH1) foi para (53,5; 55,6), junto dela.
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
  16 mm, com IA em cima e IN embaixo. Sem porca: a placa desce reta em duas guias da caixa (ver "Caixa");
  ela não tem furos.
- **J5:** o mesmo conector de 1,27 mm, na face B, entre os pinos do IB e do IC. Os pinos de GND dele ficam
  numa fileira entre pinos de sinal, onde o plano não entra: cada um tem uma trilha curta e uma via aos
  planos.
- **Cabo:** plano, de 1,27 mm, com IDC nas duas pontas, pino a pino (Samtec FFSD-08-D, ≈ 100 mm).

## Caixa

- **Face esquerda:** os bornes ficam **embutidos**. O flange fica 12,5 mm para dentro da parede, encostado num
  **bloco** da caixa, que vai da parede até ele, com um canal em U, aberto para trás, para cada gola; o bloco
  segura o puxão do plugue. A ponta da gola fica 1 mm para dentro da face de fora. A parede tem 4 rasgos de
  11,5 mm, abertos para trás e fechados pelas linguetas da tampa (a placa desce reta, com as golas nos canais;
  a rev G tinha o defeito dos furos redondos), e as gravações L1, L2, L3, N e "CAT III 300 V".
  As **abas de proteção** da primeira versão saíram: com os bornes embutidos, a própria caixa os protege.
- **Face direita:** os M8 ficam no fundo de um **rebaixo** de 62 × 14 mm, com 10,5 mm de fundo, em y 35, 51,
  67 e 83 e z 24,5; a ponta da rosca fica 3 mm para dentro da face de fora. Sem porca, que não giraria no
  rebaixo: a placa de sensores, 8 mm atrás da parede do rebaixo, desce reta em duas guias da caixa, com as
  roscas em rasgos em U de 12,4 mm; as guias seguram o puxão e o empurrão. Gravações IA, IB, IC e IN.
- **Face de cima:** o botão (furo de 8,2 mm) em x 164, z 27,5. Fica fora do plugue do cabo, acima do braço
  do berço e a 0,3 mm do espaçador do furo de cima à direita.
- **Tampa:** sem os furos dos M8; 4 linguetas fecham os rasgos dos bornes.
- **Berço:** o pack foi 8 mm para a esquerda (x 104–141), longe do plugue do cabo da placa de sensores; o
  braço de baixo desce pela parede da direita e passa abaixo da guia de baixo (y ≥ 94).

## Firmware e app

- **Firmware:** não muda. O canal 3 de tensão continua com o nome `VPE` no protocolo; em curto, ele lê só o
  offset. Ficou anotado em `pq_core.h` e `analyzer_acq.h`.
- **App:** saiu o aviso de tensão neutro–terra (`wire.pe`) do `analyzer_diagnostics.py`, que não tem mais o
  que medir.

## Pendências [conferir]

- Pinagem e altura do Samtec FTSH-108-01-L-DV-K contra o footprint `PinHeader_2x08_P1.27mm_Vertical_SMD`, e
  que o cabo FFSD-08-D escolhido liga pino 1 com pino 1.
- Corpo do M8 entre a placa de sensores e a parede do rebaixo (8 mm, o mesmo da tampa na rev G), o encaixe da
  placa nas guias e se a porca do plugue da pinça gira com os dedos dentro do rebaixo.
- Com os cabos de tensão comprados: se a luva do plugue entra toda na gola embutida.
- O fio do botão: o J13 fica na face de cima da placa principal, na borda direita, e o botão no vão.
- As pendências da rev G sobre o FCR7370 (desenho em escala, distância entre bornes, cores).

## Estado

Feito em 2026-12-16, já com os conectores embutidos:

- **Placa principal:** gerada e instalada de novo, com os bornes 12,5 mm para dentro e os divisores em U; 202
  peças, ERC só com avisos de biblioteca, DRC sem erros, tudo conectado e em paridade com o esquema (sobram
  os 2 avisos de serigrafia do ESP32-S3, como na rev G). A rota (1561 trilhas e 301 vias) precisa do
  Freerouting 2.6.0: com o 2.5.0 ficam 107 ligações sem rota.
- **Placa de sensores:** a mesma; 64 × 16 mm, 2 camadas, DRC sem erros nem avisos. Na caixa, só mudou de lugar.
- **Caixa:** sem as abas, com o bloco dos bornes, o rebaixo e as guias dos M8 e o pack mais à esquerda;
  `volumes.scad` refeito (280 volumes da placa); `conferencia`, `conferencia_compras`, `conferencia_pecas` e
  `conferencia_v0` vazias; STLs e imagens refeitos, com as duas faces laterais.
- **Firmware e app:** comentários do VPE e o aviso `wire.pe` retirado; os 18 testes do diagnóstico passam.

Falta o que é físico: o conector Samtec e o cabo, a amostra do borne, imprimir a faixa de teste e a caixa.
