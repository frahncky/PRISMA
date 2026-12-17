# PRISMA HMI — ESP32-P4

**Alvo do produto desde 2026-12-12:** Elecrow CrowPanel Advance 7" ESP32-P4
(DHE04107D), **V2.0** (P4 revisão 3.2), 1024 × 600, MIPI DSI, touch GT911.
Ver a [decisão de arquitetura](../../docs/analyzer/decisao-baixo-custo.md).
Usar ESP-IDF 5.5.3+ ou 6.0+; as versões 5.4/5.5 citadas abaixo são do
protótipo antigo e não servem para a revisão 3.2.

Ligação com o S3 de medição pelo conector UART0_OUT da CrowPanel (HY2.0-4P,
3,3 V: GND, VDD_3V3, TXD1, RXD1, pelo esquema V2.0 da Elecrow). Os GPIOs do P4
nesse conector ainda precisam ser conferidos (a wiki fala em IO47/IO48).

**Falta para a CrowPanel:** trocar o BSP da ESP32-P4 Function EV Board pelo
da Elecrow, refazer as páginas para 1024 × 600 e criar a ligação com o C6 por SDIO
(o P4 é o host; os quadros e o protocolo estão no [firmware de rede do C6](../rede_esp32c6/README.md#enlace-com-o-p4-sdio),
e o `c6_link.c` dele serve aos dois lados).

**Divisão dentro da CrowPanel (2026-12-12):** o P4 cuida só da interface (tela,
touch, gráficos, microSD, histórico). O **ESP32-C6** roda firmware próprio com
Wi-Fi, MQTT/TLS e NTP e troca dados com o P4 pelo SDIO (o C6 como escravo). O
P4 reinicia o C6 pelo GPIO32. A primeira gravação do C6 é pelos pontos de teste
P36 (IO9/BOOT), P21 (RXD0), P25 (TXD0), P37 (EN) e P31 (GND); as seguintes, por
OTA.

**Atualizações:** o C6 coordena todas, inclusive a deste P4 e a do S3. O P4 recebe
os blocos do C6 pelo SDIO, grava a própria imagem na partição OTA livre e repassa
a do S3 pela UART. Regras em `docs/analyzer/decisao-baixo-custo.md`.

Pelo esquema V2.0, o UART0_OUT (ligação com o S3 de medição) usa o GPIO47
(TXD1) e o GPIO48 (RXD1) do P4.
O texto abaixo ainda descreve o protótipo na placa de avaliação Espressif.

Implementação inicial da alternativa sem CM5 e sem áudio. A aquisição continua
no S3 e nos dois ADS131M08. Não é um firmware completo do Analyzer.

## O que existe

- Tela girada 180° (`PRISMA HMI → Tela girada 180 graus`, ligado por padrão):
  na caixa do ANALYZER a CrowPanel fica com os bornes em cima e a USB-C embaixo.
  O LVGL gira a imagem (`sw_rotate` do esp_lvgl_port, ligado pelo
  `bsp_display_start()`) e o toque. Não vale com `BSP_DISPLAY_LVGL_AVOID_TEAR`,
  em que o BSP desliga o `sw_rotate`. Falta conferir na placa, e trocar pela
  PPA do P4 (`LVGL_PORT_ENABLE_PPA`) se a rotação por software pesar.
- Painel LVGL inicial com VA/VB/VC, IA/IB/IC/IN, potência ativa e frequência.
- DEMO com aviso explícito de valores sintéticos; nenhuma UART usada nesse modo.
- Recepção UART 921600, linhas JSON limitadas a 8192 bytes, sincronização por
  newline, rejeição de mensagens inválidas e contadores de perdas por sequência.
- Enlace com CRC-32 (S3 firmware 0.19, rev F): cada linha termina em TAB + CRC
  do JSON, nos dois sentidos ([protocolo](../../docs/analyzer/protocolo.md#enlace-uart-com-a-hmi-rev-f)).
  Linha com CRC errado é descartada; sem CRC, também, com
  `PRISMA HMI → Exigir CRC-32` (padrão), o que tira as mensagens do ROM do S3.
  Os comandos saem com CRC. Contadores na tela de diagnóstico.
- Partida do S3 pelo `boot` do `pq_info`: outro valor conta um reinício e
  recomeça a sequência sem acusar perdas. Sem identificação, a HMI pede `info`
  a cada 1 s; depois, a cada 10 s.
- Liga/desliga pelo `pq_power` (S3 firmware 0.20, rev F;
  [protocolo](../../docs/analyzer/protocolo.md#pq_power-botão-ligadesliga-e-tela-rev-f-firmware-020)):
  com `off`, a HMI grava o que está na fila, fecha o arquivo do SD e mostra
  "DESLIGANDO EM N s" na linha de estado; com `cancel`, volta a gravar num
  arquivo novo; `refused` mostra o motivo por 5 s. O toque curto no botão
  (`button`) apaga e acende a luz da tela; a medição e a gravação continuam.
  A aba Sistema tem "Desligar aparelho" (`{"cmd":"power","off":1}`).
- Aceita `v` com três valores ou os quatro valores do firmware antigo; exibe os
  primeiros três. `i` continua com quatro posições. O protocolo antigo não foi
  modificado, nem o firmware S3 ou a PCB do usuário.
- Estado de dados antigos após 2 s sem nova janela, flags e calibração recebida
  por `pq_info`. Nenhuma alegação de precisão ou classe é feita pelo painel.

Ainda faltam gráficos, fasores, harmônicas, menus/calibração, histórico SD,
exportação, comandos, atualização e o BSP da CrowPanel. Sem identificação, o
estado permanece não calibrado.

## Placa e tela desta prova

Alvo de desenvolvimento: ESP32-P4 Function EV Board, usando BSP oficial
`espressif/esp32_p4_function_ev_board` 5.2.4~1 e LVGL 9.4.0. Escolher no
menuconfig a revisão real e o LCD suportado pelo BSP. Isso não comprova
compatibilidade com a Raspberry Touch Display 2 nem com a PCB PRISMA.
O BSP contém suporte a recursos da placa de avaliação, mas este aplicativo
não inicializa áudio, câmera ou rádio adicional.

## Compilação

Com ambiente ESP-IDF 5.4/5.5 exportado:

```bash
cd firmware/hmi_esp32p4
idf.py set-target esp32p4
idf.py menuconfig
idf.py build
```

DEMO vem habilitado. Para UART, desligar `PRISMA HMI → Demonstracao` e
selecionar RX/TX após conferir os pinos da placa e do LCD. RX deve receber TX
do S3 em nível de 3,3 V e compartilhar GND do domínio seguro. Não usar os
pinos da barreira de medição. TX pode ficar em -1 enquanto não há comandos.

Não há um GPIO universal seguro escolhido automaticamente para qualquer
placa de avaliação. As versões do BSP e do silício precisam ser compatíveis;
consultar as notas do fabricante para ECO/revisão da placa.

## Validação disponível

O decodificador `telemetry.c` é independente de ESP-IDF/LVGL e usa cJSON.
O ensaio nativo está em `tests/hmi_telemetry_check.c`. Exercita fragmentação,
3V/4V legado, quatro correntes, sequência, mensagens inválidas, excesso de
comprimento, recuperação, o enlace com CRC-32 (certo, errado, ausente, comando
enquadrado), a troca de `boot` e o `pq_power`. Isso não valida UART elétrica,
o display, o SD nem a luz da tela (`main.c`, `storage.c` e `ui.c` só compilam
no ESP-IDF; o `main.c` e o `storage.c` passaram por `gcc -fsyntax-only` com
cabeçalhos falsos).
`tests/test_hmi_telemetry.py` compila e roda o ensaio na suíte do pytest (pulado
sem GCC ou sem o cJSON em `.work/hmi_hostcheck/`).

Ensaio nativo executado no Windows com GCC, cJSON 1.7.19 e
`-std=c11 -Wall -Wextra -Werror`: passou, incluindo perda de calibração após
reinício/recuo de sequência. Os arquivos temporários do ensaio ficam em
`.work/hmi_hostcheck/`, ignorados pelo Git.

Não há ESP-IDF disponível na sessão Windows de criação; a imagem P4 não foi
compilada nem gravada. Compilação no SDK e ensaio na placa são pendências.

## Hardware

A HMI do produto é a própria CrowPanel Advance 7" ESP32-P4. A placa de medição fica
atrás dela, com o mesmo contorno, e fala com o P4 pela UART: ver a
[placa principal](../../hardware/analyzer/placa_principal/LEIAME.md) e o
[REV_F](../../hardware/analyzer/placa_principal/REV_F.md).

Referências:
- https://github.com/espressif/esp-bsp/tree/master/bsp/esp32_p4_function_ev_board
- https://components.espressif.com/components/espressif/esp32_p4_function_ev_board
