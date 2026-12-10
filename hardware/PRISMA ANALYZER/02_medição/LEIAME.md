# PRISMA ANALYZER · 02 Medição (rev B)

**Estado:** esquema proposto, 2026-12-04. ERC sem erros nem avisos (`kicad-cli`). PCB gerada em 2026-12-06 (`gerar_pcb.py 02`, DRC limpo; ver [PCB](#pcb-rascunho-gerado)). Ainda não há protótipo. Os valores marcados **[conferir]** precisam ser confirmados no datasheet ou na norma antes de fabricar; os que já foram conferidos estão em [Conferido nos datasheets](#conferido-nos-datasheets-2026-12-06).

Arquivos: [02_medição.kicad_sch](02_medição.kicad_sch), [02_medição.pdf](02_medição.pdf) e [02_medição.kicad_pcb](02_medição.kicad_pcb). Não edite no KiCad: o esquema sai de [ferramentas/esquema_02.py](../ferramentas/esquema_02.py) e a placa de [ferramentas/placa_02.py](../ferramentas/placa_02.py), e os dois são gerados e instalados aqui por:

```powershell
cd "hardware/PRISMA ANALYZER/ferramentas"
python gerar_pcb.py 02 --instalar
```

A rev A (2 × ADS131M04, isolação básica) está no histórico do Git, na tag `placas-rev-a`.

A rev B leva a placa ao que a [especificação metrológica](../../../docs/analyzer/especificacao-metrologica.md) pede para a classe S com alta confiabilidade:
- **A cadeia se autoverifica:** referência externa e temperatura medidas o tempo todo.
- **O sensor de corrente é identificado:** os coeficientes vêm do próprio sensor.
- **A isolação é reforçada:** serve para CAT III 300 V em campo (decidido em 2026-12-06; ver [Isolação](#isolação-o-que-a-cat-iii-600-v-pede-2026-12-06)).

As decisões de sensor estão em [Decisões do usuário](#decisões-do-usuário).

## O que muda em relação à rev A

| Item | Rev A | Rev B | Por quê |
|---|---|---|---|
| ADCs | 2 × ADS131M04 (4 canais) | 2 × **ADS131M08** (8 canais), mesmo clock e ~SYNC | 4 canais livres por ADC para autoteste sem interromper a medição |
| Canais 4–7 de cada ADC | — | 4 = referência ADR4525, 5 = NTC, 6–7 em curto | deriva de ganho, temperatura, offset e ruído medidos a cada amostra |
| Divisor de tensão | 6 × 330 kΩ 1206 (TCR não especificado) | 4 × 499 kΩ **MELF 0207 HV** (Vishay MMB 0207 HV) + 2,10 kΩ 0,1 % 10 ppm/°C | tensão de pulso, VCR e TCR especificados |
| Filtro antialiasing | 1k + 1k / 10 nF (fc ≈ 3,9 kHz na tensão) | 470 + 470 / **2,2 nF** C0G (fc ≈ 24 kHz na tensão, 77 kHz na corrente) | harmônicas até a 50ª sem queda relevante; o RC vira um atraso fixo |
| Entrada de corrente | jack P2, carga 27 Ω + jumper, ÷2 | **M8 4 pinos com trava**, só entrada em tensão, polarização 100k | sem jumper, sem secundário de TC aberto, sensor identificado |
| Identificação do sensor | — | EEPROM 1-Wire DS28E07 no plugue; DS2484 + TMUX1108 + PCA9536 no I2C | razão, fase, classe e número de série vêm do sensor |
| Isoladores | ADuM5402 + ADuM1400 (**básica**, 2,5 kV) | **ISOW7741** (isoPower + SPI) + **ISO7762** (clock, ~SYNC, ~DRDY), reforçados | CAT III 300 V em campo |
| Interface com o ESP | J10 2×6, um SPI | J10 **2×8**: dois SPI independentes + I2C | ADS131M08 tem 10 palavras por amostra: em série não cabe no período |

## Mapa de canais

| Canal | U1 — tensão (isolado, GND_ISO) | U_I — corrente (sistema, GND) |
|---|---|---|
| 0–3 | L1–N, L2–N, L3–N, PE–N | IA, IB, IC, IN |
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
- **Conector M8 de 4 pinos com trava:** 1 = sinal +, 2 = sinal −, 3 = ID (1-Wire), 4 = GND e blindagem. Peça escolhida (2026-12-06): Phoenix SACC-DSI-M8FS-4CON-L-180 (1694376), fêmea, código A, IP67, 30 V / 4 A, rosca M12 × 1, montagem por trás com porca chata por fora, furo em "D" (Ø 12,2 com chato a 10 mm), painel de até 4,0 mm. A saída é por 4 pinos de Ø 0,6 mm para solda em placa, e não por copos para fio (datasheet de 2012). Ele fica na lateral esquerda da caixa impressa; um chicote curto leva ao JST PH de 4 vias (J6–J9) na placa (pinagem em ../caixa/chicotes.md).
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
- **PCB.** A faixa sem cobre tem 7,2 mm em todas as camadas (`BAR` = 3,6 mm em `placa_02.py`; era 6,8 mm na rev A), com a ranhura fresada no meio. Os pads dos isoladores ficam a 7,25 mm entre si. `rota.py` lê a faixa da área de regra da placa.
- **ISOW7741.** Com o VSEL em curto com o GND2, o VISOOUT é de 3,3 V ± 5 % com VDD de 3,3 V, de 0 a 60 mA. A eficiência é de 43 % a 60 mA. O consumo do lado isolado:
  - ADS131M08 em alta resolução: ≤ 8,6 mA (AVDD ≤ 7,7 mA, DVDD ≤ 0,9 mA);
  - lado 2 do ISO7762: alguns mA, na faixa de 3 a 10 mA perto de 10 Mbps;
  - divisores da referência e do NTC: < 0,2 mA;
  - ADR4525: ≤ 0,95 mA.

  Somam menos de 30 mA, com folga de 2× sobre os 60 mA.
- **EN/FLT.** O pino funciona **ou** como entrada **ou** como saída de falha. Aqui ele é entrada, com pull-up de 10 kΩ, e o conversor fica sempre ligado. Para ler a falha, ele precisa ir a um GPIO do ESP com pull-up ≥ 5 kΩ, mas o J10 não tem pino livre.
- **EMI (datasheet, 12.1 e Figura 12-1).** O esquema e a PCB seguem o leiaute de referência:
  - 10 nF em 0402 a menos de 1 mm dos pinos VDD (9), VIO (1), VISOOUT (12) e VISOIN (20);
  - 1 µF e 10 µF em seguida;
  - ferrites BLM15EX331SN1 no VISOOUT **e** no GND2 (rede GNDP_ISO, com o VSEL);
  - nenhum plano e nenhuma via a menos de 4 mm dos pinos 11 e 12. Em F.Cu passam só o desacoplamento e o EN_IO2.

  Falta medir o ruído nos canais 6–7 em bancada.

## Interface com o ESP32-S3 (J10, 2×8)

| Pino | Sinal | Pino | Sinal |
|---|---|---|---|
| 1 | +3V3 (placa 01) | 2 | GND |
| 3 | SCLK_I | 4 | SCLK_V |
| 5 | MOSI_I | 6 | MOSI_V |
| 7 | MISO_I | 8 | MISO_V |
| 9 | ~CS_I | 10 | ~CS_V |
| 11 | ~DRDY_I | 12 | ~DRDY_V |
| 13 | ~SYNC/~RESET | 14 | SDA |
| 15 | SCL | 16 | GND |

- **Dois SPI.** O ADS131M08 manda 10 palavras de 24 bits por amostra (status, 8 canais, CRC), ou seja, 240 bits. A 8 MHz cada ADC leva 30 µs:
  - em série, os dois somam ≈ 64 µs, mais que o período de 62,5 µs;
  - com SPI2 e SPI3 do ESP32-S3 lendo em paralelo, ≈ 32 µs.
- **I2C.** DS2484 (0x18) e PCA9536 (0x41), com pull-ups de 2,2 kΩ na placa 02.
- **Conector (2026-12-10).** O J10 é uma barra macho 2×8 de 90°: os pinos ficam paralelos à placa e saem 6 mm da borda. Um cabo 2×8, pino a pino, liga o J10 ao J8 da placa 01, onde o ESP32-S3 fica encaixado ([chicotes.md](../caixa/chicotes.md)). Os pull-ups R63–R68 ficam logo abaixo do J10.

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

Os itens 2 e 4 não dependem da rev B: o integrador funciona com a rev A, e a identificação pode ser simulada no app.

## PCB (rascunho gerado)

![placa 02 rev B em 3D](3d.png)

<sub>Render do KiCad (`ferramentas/vitrine.py`). O lado da rede fica à esquerda, com a ranhura da barreira no meio. Na caixa: [como vai ficar](../caixa/LEIAME.md#como-vai-ficar).</sub>

`python gerar_pcb.py 02` gera o esquema e a placa em `ferramentas/saida/02_medição/`; com `--instalar`, copia o esquema, o PDF e a PCB para esta pasta. As posições estão em [ferramentas/placa_02.py](../ferramentas/placa_02.py).

Resultado em 2026-12-06: 160 × 120 mm, 4 camadas, 149 peças (com as redes LT5400 no lugar de 6 resistores soltos, e o C46 do isoPower). DRC sem erros, tudo conectado, paridade com o esquema, sem avisos. A serigrafia sai de `serigrafia.py`: quase todas as referências ao lado da peça; 6 a 10 (varia com a rota do Freerouting) ficam só na F.Fab e aparecem no `montagem.pdf` de `fabricar.py`.

Gerada de novo em 2026-12-09, com as correções da [revisão](../REVISAO_PCB.md): barreira de 7,2 mm, 3 mm entre a alta tensão e as outras redes, furos do lado da rede sem cobre em volta. DRC sem erros nem avisos, tudo conectado, paridade com o esquema. Medido na placa nova: 7,2 mm entre os lados em todas as camadas; 3,0 mm de cada fileira de alta tensão até qualquer outra rede, em todas as camadas.

Gerada de novo em 2026-12-10, com o J10 de 90° na borda (pino 1 em (123; 6,6)) e os pull-ups logo abaixo dele, para a caixa ficar mais rasa: DRC sem erros, tudo conectado, paridade com o esquema. Sobram 8 avisos de serigrafia do J10 passando da borda, de propósito: o corpo do conector encosta nela. A barreira e as distâncias da alta tensão são as mesmas (áreas de regra e classe HV conferidas pelo DRC).

| Região | O que tem | Por quê |
|---|---|---|
| Esquerda (rede, x < 78,6 mm) | bornes na borda; cada fase numa linha com os 4 MELF a 9 mm de passo (3 mm entre pads) e a perna baixa | sem plano nem área de cobre a 3 mm dos pads de alta tensão, em todas as camadas (áreas de regra "alta tensão L1…PE"); trilhas de outras redes a ≥ 2,75 mm (classe HV); pulso dividido por 4 |
| Meio dos divisores | TH1 (NTC da tensão) | mede a temperatura dos resistores que derivam |
| Junto do U1 | filtros dos 6 canais colados nos pinos; ADR4525 (U2), divisor da referência e 47 kΩ logo abaixo | trecho filtrado curto; referência e ADC na mesma temperatura |
| Barreira (x = 82 mm) | U3 ISOW7741 e U4 ISO7762, lado 1 à direita; faixa sem cobre de 7,2 mm em todas as camadas e ranhura fresada fora dos corpos | ver abaixo |
| Direita, embaixo | U5 girado 90° (entradas para baixo, SPI para cima), filtros nos pinos; conectores na borda de baixo com ESD e polarização junto do pino; TH2 entre os conectores | o trecho sem filtro, de 100 kΩ, fica em 43–56 mm (era ~70 mm com o ADC no alto): importa com o Rogowski passivo, de µV/A |
| Direita, em cima | J10, pull-ups, DS2484, PCA9536 e TMUX1108 | SPI e I2C longe das entradas analógicas |

Comprimentos medidos depois da rota (filtro → pino do ADC): 7–19 mm por perna, com diferença P/N de até 6 mm (V2). Com τ ≈ 2–7 µs, essa diferença dá um atraso da ordem de ps: não importa. O Freerouting não roteia em par; se a bancada mostrar ruído de modo comum nos canais de corrente, rotear os pares IA–IN à mão, lado a lado, sobre o plano de GND.

**Barreira.** Com SOIC-16W/20W, os pads dos dois lados ficam a 7,25 mm entre si (pad a 3,625 mm do centro). Por isso a faixa sem cobre fica em 2 × 3,6 mm (7,2 mm entre as áreas de cobre; até 2026-12-09 era 2 × 3,4 = 6,8 mm): ela só fica mais larga com isoladores de corpo extra-largo (≈ 14,5 mm). A ranhura sob os corpos não dá para fazer sem cortar a placa em duas. Para CAT III 300 V (decidida em 2026-12-06), as fontes secundárias pedem até 6,5 mm, e a faixa atual basta. Se o texto da IEC 61010-1 pedir mais de 7,2 mm **[conferir]**, ou se a categoria voltar a ser CAT III 600 V, a saída é o encapsulamento extra-largo, e `XB`/`BAR` de `placa_02.py` mudam. `rota.py` lê a faixa da própria placa (área de regra "barreira de isolação").

Para revisar à mão no KiCad antes de fabricar:

- ~~Conectores de painel ligados por fio.~~ Resolvido em 2026-12-06: os M8 vão soldados na [placa 03](../03_adaptador_m8/LEIAME.md), com cabo JST–JST pino a pino; bornes com fio de PTFE de 600 V ([chicotes.md](../caixa/chicotes.md)).
- Laço do isoPower: o leiaute já segue a Figura 12-1 (C41/C42/C14, FB2/FB4, áreas de regra "ISOW7741 sem plano"). Medido por script na placa gerada em 2026-12-06:
  - VISOOUT (pino 12) e GND2 (pino 11) correm em par até C41/C42/C14, paralelas a 1,2 mm, com ≈ 10 mm cada: simétricas, como pede o datasheet.
  - GND2 (pino 13) não tem caminho curto até o pino 11, porque a trilha do pino 12 fica no meio. Ele dá a volta por baixo, com ≈ 10 mm, até a FB4, e fecha um segundo laço de ≈ 10 × 2,4 mm em volta da VISOOUT.
  - Esse laço não encurta na F.Cu: a parte de baixo do corpo é a faixa da barreira, e as áreas de regra proíbem trilha nas outras camadas ali.
  - **Feito (2026-12-06): C46**, 10 nF 0402 entre VISOOUT e GND2, em pé entre os pinos 12 e 13 do U3 (x 75,2, y 36,8, a 0,04 mm do contorno do C41). O pino 13 ganhou um laço curto (pino 12 → C46 → pino 13, ≈ 2 mm). A corrente de chaveamento dos dois pinos de GND2 fecha junto do chip: o 11 pelo C41 e o 13 pelo C46.
  - O caminho de baixa frequência do pino 13 até a FB4 continua, porque a rede é uma só. Agora ele passa pela face de baixo, com 2 vias, fora da zona de 4 mm. DRC final: 0 erros, 0 avisos, paridade 0.
  - Se o ruído irradiado aparecer na bancada, comparar com o leiaute da EVM da TI.
- Tamanho da placa: com a caixa impressa definida, os 160 × 120 mm cabem na coluna da esquerda (girada 90°). Não é preciso encolher.
- Serigrafia: conferir a leitura das referências e onde pôr as que ficaram na F.Fab (ou deixar só no desenho de montagem).

## Decisões do usuário

- **Sensor de corrente:** TC classe 0,5 **e** Rogowski classe 1. Entrada configurável por canal, identificação no conector (2026-12-04).
- **Rede da referência:** LT5400A (2026-12-06), pela deriva de razão desprezível; a correção `g` pela referência continua útil.
- **Divisor de tensão:** Vishay MMB 0207 HV, 499 kΩ ±1 % (2026-12-06), pela margem de pulso. A deriva térmica fica com a correção pelo NTC, calibrada em cada aparelho.
- **Categoria de medição:** CAT III 300 V ao terra (2026-12-06), em vez de CAT III 600 V. Cobre 127/220, 220/380 e 277/480 V com neutro aterrado.
- **Padrão de calibração:** ainda não definido. O projeto não depende dele; as rotas estão em [calibracao.md](../../../docs/analyzer/calibracao.md).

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

## Pendências da rev B

- [x] Datasheets do ADS131M08, ISOW7741, ISO7762 e ESD9B5.0 conferidos ([tabela](#conferido-nos-datasheets-2026-12-06)). O esquema ganhou o REFIN com 100 nF e o desacoplamento do isoPower conforme o leiaute de referência (ERC limpo, 152 peças; PCB regenerada com DRC limpo).
- [ ] Ainda **[conferir]**:
  - distância de escoamento e isolação da placa pela IEC 61010-1 / 61010-2-030 para CAT III 300 V: de 5,5 a 6,5 mm nas fontes secundárias, contra 7,2 mm na placa; falta só o texto da norma;
  - deriva da impedância de entrada do ADC (bancada).
- [x] Conectores (decisão do usuário, 2026-12-06): M8 Phoenix 1694376 e bornes Hirschmann SEB 2610 F4,8 (4 mm, CAT III 1000 V, furo de 12,2 mm, faston de 4,8 mm), os dois no painel da [caixa](../caixa/LEIAME.md). Na placa: JST PH de 4 vias (J6–J9) e ilhas para fio de 0,5 mm² (J1–J5). O M8 de 2012 ainda é vendido (Farnell, Bürklin) e tem pinos para placa: ver a [placa 03](../03_adaptador_m8/LEIAME.md).
- [x] Rede casada do divisor da referência: **LT5400AIMS8E-1** (4 × 10 kΩ, grau A, −40 a 85 °C; decisão do usuário, 2026-12-06), RN1/RN2. Conferido no datasheet (rev C, cópia do chipsmall; o site da Analog não respondeu): pinagem R1 = 1–8, R2 = 2–7, R3 = 3–6, R4 = 4–5; pad exposto (9) isolado dos resistores, ligado ao GND do lado como blindagem AC, como o datasheet recomenda; pad de 1,88 × 1,68 mm. A biblioteca do KiCad não tem o LT5400: `esquema_02.py` gera o símbolo `PRISMA:LT5400` (R_Pack04 + pino 9) e a `PRISMA.kicad_sym` ao lado do esquema.
- [x] PCB (`placa_02.py`, `gerar_pcb.py 02`): monitores perto dos ADCs, NTC de tensão junto ao divisor, filtros nos pinos; DRC limpo.
- [ ] PCB: revisão manual (itens em [PCB](#pcb-rascunho-gerado)) e barreira mais larga, se a norma pedir (depende do encapsulamento extra-largo). Revisão feita em 2026-12-09 ([REVISAO_PCB.md](../REVISAO_PCB.md)). Corrigido e gerado de novo no mesmo dia: 3 mm entre a alta tensão e as outras redes (era 1,5 mm); barreira de 7,2 mm (era 6,8 mm entre as áreas de cobre); furos do lado da rede sem cobre em volta. Desacoplamento aproximado depois (U1 pino 26, U3 pino 14 e U6 a 1,9–2,5 mm dos capacitores). Falta a leitura da serigrafia no KiCad.
- [x] Firmware: itens 1–5 acima (testado no PC, firmware 0.10).
- [ ] Bancada da primeira placa: [roteiro e critérios](../../../docs/analyzer/bancada-rev-b.md) (`scripts/bancada_analyzer.py`).
- [x] RTC com bateria: fica na placa 01 rev B (DS3231SN + CR2032, I2C 0x68 no J5; ver o LEIAME da 01). Firmware 0.11 com `ANALYZER_RTC=1`; esquema em `ferramentas/esquema_01.py` e PCB gerada (`gerar_pcb.py 01`, DRC limpo). Revisão manual da PCB feita em 2026-12-09.
