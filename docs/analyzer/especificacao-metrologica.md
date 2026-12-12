# PRISMA ANALYZER · Especificação metrológica (classe S)

**Estado:** rascunho 1, 2026-12-04. Define o alvo do produto e o que a rev B das placas, o firmware e a calibração precisam cumprir. Os valores marcados **[conferir]** vêm de memória das normas e precisam ser confirmados no texto oficial antes de qualquer declaração de conformidade.

**Referência normativa a revisar (pesquisa de 2026-12-11):** a publicação atual
é a [IEC 61000-4-30:2025, edição 4, com corrigendum de julho/2026](https://webstore.iec.ch/en/publication/71611).
O texto abaixo ainda contém referências à edição anterior. Não foi conferido
contra o texto integral da edição 4; limites e métodos permanecem pendentes
de revisão antes de qualquer declaração de conformidade.

**Decisão do usuário em 2026-12-11:** o novo escopo tem três entradas de tensão
(L1–N, L2–N e L3–N) e quatro de corrente (IA, IB, IC e IN), sem áudio.
A medição adicional PE–N foi retirada dos requisitos. O terra de proteção,
a isolação e os requisitos de segurança continuam no projeto. Os arquivos
anteriores de hardware e firmware ainda contêm o canal antigo; sua retirada
será implementada no redesenho da arquitetura escolhida.

**Prioridade e tela confirmadas na continuação da análise:** pequena produção,
redução de custo por aparelho e tela de 7 polegadas em 800 × 480 autorizada,
desde que o painel continue legível. A [decisão de arquitetura](decisao-baixo-custo.md)
define dois S3 com funções separadas e mantém dois ADS131M08 como alvo da
próxima implementação. Isso não homologa o hardware ou os algoritmos atuais.

## 1. Alvo

| Item | Decisão |
|---|---|
| Método de medição | **IEC 61000-4-30, classe S** |
| Classe de produto e ensaios | IEC 62586-1 (PQI-S, portátil) e IEC 62586-2 (ensaios funcionais) |
| Harmônicas | IEC 61000-4-7, classe II, até a 50ª ordem (a classe S pede no mínimo a 40ª [conferir]) |
| Flicker | IEC 61000-4-15, classe F3 [conferir] |
| Energia e potência | IEC 61557-12, objetivo PMD classe 0,5 (sem os sensores) |
| Segurança | IEC 61010-1 e IEC 61010-2-030, **CAT III 300 V** ao terra (isolação reforçada). Decidido em 2026-12-06: a barreira da rev B (7,25 mm) não alcança CAT III 600 V; ver o [LEIAME da placa principal](../../hardware/analyzer/placa_principal/LEIAME.md) |
| Sistemas | monofásico, bifásico, trifásico 3 ou 4 fios; Udin de 127 a 480 V, com no máximo 300 V ao terra (480Y/277 V com neutro aterrado sim; 480 V em triângulo sem neutro não) |

**Princípio de projeto:** o instrumento (placa de medição + firmware, **sem os sensores de corrente**) deve ficar com **pelo menos 2× de margem** sobre o limite da classe S em toda a faixa de temperatura de operação. A margem cobre envelhecimento, a incerteza do calibrador e as tolerâncias de produção.

## 2. Requisitos por grandeza

Os limites da norma são os da classe S. A coluna "Meta PRISMA" é o que o projeto persegue.

| Grandeza | Faixa | Limite classe S | Meta PRISMA | Janela / agregação |
|---|---|---|---|---|
| Frequência | 42,5–69 Hz | ±50 mHz | ±10 mHz | 10 s (ciclos inteiros) |
| Tensão RMS (fase–N e fase–fase) | 10–150 % Udin | ±0,5 % Udin | **±0,2 % Udin** | 10/12 ciclos → 150/180 ciclos → 10 min → 2 h |
| Afundamento, elevação, interrupção | 0–150 % Udin | ±1 % Udin, duração ±2 ciclos [conferir] | ±0,5 % Udin, ±1 ciclo | Urms(1/2): 1 ciclo atualizado a cada ½ ciclo |
| Desequilíbrio u2, u0 | 0,5–5 % | ±0,3 % [conferir] | ±0,15 % | 10/12 ciclos |
| Harmônicas de tensão (2ª–50ª) | até 2× os níveis de compatibilidade classe 3 | IEC 61000-4-7 classe II | ±5 % da leitura (≥ 1 % Unom); ±0,05 % Unom abaixo | 10/12 ciclos, grupos e subgrupos |
| THD de tensão | 0–30 % | derivado das harmônicas | ±0,3 % absoluto | 10/12 ciclos |
| Corrente RMS (instrumento) | 1–120 % do fundo de escala do sensor | ±1 % FS [conferir] | ±0,2 % da leitura (10–120 % FS) | 10/12 ciclos |
| Harmônicas de corrente | idem | IEC 61000-4-7 classe II | ±5 % da leitura (≥ 3 % FS) | 10/12 ciclos |
| P, Q, S, FP | FP 0,5i–1–0,8c | — | P ±0,5 % (instrumento) | 10/12 ciclos |
| Energia ativa | — | — | classe 0,5 (instrumento) | integração contínua |
| Flicker Pst, Plt | 0,2–10 | F3 [conferir] | F3 | 10 min, 2 h |
| Relógio | — | ±5 s / 24 h [conferir] | ±1 s / 24 h sem rede; ±20 ms com NTP/GPS | — |

**Exigências de método da norma que o firmware tem de seguir:**

- **Janela base de 10 ciclos (50 Hz) ou 12 ciclos (60 Hz)**, contígua, sem lacuna nem sobreposição. A agregação é feita a partir dela.
- **Sincronismo da janela com a fundamental:** o desvio entre a duração da janela e os 10/12 ciclos reais deve ser no máximo ±0,03 % [conferir], ou o algoritmo usa reamostragem síncrona.
- **Marcação (flagging):** toda agregação que contém um afundamento, elevação ou interrupção recebe a marca. A marca também vai para a frequência, a tensão, o desequilíbrio, as harmônicas e o flicker do mesmo intervalo.
- **Medição contínua:** nenhum ciclo pode ficar de fora. Quando o processamento atrasar, o aparelho marca a janela, mas não a descarta em silêncio.

## 3. Cadeia de medição

```
borne ─ divisor HV ─ filtro RC ─ ADS131M04 (24 bits, Σ∆, simultâneo) ─ isolador ─ ESP32-S3 ─ registro / app
sensor ─ carga ─ atenuador ─ filtro RC ─ ADS131M04 ──────────────────────────────┘
```

Cada elo tem a sua contribuição de erro. As seções 4 e 5 somam essas contribuições e comparam com a meta.

## 4. Orçamento de incerteza: canal de tensão

Condições: depois da calibração a 23 °C, operação de 0 a 45 °C (ΔT = 22 °C), tensão de 10 a 150 % Udin. Soma quadrática (RSS), cobertura k = 2.

| Fonte | Rev A (hoje) | Rev B (proposta) | Comentário |
|---|---|---|---|
| Razão do divisor, temperatura | 6× 330 kΩ 1 % HV + 2,10 kΩ 0,1 %, TCR não casados: até ~±100 ppm/°C de razão → **±0,22 %** | rede de filme fino HV com razão casada ≤ 5 ppm/°C → ±0,011 % | maior erro da rev A |
| Razão do divisor, coeficiente de tensão | filme espesso, ~140 V em cada resistor: dezenas a centenas de ppm/V → **até décimos de %**, dependente do nível | filme fino ou divisor HV dedicado, < 0,1 ppm/V → desprezível | não se corrige por calibração de um ponto |
| Referência e ganho do ADC (deriva) | interna, sem compensação: tip. ~8 ppm/°C [conferir datasheet] → ±0,018 % (pior caso ~3×) | idem + sensor de temperatura na placa e correção por tabela → ±0,01 % | |
| Ruído e quantização | palavra de 16 bits (36,6 µV) | **24 bits** completos | 16 bits limita harmônicas pequenas e correntes baixas |
| Não-linearidade do ADC | < 0,01 % [conferir] | idem | |
| Filtro anti-aliasing (amplitude a 60 Hz) | RC 8 kHz: −0,003 % | idem, corrigido no software | relevante nas harmônicas, ver §6 |
| Calibração (padrão) | inexistente | calibrador com ±0,02–0,05 % | |
| Repetibilidade, 10 ciclos | — | ±0,01 % | medir em bancada |
| **Total (k = 2)** | **> ±0,3 %, sem garantia de linearidade** | **≈ ±0,06 %** | meta ±0,2 % → margem ~3× |

## 5. Orçamento de incerteza: canal de corrente

O sensor é **o maior erro da cadeia** e é tratado à parte, como a IEC 61000-4-30 faz.

### 5.1 Instrumento (sem o sensor)

| Fonte | Rev A | Rev B | Comentário |
|---|---|---|---|
| Atenuador ÷2 (1k/1k) | 0,1 %, TCR não especificado | 0,1 %, **TCR ≤ 10 ppm/°C** casados ou rede de resistores | |
| Resistor de carga 27 Ω (TC de corrente) | sem TCR especificado | **≤ 25 ppm/°C**, potência com folga (auto-aquecimento) | erro de ganho direto |
| Ganho e referência do ADC | como na tensão | como na tensão | |
| Faixa dinâmica | ganho fixo, 16 bits | 24 bits, ganho do PGA por canal escolhido pelo sensor e gravado com a calibração (ver nota) | mantém ±0,2 % de 10 a 120 % FS |
| **Total (k = 2)** | não determinado | **≈ ±0,08 %** | meta ±0,2 % |

### 5.2 Sensores

| Sensor | Erro típico | Serve para a classe S? |
|---|---|---|
| SCT-013 (rev A) | 1–3 % e fase variável com a corrente | **Não**: domina o erro e não tem classe declarada |
| TC de núcleo partido classe 0,5 / 0,2 (com certificado) | 0,5 / 0,2 % e fase especificada | Sim |
| Garra de precisão para analisador (ex.: saída em mV/A ou mA/A, classe 0,5 ou 1) | 0,5–1 % | Sim, com a classe da garra declarada |
| Rogowski flexível de qualidade | 1 % típico, sensível à posição do condutor | Sim, com a classe declarada; integrador digital no firmware |

**Requisito:** o PRISMA ANALYZER deve **identificar o sensor ligado** e aplicar os coeficientes dele: razão, erro de fase e ganho por faixa. Isso pode ser feito com um EEPROM 1-Wire ou um resistor de código no conector, ou por seleção no aparelho. A incerteza do sistema completo é a do instrumento somada à do sensor, e as duas aparecem no relatório.

## 6. Amostragem, filtro e algoritmos

| Item | Rev A | Rev B / firmware novo |
|---|---|---|
| Taxa | 8 kSPS | **16 kSPS** (OSR 256): Nyquist em 8 kHz; a 50ª a 60 Hz (3 kHz) fica longe do limite e o filtro anti-aliasing tem espaço para atuar |
| Filtro RC | 1k+1k / 10 nF, fc ≈ 8 kHz | mantido; a resposta (amplitude e fase) é **corrigida por harmônica** no software (a 3 kHz o RC atenua ~0,6 dB, e isso não é desprezível) |
| Defasagem V × I | filtros iguais, não verificado | filtros idênticos nos dois lados (0,1 %, C0G) e correção de fase por canal na calibração; meta < 0,05° a 60 Hz |
| Janela | ~1 s até o cruzamento de L1 | **10/12 ciclos** contíguos, de cruzamento a cruzamento interpolado, integrados com as bordas fracionárias (duração exata, sem reamostragem). **Implementado** em `lib/pq_core` |
| Harmônicas | FFT no app a partir de rajadas esporádicas | DFT **em todas as janelas**, nas frequências exatas, subgrupos da IEC 61000-4-7, com correção do sinc3 e do RC. **Implementado** |
| Eventos | não detecta | Urms(1/2), regra polifásica, limiares e histerese configuráveis. **Implementado**, com hora UTC quando o relógio está acertado |
| Agregação | — | 150/180 ciclos, 10 min (alinhado ao relógio), 2 h; com marcas. **Implementado** |
| Flicker | — | filtro IEC 61000-4-15 (fase posterior) |
| Integridade | CRC por quadro | CRC + contador de amostras + marca de janela inválida; nada é descartado em silêncio |

## 7. Autodiagnóstico

| Verificação | Como | Ação se falhar |
|---|---|---|
| ADCs respondendo e sincronizados | ID, CRC, DRDY e contador de amostras dos dois ADCs | marca as janelas e avisa |
| Deriva de ganho | **sinal de referência interno** (ex.: tensão de precisão chaveada num canal no autoteste) | aviso "fora de calibração" |
| Temperatura | sensor na placa 02, perto do divisor e dos ADCs | correção por tabela; aviso fora de 0–45 °C |
| Saturação | amostra no fundo de escala | marca a janela, sobe a faixa (corrente) |
| Validade da calibração | data e identificação do último ensaio no aparelho | aviso de calibração vencida (ex.: 12 meses) |
| Relógio | estado do NTP/GPS e deriva do RTC | marca de tempo como "não sincronizado" |
| Ligação | fasores fundamentais de cada janela: fase ausente, sequência, corrente oposta (~180°) ou deslocada (~120°) das outras, soma I1+I2+I3 contra IN | aviso com a causa provável, depois de 5 janelas seguidas |

**Implementado no app** (`prisma.core.analyzer_diagnostics`, menu Aquisição → Diagnóstico do PRISMA ANALYZER): validade da calibração (ausente, sem data, vencida em 12 meses, aviso 30 dias antes, ganho diferente do calibrado, não gravada), relógio, contadores da linha de estado (CRC, DRDY, sincronismo, confirmação de ganho, fila, saída, tempo de leitura acima de 80 % do período), saturação e ligação. Os achados de ligação têm histerese de 5 janelas. Dependem da rev B: deriva de ganho pela referência interna e temperatura.

## 8. Calibração e rastreabilidade

1. **Onde ficam os coeficientes:** no próprio medidor (flash do ESP32-S3, com CRC e número de série), não no app. O app só lê e exibe esses coeficientes.
2. **Ganho, offset e fase de cada canal**, em pelo menos 3 pontos de amplitude (10 %, 100 % e 150 % Udin; 10 %, 50 % e 100 % FS na corrente) e 2 temperaturas (correção térmica).
3. **Padrão de referência:** um calibrador de potência trifásico com incerteza ≤ ¼ da meta (≤ 0,05 % em tensão e corrente). Como alternativa, comparação com um analisador classe A calibrado, usando transformador isolador e variac. As três rotas (laboratório RBC, calibrador próprio, comparação) estão comparadas em [calibracao.md](calibracao.md).
4. **Ensaio de validação**, seguindo a IEC 62586-2 nas grandezas acima:
   - Frequência, tensão, harmônicas, desequilíbrio, eventos e corrente.
   - Grandezas de influência: temperatura, tensão de alimentação, harmônicas presentes e desequilíbrio.
   - O resultado é um relatório com a incerteza medida, por número de série.
5. **Firmware rastreável:** versão e hash do firmware gravados em cada registro; mudança de algoritmo exige novo ensaio.

## 9. O que muda na rev B (resumo)

**Placa principal · medição**

Esquema proposto em [LEIAME da placa principal](../../hardware/analyzer/placa_principal/LEIAME.md) (rev F: ERC e DRC limpos; sem protótipo). "Esquema" abaixo quer dizer projetado, ainda não fabricado.

- [ ] Divisor de tensão. **Esquema:** 4 × 499 kΩ Vishay MMB 0207 HV (±1 %, ±50 ppm/°C, < 2 ppm/V, Umax 1000 V; escolhido em 2026-12-06) + 2,10 kΩ 10 ppm/°C, com correção térmica pelo NTC calibrada em cada aparelho. Sem a correção, a razão deriva até 60 ppm/°C (0,12 % em 20 °C); o coeficiente de tensão dá ≤ 0,006 % entre 10 % e 120 % de Udin. Falta medir na bancada o que sobra depois da correção.
- [ ] Atenuadores e resistores de carga com TCR especificado. **Esquema:** sem atenuador nem carga na placa; a carga do TC fica no plugue e é calibrada com ele.
- [ ] Sensor de temperatura junto aos ADCs e ao divisor. **Esquema:** NTC num canal de cada ADS131M08, razão-métrico à referência.
- [ ] Fonte de referência de precisão para o autoteste. **Esquema:** ADR4525 num canal dedicado de cada ADC, medida o tempo todo, sem interromper a medição.
- [ ] Identificação do sensor de corrente no conector. **Esquema:** M8 4 pinos com trava, EEPROM DS28E07 no plugue, DS2484 + TMUX1108 + PCA9536 no I2C; formato do registro definido.
- [ ] Isolação reforçada. **Esquema:** ISOW7741 + ISO7762, os dois certificados como reforçados pela EN 61010-1 até 600 V rms (CLR/CPG > 8 mm; conferido em 2026-12-06). Categoria decidida: CAT III 300 V (2026-12-06), que a placa (7,25 mm entre pads) atende pelas fontes secundárias. Falta confirmar no texto da norma.
- [ ] Roteamento analógico simétrico, longe do clock e do SPI (PCB da rev B). **PCB gerada** (`gerar_pcb.py 02`, DRC limpo): filtros nos pinos dos ADCs, diferença P/N ≤ 6 mm, SPI e clock do lado oposto às entradas. Falta a revisão manual e a bancada.

**Firmware (ESP32-S3)**

- [x] 24 bits, 16 kSPS, fila entre aquisição e processamento, marcação de CRC, sincronismo, DRDY perdido e saturação (compila; falta bancada).
- [x] Faixa (ganho do PGA) por canal na calibração, trocada sem parar a leitura, com confirmação do ADC, assentamento marcado e escala vinculada ao ganho em que foi medida.
- Troca **automática** do PGA: descartada. Com 24 bits e ganho 1 a gama dinâmica já cobre de 1 % a 120 % do fundo de escala com ruído desprezível no RMS da janela. Cada troca suja 4 amostras no sinc3, e a troca automática exigiria calibração em todos os ganhos. Reavaliar só se um sensor exigir mais de 40 dB de faixa.
- [x] Janelas 10/12 ciclos exatas, harmônicas IEC 61000-4-7, eventos Urms(1/2), frequência de 10 s, agregação com marcas (`lib/pq_core`, testado no PC e ligado ao `main.cpp`; falta medir o tempo no ESP32-S3).
- [x] Coeficientes de calibração no aparelho: escala, offset e atraso por canal, Udin, f nominal e ligação na flash, com CRC, limites e identificação; alteração só pela USB; assistente no app (testado no PC; falta bancada).
- [x] Autodiagnóstico da §7 no que não depende de hardware novo: calibração, relógio, aquisição, saturação e ligação.
- [ ] Coeficientes do sensor de corrente pela identificação no conector; deriva pela referência interna e temperatura (rev B: quadro de 10 palavras, dois SPI, calibração v3; ver REV_B.md). **Pronto:** leitura e gravação da EEPROM do sensor pelo I2C, com a linha `pq_sensor` (firmware 0.6), e a calibração v3 (firmware 0.7): escala e atraso pelo sensor, ROM, temperatura e referência gravadas, correção térmica do divisor (testado no PC); correção de razão e fase por corrente, pelos pontos do certificado, a cada janela (firmware 0.8); quadro de 10 palavras, dois SPI e autoteste dos canais 4–7 (referência, NTC, curtos) com a linha `pq_selftest` (firmware 0.10, testado no PC). **Falta:** a bancada da rev B e a correção pela referência (`g`), depois de validada.
- [x] Integrador digital para Rogowski passivo por canal (vale também na rev A): trapézio + passa-altas de 0,5 Hz, resposta trocada pela ideal raia a raia, erro < 3e-5 na bancada simulada; tipo de sensor gravado com a calibração (testado no PC; falta medir o tempo no ESP32-S3).
- [x] Hora UTC pelo NTP ou pelo PC (USB), com fronteiras de 10 s, 10 min e 2 h no relógio e `utc` nas mensagens.
- [ ] RTC com bateria: DS3231SN (TCXO, ±2 ppm) na placa 01 rev B. O firmware 0.11 (`ANALYZER_RTC=1`) tira a hora dele sem NTP ou PC, corrige a deriva do X1 a cada 10 min e mede a diferença (`rtc_offset_ms`). Firmware pronto; esquema e PCB da placa 01 rev B gerados (DRC limpo); falta a revisão manual e a fabricação.
- [x] Protocolo próprio do ANALYZER ([protocolo.md](protocolo.md)), com 8 canais, grandezas agregadas, marcas, eventos e forma de onda sob demanda.

**Sensores**

- [ ] Escolher a linha de sensores com classe declarada (TC classe 0,5 e/ou Rogowski classe 1) e abandonar o SCT-013 como sensor de medição.

**Ensaios**

- [ ] Definir o padrão de referência disponível (calibrador próprio, laboratório RBC/Inmetro ou analisador classe A para comparação).

## 10. Pendências desta especificação

- [ ] Confirmar no texto da IEC 61000-4-30 Ed. 3 + Amd. 1 todos os valores marcados [conferir]. Isso inclui a incerteza de corrente da classe S, os limites de desequilíbrio e de eventos, a ordem mínima de harmônica e o relógio.
- [ ] Confirmar no datasheet do ADS131M04 a deriva da referência interna, a deriva de ganho e o INL. **Rev B (ADS131M08, conferido em 2026-12-06):** referência ±0,1 %, 8/20 ppm/°C; ganho com a referência 10/20 ppm/°C; INL 7,5 ppm do fundo de escala; deriva de longo prazo de 385 ppm em 1000 h a 85 °C no TQFP (90 ppm no WQFN). Ver REV_B.md.
- [ ] Escolher a peça do divisor HV e recalcular a §4 com os valores reais. **Peça escolhida** (MMB 0207 HV, ver §9); a §4 só fecha com a deriva residual medida na bancada.
- [ ] Definir a faixa de temperatura de operação do produto (0–45 °C assumido) e a categoria ambiental da IEC 62586-1.
