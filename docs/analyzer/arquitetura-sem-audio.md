# Arquitetura do PRISMA ANALYZER sem áudio

**Atualização posterior nesta data:** veja a [decisão para pequena produção](decisao-baixo-custo.md).
Com a tela 800 × 480 autorizada, o alvo passa a dois S3, separando medição
de HMI/rede. O caminho S3 + P4 deste texto fica como estudo anterior e opção
de maior desempenho, sem alteração das PCBs nesta análise.

**Comparação atualizada para 3V+4I:** veja a
[decisão comparativa](comparacao-3v-4i.md), incluindo a diferença entre os
fluxos harmônicos de ADE9000 e ADE9430 e a revisão dos domínios de isolamento.

Análise de engenharia em 2026-12-11. Resultado: recomendar, para o próximo
protótipo de custo reduzido, manter a aquisição com dois ADS131M08 e ESP32-S3
e substituir o CM5 por um ESP32-P4 para interface e armazenamento. Essa é
uma recomendação condicionada à bancada, não uma arquitetura já validada.

Nenhuma PCB ou rota manual foi alterada nesta análise. Os esquemas anteriores
ainda contêm áudio; sua retirada deverá ocorrer na implementação seguinte.

**Revisão após decisão do usuário em 2026-12-11:** foram escolhidas três
tensões e quatro correntes. PE–N saiu do escopo de medição. Os AFEs de sete
canais passam a atender à quantidade de entradas; a preferência pela aquisição
atual abaixo se refere a reaproveitamento e autoverificação, não à necessidade
de oito canais. A seleção final do AFE permanece aberta.

## 1. O que a arquitetura deve preservar

Base: especificação metrológica local, firmware e decisões do usuário. Alguns
textos antigos citam ADS131M04; a placa atual usa dois ADS131M08.

- Aparelho independente, com touchscreen, sem microfone, alto-falante ou voz.
- Três tensões (L1–N, L2–N, L3–N) e quatro correntes (incluindo neutro).
- Harmônicas até a 50ª, fasores, RMS, potência, energia, desequilíbrio e eventos.
- Aquisição simultânea, continuidade das janelas, detecção de perdas e calibração.
- Identificação de sensores, referências de autoverificação e temperatura.
- Histórico local e exportação; o formato e a retenção precisam ser dimensionados.
- Meta de método IEC 61000-4-30 classe S e flicker ainda a desenvolver/validar.
- Meta de segurança CAT III 300 V com isolação reforçada e ensaios pendentes.
- Uma PCB própria. Módulos soldados e a eletrônica da tela não são eliminados
  apenas por chamar o conjunto de placa única.

O catálogo antigo também cita NILM local. Não há aqui evidência de que uma
carga de inferência específica seja requisito implementado. Se for obrigatório
executar modelos grandes localmente, reabrir a decisão sobre Linux ou outro
processador após conhecer o modelo, memória e taxa de inferência.

## 2. Separar medição e interface

Uma CPU de interface mais cara não melhora automaticamente a precisão.
Também não basta preservar o modelo do ADC: alimentação, ruído, térmica,
sincronização, software e calibração precisam manter o desempenho.

Para este projeto, a economia de menor risco está inicialmente no computador
de interface. Trocar ao mesmo tempo ADC, processador, tela, alimentação e
algoritmos amplia demais o trabalho e dificulta descobrir a origem dos erros.

## 3. Comparação das alternativas

Os custos abaixo são relativos e qualitativos, não cotações. Consideram
componentes, memória, alimentação, montagem e desenvolvimento. Não há BOM
fechada nem medição de consumo para prometer valores ou percentuais de economia.

| Arquitetura | Canais/autotestes atuais | Aproveitamento do projeto | Principal vantagem | Principal limitação |
|---|---|---|---|---|
| 2× ADS131M08 + S3 + CM5 2 GB | Mantidos | Alto, inclusive Python | Menor esforço para o primeiro protótipo Linux | Custo e alimentação do módulo; áudio já não justifica recursos de voz |
| **2× ADS131M08 + S3 + P4** | **Mantidos** | **Alto na aquisição; interface nova** | Retira Linux sem refazer toda a metrologia | Portar painel e armazenamento para firmware embarcado |
| 2× ADS131M08 + P4 + rádio auxiliar | Mantidos | Menor: aquisição/DSP migram | Pode reduzir redundância de processamento | UI, gravação e medição passam a compartilhar CPU/memória; exige provar prazos |
| ATM90E36A + MCU/display | Atende 3V+4I; autotestes precisam ser revistos | Baixo na medição | Grandezas básicas calculadas no CI | Método harmônico e autoverificação precisam de outra solução |
| ADE9000/ADE9430 + MCU/display | Atende 3V+4I; autotestes precisam ser revistos | Baixo na medição | Metrologia dedicada e recursos de qualidade de energia | Refazer entradas/isolação e autoverificação; biblioteca e algoritmos externos |
| 2× ADS131M08 + STM32H7 + rádio | Mantidos | Médio no núcleo C++, menor nos drivers/UI | Boa alternativa de DSP e gráficos embarcados | Memória externa, software e PCB novos; cotar custo total |

Não recomendo o ESP32-S3 sozinho para assumir imediatamente a interface de
7 polegadas e toda a medição: a carga atual do DSP ainda nem foi cronometrada
na placa real. Ele pode ser adequado a uma versão mais simples de interface,
mas isso precisa de prova de desempenho e não deve ser vendido como equivalente.

## 4. Por que ATM90E36A não é a escolha principal para este Analyzer

O ATM90E36A integra sete canais, DSP de medição e leitura de amostras por DMA.
É um candidato coerente para um multimedidor de energia, não um componente
ruim. O problema é sua correspondência com os requisitos deste projeto.

O motor interno documentado calcula harmônicas de 2ª a 32ª com DFT de 4096
pontos, aproximadamente 0,5 s a 8 kSPS. Isso não corresponde automaticamente
às janelas contíguas de 10/12 ciclos e aos subgrupos até a 50ª exigidos aqui.
Há estratégias adicionais de leitura/DFT, mas precisam de engenharia externa
e validação; não são uma substituição pronta para o algoritmo atual.

Além disso, um único AFE reúne as entradas de tensão e corrente num domínio
analógico comum. Não se pode transferir a barreira atual entre ADC de tensão
e ADC de corrente para dentro de um CI. É necessário revisar os sensores,
conectores, identificação e o domínio elétrico de cada interface.

Precisão de energia anunciada para um CI não equivale à precisão de todas as
grandezas, à classe S do instrumento ou à categoria de segurança do produto.

## 5. Quando escolher ADE9000/ADE9430 ou STM32

O ADE9000 oferece buffer de formas de onda e reamostragem para 128 pontos por
ciclo, facilitando FFT externa de pelo menos 50 harmônicas. O ADE9430 tem sete
ADCs de 24 bits e, com a biblioteca opcional ADSW-PQ-CLS, um caminho específico
para implementar classe S, incluindo flicker. O componente sozinho não aprova
o instrumento. Acesso, condições de uso, integração e suporte da biblioteca
ao processador escolhido precisam ser confirmados antes de fechar a arquitetura.

Se classe S completa/flicker no menor prazo for prioridade maior que reaproveitar
a placa atual, vale uma prova separada com ADE9430 e MCU suportado pela biblioteca.
Os sete canais atendem ao novo escopo 3V+4I. A autoverificação e a separação
dos domínios elétricos ainda precisam de adaptação. A ausência do quarto
canal de tensão deixou de ser um motivo para descartar essa alternativa.

STM32H7 é uma alternativa válida quando o benchmark mostrar necessidade de
mais margem para DSP ou quando se preferir sua plataforma gráfica. A família
H7R7/S7 oferece LTDC, acelerador gráfico e interfaces de memória externa.
Isso não garante que a BOM seja menor que P4+S3: memória, rádio e montagem
precisam entrar na conta.

## 6. Arquitetura recomendada para prova

```mermaid
flowchart LR
    V["Tensões: L1–N, L2–N, L3–N"] --> HV["Divisores, proteção e filtros"]
    HV --> AV["ADS131M08 de tensão\ndomínio isolado"]
    AV --> ISO["Barreira reforçada\nSPI, clock e sincronismo"]
    C["Sensores IA, IB, IC, IN\nidentificação e filtros"] --> AI["ADS131M08 de corrente\ndomínio do sistema"]
    ISO --> S["ESP32-S3\naquisição e metrologia"]
    AI --> S
    S <--> P["ESP32-P4\ninterface e armazenamento"]
    S --> W["Wi-Fi / MQTT / NTP"]
    P --> T["Tela touch de 7 polegadas\ncom driver validado"]
    P --> SD["microSD / histórico"]
    R["RTC com retenção"] --> S
```

### ESP32-S3

Responsável pelos dois ADCs, sincronismo, integridade, calibração, identificação
dos sensores, grandezas e eventos. A interface gráfica não deve controlar o
ritmo de aquisição. A rede já possui implementação no firmware; mantê-la
assíncrona e subordinada à aquisição.

Não há prova ainda de que a carga completa atual caiba no S3 em todas as
condições. O README do firmware registra DFT de aproximadamente 150 raias ×
8 canais × 3200 amostras por janela e informa que `proc_max_us` precisa ser
medido. Esse é um ponto de decisão, não um detalhe resolvido.

Se falhar: otimizar e medir novamente; então avaliar migração do processamento
para P4/STM32 com caminho de amostras dimensionado. Não mover o problema para
outra CPU sem provar banda, filas e temporização.

### ESP32-P4

Responsável por LVGL, gráficos, interação touch, configurações e gravação.
O P4 oferece MIPI DSI e recursos gráficos; não tem rádio integrado. Nesta
proposta o S3 existente fornece os serviços de rede do instrumento. Isso não
significa que o P4 tenha uma placa de rede genérica automaticamente: definir
o protocolo de dados e comandos entre os dois firmwares.

Ponto inicial: PSRAM de 16–32 MB e flash dimensionada para duas imagens OTA,
recursos gráficos e recuperação. O tamanho final depende do firmware. Não
adicionar um terceiro ESP32 de rádio se o S3 existente atender à tarefa.

O painel atual PySide6 não executa no P4. Portar a interface do instrumento
para C/C++/LVGL, mantendo funções de medição, configurações, calibração,
eventos e consulta ao histórico. O aplicativo Python continua no PC para
análise completa e relatórios. Qualquer função que precise continuar
inteiramente no aparelho deve entrar na especificação da nova HMI.

### Tela e memória

Manter como meta a tela touch de 7 polegadas e a qualidade visual atual.
Validar resolução, brilho, ângulo de visão, toque e atualização dos gráficos.
Preferir um painel com BSP/driver mantido para o P4. A Touch Display 2 da
Raspberry não está automaticamente validada no P4 apenas por usar DSI.

A 1280 × 720, um framebuffer RGB565 ocupa 1.843.200 bytes; dois ocupam
3.686.400 bytes, sem contar recursos, buffers de gráficos e pilha do sistema.
A banda de memória e o refrescamento precisam ser medidos, não apenas a RAM.
DSI no P4 também requer alimentação dedicada de 2,5 V para o PHY.

### Comunicação e armazenamento

Começar preservando o protocolo e UART a 921600 baud para comandos, resumos
e formas de onda reduzidas para visualização. Usar CRC, sequência, timestamp,
controle de fluxo e contadores de perda. Configuração não pode bloquear ADCs.

Essa UART fornece no máximo 92.160 bytes/s em 8N1, antes do protocolo. Oito
canais brutos a 16 kSPS e 24 bits exigem 384.000 bytes/s, sem cabeçalhos.
Logo, não atende gravação bruta contínua de oito canais. Para essa função,
dimensionar outro transporte e comprová-lo na bancada; não prometer que basta
aumentar a taxa da UART. Eventos podem ser capturados em buffer e transferidos
depois, dentro da retenção e da taxa calculadas.

Usar microSD no P4 com buffers, sequência e recuperação de arquivo após queda
de energia. Considerar cartão de qualidade apropriada e medir piores pausas
de escrita. Manter relógio com retenção, por exemplo DS3231 já contemplado no
firmware histórico, mais sincronização por NTP quando houver rede.

### Alimentação e montagem

Uma PCB própria com os dois MCUs, os dois ADCs, conectores e alimentação.
Retirar microfone, amplificador, alto-falante e seus passivos. O módulo CM5 e
seu conector também saem no redesenho; fonte e consumo serão recalculados.

Manter 1S2P como decisão de bateria existente. A redução esperada de carga
permite reavaliar o estágio, mas o consumo de pico ainda não foi medido.
Não escolher carregador só pela corrente de carga: conferir descarga,
partida, curto, proteção do pack, temperatura e desligamento durante gravação.

Separar fisicamente DSI, clocks, SD e conversores da aquisição e das referências.
Preservar os domínios e barreiras elétricas; rever EMC e distâncias no redesenho.

## 7. Plano de decisão antes de redesenhar toda a placa

1. **Provar aquisição:** dois ADCs a 16 kSPS, algoritmo completo, Wi-Fi ativo,
   tempo máximo de processamento, filas, perdas e recuperação de falhas.
2. **Provar HMI P4:** painel real de 7 polegadas, osciloscópio, fasores e
   harmônicas; ajustar FPS de gráficos e interação conforme a experiência
   pretendida. Reproduzir dados gravados antes de integrar à aquisição.
3. **Provar integração:** protocolo, escrita de SD e eventos simultâneos;
   desconectar ou reiniciar a HMI sem interromper a medição. Medir consumo.
4. **Cotar a BOM entregue:** tela, memória, P4, alimentação e montagem, removendo
   CM5, rádio adicional desnecessário e áudio. Considerar desenvolvimento.
5. **Fechar a arquitetura:** somente então refazer PCB e portar funções restantes.
   O arquivo de roteamento manual do usuário continua sendo referência preservada.

Critérios mínimos: nenhuma perda silenciosa, orçamento temporal documentado,
erro dentro das metas após calibração, boa resposta touch, registros recuperáveis
e consumo compatível com a autonomia especificada. Certificação depende dos
ensaios correspondentes. Recursos ainda pendentes, como flicker, não passam a
estar prontos só por escolher outra CPU.

## 8. Recomendação final

**Para o PRISMA atual:** dois ADS131M08 + S3 de medição + P4 de interface.
Melhor compromisso esperado entre preservar a medição e retirar o custo do
computador Linux, com reescrita explícita da interface.

Com a decisão de 3V+4I, comparar essa proposta diretamente com ADE9430 + MCU
suportado e interface embarcada. Esta passa a ser uma candidata mais forte:
todos os canais externos cabem no AFE. O ATM90E36A também atende à quantidade
de entradas, mas continuam abertas as diferenças de método e de análise
harmônica para o objetivo de classe S até a 50ª.

**Para um multimedidor mais simples:** ATM90E36A + MCU/display, com escopo e
precisão próprios, sem anunciar equivalência automática ao Analyzer.

**Para priorizar classe S completa por solução dedicada:** avaliar ADE9430,
biblioteca e MCU suportado em uma prova independente; cotar o redesenho e os
canais adicionais antes de escolhê-lo.

## Referências

- Requisitos locais: `especificacao-metrologica.md`, firmware `analyzer_esp32s3`,
  placa 02 rev C e decisões posteriores do usuário. Há trechos históricos que
  precisam ser atualizados na próxima implementação.
- [ADS131M08 — Texas Instruments](https://www.ti.com/product/ADS131M08)
- [ESP32-P4 — Espressif](https://www.espressif.com/en/products/socs/esp32-p4)
- [P4: DSI e alimentação do PHY](https://docs.espressif.com/projects/esp-idf/en/v6.1.1/esp32p4/api-reference/peripherals/lcd/dsi_lcd.html)
- [ATM90E36A — Microchip](https://www.microchip.com/en-us/product/atm90e36a)
- [ATM90E36A: análise harmônica](https://www.microchip.com/content/dam/mchp/documents/OTH/ApplicationNotes/ApplicationNotes/Atmel-46104-SE-M90E36A-ApplicationNote.pdf)
- [ADE9000 — Analog Devices](https://www.analog.com/en/products/ade9000.html)
- [ADE9430 e biblioteca opcional — Analog Devices](https://www.analog.com/en/products/ade9430.html)
- [STM32H7R7/S7 — STMicroelectronics](https://www.st.com/content/st_com/en/products/microcontrollers-microprocessors/stm32-32-bit-arm-cortex-mcus/stm32-high-performance-mcus/stm32h7-series/stm32h7r7-7s7.html)
