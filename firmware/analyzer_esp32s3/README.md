# PRISMA ANALYZER — firmware do ESP32-S3

**Estado:** compila no PlatformIO (`pio run`). O driver e o núcleo foram testados no PC com ADCs simulados ([tests/test_analyzer_firmware.py](../../tests/test_analyzer_firmware.py)). **Ainda não foi gravado num ESP32-S3 nem ligado à placa 02_medição**, que também ainda não foi fabricada.

O ESP32-S3 lê os dois ADS131M04 da placa [02_medição](../../hardware/PRISMA%20ANALYZER/02_medição/LEIAME.md) e manda ao app PRISMA os **mesmos quadros v2 da DEMOEM** ([protocolo](../../docs/protocolo.md)): resumos `0x02`, rajadas `0x01` de 6 canais e respostas aos comandos INFO e RAJADA. O app reconhece o ANALYZER sem nenhuma mudança, pela USB ou pela rede.

## Fluxo

```
X1 8,192 MHz + ~SYNC ─┬─ ADS131M04 corrente (ia ib ic, IN) ──MISO_I──┐
                      └─ isoladores ─ ADS131M04 tensão (L1 L2 L3, PE) ──MISO_V──┤
                                                                     ESP32-S3
   tarefa de aquisição (núcleo 1): a cada ~DRDY_I lê os dois ADCs ──► lib/analyzer_core
   laço: resumos 0x02 + rajadas 0x01 + respostas 0x11 + estado JSON ──► USB CDC / TCP 3333
```

- **Amostragem simultânea:** os dois ADCs usam o mesmo clock e recebem o mesmo pulso ~SYNC depois da configuração. A cada ~DRDY do ADC de corrente, o ESP lê os dois quadros. Se o ADC de tensão não tiver dado novo, a amostra é marcada.
- **Palavra de 16 bits:** o ADC entrega os 16 bits mais significativos (WLENGTH = 00). O quadro tem 12 bytes, e as amostras saem em binário deslocado (0x8000 = zero), como as contagens da DEMOEM.
- **Taxa:** 8 kSPS (OSR 512) por padrão, com 133 amostras/ciclo a 60 Hz. Harmônicas até a 50ª (3 kHz) ficam abaixo de Nyquist. 16 kSPS (`ANALYZER_OSR=256`) só depois de medir `acq_max_us` em bancada: a leitura tem de caber em 62,5 µs.
- **Janelas:** `firmware/include/prisma_meter.h`, o mesmo acumulador da DEMOEM. Fecham no cruzamento ascendente de L1 depois de ~1 s, então cobrem ciclos inteiros.
- **Rajadas:** 4096 amostras × 6 canais (0,51 s a 8 kSPS) logo depois de cada janela. Alimentam osciloscópio, fasores e harmônicas. `RAJADA N` pelo app muda a frequência; 0 desliga.
- **Canais extras:** PE–N e IN não cabem no protocolo v2 (máximo de 6 canais). O RMS AC deles, em contagens, sai na linha de estado (`vpe_rms_counts`, `in_rms_counts`) a cada 5 s. Para entrarem nos gráficos, o protocolo precisa de 8 canais (pendente).

## Pinos (J10 da placa 02_medição → ESP32-S3 DevKitC-1)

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

## Configuração (`platformio.ini`)

| Flag | Padrão | Uso |
|---|---|---|
| `ANALYZER_OSR` | 512 | 128, 256, 512 ou 1024 → 32, 16, 8 ou 4 kSPS |
| `ANALYZER_PGA_V` | 1 | ganho do ADC de tensão |
| `ANALYZER_PGA_I` | 1 | ganho do ADC de corrente: TC = 1; Rogowski = 8 a 128 |
| `ANALYZER_SPI_HZ_I` / `_V` | 8 MHz / 4 MHz | SCLK de cada ADC (o de tensão passa por isoladores) |
| `ANALYZER_ISO_DELAY_NS` | 150 | atraso de ida e volta pelos isoladores, compensado na leitura do MISO_V |

Wi-Fi: copie `include/secrets.example.h` para `include/secrets.h`. Sem esse arquivo, o firmware fala só pela USB.

## Ganhos para o perfil de calibração do app

Com palavra de 16 bits e ganho G, 1 contagem = 2,4 V / 65536 / G = 36,62 µV / G no pino do ADC.

| Entrada | Conta | Ganho aproximado |
|---|---|---|
| Tensão (divisor 1,98 MΩ / 2,10 kΩ, ×943,9) | 36,62 µV × 943,9 | **0,03457 V/contagem** |
| TC 100 A:50 mA com carga de 27 Ω (jumper fechado) e ÷2 | 1 A → 6,75 mV no ADC | **0,005425 A/contagem** |
| TC de saída em tensão, X A por 1 V, com ÷2 | X A → 0,5 V | **X × 73,2 µA/contagem** (ex.: 30 A/1 V → 0,002197) |

Esses ganhos são nominais. A calibração do app com instrumento de referência corrige ganho, offset (≈ 32768) e atraso de fase (`delay_us`) de cada canal.

## Linha de estado (JSON, a cada 5 s)

Duas linhas `{"type":"status","source":"PRISMA-ANALYZER",...}`, mostradas na aba Hardware do app:

- `adc_id_i`, `adc_id_v`: registrador ID (0x24xx = 9216 a 9471). Com outro valor, a mensagem fica "ADC NAO RESPONDE".
- `crc_err_i`, `crc_err_v`, `v_not_ready`: quadros com CRC errado e leituras em que o ADC de tensão não tinha dado novo (perdeu o sincronismo).
- `drdy_missed`, `drdy_timeouts`: ~DRDY perdidos (a leitura atrasou) e ausência de ~DRDY (sem clock, sem 3,3 V ou cabo solto).
- `acq_max_us`: o maior tempo de leitura dos dois ADCs. Precisa ficar abaixo do período (125 µs a 8 kSPS).
- `usb_drop_bytes`, `tcp_drop_bytes`, `windows_dropped`, `bursts_skipped`: perdas de saída.

## Primeira ligação em bancada

1. Grave o ESP **sem a placa 02**. O app deve receber a cada 5 s a linha de estado "ADC NAO RESPONDE" e nada mais.
2. Ligue a placa 02 pelo J10, **sem nada nas entradas**. Confira `adc_id_*` = 0x24xx, `crc_err_*` = 0, `drdy_timeouts` parado e `acq_max_us` < 125. No app, os resumos devem chegar com RMS próximo de zero.
3. Aplique um sinal de **baixa tensão** de gerador (ex.: 0,5 V pico, 60 Hz) diretamente num canal de corrente. Confira forma de onda, frequência e RMS no app.
4. Só depois de revisar a isolação (ver LEIAME da placa 02), teste as tensões, com transformador isolador e fonte limitada.

## Testes

`tests/test_analyzer_firmware.py` compila `lib/ads131m`, `lib/analyzer_core` e `tests/analyzer/analyzer_check.cpp` com g++. O executável simula os quadros SPI dos dois ADCs com tensões e correntes senoidais. O teste decodifica a saída com o `StreamDecoder` do app e confere:

- comandos e registradores do ADS131M04 contra o datasheet, e o CRC-16;
- RMS, potência ativa e frequência dos resumos;
- rajadas de 6 canais, com início no cruzamento de L1;
- respostas a INFO e RAJADA;
- linha de estado com os canais extras;
- marcação da janela quando um quadro chega com CRC errado.

```bash
uv run pytest tests/test_analyzer_firmware.py
cd firmware/analyzer_esp32s3 && pio run            # compila
pio run -t upload                                   # grava o ESP32-S3
```
