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
da Elecrow, refazer as páginas para 1024 × 600 e ligar o C6 (Wi-Fi) por SDIO.
O texto abaixo ainda descreve o protótipo na placa de avaliação Espressif.

Implementação inicial da alternativa sem CM5 e sem áudio. A aquisição continua
no S3 e nos dois ADS131M08. Não é um firmware completo do Analyzer.

## O que existe

- Painel LVGL inicial com VA/VB/VC, IA/IB/IC/IN, potência ativa e frequência.
- DEMO com aviso explícito de valores sintéticos; nenhuma UART usada nesse modo.
- Recepção UART 921600, linhas JSON limitadas a 8192 bytes, sincronização por
  newline, rejeição de mensagens inválidas e contadores de perdas por sequência.
- Aceita `v` com três valores ou os quatro valores do firmware antigo; exibe os
  primeiros três. `i` continua com quatro posições. O protocolo antigo não foi
  modificado, nem o firmware S3 ou a PCB do usuário.
- Estado de dados antigos após 2 s sem nova janela, flags e calibração recebida
  por `pq_info`. Nenhuma alegação de precisão ou classe é feita pelo painel.

Ainda faltam gráficos, fasores, harmônicas, menus/calibração, histórico SD,
exportação, comandos, atualização e o BSP da PCB própria. O modo UART ainda
não envia `info`: iniciar a HMI antes do S3 ou reenviar a identificação para
receber o estado de calibração. Sem identificação, o estado permanece não
calibrado. Não há CRC no protocolo JSON v1; ele precisa ser acrescentado aos
dois lados antes de tratar a UART como transporte íntegro de produção.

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
comprimento e recuperação. Isso não valida UART elétrica nem o display.

Ensaio nativo executado no Windows com GCC, cJSON 1.7.19 e
`-std=c11 -Wall -Wextra -Werror`: passou, incluindo perda de calibração após
reinício/recuo de sequência. Os arquivos temporários do ensaio ficam em
`.work/hmi_hostcheck/`, ignorados pelo Git.

Não há ESP-IDF disponível na sessão Windows de criação; a imagem P4 não foi
compilada nem gravada. Compilação no SDK e ensaio na placa são pendências.

## Alterações de hardware previstas

Preservar o arquivo `prisma_cm5_rotas.kicad_pcb` editado pelo usuário como
referência. Criar revisão própria para P4, com:

1. Retirada de CM5/conectores, áudio e entrada PE–N.
2. P4, flash/PSRAM, boot, reset, gravação e alimentação conforme referência
   oficial; DSI exige alimentação adequada do PHY, incluindo 2,5 V.
3. Tela/touch com driver comprovado e SDMMC para armazenamento.
4. Ligação S3–P4 e pontos de teste, preservando barreira de isolamento e
   evitando clocks/DSI/SD junto aos ADCs e referências.
5. Revisão do firmware S3 para três tensões: esta prova só oculta o quarto
   valor legado, não retira fisicamente esse circuito nem altera calibração.

Referências:
- https://github.com/espressif/esp-bsp/tree/master/bsp/esp32_p4_function_ev_board
- https://components.espressif.com/components/espressif/esp32_p4_function_ev_board
- `docs/analyzer/comparacao-3v-4i.md`
