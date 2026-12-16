# PRISMA ANALYZER · Protocolo (versão 1)

O PRISMA ANALYZER mede no próprio aparelho, pelo método da IEC 61000-4-30 classe S ([especificação](especificacao-metrologica.md)). Para o host ele manda **grandezas físicas já calibradas**: V, A, W, var, VA, Hz e %. O host (app PRISMA, Raspberry, outro sistema) não recalcula nada. Ele exibe, registra e acumula.

## Transporte

- **USB CDC** (115200 nominal; a USB nativa ignora a taxa) ou **TCP 3333** (`prisma.local` por mDNS). As mensagens são as mesmas nos dois.
- **MQTT** (opcional, firmware 0.14): as mesmas linhas, sem o `

`, publicadas num broker. Ver [Publicação MQTT](#publicação-mqtt).
- **Linhas JSON:** ASCII, uma mensagem por linha, terminada em `\r\n`, com no máximo 8 KB. O aparelho só manda linhas inteiras.
- **UART com a HMI** (rev F, firmware 0.19): UART0 do S3 até o P4 da CrowPanel, 921600 8N1, as mesmas linhas com CRC no fim. Ver [Enlace UART com a HMI](#enlace-uart-com-a-hmi-rev-f).
- **Integridade:** na USB e no TCP não há CRC na linha: o transporte já detecta erro, e uma linha truncada falha no parser JSON e é descartada. Na UART com a HMI, cada linha leva CRC-32. As falhas da **medição** vêm nas marcas (`flags`) de cada resultado.
- **Tempo:** `start` conta amostras desde a partida do aparelho (`fs` em `pq_info`). Com o relógio acertado (NTP, comando `time` ou RTC), `pq_window`, `pq_agg`, `pq_event` e `pq_freq` trazem também `utc`: a hora UTC da primeira amostra, em ms desde 1970. Sem relógio, o campo não vem.

## Enlace UART com a HMI (rev F)

Vale só na UART0 entre o S3 e a CrowPanel; a USB e o TCP continuam sem sufixo.

```text
{"type":"pq_window","seq":41,...}\t<CRC de 8 hex>\r\n
{"cmd":"info"}\t865FFBE4\n
```

- **CRC:** depois do JSON vêm um TAB e o CRC-32 dele em 8 dígitos hexadecimais (o aparelho manda maiúsculos; os dois lados aceitam minúsculos). É o CRC-32/ISO-HDLC, o mesmo do `zlib.crc32`, sobre os bytes do JSON, sem o TAB e sem o fim de linha. JSON válido não tem TAB cru, então o sufixo é inequívoco.
- **Nos dois sentidos:** o S3 descarta comando sem CRC ou com CRC errado e conta em `hmi_crc_err` (linha de estado). A HMI descarta linha com CRC errado e, com `PRISMA_HMI_LINK_CRC` (padrão), também a sem CRC: as mensagens do ROM do S3 na partida caem aí.
- **Comprimento:** a linha termina no `\n`; o sufixo não muda os limites (8 KB do aparelho para a HMI, 127 bytes de JSON por comando).
- **Partida do S3:** o `pq_info` traz `boot`, o contador de partidas guardado na NVS do S3. Com outro `boot`, a HMI conta um reinício, recomeça a sequência sem acusar janelas perdidas e marca a energia como incompleta. Sem o `pq_info` (perdido), o recuo de `seq` também conta como reinício.
- **Partida da HMI:** sem identificação, a HMI pede `info` a cada 1 s; depois, a cada 10 s. O S3 responde com `pq_info` e `pq_config`, e as janelas seguem sem interrupção: a medição não depende da HMI.
- **Banda:** a 921600 baud cabem 92 KB/s; o aparelho manda cerca de 18 KB/s em média, e o sufixo acrescenta 9 bytes por linha. O que não cabe na fila da UART é descartado por linhas inteiras e contado em `hmi_drop_bytes`.

## Aparelho → host

### `pq_info`: identificação

Sai na partida e em resposta ao comando `info`.

```json
{"type":"pq_info","device":"PRISMA-ANALYZER","protocol":1,"firmware":"0.5.0",
 "method":"IEC 61000-4-30 classe S","fs":16000,"f_nominal":60,"udin":127,"wiring":"4w",
 "pga_v":1,"pga_i":1,"channels":["V1","V2","V3","VPE","I1","I2","I3","IN"],
 "clock":"ntp","calibrated":1,"cal_id":"CERT-2026-001","pga":[1,1,1,1,1,1,1,1]}
```

- `clock`: `none` (não acertado), `host` (comando `time`), `ntp` ou `rtc` (lida do DS3231 com bateria, firmware 0.11 com `ANALYZER_RTC=1`: sem NTP e sem PC, ou com os dois calados por 2 h).
- `calibrated`: 1 se a calibração em uso foi lida da flash, tem identificação e cada canal está no ganho em que foi calibrado. Com 0, os valores são nominais ou a escala foi medida em outro ganho.
- `pga`: ganho do PGA de cada canal (faixa de medição). `pga_v` e `pga_i` repetem o de V1 e o de I1.
- `boot` (firmware 0.19): contador de partidas do S3 (NVS, a partir de 1). Não sai se a NVS falhar.
- `serial` (firmware 0.13): número de série, o MAC de fábrica do ESP32-S3 em 12 dígitos hexadecimais maiúsculos (eFuse, não muda com o firmware). O app recusa outro formato. Firmware anterior não manda o campo.

- `wiring`: `1p` (monofásico), `3w` (trifásico 3 fios) ou `4w` (trifásico 4 fios).
- `udin`: tensão declarada, base dos eventos: fase–N, ou fase–fase em 3 fios.

### `pq_window`: janela base (10 ciclos em 50 Hz, 12 em 60 Hz, ~200 ms)

```json
{"type":"pq_window","seq":41,"start":131200,"n":3200,"dur":0.2,"cycles":12,"flags":0,"hz":60.0002,
 "v":[127,127,127,0.5],"i":[50,50,50,0.1],"vll":[219.97,219.97,219.97],
 "thd_v":[2.5,2.4,2.6],"thd_i":[8.1,8,8.2],"p":[5499.3,5499.2,5499.3],"q1":[3175,3175,3175],
 "s":[6350,6350,6350],"u2":0.05,"u0":0.02,"fund":[[127,0],[-63.5,-110],[...],...]}
```

| Campo | Significado |
|---|---|
| `seq` | Número da janela. Um salto indica janela perdida na saída. |
| `start`, `n` | Primeira amostra e amostras da janela. As janelas são contíguas: a próxima começa em `start + n`. |
| `dur`, `cycles`, `hz` | Duração exata em segundos (de cruzamento a cruzamento), ciclos e frequência da janela. |
| `v` | RMS de V1, V2, V3 (fase–N) e PE–N. |
| `i` | RMS de I1, I2, I3 e IN. |
| `vll` | RMS de V12, V23 e V31. |
| `thd_v`, `thd_i` | THD por subgrupos, 2ª a 50ª, em % da fundamental, por fase. |
| `p`, `q1`, `s` | Por fase: potência ativa (W), reativa da fundamental (var; positiva = indutiva) e aparente (VA = Vrms·Irms). |
| `u2`, `u0` | Desequilíbrio de sequência negativa e zero (%). |
| `fund` | Fundamental [re, im] em RMS, com fase absoluta na janela, dos 8 canais na ordem de `channels`. Só os ângulos relativos têm sentido. |

### `pq_agg`: agregações

Saem a cada 150/180 ciclos (3 s), na fronteira de 10 min e na de 2 h. Trazem os mesmos campos de `pq_window`, agregados pela raiz da média dos quadrados (P, Q e S pela média), mais:

| Campo | Significado |
|---|---|
| `level` | `150c`, `10min` ou `2h` |
| `start`, `samples`, `count` | Primeira amostra, amostras e janelas agregadas (`count` de `2h` = intervalos de 10 min) |
| `h_v`, `h_i` | Harmônicas 1ª a 50ª (RMS, subgrupos) de V1–V3 e I1–I3: 3 listas de 50 valores |

### `pq_event`: afundamento, elevação, interrupção

Sai quando o evento termina. O método é Urms(1/2) com a regra polifásica e histerese.

```json
{"type":"pq_event","kind":"dip","channel":0,"start":8112,"duration_ms":108.4,"extreme_pct":49.96}
```

- `kind`: `dip`, `swell` ou `interruption`.
- `extreme_pct`: residual (dip, interruption) ou máximo (swell), em % de `udin`.
- `channel`: canal do valor extremo (0 = V1, ou V12 em 3 fios).

### `pq_freq`: frequência de 10 s

```json
{"type":"pq_freq","start":160000,"hz":59.873,"cycles":598,"flags":0}
```

### `pq_wave`: forma de onda (sob demanda)

São os 2 primeiros ciclos de uma janela, a partir do cruzamento de V1. Os 8 canais são decimados até no máximo 400 pontos e quantizados em int16 com escala própria por canal.

```json
{"type":"pq_wave","seq":40,"start":128000,"fs":8000,"n":267,"scale":[0.0055,...],"data":"<base64>"}
```

`data` é base64 de `n × 8` int16 little-endian, amostra a amostra (V1 V2 V3 VPE I1 I2 I3 IN). O valor físico é `int16 × scale[canal]`.

Desde a rev H da placa principal não há borne de PE: a entrada do VPE fica em curto e ele lê só o offset. O nome e a posição do canal continuam, para não deslocar os índices das correntes.

### `pq_config`: calibração em uso

Sai no comando `config` e depois de `set`, `save` e `defaults`.

```json
{"type":"pq_config","saved":1,"cal_id":"CERT-2026-001","cal_utc":1733300000000,"f_nominal":60,"udin":127,
 "wiring":"4w","scale":[943.857,...],"offset":[0,...],"delay_us":[0,0,0,0,12.5,12.5,12.5,0],
 "pga":[1,1,1,1,8,8,8,8],"cal_pga":[1,1,1,1,8,8,8,8],"rogowski":[0,0,0,0,1,1,1,1],"cal_rogowski":[0,0,0,0,1,1,1,1],
 "range":[801,801,801,801,15.7,15.7,15.7,15.7]}
```

| Campo | Significado |
|---|---|
| `saved` | 1 se os valores em uso são os gravados na flash |
| `cal_utc` | hora UTC da gravação (0 = gravada sem relógio) |
| `scale` | unidade física (V ou A) por volt no pino do ADC, por canal |
| `offset` | volts no pino que correspondem a zero |
| `delay_us` | atraso do canal compensado na fase (positivo = canal atrasado) |
| `pga` | ganho do PGA em uso, por canal |
| `cal_pga` | ganho em que a escala de cada canal foi medida. Se for diferente de `pga`, recalibre o canal |
| `rogowski` | 1 = o canal vem de bobina de Rogowski e é integrado no aparelho (só I1–IN; firmware ≥ 0.5). A escala fica em A por volt na frequência nominal, e a CC sai 0 |
| `cal_rogowski` | tipo de sensor com que a escala foi medida. Se for diferente de `rogowski`, recalibre o canal |
| `range` | fundo de escala em valor eficaz de seno (V ou A), com o ganho em uso e a escala aplicada (um canal pelo sensor sem sensor dá 0) |

Campos da calibração v3 (firmware ≥ 0.7):

| Campo | Significado |
|---|---|
| `from_sensor` | 1 = a corrente usa os coeficientes da EEPROM do sensor identificado (só I1–IN). Nesse canal, `scale` é o **ganho da entrada** (V no conector por V no pino, ≈ 1; limites 0,5–4) e `delay_us` o atraso da entrada. A escala aplicada é a do sensor × esse ganho, o atraso é o do sensor + o da entrada, e o tipo (TC ou Rogowski) vem do sensor |
| `sensor_missing` | canal pelo sensor sem sensor identificado no conector: mede 0 |
| `sensor_changed` | canal pelo sistema com outro sensor (ou nenhum) no lugar do que estava na gravação |
| `sensor_overrange` | canal pelo sensor cujo `i_max` declarado passa do fundo de escala do canal (`range`): satura antes do `i_max` (firmware ≥ 0.12; só aviso, não muda `calibrated`) |
| `lin_points` | pontos da correção por corrente em uso em cada canal (firmware ≥ 0.8): os do certificado gravado na EEPROM, num canal pelo sensor identificado; 0 = sem correção |
| `cal_rom` | ROM do sensor de cada conector (I1, I2, I3, IN) na gravação; `""` = nenhum identificado |
| `div_tc` | variação da escala das tensões por °C (ppm/°C), aplicada com a temperatura do lado da tensão (rev B) |
| `t_cal` | temperatura (°C) dos NTCs do lado da tensão e da corrente na gravação; `null` = sem medida |
| `r_cal` | leitura da referência ADR4525 (V no pino) de cada ADC na gravação; 0 = sem medida. Só registrada: a correção pela referência entra depois de validada em bancada |

`calibrated` no `pq_info` fica 0 com qualquer canal em `sensor_missing` ou `sensor_changed`.

### `pq_ack`: resposta a comando que muda o aparelho

```json
{"type":"pq_ack","cmd":"set","ok":0,"error":"scale fora de 0.001..1e6"}
```

### `pq_power`: botão liga/desliga e tela (rev F, firmware 0.20)

```json
{"type":"pq_power","event":"off","in_s":10}
{"type":"pq_power","event":"refused","why":"fonte USB ligada"}
```

| `event` | Quando | Campos |
|---|---|---|
| `button` | Toque curto no botão (IO48) com a tela ligada e sem desligamento pendente. A HMI apaga ou acende a luz da tela. | — |
| `off` | Toque longo (3 s) ou `{"cmd":"power","off":1}` aceito: o BQ25895 desliga o pack em `in_s` segundos (modo de transporte, BATFET_DIS com BATFET_DLY). A HMI fecha o arquivo do SD. | `in_s` |
| `cancel` | Desligamento desfeito: toque curto, `{"cmd":"power","off":0}`, fonte USB plugada no atraso, ou o pack não desligou em 20 s. O BATFET volta a ligar. | `why` |
| `refused` | Toque longo recusado: com a fonte USB o aparelho seguiria ligado; ou o carregador não responde. | `why` |
| `hmi` | A chave da tela (HMI_EN) mudou: `{"cmd":"hmi"}` ou o toque curto com a tela desligada. | `on` (0 ou 1) |

O toque que liga o aparelho (QON por ~1 s tira o BQ25895 do modo de transporte) ainda está apertado quando o S3 parte e não conta: o botão só vale depois de visto solto. Com o S3 travado, segurar o botão por ~15 s reinicia o sistema pelo BATFET (tQON_RST do BQ25895) [conferir].

### `pq_sensor`: identificação do sensor de corrente (placa rev B)

Sai quando o estado de um conector muda e, para os 4, no comando `sensors`. A varredura lê um conector a cada 500 ms. Um sensor novo só vale depois de aparecer em duas leituras seguidas; a saída do sensor vale na hora. Firmware ≥ 0.6 compilado com `ANALYZER_SENSOR_ID=1`; sem isso, `sensors` responde `pq_ack` com erro.

```json
{"type":"pq_sensor","port":3,"ch":7,"state":"identified","rom":"F20000000010032D","sensor":"rogowski",
 "model":"RFX-3000","cert":"CERT-S-01","cal_utc":1733300000,"ratio":1.7e-06,"delay_us":-3.5,"f_ref":50,
 "i_nom":1000,"i_max":3000,"class":1,"pga":16,"points":3}
```

| Campo | Significado |
|---|---|
| `port`, `ch` | conector 0–3 (I1, I2, I3, IN) e canal correspondente (4–7) |
| `state` | `empty` (sem pulso de presença), `short` (pino ID em curto), `foreign` (ROM com CRC errado ou que não é DS28E07), `invalid` (registro recusado), `identified`, `bus_error` (DS2484 ou PCA9536 não respondem) |
| `rom` | ROM 1-Wire de 64 bits em 16 dígitos hex, família (0x2D) no byte baixo: número de série eletrônico do sensor. Ausente sem dispositivo |
| `why` | motivo, em `foreign`, `invalid` e `bus_error` (ex.: `"CRC nao confere"`) |
| `sensor` … `points` | só em `identified`: o registro da EEPROM ([formato](../../hardware/analyzer/placa_principal/LEIAME.md#identificação-do-sensor-eeprom)). `sensor` = `ct_voltage`, `ct_current`, `rogowski` ou `rogowski_integrated`; `ratio` em A/V (TC) ou V/(A·Hz) (Rogowski passivo); `points` = número de pontos de correção por corrente |

Num canal com `from_sensor` (calibração v3), a escala e o atraso vêm deste registro; nos demais a linha só informa.

### `pq_selftest`: autoteste da placa rev B (a cada 5 s)

Canais 4–7 de cada ADS131M08: referência ADR4525 ÷ 3, NTC e duas entradas em curto ([LEIAME da placa principal](../../hardware/analyzer/placa_principal/LEIAME.md#autoteste-contínuo-canais-47)). Firmware ≥ 0.10 compilado com `ANALYZER_REV_B=1`. Nos vetores de 2, índice 0 = lado da tensão (isolado) e 1 = lado da corrente; `null` = sem medida.

```json
{"type":"pq_selftest","blocks":3000,"bad":0,"t":[34.98,25.01],"ref":[0.8333341,0.8333329],"g":[1.000201,null],
 "offset_uv":[20.03,-4.98,0.02,0.01],"noise_uv":[3.01,2.99,6.02,3.00]}
```

| Campo | Significado |
|---|---|
| `blocks`, `bad` | blocos de 0,1 s somados desde a partida; amostras descartadas (CRC, DRDY, troca de ganho) |
| `t` | °C do NTC, lido em razão com a referência (não depende da deriva do ADC). Filtro de 10 s. `null`: NTC aberto, em curto ou sem referência |
| `ref` | V no pino do canal 4 (nominal 0,8333), filtro de 120 s. `null`: fora de ±10 % (ADR4525 ou ADC com defeito) |
| `g` | `r_cal / ref`: 1 = como na calibração. Só registrado; o app avisa acima de 0,05 % e acusa erro acima de 0,2 % |
| `offset_uv`, `noise_uv` | média e desvio padrão (µV no pino) dos canais em curto: V6, V7, I6, I7. Filtro de 10 s |

A calibração v3 usa `t[0]` como temperatura do divisor (`div_tc`), e o `save` grava `t` e `ref` como `t_cal` e `r_cal`.

### `status`: diagnóstico (a cada 5 s)

Formato aceito pelo app desde a DEMOEM (`type`, `message` e o grupo numérico `adc`). Os campos estão descritos no [README do firmware](../../firmware/analyzer_esp32s3/README.md#linha-de-estado-a-cada-5-s). Com o carregador BQ25895 da placa principal rev F (firmware 0.18, `ANALYZER_CHARGER=1`), o grupo `adc` traz também `chg`, `bat_*`, `in_*` e `chg_*`: tensão, corrente de carga e carga estimada da bateria, fonte, limite de entrada pelo CC da USB-C, estado da carga, NTC e falhas ([tabela](../../firmware/analyzer_esp32s3/README.md#carregador-e-bateria-libanalyzer_acqbq25895-firmware-018)). Os campos do BQ25798 (firmware 0.16 e 0.17) saíram: `bat_in` passou a 0/1, `bat_ma` só vem com fonte e `chg_temp` não existe mais. Na rev F as linhas saem também pela UART0 até a CrowPanel, e `hmi_drop_bytes` conta o que não coube nela. Desde o firmware 0.20: `chg_ship` (1 com desligamento pendente; ausente sem) e `chg_int` (pulsos do INT do BQ25895 desde a partida).

Com a tela desligada pelo `{"cmd":"hmi","on":0}`, a UART0 para e o TX fica solto (entrada), para não alimentar o P4 desligado pelos diodos de proteção; nada sai para a HMI e `hmi_drop_bytes` não conta.

### Marcas (`flags`)

| Bit | Valor | Significado |
|---|---|---|
| 0 | 1 | Sem sincronismo: sem tensão na referência, janela de duração nominal |
| 1 | 2 | Houve afundamento, elevação ou interrupção (IEC 61000-4-30 §4.7) |
| 2 | 4 | Falha de aquisição: CRC errado, ADC de tensão fora de sincronismo, DRDY ou amostra perdida |
| 3 | 8 | Saturação: alguma amostra ≥ 98 % do fundo de escala |
| 4 | 16 | Intervalo parcial: agregação ou frequência que não cobriu o intervalo inteiro |

**Valor marcado não é valor válido para relatório de conformidade.** O host deve mostrar a marca e não deve misturar valores marcados com os demais em estatísticas de conformidade.

## Host → aparelho

São linhas JSON terminadas em `\n`, com no máximo 127 caracteres. O aparelho ignora comandos desconhecidos ou malformados.

| Comando | Efeito |
|---|---|
| `{"cmd":"info"}` | Reenvia `pq_info` |
| `{"cmd":"config"}` | Manda `pq_config` |
| `{"cmd":"wave","every":N}` | `pq_wave` a cada N janelas (0 desliga; até 1000). O app pede `every: 2` ao conectar. |
| `{"cmd":"sensors"}` | Manda `pq_sensor` dos 4 conectores (placa rev B) |

Comandos que mudam o aparelho, **só pela USB** ou pela UART da HMI na rev F, os caminhos com acesso físico (pela rede: `pq_ack` com `"error":"so pela USB"`):

| Comando | Efeito |
|---|---|
| `{"cmd":"set","ch":C,"scale":S,"offset":O,"delay_us":D,"pga":G}` | Calibração e faixa do canal C (0–7, na ordem de `channels`). Qualquer subconjunto. Limites: escala 0,001–10⁶, offset ±0,12 V, atraso ±2000 µs, ganho 1, 2, 4 … 128. Trocar o ganho não para a leitura; a janela da troca sai marcada (bit 2). Uma escala nova vale para o ganho e o sensor em uso (`cal_pga`, `cal_rogowski`). |
| `{"cmd":"set","ch":C,"rogowski":R}` | Sensor da corrente C (4–7): 1 = bobina de Rogowski (o aparelho integra), 0 = TC. Recomeça a medição: os intervalos abertos saem parciais, e as janelas de ≈ 1,9 s saem marcadas (bit 2) até o integrador assentar. |
| `{"cmd":"set","ch":C,"from_sensor":1}` | Corrente C (4–7) pela EEPROM do sensor: `scale` passa a ser o ganho da entrada (volta a 1) e `delay_us` a 0, para calibrar com o assistente. O tipo (`rogowski`) do canal passa a vir do sensor. |
| `{"cmd":"set","ch":C,"from_sensor":0,"scale":S}` | Volta a corrente C à escala do sistema (A/V); exige `scale`. |
| `{"cmd":"set","div_tc":K}` | Coeficiente térmico do divisor de tensão, ppm/°C (±200). |
| `{"cmd":"set","f_nominal":F,"udin":U,"wiring":"4w"}` | Configuração de medição (F = 50 ou 60, U = 1–1000 V). Recomeça a medição: as agregações abertas saem parciais. |
| `{"cmd":"save","id":"CERT-2026-001"}` | Grava na flash a configuração em uso, com identificação (até 23 caracteres ASCII, sem aspas) e a hora atual. Na v3 grava também a ROM dos sensores, a temperatura e a leitura da referência de agora; a correção térmica em uso passa para a escala gravada. |
| `{"cmd":"defaults"}` | Volta aos valores nominais (sem gravar). |
| `{"cmd":"time","unix_ms":T}` | Acerta o relógio (ms UTC). Recusado quando o relógio vem do NTP. |
| `{"cmd":"sensor_data","off":O,"hex":"…"}` | 32 bytes do registro do sensor (64 dígitos hex) a partir do byte O (0, 32, 64, 96). `off` 0 recomeça a montagem; repetir um pedaço o substitui. Responde `pq_ack`. Firmware ≥ 0.9 com `ANALYZER_SENSOR_ID=1`. |
| `{"cmd":"power","off":1}` | Rev F: desliga o aparelho em 10 s (modo de transporte do BQ25895), como o toque longo. Recusado com a fonte USB ligada. `{"cmd":"power","off":0}` cancela. Responde `pq_ack` e, aceito, `pq_power`. Firmware ≥ 0.20. |
| `{"cmd":"hmi","on":0}` | Rev F: desliga a CrowPanel pelo HMI_EN (boost e chave dos 5 V) sem parar a medição, por exemplo para medir o consumo da placa sem a tela; `"on":1` religa, assim como o toque curto no botão. A HMI desligada não grava no SD. Firmware ≥ 0.20. |
| `{"cmd":"sensor_write","port":P,"rom":"F20000000010032D"}` | Grava os 128 bytes montados na EEPROM do sensor do conector P (0–3 = I1, I2, I3, IN). `rom` é a do `pq_sensor` do conector: outro sensor no lugar é recusado. O aparelho recusa um registro incompleto ou inválido (CRC, limites), grava de 8 em 8 bytes e relê tudo; `pq_ack` diz o resultado. A gravação para o laço ≈ 1 s (linhas de saída podem se perder, contadas em `out_drop_lines`), e o `pq_sensor` novo sai quando a varredura confirma o conector (≈ 4 s). |

Um `set` vale na hora e não fica gravado até o `save`: se o aparelho reiniciar antes, volta a calibração gravada.

## Publicação MQTT

Com `PRISMA_MQTT_URI` no `secrets.h` ([firmware](../../firmware/analyzer_esp32s3/README.md#publicação-mqtt-libiot-firmware-014)), cada linha vai, sem o `

`, para `<prefixo>/<série>/<tópico>`. O prefixo padrão é `prisma`; a série é a do `pq_info` (12 dígitos hex). Exemplo: `prisma/A1B2C3D4E5F6/agg/10min`.

| Mensagem | Tópico | QoS | Retido |
|---|---|---|---|
| (presença) | `online` | 1 | sim: "1" conectado, "0" pelo LWT |
| `pq_info` | `info` | 1 | sim |
| `pq_config` | `config` | 1 | sim |
| `pq_sensor` | `sensor/<porta>` (0–3) | 1 | sim |
| `pq_agg` 10 min / 2 h | `agg/10min`, `agg/2h` | 1 | não |
| `pq_event` | `event` | 1 | não |
| `pq_freq` | `freq` | 0 | não |
| `pq_agg` 150/180 ciclos | `agg/150c` | 0 | não; só com `PRISMA_MQTT_AGG3S=1` |
| `pq_window` | `window` | 0 | não; só com `PRISMA_MQTT_WINDOWS=1` |
| `status`, `pq_selftest` | `status`, `selftest` | 0 | não; no máximo 1 por `PRISMA_MQTT_SLOW_S` (60 s) |

`pq_wave`, `pq_ack` e `pq_power` não são publicados: são respostas a quem pediu pela USB ou pelo TCP. O aparelho não assina nenhum tópico, então comandos só chegam pela USB e pelo TCP.

## Versões

`protocol` em `pq_info` sobe quando um campo muda de significado ou some. Campos novos podem aparecer sem mudar a versão, e o host deve ignorar o que não conhece.
