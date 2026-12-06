# PRISMA ANALYZER · 01 Alimentação (rev A)

Placa de alimentação do medidor portátil: carrega uma bateria 1S Li-ion e gera **+5V_HMI** (Raspberry + tela), **+5V_AUX** (ESP32-S3, circuito de medição, sensores) e **+3V3**.

Arquivos: [01_alimentação.kicad_sch](01_alimentação.kicad_sch) (esquema, ERC sem erros nem avisos) e [01_alimentação.pdf](01_alimentação.pdf) (cópia para leitura). PCB em [01_alimentação.kicad_pcb](01_alimentação.kicad_pcb): rascunho roteado, DRC sem erros (ver "PCB" no fim).

## Arquitetura

```
USB-C 5 V ──Q3/Q4──┐                       ┌─ TPS61089 (U2) ─ +5V_HMI 5,1 V / 3,5 A ─ J6 Raspberry, J7 tela
                   ├─ VBUS ─ BQ25798 ─ SYS ┤
Jack 12 V ─F1─Q1/Q2┘        (U1)      │    └─ TPS61089 (U3) ─ +5V_AUX 5,1 V / 1,5 A ─ J8 ─ TLV75733 (U4) ─ +3V3
                                      BAT ─ F2 ─ J3 bateria 1S (18650 1S2P + BMS)
```

- **BQ25798** (carregador buck-boost NVDC): aceita de 3,6 a 24 V, então serve tanto o USB-C de 5 V quanto o jack de 12 V. Os pares de FETs back-to-back (Q1/Q2 e Q3/Q4) fazem a seleção automática de entrada. O jack é a porta 1, prioritária quando as duas entradas chegam juntas. O SYS fica entre 3,5 e 4,2 V e alimenta os boosts mesmo com a bateria descarregada.
- **2 × TPS61089**, o mesmo CI nos dois trilhos: SYS → 5,1 V. O trilho da tela/Raspberry fica separado do trilho de medição, para que o ruído e os picos do Raspberry não cheguem à medição.
- **TLV75733**: +3V3 limpo, tirado do +5V_AUX, para polarização dos sensores e pull-ups do I2C.
- **SW2 (liga/desliga)** age só no EN dos boosts. O carregador continua ativo, então a bateria carrega com o aparelho desligado.

## Valores principais (do datasheet)

| Item | Valor | Origem |
|---|---|---|
| PROG (R3) | 4,7 kΩ → 1S, 750 kHz; VREG 4,2 V, ICHG 1 A, VSYSMIN 3,5 V | BQ25798 Tab. 7-1/7-2 |
| L1 | 2,2 µH (obrigatório a 750 kHz), Isat ≥ 8 A | BQ25798 §8.2.2.2 |
| ILIM_HIZ (R4/R5) | 30,1k/100k da REGN → ~3,7 V → teto de 3,3 A na entrada | V = 1 V + 0,8 Ω·I |
| TS (R6/R7) | 5,23k/30,1k + NTC 103AT no pack → janela 0–60 °C | BQ25798 §7.3.9.5 |
| BATP (R8) | 100 Ω até o terminal do pack | tabela de pinos |
| SDRV (C4) | 1 nF ao GND (sem ship FET) | tabela de pinos |
| Boost VOUT | 1,212 V·(1 + 180k/56k) = 5,11 V | TPS61089 eq. 5 |
| Boost ILIM | 1,03 MΩ·A / R: 110k → 9,4 A (HMI), 200k → 5,2 A (AUX) | TPS61089 eq. 4 |
| Boost FSW | 301 kΩ entre FSW e SW (~500 kHz) | TPS61089 7.5 |
| Compensação | HMI 8,87k + 5,6 nF (fc ≈ 6 kHz); AUX 14,7k + 8,2 nF (fc ≈ 10 kHz) | TPS61089 eq. 17–18, **calculada, conferir em bancada** |

## Limites de potência (importante)

- O conversor do BQ25798 entrega no máximo **5 A em SYS** e o BATFET aguenta **6 A RMS** (10 A por até 1 s).
- **Só com bateria:** a soma dos dois trilhos de 5 V fica em **~3–3,5 A contínuos** (17 W). Raspberry Pi 4 + tela de 10" + medição cabem nisso; um Raspberry Pi 5 com periféricos USB pode não caber.
- **Com o jack de 12 V:** cerca de 18 W vêm do conversor e o restante sai da bateria (modo suplemento). Com carga máxima contínua, a bateria descarrega devagar mesmo com a fonte ligada.
- **USB-C sem PD:** no máximo 5 V × 3 A = 15 W. Serve para carregar e para uso leve. Para uso pesado, use o jack.

Se precisar de 5 A contínuos em qualquer condição, a revisão B deve alimentar o +5V_HMI direto do jack (buck 12 V → 5 V com OR de diodo ideal) ou passar para bateria 2S.

## O que o firmware do ESP32-S3 precisa fazer (I2C 0x6B, J5)

Sem host, a placa funciona com os padrões do chip: carga de 1 A, 4,2 V e entrada limitada pelo ILIM_HIZ. Para uso normal, o ESP32 deve:

1. Desligar o watchdog do BQ25798 ou renová-lo (WD_RST). Quando o watchdog expira, os registradores voltam aos valores padrão.
2. Programar ICHG (ex.: 2–3 A para 1S2P) e IINDPM conforme a entrada ativa: 3 A no USB-C sem PD, 3,3 A no jack.
3. Ler pelo ADC interno VBAT, IBAT, VSYS, VBUS e TS, e publicar bateria/estado. ~INT avisa mudanças.
4. Se IBAT de descarga passar de ~5,5 A, avisar ou reduzir o brilho da tela.

D+/D− ficam abertos. A detecção BC1.2 cai em "adaptador desconhecido" (3 A), o que está ok.

## Rev B: RTC com bateria

**Estado:** esquema proposto, 2026-12-06. ERC sem erros nem avisos (`kicad-cli`). O esquema do projeto (rev A) **não** foi tocado. A rev B é gerada por [ferramentas/esquema_01b.py](../ferramentas/esquema_01b.py): os blocos 1 a 7 são os da rev A, e o bloco 8 é o RTC.

```powershell
cd "hardware/PRISMA ANALYZER/ferramentas"
python esquema_01b.py "saida/01_alimentação_revB/01_alimentação.kicad_sch"
```

O firmware 0.11 já lê e acerta o RTC (`ANALYZER_RTC=1`).

**PCB da rev B** (2026-12-06): `python gerar_pcb.py 01b` gera esquema e placa em `ferramentas/saida/01_alimentação_revB/`. DRC sem erros, tudo conectado, paridade com o esquema. Os avisos são de serigrafia e cobre isolado, do mesmo tipo dos da rev A (116 contra 109). A rev A do projeto não muda: `--instalar` é recusado para a `01b`.

| Peça | Posição (mm, canto superior esquerdo) | Por quê |
|---|---|---|
| BT1 (CR2032, Keystone 3034) | (82; 37,5) | único vão de 24 × 21 mm na placa, entre o carregador e a coluna da direita |
| U5 (DS3231SN) | (102; 34) | > 40 mm do BQ25798 e do L1, > 30 mm dos indutores dos boosts; ~15 mm do J5 |
| C43, C44 | junto aos pinos 2 (VCC) e 14 (VBAT) | desacoplamento |

Para revisar à mão no KiCad antes de fabricar:

- SDA, SCL, ~CE, TS e STAT passam em F.Cu por baixo do suporte da pilha (sob máscara). O ideal é levá-los para fora da área do BT1 ou para B.Cu, onde já passam ~INT, ~QON, REGN e +3V3.
- Os dois pads "+" do suporte estão ligados por uma trilha (VBAT_RTC ≈ 50 mm). O clipe já os une; a trilha pode sair.
- A pilha fica no meio da placa, não na borda: trocá-la exige tirar a placa da caixa. Se a caixa permitir, aumente a placa ou mova o J8/SW2 para liberar a borda direita.

- **U5 DS3231SN#** (SOIC-16W, oscilador TCXO interno, ±2 ppm de 0 a 40 °C): no I2C do J5, endereço 0x68. Não colide com o BQ25798 (0x6B) nem com o DS2484 (0x18) e o PCA9536 (0x41) da identificação dos sensores na placa 02.
- **Símbolo:** o do DS3231M da biblioteca do KiCad, que tem a mesma pinagem: 5 a 13 ao GND, 14 VBAT, 15 SDA, 16 SCL. O valor e a descrição pedem o **SN** (TCXO). O M (MEMS, ±5 ppm) também funcionaria, com o dobro da deriva. **[conferir]** os pinos 5–12 no datasheet do SN ("N.C., ligar ao GND").
- **VCC** no +3V3 do TLV75733, com 100 nF (C43) junto ao pino (o +3V3 já tem 2,2 µF no LDO). **VBAT** na BT1 CR2032 (suporte SMD Keystone 3034), com 100 nF (C44). Corrente da bateria ≈ 3 µA: a CR2032 dura > 5 anos.
- **SDA/SCL:** usam os pull-ups que já existem no J5. Com o 3V3 desligado, o DS3231 desliga a interface I2C. Ele não carrega o barramento.
- **~INT/SQW e 32kHz:** abertos (o firmware desliga a saída de 32 kHz e os alarmes). O oscilador se confere pelo firmware: a virada do segundo tem de chegar em 1,5 s, e `rtc_offset_ms` mostra a deriva.
- **~RST:** aberto (tem pull-up interno). Não ligue ao reset do ESP.
- Bateria trocável sem desmontar a placa, perto da borda. Sem diodo nem resistor em série (o DS3231 já comuta a alimentação).

## Pendências antes da PCB

- [ ] Conferir no datasheet da Coilcraft o Isat real do XAL7030-222 (precisa de ≥ 11 A em L2).
- [ ] Escolher a célula 18650 (alta descarga, ≥ 10 A) e o módulo BMS 1S; definir o conector do NTC no pack.
- [ ] Revisar a compensação dos boosts com a carga real (transiente do Raspberry).
- [ ] Confirmar a pinagem do footprint do jack e do USB-C escolhidos.
- [x] Rev B: DS3231SN e CR2032 no esquema proposto (`esquema_01b.py`).
- [x] Rev B: U5, C43, C44 e BT1 posicionados e roteados (`gerar_pcb.py 01b`, DRC limpo).
- [ ] Rev B: revisão manual da PCB (itens acima) e projeto da rev B no KiCad.
- [ ] Layout: laços de comutação curtos (VBUS/PMID/SYS caps no U1; VIN/VOUT caps nos U2/U3), plano de GND contínuo, trilhas de 5 A no SYS/BAT/+5V_HMI.

## PCB (rev A, rascunho revisado)

120 × 90 mm, 4 camadas, 4 furos M3 nos cantos. Montada a partir da netlist do esquema, roteada com o Freerouting e depois revisada para potência. DRC (kicad-cli): **0 erros, 0 conexões faltando, placa igual ao esquema**. Sobram 89 avisos de serigrafia, todos estéticos.

| Camada | Uso |
|---|---|
| F.Cu | componentes, sinais, áreas de cobre de potência e preenchimento de GND |
| In1.GND | plano de GND inteiro |
| In2.PWR | plano de **SYS** inteiro: o barramento de 3,5–4,2 V que alimenta os dois boosts |
| B.Cu | sinais, áreas de potência e preenchimento de GND |

- **Net classes:**
  - Default 0,2 mm, folga 0,15 mm.
  - Power: VBUS, PMID, entradas, +5V_AUX, +3V3 e GND.
  - HighCurrent: SYS, BAT, BAT_PACK, SW*, +5V_HMI.
  - Tudo é roteado a 0,2 mm, porque os pinos do BQ25798 têm passo de 0,4 mm.
- **FETs:** a folga local dos FETs (VSON NexFET) é 0,12 mm, porque os pads S/G do próprio footprint ficam a 0,14 mm.

### Revisão de potência

- **Áreas de cobre ao longo das rotas de potência.**
  - 20 zonas, em SW1, SW2, SW_H, SW_A, BAT, BAT_PACK, +5V_HMI, +5V_AUX, VBUS, PMID, entradas e SRC.
  - Cada zona acompanha a trilha e os pads com até ~1 mm de cada lado, com prioridade sobre o GND e ligação sólida aos pads. Cada trecho fica tão largo quanto a folga dos vizinhos permite.
  - Por baixo, as trilhas também foram alargadas para 1,0 / 0,6 / 0,4 mm onde coube.
- **Boosts reposicionados como no datasheet.**
  - Indutor logo acima do pino SW.
  - 100 nF + 22 µF colados em VOUT/GND; FB e compensação do lado dos pinos de sinal.
  - Laço de saída: de 11–13 mm para **1,9 mm**. Nó SW: de 9,6 para **5,6 mm**.
- **Carregador.** L1 logo acima do BQ25798, com SW1/SW2 curtos. Capacitores de PMID à esquerda; SYS e BAT à direita, colados nos pinos.
- **Vias de costura.** 18 vias de GND e SYS ao lado de capacitores que estavam sem via próxima, ligando-os direto aos planos internos. Todas testadas contra colisão e conferidas no DRC.

**Ainda a revisar à mão no KiCad antes de fabricar:**

- [ ] **Ligação BQ25798 → bateria.** Engrossar BAT/BAT_PACK onde a área de cobre ficou estreita (perto do U1 e do R8). Considerar uma 2ª camada em paralelo, com vias, para 6 A.
- [ ] **Saída +5V_HMI.** Os ~3,5 A de U2 até J6/J7 correm por trilha + área de cobre. Medir a largura mínima no KiCad e, se precisar, abrir espaço.
- [ ] **Pads térmicos.** Vias de GND sob o TPS61089 e o BQ25798 (o footprint do TPS61089 já traz vias).
- [ ] **Conectores.** Conferir a orientação do USB-C, do jack e do XT30 com o gabinete.
- [ ] **Serigrafia.** Arrumar as referências (avisos do DRC).
