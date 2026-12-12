# PRISMA HMI — ESP32-S3, 7", 800 × 480

> **Fora do produto desde 2026-12-12.** A HMI passou a ser a CrowPanel
> Advance 7" ESP32-P4; ver [`hmi_esp32p4`](../hmi_esp32p4/README.md). Este alvo
> fica como alternativa e continua compartilhando o código de `hmi_esp32p4/main`.

Alvo de baixo custo: **Waveshare ESP32-S3-Touch-LCD-7 com toque, SKU 27078**,
ESP32-S3-N16R8. Outras placas de 7" podem ter pinagem diferente.
Este projeto usa ESP-IDF 5.5.x, LVGL 9.4 e o adaptador RGB da Espressif.
O aplicativo, parser e gravador são compartilhados com
[`hmi_esp32p4/main`](../hmi_esp32p4/main); não há duas cópias da telemetria.

## Compilar e executar

Em um terminal com ESP-IDF **5.5.3 ou 5.5.4** ativado:

```text
cd firmware/hmi_esp32s3
idf.py build
idf.py -p COMx flash monitor
```

O padrão é demonstração, identificada na tela. Ela não usa UART nem grava SD.
Para dados reais: `idf.py menuconfig` → PRISMA HMI → desativar demonstração.
Verifique RX/TX e a chave de seleção UART da placa antes da conexão.

| Sinal da HMI | Pino | Conexão |
| --- | --- | --- |
| UART1 RX | GPIO44 | TX do S3 metrológico |
| UART1 TX | GPIO43 | RX do S3 metrológico |
| GND | GND seguro | GND do domínio de corrente/controle |
| Alimentação | 5 V | Fonte dimensionada para tela e picos do rádio |

UART: 921600 baud, 8N1, lógica **3,3 V**. O console de execução usa USB
Serial/JTAG para liberar GPIO43/44. A chave da placa deve encaminhar esses
sinais ao conector externo; a USB-UART compartilha os mesmos pinos.
Tráfego de partida do ROM pode existir: o parser recupera o enquadramento
na próxima linha válida.

O protocolo atual é o JSON `pq_*` existente, com campos legados de oito
canais mapeados para 3V+4I. Ainda falta implementar o transporte de produção
com CRC, identificação de inicialização e versão explícita 3V+4I.
Não conectar esta HMI ao domínio de alta tensão.

## Tela e cartão

- LCD RGB565, 16 MHz, modo direto com dois framebuffers (1.536.000 bytes).
- Buffers de apoio em SRAM: 10 linhas × 800 pixels; o campo do driver é em
  pixels, não em bytes. Framebuffers ficam em PSRAM.
- Toque GT911 em I²C0, SDA8/SCL9, reset via CH422G/GPIO4.
- SD em SPI2: MOSI11, MISO13, CLK12; CS pelo EXIO4 do CH422G.
  O barramento SPI é exclusivo do SD; CS permanece ativo, como no exemplo
  do fabricante. A escrita de saídas preserva toque, LCD e iluminação.
- Inicializar LCD/toque/expansor antes de iniciar o gravador SD.
- Montagem sem formatação automática. Registros em
  `/sdcard/prisma/logNNNNNN.ndj`, rotação de 4 MiB e sincronização a cada
  segundo. Ausência/falha do cartão não bloqueia a apresentação.

Medidas usam tabela com colunas reais e fonte de 20 px. Gráficos dividem o
espaço disponível; só atualizamos ondas/harmônicas quando a aba está visível.
A escala de ondas informa o pico em V/A. Abas extensas permitem rolagem.
Isso prepara a interface para 800 × 480; legibilidade, latência, estabilidade
RGB e funcionamento simultâneo com SD/Wi-Fi ainda exigem ensaio na placa.
Wi-Fi/MQTT/NTP ainda não estão integrados neste alvo.

## Verificações no computador

O teste geométrico usa LVGL 9.4 real, em 800 × 480, e verifica se os
componentes das abas Medidas, Ondas e Harmônicas cabem dentro das páginas:

```text
cmake -S tests/hmi_ui -B tmp/hmi-ui-build -G Ninja
cmake --build tmp/hmi-ui-build --target hmi_ui_check
ctest --test-dir tmp/hmi-ui-build --output-on-failure
```

Executar a partir da raiz do repositório, após baixar os componentes pelo
ESP-IDF. Também é possível informar `-DLVGL_DIR=caminho/para/lvgl-9.4`.
O teste nativo `tests/hmi_telemetry_check.c` cobre fragmentação, perdas,
duplicatas, limites de mensagem, mapeamento 8→7 canais das ondas, rejeição
atômica de ondas inválidas, eventos circulares e ACK.

## Origem do suporte de placa

Pinagem e inicialização derivadas do
[exemplo oficial LVGL 9 da Waveshare](https://github.com/waveshareteam/ESP32-S3-Touch-LCD-7/tree/067da21f8a7f0db5855fb433a385e29b7de16edd/examples/ESP-IDF/09_lvgl_v9_demo)
e do [exemplo SD](https://github.com/waveshareteam/ESP32-S3-Touch-LCD-7/tree/067da21f8a7f0db5855fb433a385e29b7de16edd/examples/ESP-IDF/03_SD_Test),
fixados no commit `067da21f8a7f0db5855fb433a385e29b7de16edd`.
O arquivo RGB mantém a licença CC0-1.0 indicada em seu cabeçalho.
Modificação PRISMA no cabeçalho: tamanho do buffer de apoio em pixels.
