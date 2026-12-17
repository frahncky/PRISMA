# PRISMA ANALYZER — arquitetura para pequena produção

Data da pesquisa: **2026-12-11**. Decisão de engenharia para a próxima
implementação; ainda sem homologação física. Esta análise substitui a
preferência por S3 + P4 dos estudos anteriores **para o cenário agora autorizado:
pequena produção e tela de 7 polegadas em 800 × 480, desde que legível**.

> **Atualização de 2026-12-12: a HMI do produto passa a ser a Elecrow
> CrowPanel Advance 7" ESP32-P4 (SKU DHE04107D).** Ela substitui a Waveshare
> SKU 27078 e não é só placa de teste. A medição não muda: S3 metrológico,
> dois ADS131M08 e UART até a HMI. Onde este documento disser "S3 de
> interface", "800 × 480" ou "SKU 27078", vale o seguinte:
>
> | Item | CrowPanel Advance 7" P4 |
> |---|---|
> | Processador | ESP32-P4NRW32, 16 MB de flash, 32 MB de PSRAM |
> | Versão exigida | **V2.0**, a única com P4 revisão 3.2 (ver 3.3); ESP-IDF 5.5.3+ ou 6.0+ |
> | Tela | 7", IPS, **1024 × 600**, MIPI DSI, 400 cd/m², touch capacitivo GT911 |
> | Rede | ESP32-C6-MINI-1-N4 (Wi-Fi 6, BT 5.3) ligado ao P4 só por SDIO. **Decisão de 2026-12-12: o C6 roda firmware nosso com Wi-Fi, MQTT/TLS e NTP; o P4 fica só com a interface** |
> | Ligação com a medição | Conector UART0_OUT (HY2.0-4P: GND, 3V3, TXD1, RXD1), 3,3 V; 5 V da tela pelo UART_5V_IN (XH2.54-4P) |
> | Outros recursos | microSD, RTC (V2.0), entrada de bateria PH2.0-2P, áudio |
> | Alimentação | 5 V / 2 A por USB-C ou XH2.54-4P; **o fabricante cita 8 a 10 W** |
> | Placa | 180 × 105 mm, furos M3 em volta |
> | Software | ESP-IDF ou Arduino; o fabricante diz que o PlatformIO não atende o P4 |
>
> Consequências:
>
> - **Autonomia:** 8 a 10 W é várias vezes o que se previa para a HMI. Medir o
>   consumo real (brilho, Wi-Fi ligado/desligado) e refazer a conta da 1S2P.
> - **Caixa:** refazer o encaixe para 180 × 105 mm; o estudo anterior era para
>   cerca de 193 × 111 mm.
> - **Firmware:** `firmware/hmi_esp32p4` passa a ser o alvo do produto. É
>   preciso trocar o BSP da placa de avaliação Espressif pelo da CrowPanel e
>   redesenhar as páginas para 1024 × 600.
> - **Rede no C6:** o P4 reinicia o C6 pelo GPIO32 (C6_EN), mas o BOOT (IO9) e a UART0 do
>   C6 só vão a pontos de teste (P36, P21, P25, P37, P31 = GND). A primeira gravação do C6
>   é feita por esses pontos, com um gabarito de pinos; as seguintes, por OTA. O protocolo
>   P4 ↔ C6 roda sobre SDIO (o C6 como escravo SDIO), no lugar do ESP-Hosted de fábrica
>   ([firmware de rede do C6](../../firmware/rede_esp32c6/README.md)).
> - **O C6 é o responsável por toda atualização e toda comunicação externa** (decisão de
>   2026-12-12). Ele recebe e confere as atualizações do próprio C6, do P4 e do S3, e todo
>   dado que entra e sai por Wi-Fi/MQTT. O caminho é C6 → SDIO → P4 → UART → S3, porque o
>   C6 não tem ligação com o S3 nem acesso ao BOOT/EN do P4. Regras:
>   - O C6 baixa um **pacote único** com as três imagens e um manifesto (versões e versões
>     compatíveis do protocolo), **assinado**. O MQTT avisa e reporta o estado; o arquivo
>     vem por HTTPS (MQTT não é bom para binários grandes).
>   - O C6 confere a assinatura antes de repassar. O P4 grava a própria imagem na partição
>     OTA livre enquanto recebe os blocos (os 4 MB do C6 não comportam a imagem do P4). A
>     imagem do S3 fica guardada no P4 e segue pela UART para a OTA do S3.
>   - Cada chip parte da imagem nova e, se não confirmar que está funcionando, volta para
>     a anterior. A ordem é S3, P4 e C6 por último, para não perder o canal de atualização.
>   - Não atualizar o S3 durante uma medição registrada sem aviso na tela; o S3 só troca
>     de imagem quando a aquisição está parada.
>   - O caminho de serviço continua: USB-C da placa principal para o S3 e pontos de teste
>     para o C6.
> - **Pinagem:** a wiki da Elecrow repete alguns pinos (IO34, IO39, IO40) em
>   mais de uma função. Conferir no esquema do fabricante antes de usar.
> - **Compra:** em 2026-12-12 a placa aparecia sem estoque em elecrow.com, sem
>   preço visível. No AliExpress custava R$ 387 + cerca de R$ 136 de impostos.
>   Exigir a V2.0 do vendedor.
>
> Fontes: [produto](https://www.elecrow.com/crowpanel-advanced-7inch-esp32-p4-hmi-ai-display-1024x600-ips-touch-screen-with-wifi-6-compatible-with-arduino-lvgl-micropython.html),
> [wiki](https://www.elecrow.com/wiki/CrowPanel_Advanced_7inch_ESP32-P4_HMI_AI_Display_1024x600_IPS_Touch_Screen_with_WiFi6_Compatible_with_ArduinoLVGL.html),
> [exemplos e arquivos 3D](https://github.com/Elecrow-RD/CrowPanel-Advanced-7inch-ESP32-P4-HMI-AI-Display-1024x600-IPS-Touch-Screen).

## 1. Escolha

**Dois ESP32-S3, dois ADS131M08, tela RGB capacitiva de 7 polegadas em
800 × 480, FreeRTOS/ESP-IDF e LVGL. Sem Linux no instrumento.**

- **S3 de medição:** aquisição, integridade, metrologia, calibração, identificação
  dos sensores, relógio e supervisão da alimentação. Rádio desabilitado na
  configuração de produção proposta.
- **S3 de interface:** painel, touch, microSD, consulta/exportação de registros,
  Wi-Fi, MQTT, NTP e comunicação com o aplicativo de PC.
- **ADCs:** manter inicialmente dois ADS131M08, com tensões e correntes nos
  domínios já separados. Sete entradas externas: VA/VB/VC e IA/IB/IC/IN.
- **Aplicativo de PC:** continua em Python/PySide6 para análise e relatórios.
  A interface local será C/C++/LVGL; não executará o aplicativo Python.
- **Bateria:** manter 1S2P. Recalcular alimentação para a carga reduzida.

A resolução menor permite considerar o S3 como processador **exclusivo da HMI**.
Não se está atribuindo tela, rede e toda a metrologia ao mesmo S3.

Para o primeiro lote, a referência de aquisição da HMI é a
**Waveshare ESP32-S3-Touch-LCD-7, SKU 27078, com touch**. O fabricante documenta
IPS, 800 × 480, touch capacitivo, 16 MB de flash, 8 MB de PSRAM, microSD e UART.
O preço público observado foi US$ 36,99 por unidade e US$ 34,95 na faixa de
100 unidades. São preços de catálogo, sem entrega/impostos no Brasil.
[Especificações](https://docs.waveshare.com/ESP32-S3-Touch-LCD-7),
[oferta do SKU 27078](https://www.waveshare.com/esp32-s3-touch-lcd-7.htm?sku=27078).

**Construção recomendada para pequena série:** uma PCB PRISMA própria de
medição/alimentação, com o S3 metrológico, mais o conjunto HMI comprado.
Existem, portanto, a PCB própria e a PCB da HMI, além da eletrônica do LCD.
Esta solução altera a distribuição física do estudo CM5 integrado; não deve
ser descrita como todos os componentes numa única PCB total.
Integrar também o segundo S3 na PCB própria é uma evolução da mesma arquitetura
lógica, condicionada a uma cotação de LCD + touch + alimentação + montagem que
supere o conjunto comprado. A compra da HMI não foi realizada.

## 2. Requisitos preservados e limites da decisão

| Item | Base adotada |
|---|---|
| Entradas | Três tensões e quatro correntes; sem canal PE–N |
| Análise | RMS, P/Q/S/FP, energia, demanda, fasores, desequilíbrio, harmônicas até h50 e eventos |
| Continuidade | Reiniciar HMI/rede não interrompe a aquisição; perdas de comunicação são identificadas |
| Autonomia de uso | Configuração, calibração, consulta de dados e exportação disponíveis no aparelho |
| Sensores | Identificação e coeficientes por sensor; TC e Rogowski conforme a cadeia existente |
| Tela | 7 polegadas, 800 × 480, capacitiva, com páginas próprias para essa resolução |
| Rede | Wi-Fi de 2,4 GHz, MQTT/TLS e integração com o PC |
| Qualidade de energia | Classe S e flicker continuam metas de desenvolvimento e ensaio |
| Segurança | Preservar o objetivo CAT III 300 V e a revisão de isolamento/sensores |
| Áudio e Linux | Fora do instrumento desta versão |

A escolha é válida para esse produto. Inferência grande local, navegador
completo, vídeo, tela de maior resolução ou registro bruto contínuo com todas
as entradas não foram acrescentados como requisitos.

Há uma atualização necessária na especificação local: a edição atual publicada
é **IEC 61000-4-30:2025, edição 4**, com corrigendum de julho de 2026. O resumo
oficial informa mudanças em eventos e variações rápidas de tensão. A pesquisa
consultou o resumo público, não o texto integral; os limites marcados
`[conferir]` no projeto continuam sem confirmação. Nem o firmware atual nem uma
biblioteca de fabricante devem ser declarados conformes à edição nova sem essa
revisão. [Catálogo oficial IEC](https://webstore.iec.ch/en/publication/71611).

## 3. Por que esta arquitetura tem o menor custo esperado para este cenário

O custo relevante é o do aparelho entregue:

`componentes + PCBs + montagem + tela/touch + fontes + sensores + calibração
+ perdas de fabricação + engenharia amortizada por unidade`.

Não existe ainda uma BOM cotada completa com entrega ao Brasil. Portanto, não
se afirma um preço final do PRISMA nem uma porcentagem de redução do produto.
A escolha resulta da comparação dos subsistemas e do desenvolvimento reaproveitado.

### 3.1 Comparação dos processadores

Valores em US$, por aparelho, usando faixas públicas compatíveis com 100
unidades. **Este quadro compara apenas processamento/memória/rede**, sem LCD,
ADCs, fontes, isolação, conectores, PCB ou montagem. As fontes e encapsulamentos
diferem; são referências de aquisição, não uma proposta consolidada.

| Caminho | Conteúdo contado | Subtotal de referência | Decisão |
|---|---|---:|---|
| **Dois S3 N16R8** | Dois módulos com flash/PSRAM/radio integrados | **7,26** | Base de menor custo; apenas o rádio da HMI é utilizado |
| S3 + P4 NRW32X | S3 + P4 + flash GD25Q128ESIG | 9,29 | Mais margem gráfica; acrescenta fontes e novo projeto da HMI |
| H750IB + C3 | H750 LQFP176 + C3 + flash + reserva de US$ 2–5 para RAM externa | 15,93–18,93 | Válido para RGB; não vence a base no custo pesquisado |
| H747 + C3 | H747 LQFP176 + C3 + reserva de US$ 2–5 para RAM externa | 19,85–22,85 | Bom tecnicamente, porém mais caro antes da PCB |
| H7S7 + C3 | H7S7 + C3 + flash + reserva de US$ 2–5 para RAM externa | 15,21–18,21 | Alternativa gráfica, sem vantagem econômica demonstrada |
| CM5 + S3 | CM5 2 GB/16 GB sem rádio + S3 | 96,13 | Reaproveita Python; retirado da base de baixo custo |

A reserva para RAM dos STM32 é **estimativa de engenharia sem MPN/cotação**;
os valores desses caminhos não são BOMs fechadas. O subtotal do H747 pode
crescer com flash de recursos gráficos. A tabela não prova que o S3 tenha o
mesmo desempenho dos demais.

Fontes dos preços e das condições:
[S3 N16R8](https://www.lcsc.com/product-detail/wifi%20modules_espressif%20systems_esp32-s3-wroom-1-n16r8_C2913202.html),
[P4 NRW32X](https://www.digikey.com/en/products/detail/espressif-systems/ESP32-P4NRW32X/30310797?s=N4IgTCBcDaIKIGUAKBmCBdAvkA),
[GD25Q128ESIG](https://www.lcsc.com/product-image/C2758105.html),
[H750IB](https://www.mouser.com/en/ProductDetail/STMicroelectronics/STM32H750IBT6?qs=xZ%2FP%2Ba9zWqY4C2qMwW2Jsw%3D%3D),
[C3 N4X](https://www.mouser.com/en/ProductDetail/Espressif-Systems/ESP32-C3-MINI-1-N4X?qs=sGAEpiMZZMu3sxpa5v1qrhsPVXYeIr6WaCDCqeWXxSE%3D),
[H747](https://www.digikey.com/en/products/detail/stmicroelectronics/STM32H747IIT6/10326796),
[H7S7](https://www.digikey.com/en/products/detail/stmicroelectronics/STM32H7S7L8H6/22519655),
[CM5, tabela de novembro/2026](https://pip-assets.raspberrypi.com/categories/944-raspberry-pi-compute-module-5/documents/RP-008181-DS-13-cm5-product-brief.pdf).

Para duas unidades de S3 no mesmo aparelho, a faixa de 100 peças foi usada
conservadoramente também para a compra de 200 módulos; não se aplicou preço de
mil unidades. Usou-se US$ 3,63, sem depender do desconto promocional de US$ 3,5574.
O preço da flash de US$ 0,9068 é da faixa 95+. Os cálculos estão no
registro de custos `hardware/PRISMA ANALYZER/estudo_custo/custos-arquiteturas-2026-12-11.json`, na tag `antes-reorganizacao`.

Para a construção com HMI comprada, o subtotal rastreável de **dois M08 + um
S3 metrológico + a HMI completa** é US$ 70,43 no protótipo ou US$ 57,50 usando
as faixas de cem aparelhos. O S3 da HMI já está contado dentro do conjunto,
portanto não é somado outra vez. Esses subtotais ainda excluem isolação,
referências, RTC, alimentação, bateria, conectores, sensores, PCB/montagem,
cabos, caixa, engenharia, calibração, frete e tributos. Não são o custo do
instrumento completo.

### 3.2 O STM32 serve, mas qual modelo e qual pacote importam

O H747 reúne dois núcleos, FPU de dupla precisão no M7, controlador de LCD e
MIPI-DSI. É uma alternativa tecnicamente consistente para concentrar DSP e
gráficos. Isso não o transforma na opção mais barata nem elimina a memória e
o rádio externos. [ST, H747/757](https://www.st.com/en/microcontrollers-microprocessors/stm32h747-757.html).

O H750 mais barato encontrado foi o **VBT6, LQFP100**. Não foi usado como se
fosse uma implementação completa com SDRAM: a disponibilidade dos sinais de
memória depende do encapsulamento. A comparação acima usa o **IBT6, LQFP176**,
e inclui uma reserva de memória. O H750 tem somente 128 KB de flash interna,
portanto um painel dessa complexidade também exige planejar o firmware externo.
Ele não oferece o mesmo caminho DSI do H747.
[Datasheet H750, revisão de janeiro/2026](https://www.st.com/resource/en/datasheet/stm32h750vb.pdf).

O H7R7/S7 tem Cortex-M7 a 600 MHz, aceleração gráfica e interfaces de memória;
é interessante se houver uma necessidade gráfica comprovada. Seu bootflash
de 64 KB e a memória externa precisam entrar na conta. LTDC não significa que
qualquer modelo tenha DSI.
[ST, H7R7/S7](https://www.st.com/en/microcontrollers-microprocessors/stm32h7r7-7s7.html).

**Não escolher STM32 por reputação genérica de precisão ou robustez:** a
precisão continua dependendo da cadeia analógica, sincronismo, algoritmos,
calibração, alimentação e layout. Seu benefício real aqui seria margem de DSP
e um ecossistema diferente, a justificar por ensaio e custo.

### 3.3 Por que P4 deixou de ser obrigatório

O P4 era a preferência para a interface de maior resolução. A autorização de
800 × 480 permite usar uma HMI S3 já comercializada e evitar um projeto novo
de fontes e LCD de alta velocidade no primeiro lote. O código LVGL existente
pode ser aproveitado, mas o BSP e o alvo precisam ser portados.

Se houver motivo medido para usar P4, especificar **ESP32-P4NRW32X, revisão
3.2**, em vez dos NRW16/NRW32 antigos. A PCN do fabricante documenta a
substituição, a mudança do pino 54 para VDD_HP e a necessidade de ESP-IDF
5.5.3+ ou 6.0+. Binários das revisões antigas e novas não são intercambiáveis.
Isso também torna insuficiente a instrução genérica atual da HMI de usar
ESP-IDF 5.4/5.5. [PCN oficial](https://documentation.espressif.com/en/pcn202600801.pdf).

Não comprar estoque antigo para economizar uma pequena diferença e transferir
o custo para manutenção. O P4 continua como alternativa de desempenho, sem
ser o alvo da pequena série definida neste documento.

### 3.4 Outras opções examinadas

- **Um S3 para tudo:** retiraria um MCU, mas faria LCD/rede/SD competir com uma
  metrologia que ainda não foi cronometrada. Não foi escolhido.
- **P4 + rádio pequeno, com toda a medição no P4:** pode reduzir o custo do
  acompanhante sem preservar a independência da aquisição em relação à HMI.
  Exige portar drivers e provar concorrência; não é o menor esforço deste projeto.
- **ESP32-S31:** o fabricante já informa produção, mas o datasheet consultado
  ainda é preliminar e não lista DSI. Não assumir que substitui o P4 nessa
  interface. Não surgiu uma vantagem de aquisição demonstrada sobre dois S3
  no escopo atual. [Datasheet S31](https://documentation.espressif.com/esp32-s31_datasheet_en.pdf),
  [estado de fornecimento](https://esp32-s31.espressif.com/en/faq).
- **NXP i.MX RT1170:** tem variantes com DSP e gráficos/DSI, mas encapsulamento,
  memória, rádio e portabilidade também entram no custo. As variantes da
  família não têm todas os mesmos recursos. Não demonstrou vantagem para esta
  pequena série. [NXP](https://www.nxp.com/products/i.MX-RT1170).
- **Linux menor, como Radxa/Luckfox:** não basta trocar o CM5. Há integração de
  tela, distribuição, armazenamento e aplicativo. O estudo anterior não contém
  um benchmark que aprove essas trocas. Com a HMI LVGL aceita, a base não
  precisa de Linux.

## 4. Escolha da aquisição

### Manter dois ADS131M08

A TI documenta oito entradas simultâneas por CI, PGA por canal e CRC. Dois
ADCs permitem preservar o domínio de tensão separado do domínio de corrente,
os canais auxiliares e grande parte do firmware. A amostragem de 16 kSPS é
uma configuração do projeto, não a taxa máxima anunciada do componente.
[TI, ADS131M08](https://www.ti.com/product/ADS131M08).

A comparação de custo precisa contar **oito conversores por CI**, não oito
entradas externas utilizadas no aparelho. Para sete entradas externas, a
alocação proposta fica:

| ADC | Canais 0–3 | Canal 4 | Canal 5 | Canais 6–7 |
|---|---|---|---|---|
| Tensão | VA, VB, VC e entrada em curto/reserva | Referência de diagnóstico | Temperatura | Curtos de diagnóstico |
| Corrente | IA, IB, IC, IN | Referência de diagnóstico | Temperatura | Curtos de diagnóstico |

O esquema e o protocolo antigos ainda têm VPE. Removê-lo exige versionar o
mapa de canais; não deslocar os índices de corrente silenciosamente.

No catálogo consultado, o ADS131M08IPBSR apareceu a US$ 9,46 na faixa de 100,
e o ADS131M06IPBSR a US$ 7,25. Trocar ambos economizaria US$ 4,42 nos ADCs,
mas retiraria os canais 6–7 e exigiria rever testes de offset/ruído e o driver.
**A base mantém M08**, pois a economia maior está em outros blocos.
[M08](https://www.mouser.com/en/c/semiconductors/integrated-circuits-ics/data-converter-ics/?series=ADS131M08),
[M06](https://www.mouser.com/en/c/?q=ADS131M06IPBS).

### Por que não trocar agora por um AFE único

| Candidato | Benefício | Motivo para não entrar na base |
|---|---|---|
| ADE9000 | Sete canais, integrador Rogowski e reamostragem para análise externa até pelo menos h50 | Redesenha domínio analógico, sensores/ID, calibração e autoverificação |
| ADE9430 | Caminho de classe S/flicker com biblioteca opcional para ARM Cortex | Confirmar licença/portabilidade, método até h50 e edição da norma; Rogowski requer integrador externo |
| ATM90E36A | Metrologia de energia integrada | Motor harmônico usual de 2ª–32ª em janela diferente; não equivale à cadeia h50 atual |

Os recursos são documentados por
[ADI, ADE9000](https://www.analog.com/en/products/ade9000.html),
[ADI, ADE9430](https://www.analog.com/en/products/ade9430.html) e
[Microchip, nota de aplicação](https://www.microchip.com/content/dam/mchp/documents/OTH/ApplicationNotes/ApplicationNotes/Atmel-46104-SE-M90E36A-ApplicationNote.pdf).

Em particular, o fluxo reamostrado de 1024 pontos/12 ciclos do ADE9430 não
sustenta uma inferência automática de h50: Nyquist corresponde a 42,67 ordens.
A página do fabricante descreve pelo menos 40 harmônicas nesse fluxo. Isso
não descarta todos os outros modos de aquisição; impede tratá-lo como troca
pronta. O ADE9000 usa outro recurso de reamostragem.

Um AFE único reúne tensão e corrente num domínio analógico comum. Se o neutro
for a referência desse domínio, conectores, blindagens e identificação dos
sensores também precisam de revisão. Uma barreira SPI não isola por si só
todas essas interfaces. Não se contou uma economia de isolamento ainda não
projetada.

O preço de lista ADI para mil unidades não foi comparado como se fosse preço
de cem. Um exemplo consultado do ADE9000 apresentou US$ 16,08649 na faixa
57+, aplicável a cem peças; não se utilizou a faixa 114+ para uma compra de
cem. A diferença contra dois M08 é pequena antes dos demais circuitos e da
engenharia. [Oferta consultada](https://www.digikey.com/en/products/detail/analog-devices-inc/ADE9000ACPZ/6708866?s=N4Ig7CBcoIYE5QIwA5EGYA0IYBcmZAAcBLKZANgAZqAWAJgF8Gg).

## 5. Onde reduzir a BOM de verdade

### 5.1 Autoverificação: preservar a função, rever o circuito

`hardware/analyzer/ferramentas/esquema_principal.py` contém **duas ADR4525BRZ e duas LT5400AIMS8E-1**.
As LT5400 dividem a referência de 2,5 V para aproximadamente 0,833 V, medida
em canais auxiliares; não são os divisores de rede elétrica nem a referência
interna principal dos ADCs.

O preço público pesquisado da LT5400 foi US$ 38,45 em uma peça e US$ 24,00 na
faixa de cem. Assim, somente as duas redes representam **US$ 48 por aparelho**
nessa faixa. Esse é um custo bruto removível se o circuito for substituído,
não uma economia líquida já demonstrada.
[Preço da LT5400](https://www.mouser.com/en/ProductDetail/Analog-Devices/LT5400AIMS8E-1PBF?qs=hVkxg5c3xu%252BmTpTCBKKpCw%3D%3D).

**Direção escolhida para o redesenho:** referência de diagnóstico abaixo do
fundo de escala do ADC, dispensando a rede divisora de precisão. O
**REF35102QDBVR, de 1,024 V**, é candidato concreto. A TI informa erro inicial
máximo de 0,05% e deriva máxima de 12 ppm/°C no SOT23. Em 22 °C de diferença,
esse coeficiente corresponde a 0,0264%; não é equivalente aos 2 ppm/°C da
ADR4525. Calibrar a referência, avaliar ruído/carga/filtro e definir limiar de
diagnóstico compatível. A referência não deve corrigir automaticamente ganho
metrológico sem validação.
[TI, REF35](https://www.ti.com/lit/ds/symlink/ref35.pdf).

O modelo de custos mantém o preço da substituição como desconhecido. Não se
excluíram as redes do esquema nem se afirmou equivalência da incerteza. O
produto preserva a autoverificação, com especificação revisada antes da troca.
O circuito atual também usa essa referência na excitação dos NTCs; rever a
conversão de temperatura, os valores de `r_cal`, os limites aceitos na
calibração e os limiares de autoteste ao trocar sua tensão. Não é uma peça
substituível diretamente sem alterações de circuito e firmware.

### 5.2 Conectores, sensores e proteção

Os quatro M8 Phoenix 1694376 do gerador merecem cotação. A oferta consultada
mostrou US$ 15,53 em uma peça: quatro seriam US$ 62,12 nesse preço unitário.
Não existe nessa evidência um preço de cem unidades, portanto esse número
não entra como custo de produção de cem aparelhos.
[Oferta Phoenix](https://www.mouser.com/en/ProductDetail/Phoenix-Contact/1694376?qs=qgZcrvoyHAfxMLNuFZkBxg%3D%3D).

Buscar equivalentes M8 com documentação, travamento, vedação e geometria
verificáveis pode produzir mais economia que trocar o MCU. Manter a
identificação eletrônica e os sensores de precisão; não substituí-los por
seleção manual ou sensores de menor classe só para baratear a lista.
Economia em isolamento, proteção de rede e calibração requer projeto e ensaio,
não apenas troca por peças mais baratas.

### 5.3 Tela completa versus preço de painel nu

A oferta do ER-TFT070A2-4 de US$ 15,61 em cem peças não foi tratada como HMI
capacitiva completa: touch é opcional, há fonte de backlight, conectores e
MCU a acrescentar, e a ficha mostra brilho típico de 200 cd/m² e ângulos de
60°. O conjunto Waveshare tem outra configuração e ficha óptica. Não se
promete a mesma experiência comparando só o menor número do anúncio.
[EastRising, configuração e preços](https://www.buydisplay.com/7-tft-lcd-touch-screen-display-module-800x480-for-mp4-gps-tablet-pc).

Para produção própria integrada, pedir preço do conjunto exato de LCD + touch
capacitivo + backlight + cabos. Enquanto isso, o SKU 27078 oferece uma
referência pública mais completa para a pequena série. O encaixe de seu
conjunto de aproximadamente 193 × 111 mm precisa de novo estudo mecânico.

## 6. Software e divisão de responsabilidades

```mermaid
flowchart LR
    V["VA / VB / VC"] --> AV["ADS131M08 de tensão\ndomínio da rede"]
    AV --> ISO["Barreira reforçada\nSPI / clock / sincronismo"]
    I["IA / IB / IC / IN\nsensores identificados"] --> AI["ADS131M08 de corrente\ndomínio do sistema"]
    ISO --> M["S3 de medição\nADCs + DSP + calibração"]
    AI --> M
    RTC["RTC com retenção"] --> M
    BAT["1S2P / alimentação\nmonitoramento"] --> M
    M <-->|"UART local com CRC\nresultados / comandos / eventos"| H["S3 de interface\nLVGL + histórico + rede"]
    H --> LCD["RGB 7 polegadas\n800 × 480 + touch"]
    H --> SD["microSD"]
    H <-->|"Wi-Fi / TCP / MQTT"| PC["PC / serviços de rede"]
```

| Tarefa | Responsável | Regra |
|---|---|---|
| Clock, SYNC, DRDY, CRC dos ADCs | S3 de medição | Independentes da HMI e da rede |
| RMS, potência, harmônicas, eventos e agregações | S3 de medição | O host recebe resultados físicos; não recalibra por conta própria |
| Coeficientes e identidade metrológica | S3 de medição | Flash com CRC/versão; gravação confirmada e rastreável |
| Hora metrológica | S3 de medição + RTC | A HMI encaminha NTP com estado de sincronismo; falta de rede não interrompe contagem |
| Sensor ID e alarmes de alimentação | S3 de medição | Não dependem do funcionamento do painel |
| Touch, gráficos, menus e calibração guiada | S3 da HMI | Envia comandos validados/confirmados, sem escrever diretamente os coeficientes |
| SD e exportação | S3 da HMI | Fila própria; latência de escrita não para aquisição |
| Wi-Fi/TLS/MQTT/TCP | S3 da HMI | Uma pilha de rede ativa no produto; não um terceiro rádio |
| Relatórios completos e análise extensa | Aplicativo de PC | Não exigem Python dentro do instrumento |

Usar C/C++ com ESP-IDF/FreeRTOS, `esp_lcd` e LVGL. Fixar versões após compilar o
alvo S3 e o BSP real. A biblioteca `pq_core` é C++ independente de Arduino,
mas aquisição, sensores e persistência atuais têm partes específicas da
plataforma. Não reescrever tudo de uma vez: primeiro provar a HMI e a
metrologia separadamente, depois portar rede e armazenamento.

O protótipo `firmware/hmi_esp32p4` fornece telemetria e telas LVGL iniciais;
não é uma imagem de S3 pronta. Criar um BSP/alvo S3, reutilizando o código
portável. O nome da pasta existente não comprova nem impede esse reaproveitamento.

## 7. Orçamentos que tornam a escolha verificável

### 7.1 Aquisição e DSP

Com 16 kSPS, há **62,5 µs** entre amostras. Dois quadros de dez palavras de
24 bits representam 60 bytes por instante, incluindo palavras que não são
canais externos. São 960 kB/s no total dos ADCs. Cada quadro de 30 bytes a
8 MHz ocupa 30 µs, antes do overhead. É necessário o tratamento em paralelo
ou um escalonamento/DMA com margem; não usar as contas antigas de quadros de
18 bytes da rev A.

O núcleo atual faz 150 raias por janela. Para sete canais e aproximadamente
3200 amostras, são **3,36 milhões de iterações canal/amostra/raia por janela**,
ou 16,8 milhões/s nas condições nominais. Isso não é uma medida de ciclos
nem de FLOPS. O código existente ainda processa oito canais, correspondendo
a 3,84 milhões dessas iterações por janela; a conta de sete canais é para
o redesenho, não uma otimização já implementada.
O código também recalcula fase com `double`/trigonometria em
blocos de 32 amostras e integra Rogowski em `double`; essas operações merecem
perfilamento no S3, cuja FPU é de precisão simples.

**Este é o principal risco técnico ainda aberto.** O rádio desabilitado no
S3 metrológico reduz interferência de carga de software, mas não prova prazo.
A fila de 0,5 s absorve picos; não resolve processamento médio mais lento que
a chegada das amostras.

Critérios propostos de aprovação:

- `acq_max_us < 0,8 / fs`, isto é, menos de 50 µs a 16 kSPS.
- Processamento máximo até 60% da duração real da janela durante o ensaio
  definido; fila estável e nenhum overflow. Usar a duração real, que varia
  com a frequência, não um limite fixo de 200 ms para todos os casos.
- Nenhuma perda silenciosa ou janela descartada sem marca.
- Quatro Rogowski, h50 e autodiagnóstico ativos no pior caso suportado.
- Medir por pelo menos 24 h na integração e cobrir extremos de frequência,
  carga de comunicação, quedas de HMI e mudanças de configuração.

Se o DSP falhar, a primeira intervenção é otimizar o núcleo e validá-lo
contra os sinais de referência existentes: evitar trigonometria repetida,
melhorar acesso à memória e avaliar transformadas otimizadas. Uma FFT de
janela fixa sem sincronização/agrupamento não substitui o método atual.
Persistindo a falha, ela é um gatilho objetivo para reabrir o processador de
medição, em vez de fabricar a placa e descobrir o limite depois.

### 7.2 Memória e interface

| Resolução RGB565 | Um framebuffer | Dois framebuffers | Leitura ativa a 60 Hz, sem overhead |
|---|---:|---:|---:|
| **800 × 480** | **768.000 B** | **1.536.000 B** | **46,08 MB/s** |
| 1024 × 600 | 1.228.800 B | 2.457.600 B | 73,73 MB/s |
| 1280 × 720 | 1.843.200 B | 3.686.400 B | 110,59 MB/s |

800 × 480 tem **58,33% menos pixels** que 1280 × 720. Isso reduz o trabalho,
mas o total de PSRAM não é prova de banda disponível. Buffers de DMA, filas,
LVGL, SD e rede exigem orçamento separado de SRAM interna.

A Espressif documenta o caminho RGB do S3 com framebuffer em PSRAM e buffers
intermediários internos. Também documenta riscos de drift e configurações
relacionadas a Wi-Fi e escrita em flash. O benchmark genérico consultado de
LVGL 9.2 em 800 × 480 mostra aproximadamente 9–11 FPS em determinadas
configurações; não é benchmark do PRISMA, nem garantia de 30/60 FPS.
[Driver RGB](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/peripherals/lcd/rgb_lcd.html),
[BSP S3](https://github.com/espressif/esp-bsp/blob/master/bsp/esp32_s3_lcd_ev_board/README.md),
[medições LVGL](https://github.com/espressif/esp-bsp/blob/master/components/esp_lvgl_port/docs/performance.md).

Metas de produto propostas: números atualizados a 5 Hz, formas de onda/gráficos
visíveis a pelo menos 10 FPS, resposta ao toque p95 de até 150 ms e troca de
página até 300 ms, com gravação e Wi-Fi simultâneos. Confirmar timings do
painel e reduzir animações/transparências antes de elevar clock ou tensão.
Essas metas são requisitos de aceitação, não resultados obtidos.

Para legibilidade: valores principais em aproximadamente 32–40 px, textos
normais de pelo menos 20 px e alvos de toque com aproximadamente 48 px.
Separar visão geral, valores, formas de onda, fasores, harmônicas, energia e
histórico. A página de harmônicas pode mostrar uma fase por vez com seleção;
não reduzir o número de harmônicas calculadas. O painel atual de 1280 pixels
não deve ser simplesmente encolhido.

### 7.3 Transporte e registro

A UART de 921600 baud/8N1 oferece no máximo 92.160 B/s, antes dos cabeçalhos.
Sete canais brutos de 24 bits a 16 kSPS precisam de 336.000 B/s. Portanto:

- A ligação local leva grandezas, eventos e formas de onda reduzidas para tela.
- Na produção, acrescentar comprimento, versão, sequência, identificação do
  boot, contador de amostras, tempo/qualidade e CRC32. CRC ainda não existe no
  protocolo JSON v1 atual.
- Reservar no máximo cerca de 50% da banda nominal para tráfego sustentado;
  limitar formas de onda e priorizar ACK, eventos e medidas.
- Perder um pacote não interrompe os ADCs. Reinício da HMI é distinguido de
  retorno do contador ou troca do aparelho.
- SD com escrita em blocos, arquivos rotacionados, sequência e CRC de registro;
  retenção configurável e fechamento controlado. Testar remoção/cheio/queda de
  energia. CRC não torna FAT imune a desligamento abrupto.

Exemplos de dimensionamento, **não formatos já implementados**:

| Registro proposto | Volume decimal por dia |
|---|---:|
| Resumo de 256 B a cada segundo | 22,12 MB |
| Espectro de 7 × 50 float32 a cada 3 s, sem cabeçalho | 40,32 MB |
| Sete canais brutos de 24 bits/16 kSPS, contínuos | 29,03 GB |

Sete canais por dois segundos de evento são 672 kB antes de metadados. Tratar
esse buffer como recurso explícito, com limite e aviso de esgotamento; ele
não existe automaticamente por o módulo ter 8 MB de PSRAM. O registro bruto
contínuo não pertence à base selecionada. Se virar requisito, será necessário
dimensionar outro transporte/armazenamento e reavaliar o custo.

## 8. Alimentação

Manter **1S2P com proteção do pack e monitoramento térmico**, carregador com
distribuição entre fonte/bateria e um conversor externo para os 5 V da tela.
Não transportar o orçamento de 25 W usado no estudo CM5 para esta versão.

Como ponto de partida de circuito, **BQ25895 + boost externo** é uma opção
concreta a dimensionar. O BQ25895 fornece gerenciamento NVDC, telemetria e
BATFET de descarga especificado até 9 A. Seu boost OTG não deve ser tomado como
saída de sistema de 5 V sempre ativa durante a carga; a arquitetura usa SYS e
um boost externo. O TPS61088 é um candidato para esse estágio, sujeito a
perdas, corrente de entrada, indutor e térmica. O anúncio de corrente de chave
não equivale à corrente de saída disponível.
[BQ25895](https://www.ti.com/product/BQ25895),
[modo de carga/boost e SYS](https://www.ti.com/lit/ds/symlink/bq25895.pdf),
[TPS61088](https://www.ti.com/lit/ds/symlink/tps61088.pdf).

Para entrada USB-C em 5 V, detectar a corrente anunciada em CC e ajustar o
limite de entrada. Apenas resistores de identificação não autorizam consumir
3 A de qualquer porta. Priorizar sistema e reduzir carga da bateria quando a
fonte for insuficiente. Não ligar simultaneamente o carregador da HMI comprada
e o carregador PRISMA ao mesmo pack sem projeto específico; alimentar a HMI
pelos 5 V regulados e deixar seu conector de bateria sem uso.
[Controle CC, exemplo TI](https://www.ti.com/product/TUSB320LAI).

A ficha da HMI informa 5 V/450 mA, isto é, 2,25 W para o conjunto nas condições
do fabricante, sem caracterização completa do PRISMA. Adotar inicialmente
uma **meta de orçamento de 6 W médios e 10 W de pico** para o aparelho e medir
antes de congelar carregador, conversores e autonomia. Essas potências são
hipóteses de engenharia.

Exemplo para duas células de 3 Ah/3,6 V: 21,6 Wh nominais. Com 90% de energia
útil assumida, aproximadamente 3,24 h a 6 W ou 1,94 h a 10 W. Não inclui uma
garantia de capacidade no frio, envelhecimento, corte do pack ou eficiência
constante. Medir corrente de partida, pico Wi-Fi/SD, transição de fontes e
térmica dentro da caixa.

O RTC precisa manter a meta local de hora sem rede. O DS3231 já tem suporte
histórico e TCXO; mantê-lo na primeira integração reduz desenvolvimento.
Seu custo deve entrar na BOM. Não substituí-lo por um RTC barato de cristal
comum presumindo a mesma estabilidade.
[DS3231](https://www.analog.com/en/products/ds3231.html).

## 9. Implantação sem reabrir escolhas por preferência

1. **Fixar a arquitetura deste documento como alvo:** dois S3, dois M08,
   RGB 800 × 480, rede na HMI, RTC/medição independentes.
2. **Provar a HMI no conjunto comprado:** portar o LVGL/telemetria, construir
   as páginas 800 × 480 e testar toque, SD e Wi-Fi simultâneos. Registrar
   revisão da placa, versões do SDK/BSP e condições de brilho/consumo.
3. **Provar a metrologia existente no S3:** medir aquisição e processamento
   completos, com rádio desligado; otimizar apenas quando o perfilamento exigir.
4. **Integrar protocolo e recuperação:** CRC, versão 3V+4I, identificação do
   boot, configuração/calibração, eventos, exportação e limites de filas.
5. **Revisar custos da placa de medição:** substituir o circuito caro de
   diagnóstico após orçamento de incerteza; cotar M8 e alimentação; manter
   isolamento e sensores especificados.
6. **Só então redesenhar a PCB e a caixa**, revisar ERC/DRC e executar os
   ensaios físicos. O roteamento manual CM5 é preservado como estudo anterior.

Gatilhos objetivos para reabrir uma escolha:

| Falha ou mudança comprovada | Decisão a reavaliar |
|---|---|
| S3 metrológico não cumpre prazos após otimização validada | STM32H7 no bloco de medição e/ou AFE dedicado, com nova conta de custo |
| HMI 800 × 480 não cumpre resposta/legibilidade/estabilidade | P4 NRW32X na HMI; a aquisição permanece independente |
| Cotação entregue ou continuidade do SKU 27078 deixa de ser viável | HMI própria com segundo S3 e painel equivalente |
| Um AFE único demonstra menor custo completo, isolamento e métodos aprovados | Migração da aquisição, sem presumir vantagem só pelo preço do CI |
| Requisito novo de bruto contínuo ou IA local extensa | Transporte, armazenamento e possivelmente processadores |

Para decidir HMI própria, usar `N = engenharia adicional / economia líquida
por unidade`. Como exemplo puramente matemático, US$ 3000 de engenharia e
US$ 5 de economia requerem 600 unidades, antes de considerar o prazo.
Não há aqui cotação de engenharia nem quantidade de lote confirmada além do
cenário de pequena produção; cem unidades são a base de comparação.

## 10. Evidência e entregáveis

- Revisados requisitos, geradores da placa, `pq_core`, firmware de aquisição,
  protocolo e protótipo LVGL presentes no repositório.
- Consultados datasheets, documentação oficial de LCD/SDK, catálogo IEC,
  preços de distribuidores e do fabricante da HMI; as referências ficam junto
  às afirmações e no registro de custos.
- Calculados memória, bandas, armazenamento, subtotais e exemplos de energia
  com unidades explícitas. Os números não são benchmarks.
- **Não houve gravação em placa, alteração de esquema/PCB, fabricação ou compra.**
  A decisão de arquitetura não é aprovação metrológica ou de fabricação.

Resultado: para pequena produção e 800 × 480 autorizados, **dois S3 com funções
separadas são a base escolhida**. Manter a aquisição existente e retirar o
custo do computador Linux; usar a HMI pronta no primeiro lote e atacar as
redes de diagnóstico caras antes de trocar novamente toda a cadeia analógica.
