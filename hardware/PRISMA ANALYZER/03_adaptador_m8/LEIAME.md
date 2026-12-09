# Placa 03: adaptador dos M8

**Decisão do usuário (2026-12-06):** os M8 de painel ficam soldados numa placa adaptadora. O conector escolhido, Phoenix SACC-DSI-M8FS-4CON-L180 (1694376), não tem copo para fio: ele tem 4 pinos de Ø 0,6 mm para solda em placa.

![placa 03 em 3D, face dos M8](3d.png)

<sub>Face dos M8. A biblioteca do KiCad não tem o modelo 3D do M8: aparecem só os furos.</sub>

## O que é

- **Placa:** uma tira de 2 camadas, 70 × 22 × 1,6 mm.
  - **Face de cima (lado da parede):** os 4 M8, I1, I2, I3 e IN, com passo de 18 mm.
  - **Face de baixo (para dentro da caixa):** um JST PH de 4 vias (B4B-PH-K) atrás de cada M8.
  - Não tem nenhum outro componente. ESD, filtro e polarização ficam na placa 02.
- **Fixação:** a placa fica presa só pelos M8. Cada um entra por dentro da caixa, passa pelo furo em "D" da lateral esquerda e aperta com a porca chata por fora.
  - O passo de 18 mm é o `m8_passo` do [caixa.scad](../caixa/caixa.scad). Com 16 mm, as porcas de M12 encostariam umas nas outras.
- **Ligação à placa 02:** cada canal é um cabo JST–JST, pino a pino, de cerca de 80 mm, até J6–J9 da placa 02. O fio é de PTFE 600 V ([chicotes.md](../caixa/chicotes.md)).
- **Pinagem (a mesma da placa 02):** 1 = sinal +, 2 = sinal −, 3 = ID (1-Wire da EEPROM do sensor), 4 = GND/blindagem.

## Como gerar

Esquema, footprint do M8 e placa saem de scripts, como as outras placas:

```sh
python gerar_pcb.py 03 --instalar   # esquema_03.py -> placa_03.py -> Freerouting -> DRC; com DRC limpo, copia para esta pasta
python fabricar.py 03      # Gerber, furação, BOM, posição e PDF de montagem
```

Nesta pasta ficam o [esquema](03_adaptador_m8.kicad_sch), o [PDF](03_adaptador_m8.pdf) e a [PCB](03_adaptador_m8.kicad_pcb), instalados pelo comando acima; não edite no KiCad. O `esquema_03.py` grava, junto do esquema, a biblioteca `PRISMA.pretty` com o footprint do M8 e a `fp-lib-table` que aponta para ela, e as duas vêm para cá junto.

Estado em 2026-12-06:
- ERC: 0 violações.
- DRC: 0 erros, 0 avisos, nada sem conexão e paridade 0.
- 8 peças e 65 trilhas, sem via.

## Footprint do M8: conferir antes de fabricar

O footprint saiu do desenho de furação do datasheet de 2012, medido na imagem com a escala das cotas de 0,5 e 1,95 mm. Centro no eixo do conector, vista pela face de cima, y para baixo:

| Pino | x (mm) | y (mm) |
|---|---|---|
| 1 | +1,45 | +1,0 |
| 2 | +1,45 | −1,0 |
| 3 | −0,5 | +1,7 |
| 4 | −0,5 | −1,7 |

O furo é de Ø 0,85 mm e o pad de Ø 1,4 mm. O datasheet pede furo de Ø 0,8 (+0,05) para pino de Ø 0,6.

A numeração dos pinos supõe que o desenho de furação está visto pelo lado dos componentes, que é o mesmo lado da face fêmea ("view female side"). O datasheet não diz isso. **[conferir]** Antes de mandar fabricar:

1. Meça a posição dos pinos numa peça, com paquímetro ou contra uma impressão da placa em escala 1:1.
2. Com o multímetro, ache qual pino é o 1 a 4, pela face fêmea e pela numeração gravada no conector.

Se o par de 3,4 mm estiver no lado do 1 e do 2, troque `M8_PINOS` no `esquema_03.py` e gere de novo.

Uma troca entre 3 e 4 não danifica nada: o firmware vê o ID em curto e marca o sensor como "em curto". Já uma troca entre 1 e 2 inverte o sinal da corrente.

## Pendências

- [ ] Conferir o footprint e a pinagem do M8 na peça (acima).
- [ ] Conferir se a porca chata do M12 × 1 cabe no passo de 18 mm.
