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

**Feito no firmware 0.16** (`ANALYZER_CHARGER=1`, `lib/analyzer_acq/bq25798`): itens 1 a 3, com o watchdog do chip renovado a cada 2 s e os registradores reprogramados se voltarem ao padrão. O item 4 é aviso do app (diagnóstico acima de 5,5 A); o firmware não mexe no brilho. Testado no PC com o chip simulado; falta a bancada.

## Rev B: RTC com bateria

![placa 01 rev B em 3D](revB_3d.png)

<sub>Render do KiCad (`ferramentas/vitrine.py`). Na caixa: [como vai ficar](../caixa/LEIAME.md#como-vai-ficar).</sub>

**Estado:** esquema proposto, 2026-12-06. ERC sem erros nem avisos (`kicad-cli`). O esquema do projeto (rev A) **não** foi tocado. A rev B é gerada por [ferramentas/esquema_01b.py](../ferramentas/esquema_01b.py): os blocos 1 a 7 são os da rev A, e o bloco 8 é o RTC.

```powershell
cd "hardware/PRISMA ANALYZER/ferramentas"
python esquema_01b.py "saida/01_alimentação_revB/01_alimentação.kicad_sch"
```

O firmware 0.11 já lê e acerta o RTC (`ANALYZER_RTC=1`).

**PCB da rev B** (2026-12-06, refeita em 2026-12-09): `python gerar_pcb.py 01b` gera esquema e placa em `ferramentas/saida/01_alimentação_revB/`. DRC sem erros, tudo conectado, paridade com o esquema; sobram 4 avisos de contorno de J2/J3 na borda. O Freerouting faz 20 passadas nesta placa (com 12, às vezes deixava o INT, do lado direito do U1, sem rota); o resultado varia de uma rodada para outra, então confira a linha "sem conexão" do DRC final. A rev A do projeto não muda: `--instalar` é recusado para a `01b`.

| Peça | Posição (mm, canto superior esquerdo) | Por quê |
|---|---|---|
| BT1 (CR2032, Keystone 3034) | (82; 37,5) | único vão de 24 × 21 mm na placa, entre o carregador e a coluna da direita |
| U5 (DS3231SN) | (102; 34) | > 40 mm do BQ25798 e do L1, > 30 mm dos indutores dos boosts; ~15 mm do J5 |
| C43, C44 | junto aos pinos 2 (VCC) e 14 (VBAT) | desacoplamento |

**Sob o DS3231:** o datasheet (Maxim 19-5170, Rev 10) diz: "Avoid running signal traces under the package, unless a ground plane is placed between the package and the signal line" (o encapsulamento tem o cristal). A primeira rota passava SCL, SDA e VBAT_RTC em F.Cu sob o corpo. Agora `placa_01.py` proíbe trilha e via em F.Cu entre as fileiras de pads do U5. Em B.Cu pode, porque a In1 (GND) fica no meio. Também conferido: pinos 5–12 "N.C., must be connected to ground" (o esquema os aterra), endereço 0x68, ~RST com pull-up interno de 50 kΩ (sem pull-up externo), corrente da bateria ≤ 3,0 µA a 3,63 V.

**Sob a pilha:** a face de baixo da CR2032 é o "−", separada das trilhas só pela máscara. Por isso `placa_01.py` proíbe trilha e via em F.Cu na área da pilha (Ø 20 mm + 0,3 mm). O miolo já é o pad "−" (17,8 mm, GND). As quatro faixas entre os lados do pad e a borda da pilha são áreas proibidas separadas. O Freerouting descarta uma área proibida que contenha o centro de um pad SMD: um círculo inteiro foi ignorado. Nenhuma trilha de sinal em F.Cu passa a menos de 10 mm do centro; em B.Cu passam REGN e STAT, sob o plano GND.

Para revisar à mão no KiCad antes de fabricar:

- Os dois pads "+" do suporte estão ligados por uma trilha (o VBAT_RTC soma ≈ 55 mm). O clipe já os une, e o footprint está marcado com "pads de mesmo número são jumpers": a trilha pode ser apagada sem acusar falta de conexão.
- A pilha fica no meio da placa, não na borda: trocá-la exige tirar a placa da caixa. Se a caixa permitir, aumente a placa ou mova o J8/SW2 para liberar a borda direita.

## Pendências antes da PCB

- [x] Isat do XAL7030-222 (precisa de ≥ 11 A em L2, com o ILIM de 9,4 A): **18,0 A** típicos (queda de 30 % de L a 25 °C); Irms 10,0 A com elevação de 20 °C e 12,9 A com 40 °C; DCR 13,7 mΩ típ. / 15,1 mΩ máx. (Coilcraft, documento 863-1).
- [ ] Escolher a célula 18650 e o módulo BMS 1S; definir o conector do NTC no pack. Proposta em [AUTONOMIA.md](AUTONOMIA.md): 1S2P de ~3,5 Ah (~2,3 h de uso típico), **decidido em 2026-12-06**. Falta escolher a célula (LG MJ1 ou Samsung 35E) e o BMS.
- [ ] Revisar a compensação dos boosts com a carga real (transiente do Raspberry).
- [ ] Confirmar a pinagem do footprint do jack e do USB-C escolhidos.
- [x] Rev B: DS3231SN e CR2032 no esquema proposto (`esquema_01b.py`).
- [x] Rev B: U5, C43, C44 e BT1 posicionados e roteados (`gerar_pcb.py 01b`, DRC limpo).
- [x] Rev B: nenhuma trilha de sinal sob a pilha (áreas proibidas em `placa_01.py`).
- [ ] Rev B: projeto da rev B no KiCad. A pilha não vai mais na borda da placa: com a caixa impressa, a 18650 fica num suporte abaixo da placa 01 ([caixa](../caixa/LEIAME.md)).
- [ ] Layout: laços de comutação curtos (VBUS/PMID/SYS caps no U1; VIN/VOUT caps nos U2/U3), plano de GND contínuo, trilhas de 5 A no SYS/BAT/+5V_HMI.

## PCB (rev A, rascunho revisado)

120 × 90 mm, 4 camadas, 4 furos M3 nos cantos. Montada a partir da netlist do esquema, roteada com o Freerouting e depois revisada para potência. DRC (kicad-cli): **0 erros, 0 conexões faltando, placa igual ao esquema**. A placa instalada no projeto ainda tem 89 avisos de serigrafia, todos estéticos. Gerada de novo (`gerar_pcb.py 01`, com `serigrafia.py`), ela sai com 24 avisos: 20 de cobre isolado e 4 de contorno de J2/J3 na borda. `--instalar` troca a placa do projeto por essa e apaga qualquer edição feita à mão.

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

**Revisão de 2026-12-09** ([REVISAO_PCB.md](../REVISAO_PCB.md)): a rev B tinha seis caminhos de potência críticos (VIN_USB com 0,23 mm; SW1, SW2, SYS e PMID no BQ25798; a entrada do L2 com uma via só). Corrigido no mesmo dia: o cobre de potência agora é desenhado antes do Freerouting (`ferramentas/cobre_fixo_01.py`), com o L1, os capacitores do PMID, do BAT e do SYS e os FETs de entrada reposicionados. Medidas e o que ainda limita em [Correções feitas na placa 01](../REVISAO_PCB.md#correções-feitas-na-placa-01-2026-12-09). Ainda a revisar à mão no KiCad antes de fabricar:

- [x] **Ligação BQ25798 → bateria.** Faixa de BAT de 1,6 mm junto dos pinos a 3,5 mm até o F2; BAT_PACK de 4,2 mm até o J3; R8 junto do J3.
- [x] **Saída +5V_HMI.** Zona em F.Cu do pino 6 a J6/J7: 0,72 mm junto ao C30, ≥ 1,4 mm no resto.
- [ ] **Pedido:** 1 oz também nas camadas internas (`fabricacao/pedido.txt`).
- [ ] **Pads térmicos.** Vias de GND sob o TPS61089 e o BQ25798 (o footprint do TPS61089 já traz vias).
- [ ] **Conectores.** A orientação está definida na caixa impressa: placa girada 180°, USB-C e jack na lateral direita, XT30 para dentro. Falta medir a altura do centro do USB-C e do jack na peça (`usb_z` e `jack_z` no `caixa.scad`).
- [x] **Serigrafia.** `serigrafia.py` (etapa 6 do `gerar_pcb.py`) põe cada referência ao lado da peça, sem cobrir pad nem outra serigrafia. Na rev B, 5 sem lugar livre ficam só na F.Fab (C11, C21, C40, R16, R19). Sobram 4 avisos de contorno de J2/J3 na borda, que é de propósito. Falta só conferir a leitura no KiCad.
