# Arquitetura do PRISMA

O PRISMA separa quatro camadas:

1. Interface Windows em PySide6: editor C, osciloscópio, fasores e harmônicas.
2. Processamento NumPy: RMS, extração fasorial e harmônicos.
3. Aquisição: geração de sinais sintéticos (DEMO) ou porta serial COM com JSON.
4. Aparelho: o **PRISMA ANALYZER** mede ele mesmo e manda grandezas prontas.

Qt roda na thread principal; aquisição serial em QThread. Para altas taxas, implementar processamento em worker e decimação.

## PRISMA ANALYZER

```
CrowPanel Advance 7" ESP32-P4 (tela 1024 × 600, touch)
  ├─ P4: interface LVGL, histórico
  └─ C6: Wi-Fi, MQTT/TLS, NTP e todas as atualizações (C6 → SDIO → P4 → UART → S3)
        ▲ UART0_OUT (3,3 V)            ▲ 5 V pelo UART_5V_IN
        │                              │
placa principal (atrás da tela, mesmo contorno)
  ├─ ESP32-S3: medição IEC 61000-4-30 classe S
  ├─ 2 × ADS131M08 (tensão numa ilha isolada, CAT III 300 V)
  ├─ M8 das pinças de corrente (TC ou Rogowski, identificadas)
  ├─ USB-C, BQ25895 e pack 1S2P, boost de 5 V da tela, TPS63001 de 3,3 V
  └─ DS3231 (relógio)
```

- **Interface:** a **Elecrow CrowPanel Advance 7" ESP32-P4 (DHE04107D, V2.0)**. Dentro dela, o **P4 cuida só da interface** e o **ESP32-C6 cuida da rede** (Wi-Fi, MQTT/TLS e NTP), com firmware nosso e ligação ao P4 por SDIO. O C6 coordena toda atualização do sistema. Firmware da HMI em [`firmware/hmi_esp32p4`](../firmware/hmi_esp32p4/README.md); detalhes e pendências na [decisão de arquitetura](analyzer/decisao-baixo-custo.md).
- **Placa principal ([LEIAME](../hardware/analyzer/placa_principal/LEIAME.md), [rev F](../hardware/analyzer/placa_principal/REV_F.md)):** a única placa própria. Fala com a tela pelo conector UART0_OUT da CrowPanel (HY2.0-4P, 3,3 V) e alimenta a tela pelo UART_5V_IN.
- **ESP32-S3:** lê os ADCs a 16 kSPS e calcula tudo pelo método da IEC 61000-4-30 classe S ([especificação](analyzer/especificacao-metrologica.md)): janelas de 10/12 ciclos, agregações de 150/180 ciclos, 10 min e 2 h, eventos e frequência de 10 s. Manda as grandezas em linhas `pq_*` ([protocolo](analyzer/protocolo.md)).

O app de PC também recebe o aparelho, pela USB-C ou pela rede. Quando o aparelho para de mandar janelas, o app volta à análise local das amostras.

O firmware de medição está em [`firmware/analyzer_esp32s3/`](../firmware/analyzer_esp32s3/README.md). A placa de bancada anterior (DEMOEM / ColdFire MCF51EM256), o gateway ESP32-S3 dela e o bootloader saíram para um repositório próprio; o app ainda entende o protocolo deles. As arquiteturas anteriores (Raspberry Pi 5 com HAT, CM5, dois ESP32-S3 com tela Waveshare) ficam no histórico do Git, na tag `antes-reorganizacao`.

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
