# PRISMA ANALYZER — firmware do ESP32-S3

**Estado:** compila no PlatformIO (`pio run`, ambientes `analyzer` e `analyzer_psram`). A cadeia inteira foi testada no PC com ADCs simulados: quadros de 24 bits, fila, conversão, medição e saída JSON. Ver [tests/test_analyzer_firmware.py](../../tests/test_analyzer_firmware.py) e [tests/test_pq_core.py](../../tests/test_pq_core.py). **Ainda não foi gravado num ESP32-S3 nem ligado à placa principal**, que também ainda não foi fabricada.

O ESP32-S3 lê os dois ADCs da [placa principal](../../hardware/analyzer/placa_principal/LEIAME.md) (ADS131M04 na rev A, ADS131M08 da rev B em diante) e **mede ele mesmo** as grandezas pelo método da IEC 61000-4-30 classe S. Os resultados saem pela USB, pela rede (TCP 3333) e, opcionalmente, por MQTT/TLS no [protocolo do ANALYZER](../../docs/analyzer/protocolo.md), que o app PRISMA já exibe.

## Fluxo

```
X1 8,192 MHz + ~SYNC ─┬─ ADS131M04 corrente (I1 I2 I3 IN) ──MISO_I──────────┐
                      └─ isoladores ─ ADS131M04 tensão (V1 V2 V3 PE) ─MISO_V─┤ ESP32-S3
                                                                            │
 núcleo 1 · aquisição (prioridade máxima): a cada ~DRDY_I lê os 2 quadros de 24 bits,
            confere CRC e sincronismo, marca saturação ──► fila (lib/analyzer_acq)
 núcleo 0 · processamento: fila ──► volts ──► pq::Engine (lib/pq_core) ──► linhas JSON
 núcleo 1 · laço: linhas JSON + estado a cada 5 s ──► USB CDC / TCP 3333
```

- **Amostragem simultânea:** os dois ADCs usam o mesmo clock e recebem o mesmo pulso ~SYNC depois da configuração. A cada ~DRDY do ADC de corrente, o ESP lê os dois quadros. Se o ADC de tensão não tiver dado novo, a amostra é marcada.
- **24 bits, 16 kSPS** (OSR 256). A leitura dos dois ADCs tem de caber em 62,5 µs: 18 bytes a 16 MHz (corrente) + 18 bytes a 8 MHz pelos isoladores (tensão). Confira `acq_max_us` em bancada. Se não couber, use `ANALYZER_OSR=512` (8 kSPS): o núcleo funciona igual, com 133 amostras por ciclo.
- **Nada some em silêncio:** toda falha marca a janela em que aconteceu. Isso vale para CRC errado, ADC de tensão fora de sincronismo, DRDY perdido, fila cheia e saturação (≥ 98 % do fundo de escala). As marcas seguem para as agregações.

## Núcleo de medição classe S (`lib/pq_core`)

O ESP32-S3 mede pelo método da IEC 61000-4-30 classe S, com as metas de [docs/analyzer/especificacao-metrologica.md](../../docs/analyzer/especificacao-metrologica.md). Testes: [tests/test_pq_core.py](../../tests/test_pq_core.py).

O que mede, a partir de 8 canais simultâneos em volts no pino do ADC:

| Saída | Como |
|---|---|
| Janela base de 10 ciclos (50 Hz) ou 12 ciclos (60 Hz) | Contígua. Vai de cruzamento a cruzamento interpolado da tensão de referência (L1 passada por um passa-baixas de 2ª ordem). Integra pela regra do trapézio com as bordas fracionárias, então cobre exatamente os ciclos inteiros, sem o erro de ±1 amostra e sem reamostragem. |
| RMS (com CC), CC, fase–fase | Somas ponderadas da janela, corrigidas raia a raia pela resposta do filtro. |
| Harmônicas 1ª–50ª, THD | DFT nas frequências exatas da janela, subgrupos da IEC 61000-4-7. Cada raia é corrigida pelo sinc3 do ADS131M04, pelo polo RC da entrada e pelo atraso de fase do canal (calibração). |
| P, Q1, S, energia | P = média de v·i com a mesma correção por raia; Q1 da fundamental; energia importada e exportada por fase. |
| Desequilíbrio u2, u0 | Componentes simétricas das fundamentais (fase–fase em 3 fios). |
| Eventos | Urms(1/2) de um ciclo a cada meio ciclo. Afundamento, elevação e interrupção com a regra polifásica e histerese. As janelas que tiveram evento saem marcadas (flagging). |
| Frequência | A cada 10 s do relógio: ciclos inteiros ÷ duração deles. |
| Agregação | 150/180 ciclos, 10 min e 2 h, alinhadas ao relógio (`epochMsAtSample0`), com as marcas propagadas. Intervalos incompletos saem como parciais. |
| Sem tensão | Janelas de duração nominal, marcadas. Nenhuma amostra fica de fora: a sequência de janelas é contígua mesmo em interrupções. |

Erro do algoritmo medido na bancada simulada, com sinc3, RC, offset e quantização de 24 bits modelados, entre 59,87 e 61,3 Hz:

| Grandeza | Erro |
|---|---|
| RMS | < 0,002 % |
| 5ª e 7ª harmônicas | < 0,02 % |
| 49ª harmônica | < 0,2 % |
| P e Q1, inclusive com 120 µs de atraso compensado | < 0,005 % |
| Frequência de 10 s | < 1 mHz |

São de 2 a 3 ordens de grandeza abaixo das metas: o orçamento de incerteza fica todo para o hardware.

Recursos no ESP32-S3:

| Recurso | Uso |
|---|---|
| Código | ~16 KB |
| Estado (`pq::Engine`) | ~13 KB |
| Buffer da janela | 4800 × 8 floats = 154 KB, na PSRAM |
| Pilha de `push()` | ~4 KB (a tarefa de processamento tem 16 KB) |
| Processamento por janela | DFT de 150 raias × 8 canais × ~3200 amostras, em float. O tempo real no ESP32-S3 sai em `proc_max_us` e ainda precisa ser medido. |

## Pinos (J10 da placa de medição rev B → ESP32-S3 DevKitC-1)

| J10 | Sinal | GPIO | `build_flags` |
|---|---|---|---|
| 1 / 2, 12 | +3V3 / GND | 3V3 / GND | — |
| 3 | SCLK | 4 | `ANALYZER_PIN_SCLK` |
| 4 | MOSI | 5 | `ANALYZER_PIN_MOSI` |
| 5 | MISO_I | 6 | `ANALYZER_PIN_MISO_I` |
| 6 | MISO_V | 7 | `ANALYZER_PIN_MISO_V` |
| 7 | ~CS_I | 15 | `ANALYZER_PIN_CS_I` |
| 8 | ~CS_V | 16 | `ANALYZER_PIN_CS_V` |
| 9 | ~DRDY_I | 17 | `ANALYZER_PIN_DRDY_I` |
| 10 | ~DRDY_V | — | não usado (o ADC de tensão é lido junto) |
| 11 | ~SYNC/~RESET | 8 | `ANALYZER_PIN_SYNC` |

Os pinos ficam fora dos de boot (0, 3, 45, 46), da USB (19, 20) e da flash/PSRAM. O SPI passa pela matriz de GPIO, porque o MISO do periférico é trocado entre MISO_I e MISO_V a cada leitura.

### Rev B (ESP32-S3 encaixado na placa 01, arquivada)

A placa 01 saiu do projeto em 2026-12-11 (está na tag `antes-reorganizacao`). Este mapa vale para a bancada da rev B com o DevKitC-1.

Mapa definido em 2026-12-08. Os pinos do lado das correntes são os da rev A, e o chicote só ganha fios. Também ficam fora de 33–37 (PSRAM octal do N8R8), de 43–44 (UART0, útil para log) e do 38 e do 48 (LED RGB do DevKitC: GPIO38 na v1.1, GPIO48 na v1.0).

Desde 2026-12-10 o DevKitC-1 encaixa no soquete J5 da placa 01 (duas barras fêmea 1×22). O J10 da placa 02 chega ao J8 da placa 01 por um cabo 2×8, pino a pino, e as trilhas da placa 01 levam cada sinal ao pino do DevKit. Os GPIOs não mudaram, menos o do ~INT do BQ25798: passou do 21 (J3-18) ao 13 (J1-19), ao lado do ~CE, para a trilha que sai do carregador chegar ao DevKit sem atravessar para a outra fileira.

| J10 da 02 = J8 da 01 | Pino do DevKit | Sinal | GPIO | `build_flags` |
|---|---|---|---|---|
| 1 | — | +3V3 da placa 01 (U4) para a placa 02 | — | — |
| 2, 16 | J1-22, J3-1, J3-21, J3-22 | GND | GND | — |
| 3 | J1-4 | SCLK_I (SPI2) | 4 | `ANALYZER_PIN_SCLK` |
| 5 | J1-5 | MOSI_I | 5 | `ANALYZER_PIN_MOSI` |
| 7 | J1-6 | MISO_I | 6 | `ANALYZER_PIN_MISO_I` |
| 9 | J1-8 | ~CS_I | 15 | `ANALYZER_PIN_CS_I` |
| 11 | J1-10 | ~DRDY_I | 17 | `ANALYZER_PIN_DRDY_I` |
| 4 | J1-18 | SCLK_V (SPI3) | 12 | `ANALYZER_PIN_SCLK_V` |
| 6 | J1-17 | MOSI_V | 11 | `ANALYZER_PIN_MOSI_V` |
| 8 | J1-7 | MISO_V | 7 | `ANALYZER_PIN_MISO_V` |
| 10 | J1-9 | ~CS_V | 16 | `ANALYZER_PIN_CS_V` |
| 12 | J1-11 | ~DRDY_V | 18 | reservado: o firmware lê os dois ADCs no ~DRDY_I |
| 13 | J1-12 | ~SYNC/~RESET | 8 | `ANALYZER_PIN_SYNC` |
| 14 | J3-4 | SDA (também BQ25798 e DS3231 na placa 01) | 1 | `ANALYZER_PIN_SDA` |
| 15 | J3-5 | SCL | 2 | `ANALYZER_PIN_SCL` |
| — | J1-19 | ~INT do BQ25798 | 13 | reservado para o driver do BQ25798 |
| — | J1-20 | ~CE do BQ25798 | 14 | reservado; o 10 kΩ para GND da placa 01 deixa a carga ligada |
| — | J1-21 | +5V_AUX da placa 01 (alimenta o DevKit) | 5V | — |

O 3V3 do DevKit (J1-1, J1-2) e o RST (J1-3) ficam abertos: ele gera o próprio 3,3 V a partir do 5V. O ~QON do BQ25798 não vai ao ESP32: só ao botão da placa 01 (SW1) e ao botão de painel (J9).

O I2C é um barramento só, com DS2484 (0x18) e PCA9536 (0x41) da placa 02 e BQ25798 (0x6B) e DS3231 (0x68) da placa 01. As duas placas têm pull-ups (10 kΩ na 01, 2,2 kΩ na 02): em paralelo dão 1,8 kΩ, ou 1,8 mA em nível baixo, dentro dos 3 mA do modo padrão do I2C.

### Rev C (ESP32-S3 soldado na placa 02, encaixada no Pi 5)

> [!NOTE]
> A rev C foi substituída pela rev F: placa principal atrás da CrowPanel P4, com o P4 como host pela UART ([REV_F](../../hardware/analyzer/placa_principal/REV_F.md)). O firmware da rev F é o ambiente `analyzer_revf` ([Rev F](#rev-f-placa-principal-atrás-da-crowpanel-p4)); o texto abaixo é registro.

Ambiente `analyzer_revc` (firmware 0.17). O módulo ESP32-S3-WROOM-1-N8R8 fica soldado na placa 02, que encaixa na barra de 40 pinos do Raspberry Pi 5 (LEIAME da rev C na tag `antes-reorganizacao`). Os GPIOs de SPI, ~SYNC e I2C são os da rev B. Muda o resto:

| Sinal | GPIO do ESP | Pino do Pi | No firmware |
|---|---|---|---|
| TXD0 → RXD do Pi | 43 | 10 (GPIO15) | `Serial` = UART0 (`ARDUINO_USB_CDC_ON_BOOT=0`), `ANALYZER_HOST_BAUD` = 921600 |
| RXD0 ← TXD do Pi | 44 | 8 (GPIO14) | idem |
| Falha do isoPower (EN/FLT do ISOW7741) | 21 | — | `ANALYZER_PIN_ISO_FLT`, só entrada; `iso_ok` e `iso_faults` na linha de estado |
| EN (reset) | — | 7 (GPIO4), por 1 kΩ | — |
| IO0 (modo de gravação) | 0 | 29 (GPIO5), por 1 kΩ | — |

- **Host = o Pi, pela UART.** A saída tem ~18 KB/s em média, com `pq_wave` de ~6 KB (medido no PC com `wave` a cada 2 janelas), e 115200 baud não dá conta. A 921600, sobram 5 vezes. A UART é a ligação física: os comandos de calibração e relógio valem por ela, como valiam pela USB. O contador `usb_drop_bytes` passa a contar os bytes que a UART descartou.
- **Na partida,** o ROM do ESP32-S3 escreve na mesma UART a 115200. O app descarta o que não for linha nem quadro válido, então isso só aparece como "bytes descartados" no registro.
- **Sem placa 01:** o firmware recusa compilar a rev C com `ANALYZER_RTC` ou `ANALYZER_CHARGER`. A hora vem do Pi: o app manda `time` ao conectar e a cada hora, como fazia pela USB. O Pi 5 tem RTC próprio, com conector de bateria na placa, e guarda a hora desligado.
- **No Pi:** `dtparam=uart0=on` no `/boot/firmware/config.txt` liga a UART dos GPIO14/15 em `/dev/ttyAMA0`. O console do Pi 5 fica no conector de depuração, então não disputa a porta. O app abre a porta com o perfil [examples/profiles/analyzer-uart.json](../../examples/profiles/analyzer-uart.json), de 921600 baud: `python -m prisma --quiosque --port /dev/ttyAMA0 --profile examples/profiles/analyzer-uart.json`.
- **Gravação pelo Pi:** `pio run -e analyzer_revc` no PC gera, além do `firmware.bin`, a `analyzer_revc_completa.bin`, com bootloader, partições, boot_app0 e firmware numa imagem só (`juntar_imagem.py`). No Pi, com o quiosque fechado: `scripts/gravar_analyzer_pi.sh analyzer_revc_completa.bin` (script na tag `antes-reorganizacao`). O script põe o IO0 em baixo (GPIO5), dá um pulso no EN (GPIO4), grava pela `/dev/ttyAMA0` com o esptool 5 e reinicia o ESP no firmware. Depois, os dois GPIOs do Pi voltam a entrada. Na bancada, sem o Pi: botões BOOT e EN da placa e um adaptador USB-serial de 3,3 V nos pinos 8 e 10 da barra.

### Rev F (placa principal atrás da CrowPanel P4)

Ambiente `analyzer_revf` (firmware 0.18; enlace com CRC desde o 0.19; botão, INT e chave da tela desde o 0.20). O ESP32-S3-WROOM-1-N8R8 fica soldado na [placa principal](../../hardware/analyzer/placa_principal/REV_F.md), presa atrás da CrowPanel Advance 7" ESP32-P4. A medição (SPI, ~SYNC, I2C, autoteste e identificação dos sensores) é a da rev B. Muda o resto:

| GPIO | Uso | `build_flags` |
|---|---|---|
| 43, 44 | UART0 até a CrowPanel (TX, RX), 921600 baud | `ANALYZER_HMI_UART`, `ANALYZER_HMI_BAUD` |
| 19, 20 | USB nativa: PC, gravação e monitor | — |
| 1, 2 | I2C: DS2484 (0x18), PCA9536 (0x41), DS3231 (0x68), BQ25895 (0x6A) | `ANALYZER_PIN_SDA` / `_SCL` |
| 9, 10 | CC1 e CC2 da USB-C, pelo ADC1 | `ANALYZER_PIN_CC1` / `_CC2` |
| 21 | EN/FLT do ISOW7741 (só entrada) | `ANALYZER_PIN_ISO_FLT` |
| 13 | INT do BQ25895: lê o chip sem esperar o passo de 2 s | `ANALYZER_PIN_CHG_INT` |
| 14 | HMI_EN (boost e chave da tela): solto, o pull-up da placa liga a tela; baixo a desliga | `ANALYZER_PIN_HMI_EN` |
| 47 | 1 Hz do DS3231 | não usado: o RTC é lido pela virada do registrador dos segundos |
| 48 | botão liga/desliga (pelo BAT54W): curto e longo, ver [Botão](#botão-ligadesliga-e-tela-firmware-020) | `ANALYZER_PIN_BTN` |

- **Dois caminhos confiáveis:** a USB (PC) e a UART0 (CrowPanel). As linhas saem pelos dois, e os comandos que mudam o aparelho (calibração, relógio) valem pelos dois, porque os dois pedem acesso físico. O TCP continua só de leitura.
- **Enlace com CRC (firmware 0.19):** na UART0 cada linha termina em TAB + CRC-32 do JSON (`lib/analyzer_acq/hmi_link`), nos dois sentidos. Comando da HMI sem CRC ou com CRC errado é descartado e contado em `hmi_crc_err`. Bytes que não couberam na UART saem em `hmi_drop_bytes`; o corte é por linhas inteiras. O `pq_info` traz `boot`, o contador de partidas na NVS, para a HMI distinguir o reinício do S3. Formato em [protocolo.md](../../docs/analyzer/protocolo.md#enlace-uart-com-a-hmi-rev-f).
- **ROM na UART0:** na partida, a ROM do S3 solta mensagens a 115200 baud na UART0. Sem CRC, a HMI as descarta e se ressincroniza pela quebra de linha.
- **RTC e carregador ligados por padrão** (`ANALYZER_RTC`, `ANALYZER_CHARGER`): ver [Carregador e bateria](#carregador-e-bateria-libanalyzer_acqbq25895-firmware-018).
- **Gravação:** pela USB-C do aparelho (`pio run -e analyzer_revf -t upload`). Pela HMI, a atualização vai pela UART com o OTA do aplicativo, que ainda não existe.

## Configuração (`platformio.ini` / `build_flags`)

| Flag | Padrão | Uso |
|---|---|---|
| `ANALYZER_OSR` | 256 | 128, 256, 512 ou 1024 → 32, 16, 8 ou 4 kSPS |
| `ANALYZER_PGA_V` / `ANALYZER_PGA_I` | 1 / 1 | ganho nominal do PGA (tensão / corrente) sem calibração gravada: TC = 1; Rogowski = 8 a 128 |
| `ANALYZER_SPI_HZ_I` / `_V` | 16 MHz / 8 MHz | SCLK de cada ADC. Se o driver recusar (atraso dos isoladores), cai pela metade até aceitar. O valor usado sai em `spi_hz_*` |
| `ANALYZER_ISO_DELAY_NS` | 150 | atraso de ida e volta pelos isoladores, compensado na leitura do MISO_V |
| `PRISMA_NTP_SERVER` | `pool.ntp.org` | servidor de hora (só com Wi-Fi) |
| `ANALYZER_REV_B` | 0 | 1 = placa 02 rev B: 2 × ADS131M08 (quadro de 10 palavras), um SPI por ADC lidos ao mesmo tempo, autoteste (`pq_selftest`) e identificação dos sensores |
| `ANALYZER_PIN_SCLK_V` / `_MOSI_V` | 12 / 11 | rev B: SCLK e MOSI do SPI3 (ADC de tensão); o SPI2 usa `ANALYZER_PIN_SCLK`/`_MOSI` |
| `ANALYZER_SENSOR_ID` | = `ANALYZER_REV_B` | 1 = varre a identificação dos sensores de corrente pelo I2C |
| `ANALYZER_RTC` | = `ANALYZER_REV_F` | 1 = lê e acerta o RTC DS3231 (I2C 0x68, pilha CR1220 na rev F) |
| `ANALYZER_CHARGER` | = `ANALYZER_REV_F` | 1 = carregador BQ25895 (I2C 0x6A): ICHG, IINLIM pelo CC da USB-C, watchdog do chip e bateria na linha de estado (firmware 0.18) |
| `ANALYZER_ICHG_MA` | 960 | corrente de carga com `ANALYZER_CHARGER=1` (múltiplos de 64 mA; trilhas de 0,3 mm da rev F) |
| `ANALYZER_IINLIM_MAX_MA` | 1500 | teto do limite de entrada, seja qual for a fonte (idem, até as áreas de cobre de potência) |
| `ANALYZER_PIN_CC1` / `_CC2` | −1 (9 / 10 na rev F) | CC da USB-C no ADC1; −1 = sem leitura, entrada de 500 mA |
| `ANALYZER_PIN_SDA` / `_SCL` | 1 / 2 | I2C das revs B, C e F |
| `ANALYZER_REV_C` | 0 | 1 = placa 02 rev C (pede `ANALYZER_REV_B=1`): host pela UART0, falha do isoPower no IO21, sem RTC nem carregador ([Rev C](#rev-c-esp32-s3-soldado-na-placa-02-encaixada-no-pi-5)) |
| `ANALYZER_REV_F` | 0 | 1 = placa principal rev F (pede `ANALYZER_REV_B=1` e a USB CDC): PC pela USB, CrowPanel pela UART0, RTC, carregador e falha do isoPower ([Rev F](#rev-f-placa-principal-atrás-da-crowpanel-p4)) |
| `ANALYZER_HOST_BAUD` | 115200 (921600 na rev C) | baud da ligação com o host; na USB CDC não conta |
| `ANALYZER_HMI_UART` / `_BAUD` | = `ANALYZER_REV_F` / 921600 | UART0 até a CrowPanel, além da USB |
| `ANALYZER_PIN_ISO_FLT` | −1 (21 nas revs C e F) | EN/FLT do ISOW7741, só entrada; −1 = não ligado |
| `ANALYZER_WDT_MS` | 8000 | watchdog (firmware 0.15): aquisição, processamento e o laço principal; um deles parado por esse tempo reinicia o aparelho. 0 = desligado (nada vigiado); mínimo de 100 ms |

Os valores nominais abaixo só valem enquanto o aparelho não tiver calibração gravada (próxima seção):

| Flag | Padrão | Uso |
|---|---|---|
| `ANALYZER_F_NOMINAL` | 60 | 50 → janela de 10 ciclos; 60 → 12 ciclos |
| `ANALYZER_UDIN` | 127 | tensão declarada (fase–N; fase–fase em 3 fios): base dos eventos |
| `ANALYZER_WIRING` | 4 | 1 = monofásico, 3 = trifásico 3 fios, 4 = trifásico 4 fios |
| `ANALYZER_V_SCALE` | 943,857 | V na rede por V no pino (divisor 1,98 MΩ + 2,10 kΩ) |
| `ANALYZER_I_SCALE` | 148,148 | A por V no pino (TC 100 A:50 mA, carga 27 Ω, ÷2) |
| `ANALYZER_I_DELAY_US` | 0 | atraso de fase do sensor de corrente |

## Calibração no aparelho (`lib/analyzer_acq/analyzer_cal`)

A calibração fica na flash do ESP32-S3 (NVS, espaço `analyzer`, chave `cal`): escala, offset e atraso de cada um dos 8 canais, frequência nominal, Udin, ligação, identificação (certificado) e hora da gravação. Na partida o firmware confere versão, CRC-32 e limites. Se algo não bate, mede com os valores nominais e informa `"calibrated":0` no `pq_info`.

- Comandos `set`, `save`, `defaults` e `time` **só pela USB**: mudam o aparelho, então exigem acesso físico. Pela rede o aparelho responde `pq_ack` com erro.
- `set` vale na hora e não para a medição. Se só a calibração mudou, as janelas seguem contíguas e a janela em curso mistura os dois valores, então descarte a primeira. Se mudou f nominal, Udin ou ligação, a janela em curso é descartada (salto em `start`) e as agregações abertas saem como parciais.
- `save` grava, lê de volta e confere. A gravação na flash pode atrasar a aquisição por alguns ms, e a janela afetada sai marcada.
- No app: **Aquisição → Calibrar o PRISMA ANALYZER…** Com uma referência aplicada nas três fases, o assistente calcula as escalas novas (e o atraso das correntes, se o ângulo for dado) a partir das últimas janelas sem marcas e manda `set` + `save`.

### Calibração v3 (firmware 0.7)

A calibração gravada passou à versão 3 (`cal::kVersion`). Uma v2 gravada pelo firmware 0.4–0.6 é convertida na partida (`cal::load`) sem perder nada; ela só vira v3 na flash no próximo `save`.

- **Corrente pelo sensor** (`{"cmd":"set","ch":C,"from_sensor":1}`): a escala aplicada é `sensor::channel(registro, f_nominal, ganho da entrada)`, e o atraso é o do sensor somado ao da entrada. O tipo (TC ou Rogowski) vem do sensor. A calibração do aparelho mede só a entrada: o assistente do app ajusta `scale` (≈ 1 V/V) e `delay_us` como em qualquer canal, porque a escala aplicada é proporcional a eles. Trocar por outro sensor calibrado não pede recalibração do aparelho.
- **Sem o sensor:** o canal mede 0 e sai em `sensor_missing`. Na partida isso dura até a varredura confirmar os sensores (≈ 4 s).
- **Corrente pelo sistema** (como na v2): o `save` grava a ROM do sensor de cada conector, e outro sensor no lugar sai em `sensor_changed`.
- **Número de série (firmware 0.13):** `pq_info` traz `serial`, o MAC de fábrica do ESP32-S3 (eFuse). O app nomeia o relatório de calibração por ele.
- **Faixa (firmware 0.12):** com a corrente pelo sensor, um `i_max` da EEPROM acima do fundo de escala do canal (±1,2 V / PGA no ADC, em A rms) sai em `sensor_overrange`. É só um aviso: o canal mede normalmente, mas satura antes do `i_max`. Um TC de "1 V rms" com ganho 1 é o caso típico.
- **Temperatura:** com `div_tc` e as duas temperaturas (a da gravação e a de agora, pelo NTC do lado da tensão), a escala das tensões é multiplicada por `1 + div_tc·10⁻⁶·(T − t_cal)`. Hoje não há leitura de NTC (vem com o quadro de 10 palavras da rev B), então nada é corrigido.
- **Referência:** `r_cal` é gravado e não é aplicado, como manda o LEIAME da placa principal: primeiro registrar, depois corrigir.
- **Correção por corrente** (firmware 0.8): num canal pelo sensor, os pontos do certificado na EEPROM (erro de razão e atraso em % de In) viram a curva de nível do núcleo (`sensor::linearity` → `pq::Config::lin`). A cada janela, o RMS do canal escolhe o ganho `1/(1+erro)` e o atraso a mais, interpolados entre os pontos (constantes fora deles), e eles valem para a janela toda: RMS, harmônicas, fasores, P, Q e energia. O `pq_config` diz quantos pontos cada canal usa (`lin_points`).
  - O RMS que escolhe o ponto é o medido antes da correção. Com erros de ~1 %, isso muda o ganho em menos de 1 ppm.
  - As amostras do osciloscópio (`onSamples`) não levam essa correção.
  - Só nos canais de corrente: o núcleo recusa uma curva num canal de tensão.
  - Canal pelo sistema não usa a curva: lá o sensor já entrou na calibração.

## Faixa de medição (ganho do PGA)

O ganho de cada canal faz parte da calibração gravada e muda com `{"cmd":"set","ch":C,"pga":G}`, só pela USB. No app: **Aquisição → Faixa das correntes do PRISMA ANALYZER…**, que mostra o fundo de escala de cada ganho com o sensor atual.

- **A leitura não para.** O WREG GAIN vai no próprio quadro de leitura do ADC que muda, no lugar do NULL (`acq::PgaSwitch`). O quadro seguinte tem que trazer a confirmação do ADC; se não trouxer, `gain_err` sobe e a amostra sai marcada. Cada amostra carrega o ganho com que foi convertida, então a conversão para volts nunca usa o ganho errado.
- **Assentamento.** As 4 amostras seguintes à troca misturam os dois ganhos no sinc3 e saem marcadas (`kFlagAdc`). A janela da troca fica marcada, e as janelas seguem contíguas.
- **Calibração por ganho.** O erro de ganho do ADS131M04 muda com o PGA, então a escala de cada canal vale para o ganho em que foi medida (`cal_pga`). Com outro ganho em uso, o `pq_info` informa `calibrated: 0`, e o app avisa quais canais recalibrar.

**Sem troca automática.** O firmware não troca a faixa sozinho, de propósito:
- **Sobra gama dinâmica:** com 24 bits (~97 dB a 16 kSPS) e ganho 1, um TC de 100 A ainda mede 1 A com ruído desprezível no RMS de 3200 amostras.
- **Cada troca custa caro:** cada troca suja 4 amostras e marca a janela.
- **Precisão em todo ganho:** uma troca automática exigiria calibração em todos os ganhos.

A faixa se escolhe pelo sensor (TC: ganho 1; Rogowski: o ganho que põe a corrente máxima perto de 80 % do fundo de escala).

## Bobina de Rogowski (integração digital)

Cada corrente (I1–IN) pode vir de um TC ou de uma bobina de Rogowski passiva: `{"cmd":"set","ch":C,"rogowski":1}`, só pela USB. No app: **Aquisição → Sensor das correntes do PRISMA ANALYZER…**. A bobina entrega `v = M·di/dt`, e o núcleo (`pq::Config::integrate`) reconstrói a corrente:

- **No tempo:** integrador trapezoidal com passa-altas de 0,5 Hz (`integHpHz`), em `double`, normalizado para ganho 1 na frequência nominal. Assim a escala do canal fica em **A por volt (RMS) na frequência nominal**, a mesma unidade em que o fabricante declara a bobina (ex.: 85 µV/A a 50 Hz → escala 11 765 A/V, antes de dividir pelo ganho do PGA, que a conversão já desfaz).
- **Nas raias:** a resposta real do integrador (trapézio, passa-altas e ganho) é trocada pela ideal (`fNominal / jf`), exata em cada raia da DFT. O erro do integrador some nas harmônicas, no RMS e nas potências. Na bancada simulada, o erro fica abaixo de 3e-5 da 1ª à 49ª harmônica a 50, 60 e 61,3 Hz.
- **CC:** a bobina não vê corrente contínua. A CC do canal integrado é só o offset amplificado pelo integrador, por isso sai 0 e não entra no RMS nem na potência.
- **Partida:** o passa-altas leva 6 constantes de tempo (≈ 1,9 s) para assentar o transitório. Até lá as janelas saem marcadas (bit 2). Trocar o tipo de sensor recomeça a medição, e os intervalos abertos saem parciais.
- **Calibração:** a escala vale para o tipo de sensor com que foi medida (`cal_rogowski`). Trocar o sensor sem recalibrar deixa `calibrated: 0`, e o diagnóstico do app acusa os canais.
- **Custo:** 4 canais × 3 operações em `double` por amostra. O ESP32-S3 não tem FPU de `double`, então é preciso medir o `proc_max_us` em bancada com os 4 canais integrando.

## Placa rev B: quadro de 10 palavras e autoteste (`ANALYZER_REV_B=1`)

- **Quadro:** o ADS131M08 devolve STATUS, 8 canais e CRC (10 palavras de 24 bits, 240 bits). `ads131m::parseFrame(..., 8)` confere o CRC das 9 primeiras palavras, e a falta de dado novo é vista pelos 8 bits de DRDY. Os canais 0–3 seguem para a fila principal como na rev A; a troca de ganho (WREG GAIN1) vai no quadro de 10 palavras, e GAIN2 (canais 4–7) fica em 1.
- **Dois SPI:** SPI2 = ADC de corrente, SPI3 = ADC de tensão (SCLK e MOSI próprios), com `spi_device_polling_start` nos dois antes de esperar: ≈ 30 µs a 8 MHz em vez de ≈ 64 µs em série.
- **Bloco de diagnóstico:** a aquisição soma os canais 4–7 dos dois ADCs (soma e soma dos quadrados, em inteiros) em blocos de 1600 amostras (0,1 s) que vão por uma fila própria (`acq::DiagAcc`). Amostras marcadas não entram.
- **Autoteste** (`lib/analyzer_acq/selftest`, no laço):
  - referência com filtro de 120 s → `g = r_cal / ref`;
  - NTC em razão com a referência do mesmo bloco (10 kΩ B 3435 com 47 kΩ) → °C com filtro de 10 s;
  - offset e ruído dos curtos.
  
  A temperatura e a referência entram na calibração v3 (`cal::Live`). Com `div_tc`, a calibração é reaplicada a cada 0,1 °C de variação. Sai `pq_selftest` a cada 5 s ([protocolo](../../docs/analyzer/protocolo.md#pq_selftest-autoteste-da-placa-rev-b-a-cada-5-s)).
- **Falta:** validar em bancada (pinos do ESP, SCLK pelos isoladores reforçados, limites de ruído) e aplicar `g` depois de validado.

## Identificação dos sensores de corrente (`lib/analyzer_acq/sensor_link`, rev B)

Com `ANALYZER_SENSOR_ID=1`, o laço lê um conector a cada 500 ms pelo DS2484 (mestre 1-Wire, I2C 0x18), com o TMUX1108 escolhendo o conector pelo PCA9536 (0x41). O multiplexador fica desligado entre leituras.

- **Leitura:** reset com pulso de presença → Read ROM (CRC-8, família 0x2D do DS28E07) → Read Memory dos 128 bytes → `sensor::parse` (CRC-32 e limites). O mesmo sensor (mesma ROM) não tem a memória relida: ~10 ms por conector em vez de ~100 ms.
- **Troca de sensor:** um sensor novo só vale depois de duas leituras seguidas iguais (plugue mal encaixado); a saída, o curto e a falha do barramento valem na hora. Cada mudança sai numa linha `pq_sensor` ([protocolo](../../docs/analyzer/protocolo.md#pq_sensor-identificação-do-sensor-de-corrente-placa-rev-b)).
- **Gravação:** `sensor::Link::write` grava o registro de 8 em 8 bytes (Write Scratchpad com CRC-16 → Read Scratchpad conferido → Copy Scratchpad com autorização e espera de tPROG) e relê a memória toda. Recusa um registro que não passaria em `parse` e, se a ROM for dada, outro sensor no conector.
- **Pela USB** (firmware 0.9): 4 × `sensor_data` (32 bytes em hex cada, por causa do limite de 127 caracteres por comando) montam o registro em `pqjson::SensorUpload`; `sensor_write` com o conector e a ROM do `pq_sensor` grava e responde `pq_ack`. No app: **Aquisição → Gravar o registro do sensor de corrente…**, que transcreve o certificado.
- **Falta:** conferir em bancada os valores marcados **[conferir]** em `sensor_link.h` (família e tPROG do DS28E07). Os coeficientes entram na escala pela calibração v3 (abaixo).

O driver não depende do Arduino (interface `sensor::I2c`) e é testado no PC contra um DS2484/PCA9536/TMUX1108/DS28E07 simulados em nível de byte (`acq_check link`).

## Relógio

As agregações de 10 min e 2 h e a frequência de 10 s se alinham ao relógio UTC, e as mensagens levam `utc` (ms da primeira amostra) quando ele está acertado.

- **Com Wi-Fi:** NTP (`PRISMA_NTP_SERVER`), ressincronizado a cada hora. O NTP tem prioridade, e o comando `time` passa a ser recusado.
- **Sem Wi-Fi:** o app manda a hora do PC pela USB ao conectar e depois a cada hora (`{"cmd":"time","unix_ms":…}`).
- **Rev C:** o host é o Pi, e a hora vem do relógio dele pelo comando `time`, como acima. O Pi 5 tem RTC com bateria.
- **Com RTC (`ANALYZER_RTC=1`, rev F):** na partida, a hora vem do DS3231, lida na virada do segundo (`clock` = `rtc`). Também volta a vir dele se o NTP ou o PC ficarem 2 h sem acertar.
- **Sem nenhum dos três:** as fronteiras contam a partir da partida, e as mensagens saem sem `utc`.

Um acerto de menos de 1 s (deriva) só corrige a hora. Um salto (primeiro acerto, ou hora muito diferente) fecha as agregações abertas como parciais e realinha as fronteiras. A hora conta pelas amostras do ADC, então a deriva é a do cristal X1. Sem RTC com bateria, a hora se perde ao desligar.

### RTC com bateria (`lib/analyzer_acq/rtc_ds3231`, firmware 0.11)

O DS3231SN (TCXO, ±2 ppm de 0 a 40 °C, ≈ 1 min/ano) fica na placa principal rev F, no mesmo I2C do BQ25895. O registrador dos segundos só tem resolução de 1 s, mas a gravação dele zera a contagem interna. Por isso o firmware:

- **grava** na virada do segundo do relógio atual (NTP ou PC), quando o RTC está sem hora, ou mais de 50 ms fora;
- **lê** pela virada: consulta os segundos a cada passada do laço até mudarem (erro ≈ 1 ms; desiste em 1,5 s, oscilador parado);
- a cada 10 min, lê de novo. Com a hora vinda do RTC, corrige a deriva do X1 (passo < 1 s, sem fechar agregações). Com NTP ou PC, mede a diferença (`rtc_offset_ms`).

O bit OSF (oscilador parou: bateria fraca ou ausente) marca a hora como perdida. Ela só volta a valer depois de um acerto pelo NTP ou pelo PC. Formato de 24 h, anos 2000–2199 (bit de século). O driver não depende do Arduino (`i2c::Bus`) e é testado no PC contra um DS3231 simulado (`acq_check rtc`).

**Ambientes:**

- `analyzer`: ESP32-S3 sem PSRAM. A janela (154 KB), uma fila de 1024 amostras (64 ms) e a saída ficam na RAM interna. Com Wi-Fi ligado a memória fica justa: confira `heap_free` e a mensagem "MEMORIA INSUFICIENTE".
- `analyzer_psram`: módulos N8R8 / N16R8. A fila passa a 8192 amostras (0,5 s).
- `analyzer_revf`: a placa principal rev F, com PSRAM ([Rev F](#rev-f-placa-principal-atrás-da-crowpanel-p4)).

Wi-Fi: copie `include/secrets.example.h` para `include/secrets.h`. Sem esse arquivo, o firmware fala só pela USB.

## Carregador e bateria (`lib/analyzer_acq/bq25895`, firmware 0.18)

Com `ANALYZER_CHARGER=1` (padrão na rev F), o ESP cuida do BQ25895 da placa principal pelo I2C (0x6A). O driver do BQ25798 da placa 01 saiu no firmware 0.18; está na tag `antes-reorganizacao`.

- **Partida:** confere o número de peça (REG14, PN 111) e programa ICHG (`ANALYZER_ICHG_MA`, 960 mA), o ADC contínuo (CONV_RATE) e o watchdog do chip em 40 s. Desliga a detecção BC1.2, o HVDCP e o MaxCharge, porque as linhas D+/D− do chip não estão ligadas (as da USB-C são do S3). O ICO fica. Sem resposta, tenta de novo a cada 60 s.
- **A cada 2 s:** renova o watchdog do chip (WD_RST) e lê o estado, as falhas e o ADC. Se o ESP travar, o watchdog expira e o chip volta aos padrões: ICHG de 2 A, mas a entrada fica em 500 mA, o que limita a carga a cerca de 0,6 A. Se os registradores voltaram ao padrão, ou se o chip marca WATCHDOG_FAULT, o ESP reprograma e conta (`chg_restore`).
- **Entrada:** o ESP lê no ADC a tensão dos dois CC da USB-C a cada 500 ms (`typecSourceMa`): abaixo de 0,2 V a fonte não tem Rp (cabo antigo, 500 mA); até 0,66 V, USB padrão (500 mA); até 1,23 V, 1,5 A; acima, 3 A. O IINLIM fica no menor entre isso e `ANALYZER_IINLIM_MAX_MA` (1,5 A). O ILIM de 120 Ω da placa segura cerca de 3 A, seja qual for o registrador.
- **Falhas:** o REG0C zera na leitura. Uma falha lida fica 10 s em `bat_fault`, para aparecer em pelo menos uma linha de estado.
- **Bateria presente:** o BQ25895 não tem esse bit. Com fonte, o pack conta como ligado se o NTC (J15) responde. Com o NTC aberto, o TS satura no fim de escala do ADC (cerca de 80 % do REGN; o divisor de 5,23 k/30,1 k dá 85 %). Sem fonte, o aparelho ligado prova a bateria. Sem fonte, o chip também não mede o NTC: `bat_ts` fica 0.
- **Carga estimada:** pela tensão de circuito aberto (curva típica de 18650 NMC), descontada a queda no pack (60 mΩ × corrente) e com um filtro de 30 s. O BQ25895 só mede a corrente de carga. Na bateria, a descarga é estimada em 6 W ÷ VBAT, um valor ainda **[estimado]** (falta medir a CrowPanel). Com a fonte no limite e a bateria ajudando, fica sem correção. Carga completa = 100 %. Não há contador de coulombs. A curva e os 60 mΩ são **[conferir]** com o pack montado.

Campos na linha de estado:

| Campo | Significado |
|---|---|
| `chg` | 0 = BQ25895 não responde; 1 = ok (os campos abaixo só vêm com 1) |
| `bat` | 1 = pack ligado; 0 = NTC aberto com fonte (pack fora, BMS desligado ou J15 solto) |
| `bat_mv` | tensão da bateria (ADC do chip, passos de 20 mV) |
| `bat_ma` | corrente de carga medida (≥ 0, passos de 50 mA); só com fonte, porque o chip não mede a descarga |
| `bat_pct` | carga estimada (%), só com `bat` = 1 |
| `bat_in` | 0 = sem fonte (na bateria), 1 = USB-C |
| `bat_chg` | 0 sem carga, 2 pré-carga, 3 carga rápida, 7 completa (os mesmos códigos do BQ25798) |
| `bat_ts` | NTC do pack: 0 normal, 1 frio, 2 fresco, 3 morno, 4 quente (JEITA), 5 aberto |
| `bat_fault` | REG0C sem WATCHDOG_FAULT e NTC_FAULT: 0x40 boost, 0x30 CHRG_FAULT (1 entrada, 2 temperatura, 3 tempo de carga), 0x08 sobretensão na bateria (o app traduz) |
| `sys_mv`, `vbus_mv` | tensão do SYS (entrada do boost da tela e do 3,3 V) e da USB-C (0 sem fonte) |
| `in_ma`, `in_src_ma` | IINLIM programado (0 sem fonte) e corrente anunciada no CC (0 sem Rp) |
| `in_dpm` | 1 = a fonte chegou ao limite (VDPM ou IDPM): com a tela no máximo, a bateria pode estar ajudando |
| `chg_hot` | 1 = carga reduzida pela temperatura do chip (THERM_STAT) |
| `chg_restore` | vezes que o chip voltou aos padrões e foi reprogramado |

O app mostra a bateria no painel e avisa no diagnóstico: abaixo de 15 % e de 5 % sem fonte, ou com a fonte no limite e sem carga; falhas; NTC; regulação térmica.

| `chg_ship` | 1 = desligamento pendente (modo de transporte em até 10 s); ausente sem |
| `chg_int` | pulsos do INT (IO13) desde a partida; cada um antecipa a leitura (no máximo a cada 100 ms) |

Escalas e PN tirados do datasheet (SLUSC88), **[conferir]** na bancada, assim como a leitura do TS só com a bateria e os bits do REG09. Teste no PC: `acq_check charger` (BQ25895 simulado).

### Botão liga/desliga e tela (firmware 0.20)

O botão da placa (e o do painel, pelo J13) vai ao QON do BQ25895 e, por um BAT54W, ao IO48 (`lib/analyzer_acq/button`, filtro de 30 ms).

- **Ligar:** QON baixo por ~1 s tira o BQ25895 do modo de transporte, sem o S3. Quem segura o botão para ligar ainda o segura quando o S3 parte: esse toque não conta, e o botão só vale depois de visto solto.
- **Toque longo (3 s): desligar.** Só na bateria: o ESP liga BATFET_DIS com BATFET_DLY no REG09, e o pack desliga 10 s depois. Sai `pq_power` com `"event":"off","in_s":10`, e a HMI fecha o arquivo do SD. Com a fonte USB o aparelho seguiria ligado: sai `"event":"refused"` e nada muda. O comando `{"cmd":"power","off":1}` faz o mesmo.
- **Cancelar:** toque curto no atraso, `{"cmd":"power","off":0}` ou a fonte plugada. Se ainda houver energia 20 s depois do pedido, o pack não desligou: o ESP religa o BATFET e avisa (`"event":"cancel"`), para o aparelho não apagar depois, ao tirar a fonte.
- **Toque curto:** com a tela desligada, religa a tela; senão vai à HMI (`"event":"button"`), que apaga ou acende a luz da tela.
- **Tela:** `{"cmd":"hmi","on":0}` desliga a CrowPanel pelo HMI_EN sem parar a medição, por exemplo para medir o consumo da placa sem a tela. A UART0 para e o TX fica solto, para não alimentar o P4 desligado pelos diodos de proteção. `"on":1` ou o toque curto religam, e a HMI parte do zero.
- **S3 travado:** QON baixo por ~15 s (tQON_RST) reinicia o sistema pelo BATFET, sem o firmware **[conferir]**.
- **INT (IO13):** cada pulso (mudança de estado ou falha) faz o ESP ler o chip sem esperar o passo de 2 s: a fonte plugada aparece em ~0,1 s.

## Linha de estado (a cada 5 s)

`{"type":"status","source":"PRISMA-ANALYZER","message":...,"adc":{...}}`

- `message`: "ADC OK", "ADC NAO RESPONDE" ou "MEMORIA INSUFICIENTE".
- `adc_id_i`, `adc_id_v`: registrador ID, de 0x2400 a 0x24FF (9216 a 9471) se o ADC responde.
- `spi_hz_i`, `spi_hz_v`: frequência SPI aceita pelo driver.
- `crc_err_i`, `crc_err_v`, `v_not_ready`, `overrange`: quadros com CRC errado, leituras sem dado novo no ADC de tensão e amostras saturadas.
- `drdy_missed`, `drdy_timeouts`: ~DRDY perdidos (a leitura atrasou) e ausência de ~DRDY (sem clock, sem 3,3 V ou cabo solto).
- `gain_err`: troca de faixa sem a confirmação do ADC (o ganho real ficou incerto). Tem que ficar em 0.
- `acq_max_us`: maior tempo de leitura dos dois ADCs nos últimos 5 s. Tem de ficar abaixo de 62,5 µs a 16 kSPS.
- `ring`, `ring_high`, `ring_overflow`: tamanho da fila, maior ocupação e amostras perdidas por fila cheia.
- `proc_max_us`: maior tempo de `pq::Engine::push` nos últimos 5 s, ou seja, o processamento de uma janela. Tem de ficar bem abaixo da duração de uma fila cheia.
- `windows`, `flagged_windows`, `synced`: janelas, janelas marcadas e sincronismo com a rede.
- `psram`, `heap_free`, `out_drop_lines`, `usb_drop_bytes`, `tcp_drop_bytes`: memória e perdas de saída. Na rev F, também `hmi_drop_bytes` e `hmi_crc_err` (UART da CrowPanel: bytes descartados por fila cheia e comandos recusados por CRC).
- `reset`, `wdt` (firmware 0.15): motivo da última partida (1 ligado, 2 pino EN, 3 software, 4 pânico, 5 watchdog, 6 sono, 7 queda de tensão, 8 USB, 0 outro) e watchdog ligado (1) ou não (0). O app avisa quando a partida foi por pânico, watchdog ou queda de tensão.
- `mqtt`, `mqtt_sent`, `mqtt_drop` (só com `PRISMA_MQTT_URI`): cliente parado (0), desconectado (1) ou conectado (2); mensagens postas na fila; mensagens descartadas (rede caída ou fila cheia).
- `rtc`, `rtc_offset_ms`, `rtc_temp` (só com `ANALYZER_RTC=1`): RTC ausente (0), sem hora (1, troque a bateria) ou ok (2); diferença para o NTP/PC na última leitura; temperatura do DS3231 (°C).
- `chg`, `bat_*`, `in_*` e `chg_*` (só com `ANALYZER_CHARGER=1`, firmware 0.18): ver [Carregador e bateria](#carregador-e-bateria-libanalyzer_acqbq25895-firmware-018).
- `iso_ok`, `iso_faults` (revs C e F, firmware 0.17): EN/FLT do ISOW7741 agora (1 normal, 0 falha da alimentação isolada) e quantas vezes ele entrou em falha desde a partida. O app dá erro nos dois casos: com o isoPower em falha, o ADC de tensão fica sem alimentação.

## Primeira ligação em bancada

1. Grave o ESP **sem a placa 02** (`pio run -t upload`, monitor a 115200). Chega a linha de estado com "ADC NAO RESPONDE" a cada 5 s, com `wdt` = 1 e `reset` = 1 (ou 8, se a gravação reiniciou pela USB). Ele não pode reiniciar sozinho: `uptime_s` só cresce.
2. Ligue a placa 02 pelo J10, **sem nada nas entradas**. Confira:
   - `adc_id_*` = 0x24xx;
   - `crc_err_*` = 0 e `drdy_timeouts` parado;
   - `acq_max_us` < 62;
   - `ring_overflow` = 0, e `proc_max_us` estável.

   Saem `pq_window` marcadas com flag 1 (sem tensão), com RMS perto de zero, e um evento de interrupção aberto.
3. Aplique um sinal de **baixa tensão** de gerador (ex.: 0,5 V de pico, 60 Hz) num canal de corrente. Confira RMS, `hz` e as harmônicas em `pq_agg`.
4. Só depois de revisar a isolação (ver LEIAME da placa principal), teste as tensões, com transformador isolador e fonte limitada.
5. Rev F (carregador): com fonte USB-C e sem pack, `chg` = 1, `bat` = 0 e `bat_ts` = 5. Com o pack e uma fonte de 3 A, `bat_in` = 1, `in_src_ma` = 3000, `in_ma` = 1500, `bat_chg` = 3 e `bat_ma` perto de 950. Troque por um carregador de 5 V/1,5 A e por um cabo USB-A/C: `in_src_ma` 1500 e 500 (ou 0). Confira com um multímetro a tensão nos CC (0,25 a 2,04 V) e `bat_mv` nos terminais do pack. Tire a fonte: `bat_in` = 0, sem `bat_ma`. Segure o reset do ESP por mais de 40 s e solte: `chg_restore` sobe 1. Plugue e tire a fonte: `chg_int` sobe.
6. Rev F (botão): na bateria, segure o botão por 3 s: sai `pq_power` `off` e, 10 s depois, o aparelho apaga. Segure ~1 s: ele liga, sem desligar de novo. Repita e dê um toque curto no atraso: `cancel`. Com a fonte, o toque longo dá `refused`. Mande `{"cmd":"hmi","on":0}` pela USB e meça a corrente do pack sem a tela; um toque curto religa a CrowPanel.

Rev B: o roteiro da bancada (`docs/analyzer/bancada-rev-b.md`) está na tag `antes-reorganizacao`. O `scripts/bancada_analyzer.py` confere sozinho a partida, a aquisição, o autoteste e os sensores.

## Testes

```bash
uv run pytest tests/test_analyzer_firmware.py tests/test_analyzer_mqtt.py tests/test_pq_core.py tests/test_ui_analyzer.py
cd firmware/analyzer_esp32s3 && pio run            # compila todos os ambientes
pio run -e analyzer_psram -t upload                 # grava (escolha o ambiente do seu módulo)
```

- `test_analyzer_firmware.py` compila no PC `lib/ads131m`, `lib/analyzer_acq`, `lib/pq_core` e `tests/analyzer/acq_check.cpp`. Confere o driver (comandos, registradores, CRC), a fila, a conversão com o PGA e a cadeia completa com quadros de 24 bits: medições, marcas de CRC e de saturação, e as linhas JSON.
- `test_analyzer_firmware.py` também passa o driver do BQ25895 (`acq_check charger`) por um chip simulado: partida, ICHG, IINLIM pelo CC, watchdog expirado, falhas que zeram na leitura, NTC aberto, leitura e estimativa da carga. `tests/test_battery.py` confere o diagnóstico, o indicador no painel e o desligamento no quiosque.
- `test_analyzer_firmware.py` também passa o botão (`acq_check button`): toque da partida, repique, curto e longo, o `pq_power` lido pelo app e os comandos `power` e `hmi`. O `acq_check charger` cobre o modo de transporte (recusa com fonte, cancelamento, fonte plugada no atraso, pack que não desligou) e o INT.
- `test_analyzer_firmware.py` também confere o enlace da HMI (`acq_check hmilink`): CRC-32 contra o `zlib`, enquadramento, linhas sem sufixo ou com CRC errado e o `boot` do `pq_info`. `test_hmi_telemetry.py` compila o decodificador da HMI com o ensaio C.
- `test_analyzer_mqtt.py` passa as linhas do `acq_check` pelo roteador de `lib/iot` (`tests/analyzer/mqtt_check.cpp`) e confere tópicos, QoS, retenção, o limite do estado e do autoteste e o payload sem CR LF.
- `test_pq_core.py` mede a exatidão do núcleo com sinais conhecidos que passam pelo modelo do filtro do ADC.
- `test_analyzer_firmware.py` também passa a saída do firmware pelo decodificador do app (`prisma.core.analyzer`) e confere os comandos nos dois sentidos. `test_ui_analyzer.py` confere a tela do app com janelas, agregações, eventos e forma de onda do aparelho.
