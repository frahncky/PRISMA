# Chicotes internos do PRISMA ANALYZER

Os bornes e os M8 ficam presos na parede da caixa impressa ([LEIAME.md](LEIAME.md)) e chegam à placa 02 rev B por fios curtos; a placa 02 e a placa 01 se ligam por um cabo 2×8, e a placa 01 recebe a bateria e o botão de painel. As posições abaixo estão em vista de frente: mm a partir do canto de fora, em cima à esquerda; z é a profundidade a partir da face da frente. Elas saem do [caixa.scad](caixa.scad), do `placa_02.py` e do `placa_01.py`, com a placa 02 girada 90° no sentido horário (x da caixa = 124 − y da placa; y da caixa = 6,5 + x da placa) e a placa 01 girada 180° (x da caixa = 249 − x da placa; y da caixa = 104 − y da placa).

## Fio para todos: PTFE 600 V

Os chicotes passam dentro da mesma caixa, perto da parte ligada à rede. Por isso todo fio interno precisa de isolação para **600 V ou mais**, inclusive o do M8, que é de sinal. Um fio de sinal com isolação comum, encostado num fio de fase, deixaria de ser separado da rede.

- **Recomendado:** fio de PTFE MIL-W-16878/4 (tipo E): 600 V, 200 °C e isolação fina, o que ajuda a caber no JST.
- **Alternativa:** UL 1015 (600 V, PVC), só para os bornes. No JST ele fica grosso demais.

## Bornes → placa 02 (lado da rede)

Faston fêmea de 4,8 × 0,8 mm, **totalmente isolado** (capa de náilon), para fio de 0,5 a 1,5 mm². Ele vai na lingueta do SEB 2610 F4,8. Na placa, o fio de 0,5 mm² (AWG 20) é soldado na ilha J1–J5.

| Borne (face de cima) | x do borne | Ilha | x da ilha (y = 14,5) | Cor | Corte |
|---|---|---|---|---|---|
| L1 | 26 | J2 | 108 | vermelho | 180 mm |
| L2 | 45 | J3 | 92 | preto | 150 mm |
| L3 | 64 | J4 | 76 | cinza | 110 mm |
| N | 83 | J1 | 44 | azul | 140 mm |
| PE | 102 | J5 | 60 | verde/amarelo | 140 mm |

- **Comprimentos:** caminho em ângulo reto mais cerca de 30 mm de folga. A lingueta termina em y ≈ 30 e z ≈ 44, na frente da chapa V-0; a ilha fica em y = 14,5 e z ≈ 56.
- **Ordem cruzada:** a ordem no painel é a de costume (L1, L2, L3, N, PE da esquerda para a direita). Na placa, as ilhas ficam na ordem N, PE, L3, L2, L1, por isso os fios se cruzam. Isso não é problema, porque cada fio tem isolação de 600 V. Prenda o feixe com abraçadeira para os fios não encostarem nos componentes.
- **Caminho:** os fios sobem até a fresta de 4 mm entre a borda de cima da chapa V-0 e a parede, passam por ela e descem até as ilhas, sempre na região da rede (y < 88,5).

## M8 → JST PH da placa 02 (lado do sistema)

Ligação direta, pino a pino. As cores seguem o padrão dos cabos M8 de 4 vias (IEC 60947-5-2), as mesmas do cabo do sensor.

| Pino M8 = pino JST | Sinal | Cor |
|---|---|---|
| 1 | sinal + | marrom |
| 2 | sinal − | branco |
| 3 | ID (1-Wire da EEPROM do sensor) | azul |
| 4 | GND / blindagem | preto |

Os 4 M8 ficam soldados na **placa 03, o adaptador dos M8** ([03_adaptador_m8](../03_adaptador_m8/LEIAME.md)): uma tira de 70 × 22 mm, com passo de 18 mm, com um JST PH de 4 vias atrás de cada M8. Cada canal é um **cabo JST–JST, pino a pino**, da placa 03 até a placa 02:

| M8 (lateral esquerda) | y do M8 (z = 36) | JST da placa 03 | JST da placa 02 (x ≈ 12) | Cabo |
|---|---|---|---|---|
| I1 | 101 | J2 | J6 (IA), y 99,5 a 105,5 | 80 mm |
| I2 | 119 | J4 | J7 (IB), y 115,5 a 121,5 | 80 mm |
| I3 | 137 | J6 | J8 (IC), y 131,5 a 137,5 | 80 mm |
| IN | 155 | J8 | J9 (IN), y 147,5 a 153,5 | 80 mm |

- **Nas duas pontas:** carcaça JST PHR-4 com contatos SPH-002T-P0.5L (AWG 24 a 28, isolação de 0,9 a 1,5 mm de diâmetro) **[conferir no catálogo da JST]**. Fio de PTFE tipo E AWG 24, com ≈ 1,1 mm de diâmetro.
- **Lado do M8:** o 1694376 não tem copo para fio; ele tem 4 pinos de Ø 0,6 mm para solda em placa, num círculo de ≈ Ø 3,4 mm. Por isso vai soldado na placa 03 (decisão do usuário, 2026-12-06). A placa 03 fica presa só pelos M8, que passam pela parede e apertam com a porca por fora.
- **Pinagem do M8** (datasheet, vista pelo lado fêmea, ou seja, de fora da caixa): 4 em cima à esquerda, 2 em cima à direita, 3 embaixo à esquerda, 1 embaixo à direita. Vista por trás, pelo lado dos pinos, ela fica espelhada: 2 em cima à esquerda e 4 em cima à direita.
- Torça juntos os fios 1 e 2 (sinal + e −), com cerca de 1 volta a cada 10 mm. O sinal do Rogowski é de microvolts a milivolts.
- O pino 1 do JST fica em cima, porque a placa está girada. Os 4 JST ficam na frente dos M8, na metade do sistema (y > 88,5), longe dos fios da rede.
- **Carcaça do M8:** é metal acessível por fora, ligado só ao lado do sistema. A separação da rede é a da barreira da placa 02 (ISO7762 e isoladores), a mesma que protege o USB-C. Não ligue a carcaça a nada do lado da rede.

## Chapa V-0: recorte para os fios dos M8

A chapa V-0 (1,5 mm, 120 × 160 mm) fica na frente da placa 02, presa em 3 pontos. O componente mais alto embaixo dela é o J10 de 90° (5,1 mm, pelo modelo 3D do KiCad), então os espaçadores têm 8 mm **[conferir na placa montada]**:

- nos 2 parafusos da direita da placa, com espaçadores de 8 mm;
- em cima à esquerda, entre a coluna de fechamento da bacia e um espaçador liso de náilon de 8 mm, no parafuso de náilon que fecha a caixa ([LEIAME.md](LEIAME.md)).

O 4º furo da placa fica no recorte. Ela precisa de um **recorte de 26 × 70 mm no canto de baixo à esquerda** (x 4 a 30, y 96,5 a 166,5) para os fios dos M8 chegarem aos JST. O recorte fica todo na metade do sistema, então a região da rede continua coberta.

## Placa 02 (J10) → placa 01 (J8): cabo 2×8

Os dois são barras macho 2×8 de 2,54 mm, de 90°, na borda da placa, com a mesma pinagem: o fio sai do pino n do J10 e entra no pino n do J8 (tabela em "Interface com o ESP32-S3" no [LEIAME da placa 02](../02_medição/LEIAME.md)). O ESP32-S3 fica encaixado na placa 01, e as trilhas dela levam os sinais do J8 ao soquete.

| Ponta | Onde fica | Sai para |
|---|---|---|
| J10, borda da direita da placa 02, abaixo da ponta da nervura | pinos em x ≈ 117, y 129,5 a 147,3; o plugue vai até x ≈ 138,5 | a direita |
| J8, borda de baixo da placa 01 | pinos em x 140,6 a 158,4, y ≈ 97,4; o plugue vai até y ≈ 118,5 | baixo, de frente para a bateria |

- **Fio e carcaça:** 16 fios de PTFE tipo E AWG 26 (600 V, como os outros), crimpados em carcaça 2×8 de 2,54 mm nas duas pontas (tipo Dupont, contato para AWG 22 a 28) **[conferir o diâmetro da isolação no contato]**. Um cabo plano de 2,54 mm não serve: com 20,3 mm de largura, ele não dobra no vão.
- **Caminho:** do J10 para a direita, sobe pelo vão entre o plugue do J10 e o berço da bateria (x 138,5 a 153) e entra no J8 por baixo, na faixa entre a placa 01 e o berço (y 118,5 a 128). Corte de 80 mm.
- O SPI chega a 16 MHz: deixe os fios juntos, sem folga sobrando, com os dois GND (pinos 2 e 16) no meio do feixe.

## Placa 01: bateria, NTC e botão de painel

Os três entram pela borda de baixo da placa 01, com conector de 90°, de frente para a bateria.

| Conector | Onde fica (pinos) | Liga em | Fio | Corte |
|---|---|---|---|---|
| J3, XT30PW-M | x 165 e 170, y 92,5; o plugue vai até y 121 | XT30U-F do pack | os do próprio pack (silicone, AWG 18) | — |
| J4, JST PH 2 vias | x ≈ 177,6, y 98,7; o plugue vai até y 112 | NTC 103AT colado no pack | PTFE AWG 26 | 100 mm |
| J9, JST PH 2 vias | x ≈ 227,5, y 98,7; o plugue vai até y 112 | botão de painel da lateral direita (y 140, z 40): pino 1 = ~QON, pino 2 = GND | PTFE AWG 26 | 100 mm |

- **XT30:** o pack fica 7 mm abaixo do fim do plugue; os fios dobram nessa faixa e vão até a ponta do pack. Os fios do pack saem juntos de uma ponta (um deles corre colado ao pack).
- O botão liga o ~QON ao GND, em paralelo com o SW1 ("QON reset") da placa 01.

## Pendências

- [x] Ligação aos pinos do M8: placa 03 (adaptador), decisão do usuário em 2026-12-06.
- [ ] Conferir na peça, com o multímetro, a pinagem do footprint do M8 antes de fabricar a placa 03 (ver o LEIAME dela).
- [ ] Conferir o contato JST PH para o fio de PTFE AWG 24.
- [ ] Conferir na placa montada a altura do J10 (5,1 mm pelo modelo 3D), que define o espaçador de 8 mm da chapa V-0.
- [ ] Conferir o comprimento dos plugues de 90° (2×8 crimpado, XT30 com os fios e JST PH) além da borda das placas.
- [ ] Medir o corte do cabo I2S com o Pi montado nas costas da tela.
