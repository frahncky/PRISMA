# Arquitetura do PRISMA

O PRISMA separa quatro camadas:

1. Interface Windows em PySide6: editor C, osciloscópio, fasores e harmônicas.
2. Processamento NumPy: RMS, extração fasorial e harmônicos.
3. Aquisição: geração de sinais sintéticos (DEMO) ou porta serial COM com JSON.
4. Aparelho: o **PRISMA ANALYZER** mede ele mesmo e manda grandezas prontas.

Qt roda na thread principal; aquisição serial em QThread. Para altas taxas, implementar processamento em worker e decimação.

## PRISMA ANALYZER

### HMI do produto: CrowPanel Advance 7" P4 (2026-12-12)

A interface passa a ser a **Elecrow CrowPanel Advance 7" ESP32-P4 (DHE04107D,
V2.0)**: 1024 × 600, MIPI DSI e touch GT911. Dentro dela, o **P4 cuida só da
interface** e o **ESP32-C6 cuida da rede** (Wi-Fi, MQTT/TLS e NTP), com firmware
nosso e ligação ao P4 por SDIO (decisão de 2026-12-12). Ela
substitui a HMI S3 de 800 × 480 descrita abaixo. O S3 de medição continua igual
e fala com a HMI pelo conector UART0_OUT da CrowPanel (HY2.0-4P, 3,3 V); a
placa principal alimenta a tela pelo UART_5V_IN. Ver a
[rev F da placa 02](../hardware/PRISMA%20ANALYZER/02_medi%C3%A7%C3%A3o/REV_F.md). O firmware da HMI é o de
[`firmware/hmi_esp32p4`](../firmware/hmi_esp32p4/README.md). Detalhes e
pendências (consumo de 8 a 10 W, caixa, BSP) estão na
[decisão de arquitetura](analyzer/decisao-baixo-custo.md).

### Alvo de baixo custo para pequena produção (2026-12-11)

A [decisão de arquitetura](analyzer/decisao-baixo-custo.md) define dois ESP32-S3:
um para aquisição/metrologia e outro para interface LVGL, rede e histórico.
A tela autorizada é de 7 polegadas em 800 × 480, desde que legível. Mantêm-se
dois ADS131M08, três tensões, quatro correntes e bateria 1S2P; áudio e Linux
saem do instrumento. Na pequena série, a referência é uma PCB própria de
medição/alimentação com HMI comprada. A integração completa numa única PCB
própria depende de cotação do conjunto de tela e montagem.

O [alvo de firmware HMI S3](../firmware/hmi_esp32s3/README.md) compartilha o
aplicativo LVGL/telemetria com o protótipo P4. Ainda não há homologação física;
as PCBs existentes continuam refletindo etapas anteriores. Critérios de
desempenho, preços com fontes e divisão das tarefas estão no documento de decisão.

### Histórico: estudo da revisão E com CM5

**Captura iniciada em 2026-12-11:** o estudo utiliza um
Compute Module 5 encaixado na PCB PRISMA, reunindo medição, ESP32-S3, áudio e
alimentação. O [projeto CM5](../hardware/PRISMA%20ANALYZER/prisma_cm5/LEIAME.md)
já contém a captura inicial e o posicionamento. A alimentação por bateria e o
roteamento continuam em desenvolvimento; atualmente usa 5 V de bancada.
O [estudo de alimentação](../hardware/PRISMA%20ANALYZER/prisma_cm5/ALIMENTACAO.md)
compara 1S2P com a alternativa 2S; a decisão anterior de 1S2P permanece válida.

```
Touch Display 2 de 7" ─DSI─ PCB PRISMA
                              ├─ CM5 com eMMC: app, registro e interface
                              ├─ ESP32-S3 ─SPI─ 2 × ADS131M08 (tensão isolada)
                              ├─ áudio I2S e conectores M8
                              └─ alimentação/bateria integrada (em projeto)
```

### Histórico: revisão C com Pi 5 e UPS separado

Desde a rev C (2026-12-10), o aparelho tem dois processadores e uma placa própria só:

```
Touch Display 2 de 7" ─DSI─ Raspberry Pi 5 ─barra de 40 pinos─ placa 02 (medição)
                            app PRISMA, tela,   5 V, UART          2 × ADS131M08, lado de
                            registro, RTC                          tensão isolado, ESP32-S3
UPS com 18650 (comprado) ─5 V─┘
```

- **Placa 02 ([medição](../hardware/PRISMA%20ANALYZER/02_medição/LEIAME.md)):** dois ADS131M08 de 24 bits, com o lado de tensão isolado, e o ESP32-S3-WROOM-1 soldado. Ela encaixa no Pi 5 como HAT. Tira o 3,3 V dos 5 V do Pi, fala com ele pela UART e é gravada por ele.
- **ESP32-S3:** lê os ADCs a 16 kSPS e calcula tudo pelo método da IEC 61000-4-30 classe S ([especificação](analyzer/especificacao-metrologica.md)): janelas de 10/12 ciclos, agregações de 150/180 ciclos, 10 min e 2 h, eventos e frequência de 10 s.
- **Raspberry Pi 5:** roda o app no modo quiosque. Recebe essas grandezas pela UART ([protocolo](analyzer/protocolo.md)) e só exibe, registra e acumula. A hora do aparelho vem do RTC do Pi.
- **Alimentação:** um UPS comprado, ainda por escolher. A placa 01, de alimentação, foi [arquivada](../arquivo/analyzer_placa_01/README.md).

O app também roda num PC, com o aparelho na USB (rev A e B, com o DevKit) ou pelo Wi-Fi. Quando o aparelho para de mandar janelas, o app volta à análise local das amostras.

O firmware está em [`firmware/analyzer_esp32s3/`](../firmware/analyzer_esp32s3/README.md). A placa de bancada anterior (DEMOEM / ColdFire MCF51EM256), o gateway ESP32-S3 que a acompanhava e o bootloader estão [arquivados](../arquivo/demoem/README.md). O app ainda entende o protocolo deles.

**Limite de segurança:** os valores são estimativas até que o aparelho seja calibrado contra um padrão rastreável.

## Entregas de software v0.2

- `core/history.py`: sessões SQLite e exportação incremental com filtro temporal.
- `core/calibration.py`: transformação de entrada por canal, antes do buffer e do registro.
- `core/measurement.py`: estimação de frequência, ajuste harmônico ponderado, RMS e potência AC.
- `core/devices.py`: perfis declarativos de protocolo/baud e inventário de portas.
- `core/reports.py`: relatório HTML autossuficiente com condições e origem da análise.
- `core/toolchain.py`: projetos, `QProcess` assíncrono, digest e cliente GDB/MI.
- `ui/features.py`: controles de análise, histórico, estados de hardware e desenvolvimento.
- `core/analyzer.py`: mensagens `pq_*` do PRISMA ANALYZER.

Os perfis selecionam PRISMA JSON v1 ou plugins instalados no grupo `prisma.protocols`. A distribuição inclui um plugin CSV trifásico; novos adaptadores são carregados apenas ao selecionar o perfil. Drivers para outros enquadramentos e protocolos proprietários exigem implementação específica. A gravação delega ao executável explicitamente configurado; o aplicativo não implementa o protocolo proprietário BDM nem distribui ferramentas do fabricante. O cliente GDB/MI exige servidor compatível e ainda precisa de validação com o ColdFire da bancada.

CSV e SQLite recebem amostras aceitas já calibradas. Troca de fonte/calibração encerra o registro e limpa a janela. SQLite confirma as transações a cada atualização da interface e no encerramento; uma queda abrupta pode perder a última transação. A gravação e o ajuste ainda rodam na thread de interface: taxas elevadas precisam de medição de desempenho e eventual extração para workers antes de homologação.
