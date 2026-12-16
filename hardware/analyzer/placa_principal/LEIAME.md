# PRISMA ANALYZER · Placa principal (rev H)

**Revisão F (2026-12-12):** a placa fica atrás da HMI Elecrow CrowPanel Advance
7" P4, com o contorno e os furos dela (176,9 × 104 mm), e reúne medição,
ESP32-S3, bateria 1S2P, alimentação da tela e relógio. A rede fica numa **ilha
isolada** cercada por um fosso de 7,2 mm sem cobre, sem ranhura. Veja o
[escopo, as peças e a disposição](REV_F.md). As revs G e H partem desta
disposição; os arquivos desta pasta são os da rev H (abaixo).

**Rev G (2026-12-13):** bornes de tensão Cliff FCR7370 soldados na face de baixo, na borda da ilha, no lugar dos fios dos bornes de painel (SEB 2610). Mudou em relação à rev F:

- J1–J5 são os bornes FCR7370, em x 8, 24, 40, 56 e 72 mm, na ordem L1, L2, L3, PE e N; os 6 pads de cada um estão na rede da fase e contam como alta tensão;
- a ilha cresceu 10 mm (fica em y > 42 no KiCad), e as colunas dos divisores subiram para y 57,7–80,5, em cima de cada borne;
- a referência (U2, RN1, R34, C10, C11) foi para a faixa nova da ilha; U4, C20 e C21 subiram 6 mm;
- saiu o furo da ilha (H3): a placa fica em 3 espaçadores e nos 5 bornes.

O plano, o que mudou na execução e os itens [conferir] do borne estão em [REV_G.md](REV_G.md).

**Rev H (2026-12-16):** bornes na lateral esquerda da caixa e M8 na direita, os dois embutidos (nada sai da caixa). **O esquema, o PDF e a PCB desta pasta são os da rev H** (DRC sem erros, sem itens desconectados e com paridade). Mudou em relação à rev G:

- 4 bornes (J2 L1, J3 L2, J4 L3, J1 N) na **borda esquerda** da ilha, com o flange 12,5 mm para dentro (x 11,9), em y 97, 81, 65 e 49 mm; **saiu o PE** (J5 e o divisor e o filtro dele, R22–R28 e C4), e o canal 3 do ADC de tensão fica em curto;
- os divisores viraram um **U** à direita de cada borne (MELF em x 33,4–55,8 e a perna baixa de pé em x 55,75), com as trilhas de alta tensão já saindo do `placa_principal.py`;
- os M8 (J6–J9) saíram para a [placa de sensores](../placa_sensores/), na face direita da caixa; no lugar deles, o **J6** (2 × 8, 1,27 mm, face de baixo) recebe o cabo plano dela.

Detalhes em [REV_H.md](REV_H.md). O texto abaixo ainda descreve a rev F onde as revs G e H não mudam nada (medição, barreira, ESP, bateria, firmware).

Arquivos: [placa_principal.kicad_sch](placa_principal.kicad_sch), [placa_principal.pdf](placa_principal.pdf), [placa_principal.kicad_pcb](placa_principal.kicad_pcb) e a [vista 3D](3d.png). Não edite no KiCad: o esquema sai de [ferramentas/esquema_principal.py](../ferramentas/esquema_principal.py) e a placa de [ferramentas/placa_principal.py](../ferramentas/placa_principal.py), e os dois são gerados e instalados aqui por:

```powershell
cd hardware/analyzer/ferramentas
python gerar_pcb.py --instalar
```

Ainda não há protótipo. Os valores marcados **[conferir]** precisam ser confirmados no datasheet ou na norma antes de fabricar; os que já foram conferidos estão em [Conferido nos datasheets](#conferido-nos-datasheets-2026-12-06). As revisões anteriores ficam no histórico do Git: rev A na tag `placas-rev-a`, rev B na `placas-rev-b`, e as revs C a E (Pi 5, HAT, CM5) na `antes-reorganizacao`.

Desde a rev B, a medição atende ao que a [especificação metrológica](../../../docs/analyzer/especificacao-metrologica.md) pede para a classe S com alta confiabilidade:
- **A cadeia se autoverifica:** referência externa e temperatura medidas o tempo todo.
- **O sensor de corrente é identificado:** os coeficientes vêm do próprio sensor.
- **A isolação é reforçada:** serve para CAT III 300 V em campo (decidido em 2026-12-06; ver [Isolação](#isolação-o-que-a-cat-iii-600-v-pede-2026-12-06)).

As decisões de sensor estão em [Decisões do usuário](#decisões-do-usuário).

## Mapa de canais

| Canal | U1 — tensão (isolado, GND_ISO) | U_I — corrente (sistema, GND) |
|---|---|---|
| 0–3 | L1–N, L2–N, L3–N; o 3 (PE–N até a rev G) em curto desde a rev H | IA, IB, IC, IN |
| 4 | REF_V: ADR4525 ÷ 3 = 0,833 V | REF_I: ADR4525 ÷ 3 = 0,833 V |
| 5 | NTC junto ao divisor HV | NTC junto às entradas de corrente |
| 6, 7 | entradas em curto no AGND | entradas em curto no GND |

Os canais 0–3 seguem a numeração atual do firmware e do protocolo. A ordem das 8 grandezas não muda; os canais 4–7 são novos e só de diagnóstico.

## Tensão

| Item | Valor |
|---|---|
| Divisor | 4 × 499 kΩ Vishay MMB 0207 HV (±1 %, ±50 ppm/°C, < 2 ppm/V, Umax 1000 V) + 2,10 kΩ 0,1 % 10 ppm/°C. Razão nominal 951,5 : 1; a tolerância de 1 % sai na calibração |
| Faixa | 600 V rms → 0,89 V pico; 120 % → 1,07 V pico (FS ±1,2 V, ganho 1) |
| Dissipação | 0,18 W na cadeia a 600 V (45 mW por resistor) |
| Pulso | 4 kV (CAT III 300 V) divididos por 4 resistores ≈ 1 kV cada. O MMB 0207 HV aceita 2 × Umax = 2 kV em pulso curto e tem curva de 1,2/50 µs pela IEC 60115-1 (datasheet 28880). Em operação: ≈ 110 V de pico por resistor a 300 V rms e 212 V a 600 V rms de faixa, contra 1000 V |
| Filtro | 470 + 470 Ω / 2,2 nF C0G. Com a perna baixa (2,1 kΩ) em série, τ ≈ 6,7 µs e fc ≈ 24 kHz |

**Por que o filtro mudou.** Na rev A a perna baixa do divisor somava 2,1 kΩ ao filtro e deixava fc perto de 3,9 kHz. Isso derruba a 50ª harmônica (2,5 kHz a 50 Hz; 3 kHz a 60 Hz) em vários por cento. Com fc ≈ 24 kHz:
- A queda a 3 kHz é de 0,8 %.
- Abaixo de 3 kHz o RC se comporta como um atraso constante de ≈ 6,7 µs. O `delay_us` da calibração já compensa esse atraso.
- O sinc3 do ADS131M08, com modulador a 4,096 MHz, cuida do resto do antialiasing.

**Carga do ADC.** A impedância de entrada do ADS131M08 é de 330 kΩ × 4,096 MHz / f_MOD com ganho 1, 2 ou 4 (datasheet, Eq. 4); com CLKIN de 8,192 MHz, f_MOD = 4,096 MHz e Zin = 330 kΩ. Ela fica em série com ≈ 3,0 kΩ, o que dá ≈ 0,9 % de erro de ganho fixo, que a calibração absorve. O datasheet não especifica a deriva térmica dessa impedância ("sem considerar tolerância e variação com a temperatura"). A estimativa de ≤ 0,01 % no orçamento tem de ser medida em bancada, em duas temperaturas.

**Deriva do divisor.** A razão deriva com a diferença de TCR entre a cadeia de 499 kΩ (MMB 0207 HV, ±50 ppm/°C) e a perna baixa (10 ppm/°C): até 60 ppm/°C no pior caso, ou 0,12 % em 20 °C. O coeficiente de tensão (< 2 ppm/V, ≈ 30 V rms por resistor a 127 V) muda a razão em ≤ 0,006 % entre 10 % e 120 % de Udin. Há dois caminhos para reduzir a deriva térmica:
1. **Compensar (escolhido, 2026-12-06):** o NTC do canal 5 fica junto ao divisor, e o coeficiente medido na calibração em 2 temperaturas corrige a razão. Com o ±50 ppm/°C de cada peça, esse coeficiente tem de ser medido **em cada aparelho**, não por tipo.
2. **Trocar a peça:** usar uma rede HV de razão casada (TCR de razão ≤ 5 ppm/°C) quando houver peça definida **[conferir]**, como pede a especificação.

O esquema já aceita os dois caminhos: os footprints MELF podem ser trocados pela rede.

## Corrente

**Decisão: a placa só recebe tensão.** Toda a configuração por canal vem do sensor:

| Sensor | Como liga | Sinal típico | Ganho do PGA | Firmware |
|---|---|---|---|---|
| TC com saída em tensão (333 mV; 1 V só com atenuação no plugue) | direto | 333 mV rms a In | 1 ou 2 | razão e fase da EEPROM |
| TC com saída em corrente (5 A, 1 A, mA) | **com a carga dentro do plugue** | o da carga | 1 | razão e fase da EEPROM; a carga faz parte do sensor calibrado |
| Rogowski passivo | direto (bobina) | ≈ 50–100 µV/A a 50 Hz | 8–128 | **integração digital** e constante da EEPROM |
| Rogowski com integrador | direto (saída do integrador) | 333 mV / 1 V a In | 1 ou 2 | como TC em tensão |

**Fundo de escala.** Com ganho 1, a faixa diferencial é ±1,2 V (referência interna). Um sensor de "1 V rms" chega a 1,41 V de pico na corrente nominal e satura. Esses sensores precisam de um divisor dentro do plugue, calibrado junto, como a carga do TC de corrente. Também serve um sensor de 333 mV. Com 333 mV a In, sobra margem até ≈ 2,5 × In de pico com ganho 1 e ≈ 1,27 × In com ganho 2. O firmware 0.12 confere isso: com a corrente pelo sensor, um `i_max` da EEPROM acima do fundo de escala do canal sai em `sensor_overrange`, e o app mostra o aviso `cal.sensor_overrange`.

Por que não há carga nem jumper na placa:
- **Segurança.** Um TC de corrente desligado com a carga na placa fica com o secundário aberto, o que gera alta tensão. Com a carga no plugue, o secundário nunca abre.
- **Metrologia.** A carga é calibrada junto com o TC, como um só sensor, e o erro da carga entra no certificado do sensor.
- **Configuração.** O modo de cada canal é escolhido pelo sensor. Não sobra jumper para esquecer.

Cada canal tem:
- **Conector M8 de 4 pinos com trava:** 1 = sinal +, 2 = sinal −, 3 = ID (1-Wire), 4 = GND e blindagem. Peça escolhida (2026-12-06): Phoenix SACC-DSI-M8FS-4CON-L-180 (1694376), fêmea, código A, IP67, 30 V / 4 A, rosca M12 × 1, montagem por trás com porca chata por fora, furo em "D" (Ø 12,2 com chato a 10 mm), painel de até 4,0 mm. A saída é por 4 pinos de Ø 0,6 mm para solda em placa, e não por copos para fio (datasheet de 2012). Nas revs F e G ele ia soldado direto na placa (J6–J9), com acesso pela tampa traseira; desde a rev H fica na [placa de sensores](../placa_sensores/), embutido num rebaixo da face direita da caixa e sem a porca (a placa fica presa em guias da caixa).
- **Supressores ESD9B5.0ST5G nos três pinos:** bidirecionais, 15 pF típicos (0 V, 1 MHz), V_RWM = 5,0 V e fuga ≤ 100 nA a 5 V (datasheet onsemi). Com sinais ≤ 1,2 V a fuga é bem menor e só gera offset DC, que a medição em CA descarta. TVS grandes (SMAJ) teriam capacitância de nF, que varia com a tensão e distorce o sinal de uma bobina.
- **Polarização:** 100 kΩ por perna ao GND, que fixa o modo comum de um sensor flutuante. Com a fonte da bobina na faixa de 100–400 Ω, a carga de 200 kΩ diferencial vale 0,2 %, que a calibração absorve.
- **Filtro:** 470 + 470 Ω 0,1 % / 2,2 nF C0G, com fc ≈ 77 kHz e τ ≈ 2 µs.

### Integração do Rogowski (firmware 0.5)

Implementada no núcleo e válida também na rev A; ver [README do firmware](../../../firmware/analyzer_esp32s3/README.md#bobina-de-rogowski-integração-digital):
- **No tempo:** integrador trapezoidal com passa-altas de 0,5 Hz, normalizado para ganho 1 na frequência nominal.
- **Nas raias:** a resposta real é trocada pela ideal raia a raia (exato e independente do passa-altas).
- **Escala:** em A por volt na frequência nominal. Com a EEPROM, ela vem da constante declarada do sensor (V/A na frequência de referência), e a calibração do sistema continua por cima.

### Identificação do sensor (EEPROM)

Peças:
- **No plugue:** DS28E07, com 1024 bits e ROM de 64 bits única. A ROM serve de número de série eletrônico.
- **Na placa:**
  - DS2484: mestre 1-Wire, I2C 0x18;
  - TMUX1108: escolhe o conector (S1–S4);
  - PCA9536: I2C 0x41, comanda A0–A2 e EN do multiplexador. O EN tem pull-down, então na partida nenhum conector fica ligado.

O pulso de presença do 1-Wire diz se há sensor no conector.

Registro gravado no sensor (128 bytes, little-endian, versão 1):

| Bytes | Campo | Tipo | Nota |
|---|---|---|---|
| 0–3 | `"PRS"` + versão (1) | char[3] + u8 | |
| 4 | tipo | u8 | 1 TC tensão, 2 TC corrente com carga, 3 Rogowski passivo, 4 Rogowski com integrador |
| 5 | ganho do PGA recomendado | u8 | 1…128 |
| 6–7 | frequência de referência | u16 | Hz (50 ou 60) para `M` e a fase |
| 8–11 | razão | f32 | A por V no conector (TC) ou V/(A·Hz) (Rogowski passivo) |
| 12–15 | atraso de fase | f32 | µs na frequência de referência (positivo = sensor atrasa) |
| 16–19 | corrente nominal | f32 | A rms |
| 20–23 | corrente máxima | f32 | A rms |
| 24–25 | classe | u16 | em 0,01 % (50 = classe 0,5) |
| 26–27 | reservado | | |
| 28–43 | modelo | char[16] | |
| 44–47 | data da calibração | u32 | UTC, s |
| 48–63 | identificação do certificado | char[16] | |
| 64–111 | correção por corrente (até 8 pontos) | 8 × {u16 corrente em 0,1 % de In; i16 erro de razão em 10 ppm (±32 %); i16 atraso em 10 ns (±327 µs)} | opcional, em ordem crescente de corrente; pontos com corrente 0 são vazios e só podem vir no fim |
| 112–123 | reservado | | |
| 124–127 | CRC-32 dos bytes 0–123 | u32 | o mesmo CRC da calibração do aparelho |

**Implementado:**
- **Firmware:** `lib/analyzer_acq/sensor_id` faz a leitura, a validação e a escrita do registro. Também calcula a escala nominal do canal e a correção de razão por corrente, interpolada entre os pontos.
- **App:** `prisma.core.sensor_record` monta o registro a partir do certificado, e Aquisição → Gravar o registro do sensor de corrente… o grava pela USB (`sensor_data` + `sensor_write`, firmware 0.9).
- **Testes cruzados:** o registro gravado pelo app é lido pelo firmware e recodificado igual, byte a byte.
- **Driver:** `lib/analyzer_acq/sensor_link` (firmware 0.6, `ANALYZER_SENSOR_ID=1`): varredura de um conector a cada 500 ms, troca de sensor confirmada em duas leituras, linha `pq_sensor` e gravação do registro com conferência. Testado no PC contra o barramento simulado; falta a placa.

Um sensor sem EEPROM, ou com CRC errado, entra como **"não identificado"**. Nesse caso:
- o canal usa a calibração do aparelho;
- o diagnóstico acusa o sensor não identificado;
- o `pq_info` informa o canal fora da calibração.

## Autoteste contínuo (canais 4–7)

- **Referência (canal 4).** O ADR4525 (2,5 V, 0,02 %, 2 ppm/°C classe B; conferido) passa por um divisor de razão casada (3 resistores de uma LT5400AIMS8E-1, 4 × 10 kΩ, casamento de 0,01 % e 0,2 ppm/°C; RN1 e RN2) e entrega 0,833 V. A deriva da razão fica bem abaixo da do próprio ADR4525. Na calibração o firmware grava a leitura `r_cal` desse canal. Em operação, depois de um filtro de minutos, calcula `g = r_cal / r`. O que `g` mostra:
  - a deriva da referência interna e do ganho do ADC, que vale para os canais 0–3 do mesmo ADC no ganho 1;
  - com |g − 1| > 0,05 %, um aviso; com > 0,2 %, uma falha de diagnóstico, porque a referência externa ou o ADC está fora;
  - a correção é aplicada só depois de validada em bancada: primeiro registrar, depois corrigir.
- **Temperatura (canal 5).** O NTC de 10 kΩ (B 3435) vai com 47 kΩ 0,1 % a partir da mesma referência, então a medida é razão-métrica e não depende da deriva da referência. A leitura é 0,44 V a 25 °C e fica abaixo de 1,2 V acima de −10 °C. Ela serve para três coisas:
  - corrigir o TCR do divisor;
  - registrar a temperatura em cada intervalo;
  - indicar quando a calibração é usada fora da faixa de temperatura em que foi feita.
- **Curto (canais 6 e 7).** Medem o offset e o ruído do ADC a cada janela. Ruído acima do normal indica placa contaminada, EMI ou ADC danificado.
- **Comparação cruzada.** As duas referências (uma em cada domínio) e os dois NTCs têm que concordar. Se uma referência divergir, a falha é localizada no lado dela.

## Barreira de isolação

| Sinal | Isolador | Sentido |
|---|---|---|
| alimentação 3,3 V → VISO | ISOW7741 (isoPower) | → rede |
| SCLK_V, MOSI_V, CS_V | ISOW7741 A, B, C | → rede |
| MISO_V | ISOW7741 D | ← rede |
| CLK 8,192 MHz, ~SYNC | ISO7762 A, B (C e D reservas, entradas no GND) | → rede |
| ~DRDY_V | ISO7762 E (F reserva) | ← rede |

- **Isolação reforçada.** Os dois isoladores têm certificado TÜV de isolação reforçada pela **EN 61010-1 até 600 V rms de trabalho**: ISOW7741 (DFM) e ISO7762 (DW-16), 5000 V rms. Os dois têm CLR e CPG > 8 mm, CTI > 600 V e grupo de material I. A categoria de sobretensão I–IV vale para rede de 600 V rms. Os mesmos > 8 mm valem para o componente. Na placa, a distância entre os pads é de 7,25 mm, e o datasheet avisa que os pads não podem reduzir o escoamento. Para a categoria decidida, **CAT III 300 V**, as fontes secundárias pedem de 5,5 a 6,5 mm na placa, contra os 7,25 mm atuais; falta confirmar no texto da IEC 61010-1 / 61010-2-030 **[conferir]**. Só se a norma pedir mais de 7,25 mm é preciso trocar de encapsulamento (ver [PCB](#pcb-rascunho-gerado) e [Isolação](#isolação-o-que-a-cat-iii-600-v-pede-2026-12-06)).
- **PCB.** A rede fica numa ilha cercada por um fosso de 7,2 mm sem cobre em todas as camadas (`BAR` = 3,6 mm em `placa_principal.py`), sem ranhura nem corte. Os isoladores atravessam o trecho vertical do fosso, com os pads a 7,25 mm entre si. Ver [Placa e isolação](REV_F.md#placa-e-isolação-2026-12-12).
- **ISOW7741.** Com o VSEL em curto com o GND2, o VISOOUT é de 3,3 V ± 5 % com VDD de 3,3 V, de 0 a 60 mA. A eficiência é de 43 % a 60 mA. O consumo do lado isolado:
  - ADS131M08 em alta resolução: ≤ 8,6 mA (AVDD ≤ 7,7 mA, DVDD ≤ 0,9 mA);
  - lado 2 do ISO7762: alguns mA, na faixa de 3 a 10 mA perto de 10 Mbps;
  - divisores da referência e do NTC: < 0,2 mA;
  - ADR4525: ≤ 0,95 mA.

  Somam menos de 30 mA, com folga de 2× sobre os 60 mA.
- **EN/FLT.** O pino funciona **ou** como entrada **ou** como saída de falha. Aqui ele é entrada, com pull-up de 10 kΩ, e o conversor fica sempre ligado. Desde a rev C ele vai também ao IO21 do ESP, que lê a falha (nível baixo). O GPIO fica como entrada: se o firmware o puser em saída baixa, desliga o isoPower.
- **EMI (datasheet, 12.1 e Figura 12-1).** O esquema e a PCB seguem o leiaute de referência:
  - 10 nF em 0402 a menos de 1 mm dos pinos VDD (9), VIO (1), VISOOUT (12) e VISOIN (20);
  - 1 µF e 10 µF em seguida;
  - ferrites BLM15EX331SN1 no VISOOUT **e** no GND2 (rede GNDP_ISO, com o VSEL);
  - nenhum plano e nenhuma via a menos de 4 mm dos pinos 11 e 12. Em F.Cu passam só o desacoplamento e o EN_IO2.

  Falta medir o ruído nos canais 6–7 em bancada.

## ESP32-S3, bateria e HMI (rev F)

O ESP32-S3-WROOM-1-N8R8, o USB-C, o BQ25895 com o pack 1S2P, o boost da tela, o TPS63001, o DS3231 e a ligação com a CrowPanel estão em [REV_F.md](REV_F.md), com a tabela de GPIOs do ESP.

## Impacto no firmware

1. ~~`analyzer_acq`: quadro de 10 palavras; dois hosts SPI com transação simultânea; canais 4–7 de cada ADC num bloco de diagnóstico, fora do anel principal.~~ Feito no firmware 0.10 (`ANALYZER_REV_B=1`, autoteste em `selftest`, linha `pq_selftest`); falta a bancada.
2. ~~Novo `sensor_id`: varredura 1-Wire na partida e a cada 2 s, leitura e validação do registro, evento quando o sensor é trocado.~~ Feito no firmware 0.6 (`sensor_link`, linha `pq_sensor`); falta a bancada.
3. Calibração v3 (feita no firmware 0.7, a correção por corrente no 0.8 e a temperatura e a referência pelos canais 4–7 no 0.10; ver o [README do firmware](../../../firmware/analyzer_esp32s3/README.md#calibração-v3-firmware-07)):
   - `r_cal` de cada referência;
   - temperatura da calibração;
   - coeficiente térmico do divisor;
   - a ROM de cada sensor usado na calibração (calibrar com um sensor e medir com outro vira diagnóstico).
4. ~~Integrador do Rogowski (tipo 3).~~ Feito no firmware 0.5 (seleção manual por canal; com a rev B, pela EEPROM).
5. Temperaturas, `g` das referências e ruído dos canais em curto: na linha `pq_selftest` (firmware 0.10), com os achados no diagnóstico do app; os sensores identificados, no `pq_sensor`.
6. **Rev F (firmware 0.18 a 0.20, ambiente `analyzer_revf`; testado no PC, falta a placa):**
   - ligação com a CrowPanel pela UART0 (GPIO43/44), com CRC-32 em cada linha: a HMI descarta o que o ROM do ESP32-S3 escreve na partida;
   - BQ25895 (I2C 0x6A): limite de entrada pelo CC do USB-C (IO9/IO10), carga de 960 mA e entrada até 1,5 A até medir o aquecimento na bancada, INT no IO13;
   - DS3231 (0x68) com SQW de 1 Hz no IO47 (`ANALYZER_RTC`);
   - chave da tela (HMI_EN, IO14) e botão liga/desliga (IO48), com o modo de transporte;
   - leitura da falha do isoPower no IO21.

Os itens 2 e 4 não dependem da rev B: o integrador funciona com a rev A, e a identificação pode ser simulada no app.

## PCB (rascunho gerado)

![placa principal rev F em 3D](3d.png)

<sub>Render do KiCad, vista pela face dos componentes, que olha para a tampa traseira. A rede fica na ilha do canto de baixo à esquerda.</sub>

`python gerar_pcb.py` gera o esquema e a placa em `ferramentas/saida/placa_principal/`; com `--instalar`, copia o esquema, o PDF, a PCB e a vista 3D para esta pasta. As posições estão em [ferramentas/placa_principal.py](../ferramentas/placa_principal.py), e a disposição está explicada em [REV_F.md](REV_F.md#placa-e-isolação-2026-12-12).

**Resultado da rev H (2026-12-16):**

- **Placa:** 202 peças (12 a menos que na rev F: saíram o PE e os M8). A rota tem 1561 trilhas e 301 vias do Freerouting, mais as de potência e de costura.
- **DRC:** sem erros, tudo conectado, paridade com o esquema; sobram os 2 avisos de serigrafia do ESP32-S3 na borda de cima.
- **Rota:** com o Freerouting 2.6.0 (o 2.5.0 deixa 107 ligações sem rota nesta placa). Os 6 pads de cada borne já saem do `placa_principal.py` ligados entre si na face de baixo, e as ligações de cada divisor em U (0,5 mm, na face de cima), também; uma faixa de 0,7 mm sem trilha corre pela borda nas faces de fora.

**Resultado da rev F (2026-12-12):**

- **Placa:** 176,9 × 104 mm (o contorno da CrowPanel), 4 camadas, 214 peças. A rota tem cerca de 1520 trilhas e 330 vias, contando as de costura. As referências que não acham lugar livre ficam só na F.Fab e aparecem no `montagem.pdf` de `fabricar.py`.
- **DRC:** sem erros, tudo conectado, paridade com o esquema. Sobram 2 avisos de serigrafia do ESP32-S3, que encosta na borda de cima, com a antena para fora do cobre.
- **Isolação e alta tensão:** fosso de 7,2 mm em volta da ilha; as distâncias da alta tensão são as da rev B, conferidas pelo DRC (classe HV, `.kicad_dru` de 3 mm, áreas de regra "alta tensão L1…L3" e "furo da ilha"). Na rev G a área do furo da ilha saiu com o furo, e as de alta tensão passaram a ser duas por fase: uma no borne e outra no divisor.
- **Isoladores:** o bloco do U1, do ADR4525 e dos isoladores tem as mesmas posições da rev B, 23 mm mais abaixo. Valem as conferências do laço do isoPower abaixo.

Para revisar à mão no KiCad antes de fabricar (itens da rev B; a disposição do isoPower é a mesma):

- Laço do isoPower: o leiaute já segue a Figura 12-1 (C41/C42/C14, FB2/FB4, áreas de regra "ISOW7741 sem plano"). Medido por script na placa gerada em 2026-12-06:
  - VISOOUT (pino 12) e GND2 (pino 11) correm em par até C41/C42/C14, paralelas a 1,2 mm, com ≈ 10 mm cada: simétricas, como pede o datasheet.
  - GND2 (pino 13) não tem caminho curto até o pino 11, porque a trilha do pino 12 fica no meio. Ele dá a volta por baixo, com ≈ 10 mm, até a FB4, e fecha um segundo laço de ≈ 10 × 2,4 mm em volta da VISOOUT.
  - Esse laço não encurta na F.Cu: a parte de baixo do corpo é a faixa da barreira, e as áreas de regra proíbem trilha nas outras camadas ali.
  - **Feito (2026-12-06): C46**, 10 nF 0402 entre VISOOUT e GND2, em pé entre os pinos 12 e 13 do U3 (na rev B em x 75,2, y 36,8; na rev F, 23 mm mais abaixo). O pino 13 ganhou um laço curto (pino 12 → C46 → pino 13, ≈ 2 mm). A corrente de chaveamento dos dois pinos de GND2 fecha junto do chip: o 11 pelo C41 e o 13 pelo C46.
  - O caminho de baixa frequência do pino 13 até a FB4 continua, porque a rede é uma só. Agora ele passa pela face de baixo, com 2 vias, fora da zona de 4 mm. DRC final: 0 erros, 0 avisos, paridade 0.
  - Se o ruído irradiado aparecer na bancada, comparar com o leiaute da EVM da TI.
- Serigrafia: conferir a leitura das referências e onde pôr as que ficaram na F.Fab (ou deixar só no desenho de montagem).

## Decisões do usuário

- **Sensor de corrente:** TC classe 0,5 **e** Rogowski classe 1. Entrada configurável por canal, identificação no conector (2026-12-04).
- **Rede da referência:** LT5400A (2026-12-06), pela deriva de razão desprezível; a correção `g` pela referência continua útil.
- **Divisor de tensão:** Vishay MMB 0207 HV, 499 kΩ ±1 % (2026-12-06), pela margem de pulso. A deriva térmica fica com a correção pelo NTC, calibrada em cada aparelho.
- **Categoria de medição:** CAT III 300 V ao terra (2026-12-06), em vez de CAT III 600 V. Cobre 127/220, 220/380 e 277/480 V com neutro aterrado.
- **Padrão de calibração:** ainda não definido. O projeto não depende dele; as rotas estão em [calibracao.md](../../../docs/analyzer/calibracao.md).
- **Arquitetura (2026-12-12):** a HMI é a CrowPanel Advance 7" P4; esta placa fica atrás dela, com o mesmo contorno, e reúne medição, ESP32-S3, bateria 1S2P, alimentação da tela e relógio. Daí a rev F.
- **Isolação na placa (2026-12-12):** ilha isolada com fosso contínuo de 7,2 mm, sem ranhura (a ranhura foi recusada: feia e com risco de quebrar a placa).

## Isolação: o que a CAT III 600 V pede (2026-12-06)

A norma não é pública. Os números abaixo vêm de fontes secundárias e precisam ser conferidos no texto da IEC 61010-1 / 61010-2-030 antes de fabricar **[conferir]**.

- **Relatório de ensaio de um multímetro CAT III 600 V** (laboratório Eurber, relatório EBSZ240403023S, PD2, até 2000 m): limites aplicados de **5,5 mm (básica) e 10,5 mm (reforçada) no ar**. Na placa, 5,5 mm para a básica; na caixa, 7,1 / 14,2 mm de escoamento.
- **TI SLLA563 (IEC 61010-1, Tabela K.2, rede em categoria II):** 3,0 mm básica / 6,0 mm reforçada de 300 a 600 V. Essa é a base do certificado "reforçado EN 61010-1 até 600 V rms" dos isoladores, e **não** se aplica a entrada de medição CAT III.
- **Pela IEC 60664-1 (estimativa):** o impulso da CAT III 600 V é de 6 kV, e a isolação reforçada sobe um nível, para 8 kV. Isso dá ≈ 8 mm no ar, contra os 10,5 mm do relatório. A diferença tem de ser resolvida na norma.

- **Broadcom AV02-2041EN, "Regulatory Guide to Isolation Circuits", Tabela 4.1.3** (IEC 61010-1 a partir da IEC 60664, grau de poluição 2, placa sem verniz; pela data, da 2ª edição da norma): em CAT III, **300 V: 3 / 3 mm na básica e 6,5 / 6,5 mm na reforçada** (no ar / na superfície); 600 V: 5,5 / 5,5 e 11,5 / 11,5 mm. É a única tabela completa achada em fonte legível (lida em 2026-12-06) e a mais conservadora para 300 V.

Com qualquer desses números, os **7,25 mm** entre os pads do U3/U4 **não bastam para isolação reforçada em CAT III 600 V**. Os 8 mm dos próprios isoladores também não. Com **CAT III 300 V**, a placa atual atende mesmo pelo valor mais conservador: o impulso de 4 kV, com a reforçada a 6 kV, dá ≈ 5,5 mm, e a tabela da Broadcom pede 6,5 mm. A placa tem 7,2 mm entre as áreas de cobre e 7,25 mm entre os pads. Acima de 2000 m de altitude as distâncias no ar aumentam (fator da IEC 60664-1), e o aparelho é especificado até 2000 m.

O que decide é a tensão **ao terra** nas entradas:
- 480Y/277 V, 380/220 V ou 220/127 V com neutro aterrado: no máximo 277 V ao terra. CAT III 300 V cobre.
- Um sistema de 480 V em triângulo sem neutro (ou com fase aterrada): até 480 V ao terra. Esse caso pede 600 V.

Caminhos:
1. **Manter CAT III 600 V reforçada:** barreira de ≥ 10,5 mm, com isoladores de corpo extra-largo e alimentação isolada com o mesmo afastamento.
   - Isoladores: DWW, > 14,5 mm, como o ISO7741DWW. Falta achar o equivalente do ISO7762.
   - Alimentação isolada: o ISOW7741 não existe em corpo extra-largo. Precisa de um conversor com transformador de isolação reforçada.
2. **Declarar CAT III 300 V** (cobre sistemas de até 480 V entre fases com neutro aterrado): a placa atual serve.
3. **Declarar CAT II 600 V:** para medições depois da tomada, não no quadro.

**Decisão do usuário (2026-12-06): CAT III 300 V.** A barreira atual (ISOW7741 + ISO7762, 7,25 mm entre pads) fica. O manual e a marcação dos bornes têm de dizer "CAT III 300 V". Sistemas de 480 V em triângulo sem neutro ficam fora do uso previsto.

## Conferido nos datasheets (2026-12-06)

| Item | Fonte | Resultado | Ação |
|---|---|---|---|
| REFIN do ADS131M08 | SBAS950B | A referência interna é o padrão (EXTREF_EN = 0, registro CLOCK). O REFIN é a entrada da referência externa, e todas as tabelas foram medidas com 100 nF no REFIN | O REFIN deixou de ir ao AGND: C44/C45 de 100 nF. Não usar o modo current-detect, que proíbe capacitor no REFIN |
| Pinagem do ADS131M08 (TQFP-32) | SBAS950B, Figura 11-1 | Igual ao símbolo do KiCad | — |
| Impedância de entrada | SBAS950B, Eq. 4 | 330 kΩ a f_MOD = 4,096 MHz (ganho 1–4) | Deriva não especificada: medir em bancada |
| Deriva do ADC | SBAS950B | Referência interna: ±0,1 % a 25 °C, 8 (típ.) / 20 (máx.) ppm/°C. Ganho com a referência: 10 / 20 ppm/°C. **Deriva de longo prazo: 385 ppm (TQFP) contra 90 ppm (WQFN)**, em 1000 h a 85 °C. INL de 7,5 ppm do fundo de escala | O canal 4 (ADR4525) acompanha essa deriva. A versão WQFN (RUK) deriva 4× menos: considerar na próxima revisão |
| Faixa de entrada | SBAS950B | ±1,2 V diferencial (ganho 1). Entrada absoluta de AGND − 1,3 V até AVDD | Sensores de 1 V rms precisam de divisor no plugue (ver [Corrente](#corrente)) |
| VSEL, corrente e EN/FLT do ISOW7741 | SLLSFK1C | 3,3 V com VSEL no GND2, até 60 mA; EN/FLT é entrada ou saída | Ver [Barreira](#barreira-de-isolação) |
| Leiaute do isoPower | SLLSFK1C, 12.1 e Figura 12-1 | 10 nF 0402 a < 1 mm; ferrites no VISOOUT e no GND2; nada a < 4 mm dos pinos 11/12 | C39–C43, FB4, GNDP_ISO e áreas de regra na PCB |
| Isolação | SLLSFK1C, SLLSER1H | Os dois são reforçados pela EN 61010-1 até 600 V rms de trabalho; CLR/CPG > 8 mm | Falta a distância da placa pela norma |
| ESD9B5.0ST5G | onsemi ESD9B/D | 15 pF, V_RWM 5 V, fuga ≤ 100 nA | — |
| ADR4525 (classe B) | Analog Devices, cópia da RS | Erro inicial ±0,02 %, 2 ppm/°C máx. (−40 a 125 °C); VIN de 3 a 15 V, queda ≤ 500 mV sem carga; IQ 700 µA típ. / 950 µA máx.; saída ≥ 1 µF; pino 8 = TP, "do not connect"; deriva de longo prazo 25 ppm (1000 h a 60 °C) | O esquema já atende (1 µF na saída, 100 nF na entrada, pino 8 livre) |
| Pulso dos MELF | Vishay 28880 (MMA 0204 HV, MMB 0207 HV) | 340 kΩ a 10 MΩ (E96: 499 kΩ existe), ±1 %, ±50 ppm/K, < 2 ppm/V, Umax 1000 V AC rms/DC, 2 × Umax em sobrecarga curta, 1 W a 70 °C, ESD 4 kV | Escolhido pelo usuário em 2026-12-06 |

## Pendências

- [ ] Itens da rev F: ver [REV_F.md](REV_F.md#pendências) (consumo da CrowPanel, pinos dos cabos, espaçadores, aquecimento do caminho de potência, autonomia).
- [ ] Ainda **[conferir]**:
  - distância de escoamento e isolação da placa pela IEC 61010-1 / 61010-2-030 para CAT III 300 V: de 5,5 a 6,5 mm nas fontes secundárias, contra 7,2 mm na placa; falta só o texto da norma;
  - deriva da impedância de entrada do ADC (bancada).
- [ ] Revisão manual da PCB, como a da rev B ([REVISAO_PCB.md](../REVISAO_PCB.md)): isolação, laço do isoPower, antena do ESP, serigrafia.
- [ ] Bancada da primeira placa (`scripts/bancada_analyzer.py`).
- [x] Datasheets do ADS131M08, ISOW7741, ISO7762 e ESD9B5.0 conferidos ([tabela](#conferido-nos-datasheets-2026-12-06)).
- [x] Rede casada do divisor da referência: **LT5400AIMS8E-1** (4 × 10 kΩ, grau A; decisão do usuário, 2026-12-06), RN1/RN2. Pinagem conferida no datasheet: R1 = 1–8, R2 = 2–7, R3 = 3–6, R4 = 4–5; pad exposto (9) isolado dos resistores, ligado ao GND do lado como blindagem AC. A biblioteca do KiCad não tem o LT5400: `esquema_principal.py` gera o símbolo `PRISMA:LT5400` e a `PRISMA.kicad_sym` ao lado do esquema.
- [x] Firmware da medição: itens 1–5 de [Impacto no firmware](#impacto-no-firmware) (testado no PC, firmware 0.10).
