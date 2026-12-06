# Caixa do PRISMA ANALYZER

**Decisão do usuário (2026-12-06):** OKW **CARRYTEC L**, código **B4213208** (ASA+PC, UL 94 V-0, cor "lava"), com tela touch de **10,1"**. A CARRYTEC M (B4210208, 270 × 246 × 91 mm) foi descartada: o rebaixo dela (219,5 × 162,5 mm) não recebe o vidro de 10,1", e por dentro as colunas da tampa caem sobre ele.

Fonte das cotas: desenho OKW 00013728 (CARRYTEC L, B4213\*0\*, escala 1:2) e página do produto. A OKW avisa que as cotas são de orientação: **conferir na peça ou no modelo 3D** (STEP 00013728, no site da OKW) antes de usinar.

## Dados da caixa

| Item | Valor | Observação |
|---|---|---|
| Externo | 348,0 × 302,6 × 116,4 mm | com a alça |
| Material | ASA+PC, UL 94 V-0 | a variante B4213107 é ABS HB: não usar (invólucro contra fogo, IEC 61010-1) |
| Proteção | IP 54 com o kit de vedação B4313001 | vale para a caixa sem furos: cada furo precisa de vedação própria |
| Rebaixo da frente (teclado de membrana) | 284,5 × 209,5 mm | recebe a tela |
| Área de placa, tampa | 300 × 216 mm (contorno de 305 com recortes) | colunas Ø 2,7 mm para parafuso 2,5 × 8 mm (A0325080) |
| Área de placa, base | 310 × 213 mm acima das pegadas; 210 × 170 mm no miolo | furação VESA MIS-D 100 no miolo |
| Profundidade interna | até ≈ 108 mm (corte A-A) | menor nas bordas, por causa da curvatura do fundo |
| Paredes | 2 a 3 mm | o kit de pilhas da OKW pede 3 mm |
| Peso | 1211 g (vazia) | |

## Disposição proposta

```
                 alça (200 mm)
   ┌────────────────────────────────────────┐
   │  ┌──────────────────────────────────┐  │
 L │  │                                  │  │ U
 1 │  │      tela 10,1" (vidro no        │  │ S
 L │  │      rebaixo de 284,5 × 209,5)   │  │ B
 2 │  │                                  │  │ |
 L │  │                                  │  │ C
 3 │  └──────────────────────────────────┘  │ 1
 N │      alto-falante · microfone          │ 2
 PE└────────────────────────────────────────┘ V
            M8: I1  I2  I3  IN  (face de baixo)
```

- **Frente:** a Raspberry Pi Touch Display 2 de 10,1" (≈ 248 × 162 mm; as fontes variam até 249 × 167) colada ou presa por moldura no rebaixo, com uma janela na tampa para o corpo do módulo. A faixa livre de baixo (≈ 20 mm) leva a grade do alto-falante e o furo do microfone.
- **Raspberry Pi:** nas costas da tela, na furação própria dela.
- **Lateral esquerda:** os 5 bornes de segurança de 4 mm (L1, L2, L3, N, PE) em coluna, passo ≈ 19 mm, marcados "CAT III 300 V". A placa 02 já tem os bornes na borda esquerda.
- **Face de baixo:** os 4 M8 dos sensores de corrente. Com o aparelho pendurado pela alça, os cabos dos sensores descem. A placa 02 já tem os M8 na borda de baixo.
- **Lateral direita:** USB-C, jack de 12 V e botão liga/desliga, perto da placa 01.
- **Base, por dentro:** a placa 02 (160 × 120 mm) no canto de baixo à esquerda e a placa 01 (120 × 90 mm) à direita, lado a lado numa placa de montagem de policarbonato (não de metal) parafusada nas colunas da base, acima das pegadas. Não empilhar a placa 01 (fontes chaveadas) sobre a 02 (medição).
- **Bateria 18650:** num suporte junto da placa 01, longe da placa 02.

**Bornes e M8 no painel, ligados por fios curtos.** Os bornes e os M8 ficam presos na parede da caixa, e não soldados na borda da placa. Assim a placa não sustenta o esforço dos cabos, e a posição exata da parede não depende da placa. Na placa 02, os footprints provisórios (borne genérico e barra de 4 pinos) viram pontos de fio ou conectores de placa. Isso entra na revisão dos footprints, junto com a escolha do M8.

## CAT III 300 V na caixa

- Caixa de plástico V-0, sem metal acessível por fora. Os parafusos da caixa e os insertos ficam a pelo menos 5,5 mm de qualquer parte do lado da rede (bornes, fios dos bornes, lado esquerdo da placa 02) **[conferir na norma]**.
- Bornes de segurança com proteção contra toque, furo da parede justo ao corpo do borne, e marcação de categoria na caixa.
- Divisória de plástico entre a região dos bornes e da placa 02 e o resto (Pi, placa 01, bateria).
- Tampa da bateria só com ferramenta.
- Cada furo de painel com vedação para manter o IP54: bornes, M8 (IP67 de série), USB-C e jack com capa.

## Pendências

- [ ] Conferir no STEP 00013728: altura das pegadas por dentro, posição das colunas da base e da tampa, folga entre a pilha da tela e o Pi e a placa de montagem.
- [ ] Confirmar as medidas da Touch Display 2 de 10,1" no desenho mecânico da Raspberry e desenhar a janela da tampa e a moldura.
- [x] Conectores de painel (2026-12-06): **M8** Phoenix SACC-DSI-M8FS-4CON-L-180 (1694376), fêmea, código A, IP67, 30 V / 4 A, rosca M12 × 1 com porca chata por dentro, solda para fio (4 furos para M12 na face de baixo); **bornes** Hirschmann SEB 2610 F4,8, 4 mm de segurança, CAT III 1000 V, 25 A, furo de 12,2 mm, painel até 6 mm, faston de 4,8 mm (5 furos na lateral esquerda; cores: L1 vermelho, L2 preto, L3 cinza, N azul, PE verde/amarelo).
- [ ] Desenhar a placa de montagem interna (policarbonato) com a furação das placas 01 e 02.
- [x] Placa 02: footprints trocados por ligação por fio (J1–J5 ilhas de 0,5 mm², J6–J9 JST PH de 4 vias); ERC e DRC limpos.
- [x] Placa 01: sem mudança na placa. Ela vai girada 180° no canto de baixo à direita: a borda x = 0 (USB-C J1 em y = 14 mm, jack J2 em y = 40 mm, medidos do topo da placa) encosta na lateral direita da caixa, e o XT30 (J3) fica para dentro, do lado da 18650. Os recortes da parede seguem essas posições. **[conferir]** com o STEP a distância entre a coluna da base e a parede: o USB-C sai cerca de 1 mm da borda da placa.
- [ ] STEP 00013728: o download pede login no site da OKW (cadastro gratuito). O PDF 3D público usa U3D/PRC e não serve para medir aqui.
