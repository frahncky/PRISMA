# Estudo: tela de 7" e placa de medição encaixada no Pi 5

**Decisões do usuário (2026-12-10):**

- a tela é a **Raspberry Pi Touch Display 2 de 7"**, e não a de 10,1";
- passa a haver **uma placa própria só**: a de medição, com o ESP32-S3 soldado e encaixada como HAT na barra de 40 pinos do Pi 5;
- a alimentação passa a ser comprada (UPS com 18650) e substitui a placa 01.

Este estudo verifica se tudo isso cabe numa caixa e de que tamanho. É só um modelo de volumes ([conceito_hat_7.scad](conceito_hat_7.scad)), não uma peça para imprimir. A caixa atual ([caixa.scad](caixa.scad), [LEIAME.md](LEIAME.md)) ainda é a da tela de 10,1" com as placas 01 e 02, e não foi mudada.

```sh
openscad conceito_hat_7.scad                                  # caixa translúcida com tudo dentro
openscad -D explodir=1 -D caixa_alpha=0 conceito_hat_7.scad   # camadas afastadas
openscad -D mostrar=1 -D caixa_alpha=0 conceito_hat_7.scad    # só a tela e a camada do Pi
```

| Por fora | Camada do Pi, vista por trás | Camadas, vistas por trás |
|---|---|---|
| ![caixa por fora](img/conceito_hat_7_frente.png) | ![camada do Pi](img/conceito_hat_7_camada_pi.png) | ![camadas afastadas](img/conceito_hat_7_explodido.png) |

<sub>Na vista por trás, a esquerda e a direita ficam trocadas. Verde: Pi 5 com o cooler e a barra de 40 pinos (preta). Amarelo: bateria. Azul: módulo UPS. Vermelho: lado da rede da placa de medição e os bornes. Laranja: chapa V-0.</sub>

## Resultado

| | Hoje (10,1", placas 01 e 02) | Este estudo (7", uma placa no Pi) |
|---|---|---|
| Caixa (L × A × P) | 254 × 173 × 68 mm | **196 × 127 × 62 mm** |
| Volume | 2,99 L | **1,54 L** (−48 %) |
| Placas próprias | 4 (01, 02, 03 e 04) | **1** |
| Cabos entre placas | J10–J8 (SPI de 16 MHz, 80 mm), M8, I2S | nenhum (só os fios dos bornes e dos M8) |

A tela fica deitada, com 1280 × 720 pixels, perto dos 1280 × 800 para os quais o painel do app foi feito.

## Medidas usadas

| Peça | Medida | Fonte |
|---|---|---|
| Tela 7" | 120,24 × 189,32 mm, 14,92 mm de espessura sem a película; área visível 155,36 × 87,74 mm; 2,4 W (backlight 5 V / 450 mA) | product brief RP-010429, "Specification" e "Physical specification" |
| Furos do Pi nas costas da tela | 58 × 49 mm, centrados na largura; o primeiro a 68 mm da borda da chapa de trás | idem |
| Abas de fixação da tela | 140 × 70,71 mm entre furos | idem; a posição no comprimento é **[conferir]** |
| Pi 5 | 85 × 56 mm; furos Ø 2,7 a 3,5 mm das bordas (58 × 49); barra de 40 pinos centrada entre os furos de um lado; USB e Ethernet passam 3 mm da borda | desenho mecânico RP-008347 |
| Active Cooler | 63,5 × 42,5 mm, 13,7 mm de altura | product brief RP-008188 |
| Vão entre o Pi e o HAT | no mínimo 15 mm; 16 mm é o ideal com o Active Cooler. O estudo usa **18 mm**, porque a placa cobre as USB e a Ethernet do Pi (≈ 16 mm de altura) **[conferir]** | HAT+ RP-008281, cap. 7 |

## Camadas, da frente para trás

| z (mm) | O quê |
|---|---|
| 0–2,5 | parede da frente, com a janela da área visível |
| 2,5–17,4 | tela; a chapa de trás fica a 8,5 mm do vidro **[conferir]** e os espaçadores do Pi vão até 14,92 mm **[conferir]** |
| 17,4–34,6 | Pi 5 (placa de 1,6 mm) com o Active Cooler e as USB; ao lado, a bateria e o UPS |
| 37,0–38,6 | placa de medição, 18 mm acima da placa do Pi |
| 38,6–41,1 | componentes da placa, do lado de trás (o mais alto, o MELF dos divisores, tem 2,3 mm) |
| 41,6–55,6 | bornes e M8, com eixo em z = 48,6, 0,5 mm acima dos componentes |
| 56,6–58,1 | chapa V-0 atrás do lado da rede |
| 59,5–62 | parede de trás |

## Disposição, vista de frente

| Peça | Onde (mm, canto de cima à esquerda da caixa) | Por quê |
|---|---|---|
| Pi 5 | x 74,3–162,3, y 35,5–91,5; barra de 40 pinos embaixo, USB e Ethernet à direita | os furos da tela fixam a posição. A outra montagem possível é a mesma girada 180°, e o lado da rede iria para a direita |
| Barra de 40 pinos | x 81,4–132,2, y ≈ 88 | é onde a placa de medição encaixa (barra fêmea alta na face da frente dela) |
| Placa de medição | 186 × 118 mm: a [placa 02 rev C](../02_medição/LEIAME.md) | ocupa toda a área atrás da tela |
| Lado da rede | x 5–67 (≈ 62 mm de largura), à esquerda | à esquerda do Pi sobra uma faixa de ≈ 70 mm; a barreira de 7,2 mm termina na borda do Pi |
| Lado do sistema | x 74–191, sobre o Pi | sobra área: ADC das correntes, ESP32-S3 e a barra fêmea |
| ESP32-S3-WROOM-1 | x 92–110, y 4,5–30, antena na borda de cima | entre a medição de corrente e os isoladores, fora do Pi |
| Bornes (L1, L2, L3, N, PE) | parede da esquerda, passo de 19 mm, atrás da placa | do lado da rede; na face de cima só cabem 62 mm, pouco para 5 bornes |
| M8 (IA, IB, IC, IN) | parede de **cima**, x 134–182, passo de 16 mm | logo acima dos JST da placa: entradas de corrente curtas, longe do Pi e do conversor do UPS |
| Bateria 1S2P | camada do Pi, à esquerda, entre as abas da tela | é a única área livre que tem a altura de uma 18650 (≈ 24 mm entre a chapa da tela e a placa de medição) |
| Módulo UPS | camada do Pi, faixa de 85 × 28 mm embaixo do Pi **[escolher o módulo]** | ao lado da USB-C do Pi; a entrada USB-C de carga fica na parede de baixo, longe dos bornes |
| Ventilação | paredes de cima e de baixo, na camada do Pi, x 84–186 | do lado do sistema, longe da rede |

## O que o estudo mudou na proposta

1. **O UPS não cabe embaixo do Pi.** Na Touch Display 2, o Pi é parafusado direto nos espaçadores da tela. Por isso o UPS e a bateria ficam ao lado dele, na mesma camada. A ligação pode ir à USB-C do Pi ou, pela placa de medição, aos pinos de 5 V da barra (o HAT+ chama isso de "Power HAT+" e pede pelo menos 3 A a 5,1 V; 5 A é o recomendado).
2. **O cabo de alimentação da tela usa os pinos 2 (5 V) e 6 (GND) da barra**, que ficam ocupados pela placa de medição. Ela precisa repassar 5 V e GND num conector de 3 vias para esse cabo.
3. **O lado da rede tem de caber em ≈ 62 mm** (hoje tem 78,6 mm) para nada do Pi ficar embaixo dele. Se não couber, a sobreposição pede uma película isolante na face da frente desse lado. O vão de 16 mm no ar é bem maior que a distância de isolação, mas isso precisa ser conferido na IEC 61010-1.
4. **Os bornes vão para a parede da esquerda e definem a profundidade.** Com bornes de painel atrás da placa, a caixa fica com 62 mm. Com bornes soldados na placa, ficaria perto de 54 mm.
5. **Sobram só 4,3 mm entre o cooler e a placa de medição** (2,3 mm com o vão de 16 mm). A entrada de ar do ventilador fica quase fechada. É preciso ventilar a camada do Pi e medir a temperatura do Pi com a caixa fechada; se não bastar, furar a placa sobre o ventilador (a área sobre o cooler só tem trilhas e peças SMD).

## O que a placa de medição (rev C) mudou no estudo (2026-12-10)

A [placa 02 rev C](../02_medição/LEIAME.md) foi desenhada com as medidas deste estudo. Ao encaixar as peças, três coisas mudaram:

1. **Os M8 foram para a parede de cima.** A medição de corrente ficou no canto de cima da placa, fora do Pi, longe do conversor do UPS (embaixo) e do PMIC do Pi. Os JST de 90° ficam logo abaixo dos M8, e o chicote tem poucos centímetros.
2. **Os conectores de painel ficaram 4 mm mais para trás.** Os divisores ficam embaixo dos bornes, e os MELF têm 2,3 mm de altura; o estudo deixava só 2 mm. Agora há 0,5 mm acima de uma peça de 2,5 mm.
3. **O vão entre o Pi e a placa subiu para 18 mm [conferir].** A placa cobre as USB e a Ethernet do Pi, que têm ≈ 16 mm. Sem peças de furo passante sobre essa área nem sobre o cooler (só a barra de 40 pinos), a face de baixo da placa fica lisa ali.

A caixa passou de 58 para 62 mm de profundidade.

## A conferir

- [ ] Profundidade da tela: 8,5 mm até a chapa de trás e 14,92 mm até os espaçadores, lidas no desenho do product brief (as cotas laterais não dizem a que ponto vão).
- [ ] Posição das abas de fixação da tela ao longo do comprimento (18,21 mm da borda da chapa, lido no desenho).
- [ ] Escolher o módulo UPS (5 V / 5 A, 1S2P de 18650) e conferir se ele cabe em 85 × 28 × 15 mm.
- [ ] Altura real dos componentes da placa de medição e o tipo de borne (de painel ou de placa).
- [ ] Altura das USB e da Ethernet do Pi 5 (o estudo usa 15,5 mm) e, com ela, o vão entre as placas: 18 mm no estudo.
- [ ] Barra fêmea 2 × 20 para esse vão (corpo alto ou barra comum com extensor).
