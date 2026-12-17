# PRISMA ANALYZER · Rede (ESP32-C6)

Firmware do ESP32-C6-MINI-1-N4 da CrowPanel Advance 7" P4. Ele substitui o ESP-Hosted de fábrica
e faz a parte de rede do aparelho: Wi-Fi, MQTT/TLS e NTP. O P4 fica só com a interface
([decisão de arquitetura](../../docs/analyzer/decisao-baixo-custo.md)).

```text
S3 ──UART 921600, linhas pq_* com CRC──► P4 ──SDIO, quadros C6L_LINE──► C6 ──Wi-Fi──► broker MQTT/TLS
                                          ◄── c6_status, c6_time, c6_ack ──┘          servidor NTP
```

**Situação (2026-12-16, versão 0.1.0):** a lógica e o enlace foram testados no PC
(`tests/test_rede_c6.py`). O `main.cpp` passou por `g++ -fsyntax-only` com cabeçalhos falsos,
escritos a partir das declarações do ESP-IDF 5.5. Ainda não compilou no ESP-IDF e não foi gravado
num C6. O lado do P4 (host SDIO) e o pacote de atualização ainda não existem.

## O que faz

- **Publica** as linhas do S3 que o P4 repassa, nos mesmos tópicos, QoS e retenção do S3
  ([Publicação MQTT](../../docs/analyzer/protocolo.md#publicação-mqtt)). O roteador é o do S3
  (`firmware/analyzer_esp32s3/lib/iot`), compilado direto da pasta dele, então os tópicos não
  divergem. A série do tópico é o `serial` do `pq_info` (o MAC do S3, não o do C6). Antes do
  primeiro `pq_info`, nada é publicado.
- **Retidas:** guarda a última `info`, `config` e `sensor/N` (até 2 KB cada) e as publica de novo a
  cada conexão com o broker, porque o C6 não pode pedir ao S3 que as repita. Com o broker fora, as
  retidas só ficam guardadas; as de QoS 1 sem retenção esperam na fila do cliente (`outbox_kb`); as
  de QoS 0 são descartadas e contadas.
- **Presença:** `<prefixo>/<série>/online` = `1` retido ao conectar; o LWT põe `0` quando o C6 some.
- **Só publica:** não assina nenhum tópico. Nada pela rede muda a medição.
- **Hora:** SNTP a cada hora; cada acerto vai ao P4 como `c6_time`.
- **Configuração:** vem do P4 (tela) e fica na NVS do C6. As senhas não voltam ao P4.

Não ligue ao mesmo tempo o MQTT do próprio S3 (`PRISMA_MQTT_URI` no `secrets.h` dele): os dois
publicariam nos mesmos tópicos.

## Enlace com o P4 (SDIO)

O C6 é o escravo SDIO, nos pinos fixos do IO_MUX (os mesmos do ESP-Hosted de fábrica). O SDIO é
tratado como fluxo de bytes (`SDIO_SLAVE_SEND_STREAM`) e os dois lados trocam **quadros**
(`components/c6_link`, em C, para o P4 usar o mesmo arquivo):

| Bytes | Campo |
|---|---|
| 0–1 | marca `P` `L` |
| 2 | versão do enlace (1) |
| 3 | tipo |
| 4–5 | sequência (uint16 LE; cada lado conta os seus) |
| 6–7 | tamanho da carga (uint16 LE, até 8448) |
| 8… | carga: um objeto JSON, sem fim de linha |
| fim | CRC-32/ISO-HDLC (o do `zlib.crc32`) dos bytes anteriores, uint32 LE |

O decodificador descarta lixo, quadro cortado e CRC errado até a próxima marca, conta cada caso e
segue: um quadro bom logo depois de um ruim não se perde.

| Tipo | Sentido | Carga |
|---|---|---|
| `0x01` HELLO | P4 → C6 | `{"type":"p4_hello","fw":"0.3.0","link":1}`: na partida do P4. O C6 responde com `c6_info`, `c6_status` e, com NTP, `c6_time` |
| `0x02` INFO | C6 → P4 | `c6_info`: versão, `mac` do C6, `serial` do S3 visto, configuração sem as senhas (`pass_set`, `mqtt_pass_set`, `mqtt_ca_set`). Sai na partida do C6 (sequência 0: o C6 reiniciou), ao mudar a série e depois de cada configuração |
| `0x03` STATUS | C6 → P4 | `c6_status`: a cada 10 s e na hora em que o Wi-Fi, o MQTT ou o NTP mudam |
| `0x04` TIME | C6 → P4 | `{"type":"c6_time","unix_ms":T,"src":"ntp"}` a cada acerto do SNTP |
| `0x05` ACK | C6 → P4 | `{"type":"c6_ack","ref":seq,"ok":true}` ou com `"ok":false,"err":"campo"` |
| `0x10` LINE | P4 → C6 | uma linha do S3 como chegou pela UART. O sufixo de CRC da UART e o CR LF podem vir ou não: o C6 tira os dois |
| `0x20` CONFIG | P4 → C6 | só os campos que mudam (tabela abaixo) |
| `0x21` CMD | P4 → C6 | `{"cmd":"info"}`, `{"cmd":"status"}` ou `{"cmd":"reboot"}` |
| `0x40`–`0x4F` | | reservados para a atualização |

O C6 confirma uma imagem nova (OTA) no primeiro quadro válido do P4. Sem ele em
`C6_CONFIRM_TIMEOUT_S` (120 s), reinicia e o carregador volta para a imagem anterior.

### Configuração (`C6L_CONFIG`)

| Campo | Padrão | Regra |
|---|---|---|
| `ssid`, `pass` | vazio | até 32 e 64 bytes; senha vazia (rede aberta) ou de 8 a 64. Sem SSID, o rádio fica desligado |
| `mqtt_uri` | vazio | `mqtt://`, `mqtts://`, `ws://` ou `wss://`; vazio desliga o MQTT |
| `mqtt_user`, `mqtt_pass` | vazio | |
| `mqtt_ca` | vazio | PEM da CA do broker; vazio usa as CAs públicas do ESP-IDF |
| `ntp` | `pool.ntp.org` | |
| `prefix` | `prisma` | não vazio, sem `/`, `+` ou `#` |
| `windows`, `agg3s` | `false` | publicar `pq_window` e `pq_agg` de 3 s |
| `slow_s` | 60 | 1 a 3600: `status` e `pq_selftest`, no máximo 1 por período |
| `outbox_kb` | 64 | 4 a 256: fila do cliente MQTT com a rede caída |

Um campo errado recusa o quadro inteiro (`err` traz o nome do campo; `json` para JSON inválido,
`nvs` para falha ao gravar) e nada muda. Campos desconhecidos são ignorados. Cada mudança
reinicia só o que depende dela: Wi-Fi (e NTP), NTP, cliente MQTT ou o roteador.

### Estado (`c6_status`)

- `wifi`: desligado (0), conectando (1) ou conectado (2); `rssi` (dBm) e `ip` quando conectado.
- `mqtt`: sem broker configurado ou sem série (0), desconectado (1) ou conectado (2).
- `ntp`: o relógio já foi acertado.
- `sent`, `drop`: mensagens postas na fila do MQTT e descartadas (rede caída com QoS 0, fila cheia).
- `no_serial`: linhas antes do primeiro `pq_info`; `no_cache`: retidas grandes demais para guardar.
- `bad_frame`: quadro de tipo desconhecido; `link_crc_err`, `link_hdr_err`: quadros do P4
  descartados por CRC ou cabeçalho; `tx_drop`: quadros para o P4 descartados (P4 sem ler).
- `heap`, `uptime_s`.

## Compilar e gravar

ESP-IDF **5.5** (no 6.0 o esp-mqtt saiu do SDK e vira o componente `espressif/mqtt`):

```text
cd firmware/rede_esp32c6
idf.py set-target esp32c6
idf.py menuconfig      # "PRISMA rede C6": Wi-Fi e MQTT de bancada, bordas do SDIO
idf.py build
```

A primeira gravação é pelos pontos de teste da CrowPanel: P36 (IO9/BOOT) ao GND na partida, P21
(RXD0), P25 (TXD0), P37 (EN) e P31 (GND), com um adaptador USB-serial de 3,3 V:

```text
idf.py -p COM5 flash monitor
```

Sem configuração gravada, o C6 usa a de bancada do `menuconfig` (`C6_BENCH_*`), para testar
Wi-Fi e MQTT antes de o P4 mandar a dele. Deixe esses campos vazios no produto: o `sdkconfig`
fica fora do Git.

Partições (`partitions.csv`, 4 MB): NVS, dados de OTA e duas partições de aplicação de 1,875 MB
com volta automática (`CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE`).

## Estrutura

```text
components/c6_link/   quadros do enlace com o P4 (C puro, sem ESP-IDF)
components/c6_core/   lógica: roteamento, retidas, configuração, comandos, estado (C++ sem ESP-IDF)
                      json_flat: leitor de JSON de primeiro nível, sem alocação
main/main.cpp         Wi-Fi, esp-mqtt, SNTP, SDIO escravo, NVS e confirmação da OTA
```

Uma tarefa só chama a lógica: ela lê o SDIO, entrega os quadros e, a cada segundo, o estado da
rede. Os eventos do Wi-Fi, do MQTT e do SNTP só mexem em variáveis atômicas que essa tarefa lê,
então nenhum callback espera pela lógica. O envio ao P4 tem tarefa própria, porque
`sdio_slave_transmit` espera o P4 ler; com a fila cheia, o quadro é descartado e contado.

## Testes

```text
uv run pytest tests/test_rede_c6.py
```

`tests/rede_c6/c6_check.cpp` compila a lógica, o enlace e o roteador do S3 com o GCC do PC, com
uma plataforma simulada no lugar do ESP-IDF. Cobre quadros (um byte por vez, pedaços aleatórios,
lixo, CRC errado, versão errada, carga grande demais, quadro cortado, carga máxima), o leitor de
JSON (escapes, `\u` com pares substitutos, valores aninhados, documentos inválidos, texto
aleatório), a série vinda do `pq_info`, os tópicos e QoS, as retidas a cada conexão, o descarte
com o broker fora, o limite do `status`, as recusas da configuração, o que cada mudança
reinicia (o cliente MQTT para antes de a configuração mudar), os comandos e o estado.

## Falta

- Compilar no ESP-IDF 5.5 e gravar num C6; medir a vazão do SDIO com o P4.
- Lado do P4: host SDIO (`esp_serial_slave_link`) com o mesmo `c6_link.c`, `HELLO` na partida,
  repasse das linhas do S3, tela de rede (configuração e estado).
- Levar a hora do NTP ao S3 com a origem: hoje o comando `time` do S3 marca o relógio como `host`.
- Pacote de atualização assinado (C6, P4 e S3), baixado por HTTPS, com o aviso e o estado pelo
  MQTT ([regras](../../docs/analyzer/decisao-baixo-custo.md)).
