# Roadmap — PRISMA

## Próxima implementação — pequena produção, 800 × 480 (2026-12-11)

A [decisão de arquitetura](analyzer/decisao-baixo-custo.md) define dois S3,
dois ADS131M08 e HMI de 7 polegadas em 800 × 480. A separação passa a ser
S3 metrológico sem rádio ativo e S3 de interface/rede/histórico. O estudo CM5
e o protótipo P4 continuam preservados; os itens históricos abaixo não significam
que o novo alvo já foi implementado.

- [x] Compartilhar LVGL/telemetria com o alvo HMI S3 e testar no computador
      o encaixe das abas Medidas/Ondas/Harmônicas em 800 × 480.
- [ ] Validar na placa o alvo [HMI S3](../firmware/hmi_esp32s3/README.md):
      legibilidade, latência, estabilidade RGB, SD e Wi-Fi simultâneos.
- [ ] Medir aquisição/DSP completos no S3 e cumprir os orçamentos da decisão.
- [ ] Integrar UART com CRC, versão 3V+4I, comandos, eventos e recuperação após reinício da HMI.
- [ ] Revisar a autoverificação sem LT5400, com novo orçamento de incerteza e faixas no firmware.
- [ ] Cotar conectores, alimentação e conjunto HMI com entrega para pequena série.
- [ ] Rever a especificação contra IEC 61000-4-30:2025 e seu corrigendum, sem declarar conformidade antes dos ensaios.
- [ ] Após as provas, redesenhar placa/caixa, validar alimentação e executar ensaios físicos.

## Critério de conclusão

`[x]` significa entrega implementada e testada no ambiente indicado. As fases 1 a 5 foram feitas com a placa de bancada DEMOEM, hoje [arquivada](../arquivo/demoem/README.md); seus itens físicos pendentes não serão mais feitos. O aparelho do projeto é o PRISMA ANALYZER (fase 6).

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
- [ ] RTC com bateria: na rev C é o do Raspberry Pi 5 (bateria no conector da placa do Pi), e o app acerta a hora do ESP pela UART. O DS3231 da placa 01 (firmware 0.11) foi arquivado com ela. Falta a bateria e o teste no Pi
- [x] Carregador e bateria (firmware 0.16, `ANALYZER_CHARGER=1`): BQ25798 com ICHG, IINDPM por entrada e watchdog do chip; bateria na linha de estado; no app, indicador no painel, avisos e desligamento controlado do Raspberry no quiosque (`--desligar-bateria`). Testado no PC com o chip simulado. A placa 01 foi arquivada em 2026-12-11: na rev C a bateria é de um UPS comprado, ainda por escolher
- [x] Autodiagnóstico: calibração (validade, ganho), relógio, aquisição e ligação (fase ausente, sequência, TC invertido ou em outra fase, neutro, PE–N)
- [x] Faixa das correntes (ganho do PGA) na calibração, trocada sem parar a leitura; troca automática descartada (ver a especificação)
- [ ] Rev B da placa 02. Esquema proposto ([LEIAME da placa 02](../hardware/PRISMA%20ANALYZER/02_medição/LEIAME.md)): ADS131M08 com referência e temperatura contínuas, isolação reforçada, sensores TC e Rogowski identificados por EEPROM. PCB gerada (DRC limpo) e firmware pronto (0.10–0.13). Revisão das PCBs feita em 2026-12-09 ([REVISAO_PCB.md](../hardware/PRISMA%20ANALYZER/REVISAO_PCB.md)): a placa 02 foi corrigida e gerada de novo no mesmo dia (3 mm entre fase e neutro, barreira de 7,2 mm); a placa 01 também, com o cobre de potência desenhado antes do Freerouting (`cobre_fixo_01.py`). Falta o protótipo e a bancada
- [ ] Rev C (2026-12-10): uma placa própria só, a de medição, com o ESP32-S3-WROOM-1 soldado, encaixada no Raspberry Pi 5 como HAT; tela Touch Display 2 de 7"; UPS comprado no lugar da placa 01, que foi [arquivada](../arquivo/analyzer_placa_01/README.md). Esquema e PCB gerados (ERC e DRC limpos, [LEIAME da placa 02](../hardware/PRISMA%20ANALYZER/02_medição/LEIAME.md)) e estudo de encaixe da caixa ([conceito_hat_7](../hardware/PRISMA%20ANALYZER/caixa/conceito_hat_7.md)). Firmware 0.17 com o ambiente `analyzer_revc`: UART com o Pi a 921600 baud, falha do isoPower no IO21 e gravação pelo Pi (`scripts/gravar_analyzer_pi.sh`). Falta: barra fêmea e UPS, revisão manual da PCB, EEPROM do HAT+, a caixa nova e a bancada
- [x] Publicação MQTT/TLS (firmware 0.14): só publica, tópicos por série, QoS e retenção por mensagem, presença por LWT; roteamento testado no PC, cliente compila. Falta testar com broker real
- [ ] Áudio ([placa 04](../hardware/PRISMA%20ANALYZER/04_audio/LEIAME.md)): alto-falante (MAX98357A) e microfone (ICS-43434) no I2S do Raspberry Pi 5. Esquema e PCB gerados (DRC limpo). Em 2026-12-08 a placa e o alto-falante saíram da frente da caixa, que ficou lisa e depois baixou de 210 para 173 mm, com a tela centralizada. Falta decidir onde o áudio volta a ficar, conferir o overlay no Pi 5, escolher o alto-falante e testar a gravação. A voz volta ao painel depois disso
- [ ] Rotas de calibração comparadas ([calibracao.md](analyzer/calibracao.md)); falta escolher o padrão
- [ ] Gravação no ESP32-S3 e medição dos tempos de aquisição e processamento
- [ ] Calibração contra padrão rastreável e ensaios da IEC 62586-2

## Evidências e documentação

- [Especificação metrológica do ANALYZER](analyzer/especificacao-metrologica.md) e [protocolo](analyzer/protocolo.md).
- [Firmware do ANALYZER](../firmware/analyzer_esp32s3/README.md): compila; núcleo e cadeia testados no PC; sem validação física.
- [DEMOEM arquivada](../arquivo/demoem/README.md): gateway, ligações, bancada, toolchain, firmware ColdFire e bootloader.
- [Instrumentação](instrumentacao.md): métodos, semântica das potências, calibração, histórico e relatórios.
- [Plugins](plugins.md): perfis, protocolos incluídos e API de adaptadores instaláveis.

Para encerrar todas as fases, preencher e executar os critérios físicos. Não marcar os itens pendentes como concluídos somente por existir uma interface, um template ou um simulador.
