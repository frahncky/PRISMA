# Chicotes internos do PRISMA ANALYZER

Os bornes e os M8 ficam presos na parede da caixa impressa ([LEIAME.md](LEIAME.md)) e chegam à placa 02 rev B por fios curtos. As posições abaixo estão em vista de frente: mm a partir do canto de fora, em cima à esquerda; z é a profundidade a partir da face da frente. Elas saem do [caixa.scad](caixa.scad) e do `placa_02b.py`, com a placa 02 girada 90° no sentido horário: x da caixa = 124 − y da placa; y da caixa = 35 + x da placa.

## Fio para todos: PTFE 600 V

Os dois chicotes passam dentro da mesma caixa, perto da parte ligada à rede. Por isso todo fio interno precisa de isolação para **600 V ou mais**, inclusive o do M8, que é de sinal. Um fio de sinal com isolação comum, encostado num fio de fase, deixaria de ser separado da rede.

- **Recomendado:** fio de PTFE MIL-W-16878/4 (tipo E): 600 V, 200 °C e isolação fina, o que ajuda a caber no JST.
- **Alternativa:** UL 1015 (600 V, PVC), só para os bornes. No JST ele fica grosso demais.

## Bornes → placa 02 (lado da rede)

Faston fêmea de 4,8 × 0,8 mm, **totalmente isolado** (capa de náilon), para fio de 0,5 a 1,5 mm². Ele vai na lingueta do SEB 2610 F4,8. Na placa, o fio de 0,5 mm² (AWG 20) é soldado na ilha J1–J5.

| Borne (face de cima) | x do borne | Ilha | x da ilha (y = 43) | Cor | Corte |
|---|---|---|---|---|---|
| L1 | 26 | J2 | 108 | vermelho | 150 mm |
| L2 | 45 | J3 | 92 | preto | 120 mm |
| L3 | 64 | J4 | 76 | cinza | 80 mm |
| N | 83 | J1 | 44 | azul | 110 mm |
| PE | 102 | J5 | 60 | verde/amarelo | 110 mm |

- **Comprimentos:** caminho em ângulo reto mais cerca de 30 mm de folga. A lingueta termina em y ≈ 30 e z ≈ 50; a ilha fica em z ≈ 73.
- **Ordem cruzada:** a ordem no painel é a de costume (L1, L2, L3, N, PE da esquerda para a direita). Na placa, as ilhas ficam na ordem N, PE, L3, L2, L1, por isso os fios se cruzam. Isso não é problema, porque cada fio tem isolação de 600 V. Prenda o feixe com abraçadeira para os fios não encostarem nos componentes.
- **Caminho:** os fios contornam a borda de cima da chapa V-0 e ficam na região da rede (y < 117).

## M8 → JST PH da placa 02 (lado do sistema)

Ligação direta, pino a pino. As cores seguem o padrão dos cabos M8 de 4 vias (IEC 60947-5-2), as mesmas do cabo do sensor.

| Pino M8 = pino JST | Sinal | Cor |
|---|---|---|
| 1 | sinal + | marrom |
| 2 | sinal − | branco |
| 3 | ID (1-Wire da EEPROM do sensor) | azul |
| 4 | GND / blindagem | preto |

Os 4 M8 ficam soldados na **placa 03, o adaptador dos M8** ([03_adaptador_m8](../03_adaptador_m8/LEIAME.md)): uma tira de 70 × 22 mm, com passo de 18 mm, com um JST PH de 4 vias atrás de cada M8. Cada canal é um **cabo JST–JST, pino a pino**, da placa 03 até a placa 02:

| M8 (lateral esquerda) | y do M8 (z = 40) | JST da placa 03 | JST da placa 02 (x ≈ 12) | Cabo |
|---|---|---|---|---|
| I1 | 129 | J2 | J6 (IA), y 128 a 134 | 80 mm |
| I2 | 147 | J4 | J7 (IB), y 144 a 150 | 80 mm |
| I3 | 165 | J6 | J8 (IC), y 160 a 166 | 80 mm |
| IN | 183 | J8 | J9 (IN), y 176 a 182 | 80 mm |

- **Nas duas pontas:** carcaça JST PHR-4 com contatos SPH-002T-P0.5L (AWG 24 a 28, isolação de 0,9 a 1,5 mm de diâmetro) **[conferir no catálogo da JST]**. Fio de PTFE tipo E AWG 24, com ≈ 1,1 mm de diâmetro.
- **Lado do M8:** o 1694376 não tem copo para fio; ele tem 4 pinos de Ø 0,6 mm para solda em placa, num círculo de ≈ Ø 3,4 mm. Por isso vai soldado na placa 03 (decisão do usuário, 2026-12-06). A placa 03 fica presa só pelos M8, que passam pela parede e apertam com a porca por fora.
- **Pinagem do M8** (datasheet, vista pelo lado fêmea, ou seja, de fora da caixa): 4 em cima à esquerda, 2 em cima à direita, 3 embaixo à esquerda, 1 embaixo à direita. Vista por trás, pelo lado dos pinos, ela fica espelhada: 2 em cima à esquerda e 4 em cima à direita.
- Torça juntos os fios 1 e 2 (sinal + e −), com cerca de 1 volta a cada 10 mm. O sinal do Rogowski é de microvolts a milivolts.
- O pino 1 do JST fica em cima, porque a placa está girada. Os 4 JST ficam na frente dos M8, na metade do sistema (y > 117), longe dos fios da rede.
- **Carcaça do M8:** é metal acessível por fora, ligado só ao lado do sistema. A separação da rede é a da barreira da placa 02 (ISO7762 e isoladores), a mesma que protege o USB-C. Não ligue a carcaça a nada do lado da rede.

## Chapa V-0: recorte para os fios dos M8

A chapa V-0 (1,5 mm, 120 × 160 mm) fica na frente da placa 02, presa nos 4 parafusos dela com espaçadores de cerca de 20 mm **[conferir com o componente mais alto]**. Ela precisa de um **recorte de 26 × 70 mm no canto de baixo à esquerda** (x 4 a 30, y 125 a 195) para os fios dos M8 chegarem aos JST. O recorte fica todo na metade do sistema, então a região da rede continua coberta.

## Placa 04 (áudio) → Raspberry Pi 5

A [placa 04](../04_audio/LEIAME.md) fica na faixa de baixo da frente (x 100–160, y 175–197, z ≈ 9). Ela leva 2 cabos, os dois em fio de PTFE tipo E AWG 24, pela regra do começo deste arquivo:

| Cabo | De | Para | Corte |
|---|---|---|---|
| I2S, 8 vias | J1 da placa 04 (JST PH, x ≈ 106–125) | conector de 40 pinos do Pi, fios Dupont avulsos | ≈ 150 mm **[conferir com o Pi montado]** |
| alto-falante, 2 vias | J2 da placa 04 (JST PH, x ≈ 149) | terminais do alto-falante (x 190, y 190), soldados | ≈ 70 mm, torcido |

| J1 | Sinal | Pino do Pi | Cor |
|---|---|---|---|
| 1 | +5V | 2 ou 4 (o que a tela deixar livre) | vermelho |
| 2 | GND | 39 | preto |
| 3 | +3V3 | 1 | laranja |
| 4 | BCLK (GPIO 18) | 12 | amarelo |
| 5 | LRCLK (GPIO 19) | 35 | verde |
| 6 | DIN do amplificador (GPIO 21) | 40 | azul |
| 7 | SD do microfone (GPIO 20) | 38 | branco |
| 8 | AMP_SD (GPIO 16) | 36 | cinza |

- O cabo sobe pela metade direita da caixa (x > 127), longe da região da rede da placa 02 (x < 124, y < 117).
- BCLK passa de 3 MHz. Mantenha o fio do GND junto dos sinais, no mesmo feixe.

## Pendências

- [x] Ligação aos pinos do M8: placa 03 (adaptador), decisão do usuário em 2026-12-06.
- [ ] Conferir na peça, com o multímetro, a pinagem do footprint do M8 antes de fabricar a placa 03 (ver o LEIAME dela).
- [ ] Conferir o contato JST PH para o fio de PTFE AWG 24.
- [ ] Medir a altura do componente mais alto da placa 02 para definir o espaçador da chapa V-0.
- [ ] Medir o corte do cabo I2S com o Pi montado nas costas da tela.
