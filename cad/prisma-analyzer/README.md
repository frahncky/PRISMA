# PRISMA ANALYZER — Especificação de arquitetura de hardware

> [!WARNING]
> **Proposta substituída (2026-12-07).** Esta arquitetura (STM32H753 + ADE9430) não é a que está em desenvolvimento. O PRISMA ANALYZER usa ESP32-S3 com 2× ADS131M04: ver o [firmware](../../firmware/analyzer_esp32s3/README.md), as [placas](../../hardware/PRISMA%20ANALYZER/) e a [especificação metrológica](../../docs/analyzer/especificacao-metrologica.md). Este documento fica só como registro.

**Estado:** arquitetura de referência para revisão de engenharia; não liberada para fabricação.  
**Plataforma:** ADE9430 + STM32H753IIT6 + SDRAM externa + eMMC.  
**NILM:** inferência local e processamento complementar no servidor.

![Diagrama de blocos do PRISMA ANALYZER](architecture.svg)

## 1. Objetivo

Desenvolver um instrumento touchscreen que integre medição de tensão, corrente, frequência, potência, fator de potência, energia e demanda; análise de formas de onda, fasores, harmônicas e qualidade de energia; histórico local; NILM local e remoto; conectividade e OTA de firmware/modelos.

Esta revisão define arquitetura, placas e interfaces. Não define valores de entrada, burden de TC, fusíveis, distâncias de isolamento, classe metrológica final ou pinagem congelada. Esses dados dependem de tensão máxima, categoria de medição, sensores, corrente nominal e classe pretendida. Não fabricar nem ligar à rede com base apenas neste documento.

## 2. Decisões técnicas de referência

| Bloco | Seleção | Estado |
|---|---|---|
| CI metrológico | ADE9430 | Selecionado para avaliação |
| MCU | STM32H753IIT6, LQFP176 | Selecionado para avaliação |
| RAM externa | SDRAM x16, 16 MB | Capacidade preliminar |
| Armazenamento | eMMC industrial, 16 GB inicial; footprint/variante para 32 GB | Fornecedor pendente |
| Tela | TFT RGB 16-bit, touch capacitivo, 5" / 800×480 inicial | Painel exato pendente |
| Comunicação | Ethernet 10/100 RMII, Wi-Fi e RS-485 isolado | Implementação por revisão |
| NILM | Modelo compacto local; análise/treinamento complementar no servidor | Estratégia definida |
| Alimentação | AC/DC isolado ou variante DC, com conversores secundários | Faixa e potência pendentes |

### 2.1 ADE9430

O ADE9430 oferece sete ADCs sigma-delta de 24 bits e medição polifásica. A configuração de referência utiliza três canais de tensão (VA/VB/VC) e quatro canais de corrente (IA/IB/IC/IN), permitindo medir as três fases e, opcionalmente, a corrente do neutro.

- Interface SPI com o STM32, mais IRQ/evento e reset.
- Cristal de referência de 24,576 MHz conforme circuito recomendado pelo fabricante.
- Desacoplamento, referência e alimentação conforme datasheet.
- Captura de formas de onda e indicadores de qualidade tratados pelo CI e pelo firmware.
- Avaliar/licenciar a biblioteca opcional ADSW-PQ-CLS se o objetivo incluir implementação IEC 61000-4-30 Classe S.

O ADE9430 não torna o produto automaticamente classe 0,2, Classe S ou certificado. O resultado depende dos transdutores, redes de entrada, layout, calibração, firmware, ensaios e avaliação do instrumento completo.

### 2.2 STM32H753IIT6

Selecionado em encapsulamento LQFP176 para oferecer margem de pinos para LTDC, FMC/SDRAM, SDMMC/eMMC, Ethernet, SPI, USB, UART e depuração. Recursos relevantes: Cortex-M7 até 480 MHz, FPU/DSP, 2 MB Flash, até 1 MB RAM, FMC, SDMMC, Ethernet MAC e aceleração criptográfica.

A pinagem não está congelada. Antes do esquemático detalhado, criar projeto STM32CubeMX e verificar conflitos de alternate function, disponibilidade no encapsulamento, clocks, DMA e prioridades de interrupção. Exportar a tabela de pinos validada para a documentação do KiCad.

## 3. Diagrama funcional e aquisição

1. Bornes de tensão e TCs/sensores entram na placa metrológica.
2. Proteção, atenuação, burden/condicionamento e filtros são dimensionados para cada entrada.
3. Sinais diferenciais compatíveis com o ADE9430 alimentam VA/VB/VC e IA/IB/IC/IN.
4. O ADE9430 calcula grandezas e disponibiliza registros, eventos e amostras pelo SPI.
5. SPI, IRQ, RESET e sinais de controle cruzam a barreira galvânica por isoladores digitais.
6. O STM32 valida sequência/tempo, processa janelas e publica grandezas para armazenamento, NILM, tela e rede.

A configuração inicial de referência é trifásica 3F+N, com três canais de tensão e três canais de corrente, deixando o quarto canal de corrente disponível para neutro. Modos 3F3F, monofásico ou outras ligações exigem configuração e validação específicas.

## 4. Domínios elétricos e isolamento

**Não misturar a referência de medição com o terra lógico.**

Para a variante com divisores resistivos ligados diretamente às fases, considerar a placa de metrologia como domínio potencialmente perigoso (MEAS_HV). ADE9430, entradas, proteção e condicionamento ficam nessa região. A placa digital (SELV) contém STM32, eMMC, display, Ethernet, Wi-Fi, USB e conectores acessíveis.

A fronteira MEAS_HV ↔ SELV deve conter:
- isolador digital com quantidade de canais e tensão de isolamento adequadas;
- conversor DC/DC isolado dedicado ao domínio metrológico;
- distâncias de escoamento e separação calculadas pela tensão de trabalho, categoria de sobretensão, grau de poluição, altitude e material;
- fenda/barreira no PCB quando exigida pelo cálculo;
- proibição de planos, cobre, parafusos, blindagens ou conectores atravessando a barreira sem avaliação.

Alternativa: transdutores de tensão isolados com saída de baixa tensão. Essa solução pode alterar erro de relação e fase e precisa ser avaliada contra a classe pretendida.

Ethernet, USB, touchscreen e interfaces acessíveis permanecem no domínio SELV. Não conectar o GND da placa metrológica diretamente ao GND do STM32.

### 4.1 Entradas de tensão

- VA, VB, VC e referência N conforme a ligação de rede escolhida.
- Cada canal terá proteção coordenada, limitação de corrente e rede de atenuação diferencial.
- Usar resistores de precisão, baixo coeficiente térmico e tensão de trabalho adequada.
- Dimensionar filtro anti-alias/EMI pela taxa de amostragem e resposta exigida.
- Pontos de teste apenas em regiões seguras e protegidas.
- Valores e topologia não serão congelados antes de definir V(L-N) máxima, V(L-L) máxima, frequência, categoria e sensor.

### 4.2 Entradas de corrente

- IA, IB e IC como canais de fase; IN como canal opcional para corrente de neutro.
- Interface inicial por TCs externos, com variantes para secundário 1 A, 5 A ou saída em mV somente após escolha do sensor.
- Prever bornes de curto-circuito/manutenção para TC quando aplicável: nunca deixar secundário de TC aberto sob carga.
- Burden, proteção, filtros e ganho dimensionados para o modelo de TC, corrente máxima e faixa dinâmica.
- O ADE9430 também permite avaliar sensores Rogowski; a rede e o cabeamento devem seguir a configuração indicada pelo fabricante.

Não misturar variantes 1 A, 5 A, mV e Rogowski no mesmo circuito sem seleção de componentes, identificação de hardware e calibração apropriadas.

## 5. Partição física das placas

### A — PRISMA-ANA-METROLOGY (domínio MEAS_HV)

Bornes de tensão e corrente; proteção; redes de atenuação de tensão; entradas e burden/condicionamento de corrente; ADE9430 e cristal de 24,576 MHz; desacoplamento/referência analógica; isolador digital SPI/IRQ/RESET; DC/DC isolado; identificação clara da barreira MEAS_HV/SELV.

Esta placa não deve expor USB, Ethernet, display ou conectores acessíveis ligados ao domínio de medição.

### B — PRISMA-ANA-CORE (domínio SELV)

STM32H753IIT6 LQFP176; HSE/LSE; SDRAM x16 de 16 MB pelo FMC; eMMC industrial pelo SDMMC; QSPI NOR opcional para recovery/modelos se necessário; Ethernet PHY RMII e interface para magnetics/RJ45; interface para módulo Wi-Fi; RS-485 isolado; USB-C de serviço; SWD; RTC/backup; watchdog; supervisão de alimentação; conectores para HMI e metrologia.

### C — PRISMA-ANA-HMI (painel frontal)

Ponto de partida: TFT de 5" 800×480, RGB565 e touch capacitivo I²C. O painel exato será escolhido após validar pinagem LTDC, corrente da retroiluminação, disponibilidade e dimensões mecânicas.

Conexões: RGB[15:0], PCLK, HSYNC, VSYNC, DE, I²C touch, INT/RESET touch, PWM/EN backlight, alimentação e GND SELV. Se o display escolhido usar interface diferente, revisar esta partição antes de congelar o CORE.

### D — PRISMA-ANA-POWER

Começar com módulo AC/DC isolado de fabricante reconhecido, dimensionado após fechar consumo do display, MCU, eMMC, rádio e periféricos. Gerar barramentos secundários (por exemplo 12 V, 5 V e 3,3 V) com conversores adequados.

- Entrada AC com proteção, fusível, filtro e distâncias calculadas.
- Variante DC pode ser prevista por circuito/versão separado.
- DC/DC isolado independente para MEAS_HV.
- Sinal POWER_FAIL ao STM32 e reserva de energia para concluir gravações críticas.
- Não desenhar fonte ligada à rede sem especificação de tensão, potência, categoria e revisão de segurança.

## 6. Memória e armazenamento

| Memória | Uso | Diretriz |
|---|---|---|
| Flash interna STM32 | Bootloader, aplicação e parâmetros protegidos | Mapa e proteção documentados |
| SRAM interna | ISR, filas SPI e buffers críticos | Tempo real não depende da eMMC |
| SDRAM 16 MB | Framebuffers, janelas de amostras e workspace NILM | FMC, x16 |
| eMMC 16/32 GB | Histórico, eventos, logs, modelos e pacotes OTA | Industrial, endurance informada |
| QSPI NOR opcional | Recovery/modelo alternativo/cache | Incluir somente se necessário |

### 6.1 Política de gravação

Não gravar continuamente todas as amostras brutas dos ADCs na eMMC. Sete canais a 8 kSPS e 24 bits representam aproximadamente 14,5 GB/dia antes de metadados e filesystem; isso é inadequado como registro bruto permanente em eMMC de 16 GB.

Política recomendada:
- grandezas agregadas em intervalos configuráveis (por exemplo 1 s, 10 s e 1 min);
- eventos e assinaturas NILM com timestamp, características e confiança;
- formas de onda brutas em buffer circular de RAM/SDRAM;
- persistência de janelas antes/depois de eventos, dips/swells e transições de carga;
- retenção circular configurável para eventos e dados detalhados;
- sincronização com servidor e fila local offline.

Dimensionar retenção com taxa real de bytes/s, quantidade de eventos e reserva livre. Exemplo de planejamento: um registro agregado de 256 bytes/s representa cerca de 22 MB/dia antes de overhead; valor ilustrativo, não garantia de retenção.

### 6.2 Integridade dos dados

- eMMC com wear leveling interno e faixa de temperatura industrial.
- Escritas em lotes, não uma transação por amostra.
- Arquivos rotativos/append-only com timestamp, sequência e CRC.
- Metadados, coeficientes de calibração e identificação do instrumento em armazenamento redundante e protegido.
- Detecção de queda de alimentação e fechamento controlado.
- Não depender de uma última transação no desligamento para preservar todo o histórico.

## 7. Arquitetura NILM — edge + servidor

### No instrumento (STM32H753)

- Captura de estatísticas e eventos do ADE9430.
- Pré-processamento, alinhamento temporal e extração de características.
- Detecção de mudanças de estado/carga.
- Inferência de modelos compactos e quantizados, com orçamento de RAM/CPU medido.
- Estimativa por carga, confiança e estado desconhecido.
- Fila e histórico local mesmo sem internet.

O STM32H753 não será usado para treinar redes profundas. A inferência local começa com modelos enxutos (regras/eventos, classificadores leves ou rede quantizada pequena) e avança somente após medir latência, RAM e acurácia em dados reais.

### No servidor

- Receber agregados, eventos, características e, quando autorizado/configurado, janelas de forma de onda.
- Executar modelos mais pesados, combinar contexto de longo prazo e treinar/avaliar modelos.
- Enviar modelos versionados, assinados e compatíveis com a revisão de hardware/firmware.
- Comparar estimativas locais e análises do servidor, registrando a versão do modelo.

A comunicação não deve depender de conexão permanente. Não enviar formas de onda continuamente por padrão; priorizar features e eventos, preservando privacidade, largura de banda e armazenamento.

## 8. Interfaces entre placas

| Ligação | Sinais de referência | Observações |
|---|---|---|
| METROLOGY → CORE (isolada) | MTR_SCK, MTR_MOSI, MTR_MISO, MTR_CS_N, MTR_IRQ, MTR_RESET_N | SPI/controle atravessam isolador; alimentação metrológica isolada |
| CORE → HMI | RGB565[15:0], PCLK, HSYNC, VSYNC, DE | LTDC; revisar pin mux |
| CORE ↔ TOUCH | I²C_SCL, I²C_SDA, TOUCH_INT, TOUCH_RESET | Domínio SELV |
| CORE ↔ eMMC | SDMMC_CK, CMD, D0…D3 | Barramento de 4 bits inicial; avaliar 8 bits depois |
| CORE ↔ SDRAM | FMC_Ax, D[15:0], sinais de controle | Roteamento conforme datasheet |
| CORE ↔ Ethernet | RMII, MDC, MDIO, RESET, REF_CLK | Magnetics entre PHY e cabo |
| CORE ↔ Wi-Fi | UART ou SPI + RESET/BOOT/IRQ | Módulo RF pré-certificado |
| CORE ↔ RS-485 | UART, DE/RE, isolação e DC/DC próprio | Modbus RTU opcional |
| Serviço | USB-C, SWD, UART console | Somente SELV |

**eMMC:** iniciar com SDMMC de 4 bits para reduzir conflitos e complexidade. A opção 8-bit será avaliada se pin mux do H753 e eMMC selecionada permitirem sem sacrificar LTDC/FMC/Ethernet. Validar modo, VCC/VCCQ e timing com a peça concreta e a nota AN5200.

## 9. Alimentação e supervisão

Criar árvore de alimentação separada e documentada:
- AC/DC isolado ou entrada DC, ainda a definir;
- barramento secundário principal;
- 5 V para periféricos/display conforme painel;
- 3,3 V digital para MCU e lógica;
- tensões de memória conforme SDRAM/eMMC;
- alimentação analógica do ADE9430 no domínio de medição;
- DC/DC isolado dedicado a MEAS_HV;
- backlight por driver dimensionado para o painel.

Usar supervisor de reset/brownout, watchdog independente, medição de barramento e POWER_FAIL. Dimensionar hold-up para concluir o bloco de escrita e atualizar metadados críticos.

## 10. Segurança, OTA e calibração

### Firmware OTA
1. Receber pacote por HTTPS ou MQTT/TLS.
2. Verificar assinatura digital, hash, modelo do equipamento e versão.
3. Gravar pacote no staging da eMMC.
4. Verificar integridade antes da instalação.
5. Instalar por bootloader seguro e manter recuperação após falha de energia.
6. Confirmar inicialização saudável antes de marcar a versão como válida.

Avaliar SBSFU/secure boot da ST, proteção de leitura, chaves por equipamento e hardware crypto do H753. O rollback precisa de mapa de Flash e cálculo de tamanho; não assumir A/B interno sem dimensionamento.

### OTA de modelos NILM
Modelos são artefatos separados do firmware, com assinatura, checksum, versão, requisitos de RAM/CPU, compatibilidade e rollback. Um pacote de modelo nunca pode alterar coeficientes metrológicos.

### Calibração
Coeficientes por canal (ganho, offset e correção de fase, conforme procedimento), identificação do instrumento, versão da placa, sensores, padrão de referência, data e operador. Valores de calibração protegidos de atualizações comuns. Calibração trifásica rastreável em diferentes pontos de carga e fator de potência.

## 11. Hierarquia KiCad proposta

Projeto em cad/prisma-analyzer/PRISMA_ANALYZER:

- PRISMA_ANALYZER.kicad_pro e PRISMA_ANALYZER.kicad_sch (top-level)
- sheets/01_power_entry.kicad_sch
- sheets/02_metrology_voltage_inputs.kicad_sch
- sheets/03_metrology_current_inputs.kicad_sch
- sheets/04_ade9430_clock_reference.kicad_sch
- sheets/05_isolation_boundary.kicad_sch
- sheets/06_stm32h753_core.kicad_sch
- sheets/07_fmc_sdram.kicad_sch
- sheets/08_sdmmc_emmc.kicad_sch
- sheets/09_ltdc_display_touch.kicad_sch
- sheets/10_ethernet_wifi.kicad_sch
- sheets/11_rs485_usb_debug.kicad_sch
- sheets/12_rtc_supervision.kicad_sch
- pcb/metrology/, pcb/core/, pcb/hmi/, pcb/power/
- bom/, 3d/ e test/

A hierarquia lógica representa blocos funcionais; a separação em quatro PCBs representa a partição física. Se a primeira revisão integrar HMI ou fonte no CORE, atualizar a hierarquia e manter a zona de isolamento claramente desenhada.

### Regras de projeto KiCad

- Criar classes de rede: MEAS_HV, SELV_3V3, SELV_5V, PWR_12V, MTR_ISO, USB, ETH_RMII, SDMMC, FMC e LTDC.
- Não criar plano de cobre atravessando a barreira MEAS_HV/SELV.
- Criar keepout e restrições de distância na barreira; confirmar por cálculo normativo, não por valor genérico.
- ADE9430 e passivos analógicos próximos; separar cristal, referência, entradas e retornos.
- Desacoplamento por pino e bulk conforme datasheets.
- SDMMC/eMMC, FMC/SDRAM, LTDC e RMII com roteamento curto, plano de referência contínuo e restrições de comprimento/impedância dos respectivos fabricantes.
- Pontos de teste em baixa tensão; pontos na zona perigosa apenas se indispensáveis e protegidos.
- Marcar conectores por função, fase, polaridade, sentido e tipo de sensor.
- BOM com MPN, fabricante, tolerância, coeficiente térmico, tensão/corrente nominal e alternativa aprovada.
- Liberar fabricação somente após ERC, DRC, revisão independente, análise térmica e revisão de segurança.

## 12. Ordem de desenvolvimento

1. Fechar requisitos de entrada: 3F+N, tensão L-N/L-L mínima e máxima, frequência, CAT, TC, temperatura, classe de medição e classe de qualidade.
2. Validar pin mux no STM32CubeMX: H753IIT6, LTDC RGB565, FMC SDRAM, SDMMC eMMC, RMII, SPI metrologia, USB, UART e SWD.
3. Prototipar CORE: H753 + eMMC + SDRAM + TFT + Ethernet; medir throughput e margem de memória.
4. Desenvolver METROLOGY: ADE9430 com sinais seguros simulados, validar SPI, ruído, sincronismo e cálculos.
5. Desenvolver front-end de tensão/corrente após definir sensores e faixas; revisar isolamento e segurança.
6. Integrar placas: validar aquisição sem perdas durante tela, gravação, NILM e comunicação simultâneos.
7. Implementar logger: medir bytes/dia, retenção, perda de energia, recuperação e endurance.
8. Treinar/validar NILM: dataset rotulado, precision/recall/F1 e erro de energia por carga; depois escolher modelo local e servidor.
9. Testar OTA e segurança: pacote inválido, interrupção, downgrade, chaves, recuperação e modelo.
10. Fazer pré-conformidade e calibração: segurança, EMC, imunidade, metrologia, temperatura e qualidade de energia.

## 13. Decisões pendentes antes do esquemático de entrada

| Parâmetro | Referência inicial | Confirmação |
|---|---|---|
| Sistema | Trifásico 3F+N | Obrigatória |
| Tensão nominal/máxima | Não congelada | Obrigatória |
| Corrente | TC externo | 1 A, 5 A, mV ou Rogowski |
| Canal de neutro | Previsto | Sim |
| Classe de energia | Não declarada | Definir |
| Qualidade de energia | Alvo Classe S a avaliar | Definir |
| Display | 5" 800×480 | Painel exato |
| eMMC | 16 GB, opção 32 GB | MPN e endurance |
| Retenção | Por taxa de dados/eventos | Definir |
| Temperatura/categoria | Industrial, sem especificação final | Definir |

## 14. Referências técnicas

- [Analog Devices — ADE9430, datasheet e documentação](https://www.analog.com/en/products/ade9430.html)
- [Analog Devices — driver ADE9430](https://developer.analog.com/docs/no-os/drivers/meter/ade9430.html)
- [ST — STM32H753II, produto e recursos](https://www.st.com/en/microcontrollers-microprocessors/stm32h753ii.html)
- [ST — STM32H753, datasheet](https://www.st.com/resource/en/datasheet/stm32h753zi.pdf)
- [ST — AN5200, SDMMC/eMMC no STM32H7](https://www.st.com/resource/en/application_note/an5200-getting-started-with-stm32h7-mcu-sdmmc-host-controller-stmicroelectronics.pdf)
- [ST — X-CUBE-SBSFU, secure boot e atualização](https://www.st.com/en/embedded-software/x-cube-sbsfu.html)
- [Online non-intrusive load monitoring: a review (2025)](https://doi.org/10.1016/j.nexus.2024.100348)

---
**Status de liberação:** arquitetura de referência para iniciar o projeto KiCad. Nenhuma placa, entrada de rede, classe metrológica ou recurso de NILM é declarado validado até concluir projeto, protótipo e ensaios.
