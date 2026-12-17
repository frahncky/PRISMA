# Roadmap — PRISMA

## Próxima implementação — rev F com a CrowPanel P4 (2026-12-12)

O aparelho tem uma placa própria só, a [placa principal](../hardware/analyzer/placa_principal/LEIAME.md),
com o ESP32-S3 de medição e dois ADS131M08, presa atrás da CrowPanel Advance 7" ESP32-P4
(1024 × 600). O P4 cuida da interface; o C6 da CrowPanel cuida da rede e de todas as atualizações.
Os projetos anteriores (placa 01, CM5, HMI S3, áudio, caixa antiga) estão na tag `antes-reorganizacao`.

- [x] Esquema e PCB da rev F gerados (ERC e DRC limpos): 176,9 × 104 mm, ilha isolada da rede, 1S2P.
- [x] Áreas de cobre de potência da bateria e dos conversores, com vias em paralelo (`potencia.py`, DRC limpo).
- [ ] Revisão manual da PCB e aquecimento do caminho de potência na bancada (antes de subir a carga de 960 mA).
- [ ] Validar na CrowPanel o alvo [HMI P4](../firmware/hmi_esp32p4/README.md):
      legibilidade, latência, SD e rede pelo C6.
- [ ] Medir aquisição/DSP completos no S3 e cumprir os orçamentos da decisão.
- [x] Firmware do S3 para a rev F (`analyzer_revf`, 0.18): BQ25895 (960 mA, entrada até 1,5 A pelo CC da USB-C), DS3231, UART0 até a CrowPanel ao lado da USB do PC. Compila; carregador testado no PC com o chip simulado. Falta a placa.
- [x] Enlace UART S3 ↔ HMI com CRC-32 nos dois sentidos, `boot` no `pq_info` (reinício do S3 distinguido de perda) e pedido de `info` a cada 1 s até a HMI se identificar (firmware 0.19). Testado no PC dos dois lados; falta na placa.
- [x] Botão liga/desliga (IO48): toque longo desliga pelo modo de transporte do BQ25895 (só na bateria, 10 s para a HMI fechar o SD), toque curto cancela ou apaga a luz da tela; INT do BQ25895 (IO13) e chave da tela (HMI_EN) pelo comando `hmi` (firmware 0.20). Testado no PC (S3, app e decodificador da HMI); falta na placa.
- [ ] Comandos e eventos pela tela da HMI (calibração, faixa, exportação) e limites de fila da UART medidos na placa.
- [x] [Firmware de rede do C6](../firmware/rede_esp32c6/README.md) (0.1.0): enlace SDIO com o P4 em quadros com CRC-32, publicação MQTT/TLS pelo roteador do S3 com as retidas repetidas a cada conexão, NTP repassado ao P4, configuração vinda do P4 na NVS, confirmação da OTA com volta automática. Lógica e enlace testados no PC; falta compilar no ESP-IDF 5.5 e gravar.
- [ ] Lado do P4 do enlace com o C6 (host SDIO, `HELLO`, repasse das linhas do S3, tela de rede) e a hora do NTP levada ao S3 com a origem.
- [ ] Pacote de atualização assinado (C6, P4 e S3) baixado pelo C6 por HTTPS.
- [ ] Revisar a autoverificação sem LT5400, com novo orçamento de incerteza e faixas no firmware.
- [ ] Cotar as pinças OEM ([RFQ](../hardware/analyzer/sensores/RFQ_clamp_OEM.md)), conectores e bateria para pequena série.
- [ ] Caixa para a CrowPanel com a placa atrás (184 × 115,6 × 47,6 mm na rev G, bordas rentes à tela; bornes soldados na placa e pack num berço entre as placas): modelo e STL feitos ([caixa](../hardware/analyzer/caixa/LEIAME.md)); falta imprimir a faixa de teste, conferir as medidas marcadas e a imagem girada em 180° (já no firmware da HMI) na CrowPanel.
- [ ] Rever a especificação contra IEC 61000-4-30:2025 e seu corrigendum, sem declarar conformidade antes dos ensaios.

## Critério de conclusão

`[x]` significa entrega implementada e testada no ambiente indicado. As fases 1 a 5 foram feitas com a placa de bancada DEMOEM, hoje num repositório próprio; seus itens físicos pendentes não serão mais feitos. O aparelho do projeto é o PRISMA ANALYZER (fase 6).

| Fase | Software | Encerramento da fase |
| --- | --- | --- |
| 1 · Protótipo | Disponível e testado em computador | Pendente de teste com DEMOEM real |
| 2 · Aquisição | CSV/SQLite, diagnóstico e telemetria de estados disponíveis; encoder C testado no host | Pendente de port e validação de hardware |
| 3 · Programação e depuração | Executor de toolchain e cliente GDB/MI testados com processos de teste; build C host real validado | Pendente de compatibilidade CodeWarrior/PEmicro e testes físicos |
| 4 · Instrumentação avançada | Cálculos, calibração, janelas, fasores, relatórios, perfis e API de plugins disponíveis | Software entregue para JSON/CSV; validação metrológica e drivers de hardware específicos pendentes |
| 5 · Gateway, touch, bateria e IoT | Firmware ESP32-S3 (protocolo v2, ponte, resumos, OTA da DEMOEM) compilado e com núcleo testado no PC; web HMI | Arquivada com a DEMOEM |
| 6 · PRISMA ANALYZER | Núcleo classe S testado no PC; firmware ESP32-S3 compila; protocolo `pq_*` e app integrados | Gravar no ESP32-S3, medir tempos, calibrar e validar contra referência |

## Fase 1 — protótipo

- [x] Aplicativo desktop em Python/PySide6, voltado ao Windows
- [x] Editor C para abrir e salvar arquivos
- [x] Osciloscópio, fasores, harmônicas e valores RMS em demonstração
- [x] Leitura serial e protocolo JSON v1
- [x] Testes automatizados do parser, cálculos e interface sem tela
- [x] Testes de gravação, execução e serial com placa DEMOEM real

## Fase 2 — aquisição real

- [x] Coleta de portas, VID/PID e metadados USB pelo aplicativo
- [x] Script Windows de inventário USB, COM e versões dos drivers
- [x] Identificação do PEmicro para BDM e do CH340 como porta COM
- [x] Roteiro de integração e tabelas para documentar a revisão da placa
- [x] Confirmação e teste da SCI3 em J6 e do CH340 externo
- [x] Encoder de telemetria C, interface HAL, aplicação e simulador host compilados e testados
- [x] Projeto ColdFire V1 com startup/linker, SCI3 e ADC bruto gravável na DEMOEM
- [x] Recepção e tela de estados LED, GPIO, ADC e LCD informados pelo firmware
- [ ] Comparação dos indicadores com estados físicos da placa
- [x] Registro incremental CSV, com origem, correntes opcionais e calibração
- [x] Histórico SQLite por sessão, consulta, filtro temporal e exportação CSV
- [ ] Validação de vazão serial e sincronismo no hardware, incluindo transporte mais eficiente se necessário

## Fase 3 — programação e depuração

- [x] Projeto JSON com executáveis/argumentos configuráveis para a toolchain instalada
- [x] Execução assíncrona, saída de erros, cancelamento, timeout e exibição de mapa de memória
- [x] Projeto GCC host de referência compilável, com artefato e mapa reais
- [x] Hash do artefato e confirmação explícita antes de executar o gravador configurado
- [x] Cliente GDB/MI para conexão remota, breakpoints e inspeção de registradores; testes com processo de teste
- [x] Receita CodeWarrior 6.3.2/ColdFire compilada e validada
- [x] Gravação física pelo PEmicro/HI-WAVE e execução sem o USB BDM validadas
- [ ] Compatibilidade do servidor/depurador com ColdFire e teste real de breakpoint/registradores

## Fase 4 — instrumentação avançada

- [x] Estimação dinâmica de frequência entre 40 e 70 Hz
- [x] Perfis de calibração linear por canal e janelas retangular/Hann
- [x] Ajuste harmônico e THD com limite de Nyquist e validação de dados
- [x] Correntes trifásicas opcionais, P, Q1, S e fator de potência AC por fase
- [x] Ligação do experimento (monofásico, bifásico, trifásico): fases mostradas, totais, tensões de linha, energia, alertas e relatório só com as fases ligadas
- [x] Fasores selecionáveis e referência visual absoluta ou relativa a uma fase
- [x] Relatório HTML autossuficiente e exportação de dados CSV/SQLite
- [x] Perfis declarativos para outras placas que transmitam PRISMA JSON v1
- [x] API de plugins Python instaláveis por entry points, carregados apenas ao selecionar o perfil
- [x] Plugin CSV trifásico com correntes opcionais e perfil de exemplo
- [ ] Drivers proprietários e validação específica em outras placas
- [ ] Calibração física, precisão, janelas e desempenho comparados com referência de bancada

## Fase 5 — sistema integrado DEMOEM + ESP32-S3

- [x] Código-fonte gateway ESP32-S3 para recepção UART, retransmissão USB CDC e avaliação de amostras JSON v1 (**sem compilação no hardware nesta entrega**)
- [x] Painel web responsivo para navegador touch com indicador de dados antigos e sem correntes
- [x] Lógica inicial de estimativa RMS AC e potência ativa em janela de um segundo
- [x] Código inicial de MQTT com TLS/CA, NTP, reconexão e contadores, sem credenciais no Git
- [x] Gateway no protocolo v2: ponte USB transparente nos dois sentidos, resumos `0x02` (RMS, P e frequência exatos) e atualização da DEMOEM por Wi-Fi pelo bootloader; núcleo testado no PC contra o bootloader simulado
- [x] Firmware ESP32-S3 compila no PlatformIO (`pio run`)
- [x] App PRISMA pela rede: gateway ESP32-S3 (TCP 3333, mDNS `prisma.local`) ou ponte serial→TCP no PC, reconexão automática e filtro que deixa passar só comandos inofensivos; testado no PC com a ponte de demonstração
- [x] Documentação de ligação, power-path, sensores, interfaces, riscos e testes
- [ ] Gravação do firmware ESP32-S3 na placa adquirida e teste da ponte e da atualização com a DEMOEM
- [ ] Teste de encaminhamento USB CDC (115200 8N1), perdas, latência e qualidade temporal
- [x] Modo quiosque para tela dedicada (`--quiosque`): só o painel, sem demonstração, conexão e reconexão automáticas (rede e serial), aviso de dados parados, tela sempre ligada no Windows, saída por toque longo e partida automática (Windows e Linux); testado no PC, não num Raspberry Pi
- [ ] Seleção/integração do módulo TFT/touch real com driver e alimentação próprios
- [ ] Modelo de pack, BMS, carregador power-path, DC/DC e bateria testados e certificados
- [ ] Validação de segurança da rede HTTP e de MQTT/TLS com broker real
- [ ] Integração com aquisição física e firmware ColdFire autenticado/calibrado

## Fase 6 — PRISMA ANALYZER (IEC 61000-4-30 classe S)

- [x] Especificação metrológica: requisitos da classe S, orçamento de incerteza, calibração e itens da rev B
- [x] Núcleo de medição: janelas de cruzamento a cruzamento, harmônicas por subgrupos (h1–h50), P/Q/S, desequilíbrio, eventos, frequência de 10 s e agregações alinhadas ao relógio; testado no PC com sinais simulados
- [x] Firmware ESP32-S3: 2× ADS131M04 em 24 bits a 16 kSPS, CRC, marcas de falha e saturação, aquisição e processamento em núcleos separados; compila no PlatformIO
- [x] Protocolo `pq_*` e app: o app exibe o que o aparelho mede, com marcas, perdas e eventos
- [x] Calibração guardada no aparelho (flash com CRC, só pela USB) e assistente no app; relógio UTC pelo NTP ou pelo PC
- [ ] RTC com bateria: na rev F é o DS3231 da placa principal, com CR1220, ligado por padrão no `analyzer_revf`; o relógio vai ao P4 pela UART. Falta o teste na placa
- [x] Carregador e bateria: firmware 0.16 escrito para o BQ25798 da placa 01; desde o 0.18, BQ25895 da placa principal rev F (`analyzer_revf`): ICHG de 960 mA, IINLIM pelo CC da USB-C limitado a 1,5 A até medir o aquecimento na bancada, watchdog do chip; bateria na linha de estado; no app, indicador no painel e avisos. Testado no PC com o chip simulado. Modo de transporte pelo botão desde o 0.20. Falta a bancada
- [x] Autodiagnóstico: calibração (validade, ganho), relógio, aquisição e ligação (fase ausente, sequência, TC invertido ou em outra fase, neutro, PE–N)
- [x] Faixa das correntes (ganho do PGA) na calibração, trocada sem parar a leitura; troca automática descartada (ver a especificação)
- [x] Rev B a E da placa de medição (2026-12-08 a 12-11): ADS131M08, isolação reforçada, sensores TC e Rogowski identificados por EEPROM; depois ESP32-S3 soldado, HAT do Raspberry Pi 5 e estudo CM5. Substituídas pela rev F; histórico nas tags `placas-rev-b` e `antes-reorganizacao`
- [ ] Rev F (2026-12-12): placa principal atrás da CrowPanel P4, com ilha isolada da rede, bateria 1S2P e carregador ([LEIAME](../hardware/analyzer/placa_principal/LEIAME.md), [REV_F](../hardware/analyzer/placa_principal/REV_F.md)). Esquema e PCB gerados (ERC e DRC limpos). Cobre de potência feito. Falta: revisão manual da PCB, caixa impressa, protótipo e bancada
- [ ] Rev G (2026-12-13): bornes de tensão Cliff FCR7370 soldados na borda da ilha, no lugar dos fios dos SEB 2610; caixa de 54,6 para 47,6 mm de profundidade ([REV_G](../hardware/analyzer/placa_principal/REV_G.md)). Esquema e PCB gerados e instalados (DRC limpo, ordem L1 L2 L3 PE N, ilha 10 mm maior). Caixa da rev G feita em 2026-12-15 (47,6 mm, berço só do pack, conferências vazias, STLs e imagens), com os LEIAMEs da placa e da caixa. Falta: conferir o borne numa amostra, o apoio atrás dos flanges e imprimir
- [x] Publicação MQTT/TLS (firmware 0.14): só publica, tópicos por série, QoS e retenção por mensagem, presença por LWT; roteamento testado no PC, cliente compila. Falta testar com broker real
- [ ] Áudio e voz: a placa 04 (Raspberry Pi 5) saiu com a arquitetura HAT; na CrowPanel o áudio fica no P4. Falta escolher alto-falante e microfone e testar a gravação
- [ ] Rotas de calibração comparadas ([calibracao.md](analyzer/calibracao.md)); falta escolher o padrão
- [ ] Gravação no ESP32-S3 e medição dos tempos de aquisição e processamento
- [ ] Calibração contra padrão rastreável e ensaios da IEC 62586-2

## Evidências e documentação

- [Especificação metrológica do ANALYZER](analyzer/especificacao-metrologica.md) e [protocolo](analyzer/protocolo.md).
- [Firmware do ANALYZER](../firmware/analyzer_esp32s3/README.md): compila; núcleo e cadeia testados no PC; sem validação física.
- DEMOEM: gateway, ligações, bancada, toolchain, firmware ColdFire e bootloader estão num repositório próprio.
- [Instrumentação](instrumentacao.md): métodos, semântica das potências, calibração, histórico e relatórios.
- [Plugins](plugins.md): perfis, protocolos incluídos e API de adaptadores instaláveis.

Para encerrar todas as fases, preencher e executar os critérios físicos. Não marcar os itens pendentes como concluídos somente por existir uma interface, um template ou um simulador.
