# Comparação de arquitetura — três tensões e quatro correntes

**Atualização posterior nesta data:** a [decisão para pequena produção](decisao-baixo-custo.md)
incorpora a autorização de tela 800 × 480 e escolhe dois S3 com funções
separadas. A recomendação S3 + P4 abaixo é o estudo anterior para HMI de maior
resolução; não é o alvo atual de baixo custo.

Data: 2026-12-11. Escopo confirmado: VA, VB, VC, IA, IB, IC e IN;
sem medição PE–N, sem áudio, touchscreen de 7 polegadas, histórico e rede.
Preservar os objetivos de 50 harmônicas, eventos, calibração e diagnóstico.
Classe S continua uma meta a implementar e comprovar, não uma certificação atual.

## Decisão recomendada

Para continuar o PRISMA existente com menor risco técnico: **dois ADS131M08,
ESP32-S3 para medição/rede e ESP32-P4 para HMI/armazenamento**. Retirar CM5,
áudio e a entrada PE–N no próximo redesenho. Essa decisão economiza na parte
de interface sem trocar simultaneamente toda a cadeia de medição.

Para um AFE novo de sete canais, **ADE9000 é a alternativa prioritária** a
comparar em bancada. Sua reamostragem é diretamente interessante para a
50ª harmônica; a vantagem deve compensar a nova placa, drivers, calibração,
autoverificação e revisão dos sensores/isolação.

Não congelar ATM90E36A ou ADE9430 apenas porque agora cabem os sete canais.
Contagem de canais é um requisito necessário, mas não suficiente.

## Comparação técnica

| Critério | 2× ADS131M08 | ATM90E36A | ADE9000 | ADE9430 |
|---|---|---|---|---|
| Sete grandezas externas | Atende; há canais de diagnóstico | Atende 3V+4I | Atende 3V+4I | Atende 3V+4I |
| Grandezas calculadas no CI | ADCs, cálculo no MCU | RMS, potência, energia e análise dedicada | Metrologia, eventos, THD e buffers | Metrologia e caminho para qualidade de energia |
| 50 harmônicas | Algoritmo atual precisa de validação real | Motor usual 2ª–32ª; restante exige desenvolvimento | 128 pontos/ciclo, FFT externa de pelo menos 50 | Fluxo de 1024 pontos/10 ou 12 ciclos facilita pelo menos 40; avaliar outro caminho para 50 |
| Classe S e flicker | Implementação própria; flicker pendente | Não considerar atendidos pelo chip | Desenvolvimento e validação externos | Biblioteca ADSW-PQ-CLS opcional; acesso/integração precisam ser confirmados |
| Autoverificação atual | Maior reaproveitamento | Refazer estratégia | Refazer estratégia | Refazer estratégia |
| Separação tensão/corrente atual | Pode ser preservada | Refazer domínios e interfaces | Refazer domínios e interfaces | Refazer domínios e interfaces |
| Firmware de aquisição | Já existe, sem validação no hardware final | Driver e integração novos | Driver e integração novos | Driver e integração novos; biblioteca depende de MCU/ambiente |
| Risco imediato do redesenho | Menor na medição | Maior que reaproveitar a aquisição | Maior que reaproveitar a aquisição | Maior que reaproveitar a aquisição |

Os nomes das normas de energia nas páginas de um componente não devem ser
confundidos com atendimento integral à qualidade de energia do aparelho.
Também não é correto escolher pela palavra “24 bits” isoladamente: considerar
ruído, banda útil, deriva, sensores, faixa dinâmica e método de cálculo.

## Diferença entre os fluxos harmônicos

ADE9000: 128 pontos por ciclo correspondem a uma frequência de Nyquist de
64 ordens harmônicas. O fabricante declara simplificação da FFT externa de
pelo menos 50 harmônicas. Isso não dispensa agrupamento, janelas e validação.

ADE9430: o fluxo descrito de 1024 pontos em 12 ciclos tem aproximadamente
85,33 pontos/ciclo, com limite de Nyquist de 42,67 ordens. Portanto, esse fluxo
não pode fundamentar uma promessa de 50ª a 60 Hz. Isso não demonstra que o CI
seja incapaz por qualquer caminho: requer estudar outras taxas/modos, filtros
e software. O fabricante apresenta esse recurso como suporte a pelo menos
40 harmônicas. Não assumir equivalência entre os buffers dos dois ADEs.

ATM90E36A: a análise interna documentada de 2ª–32ª usa 4096 pontos e cerca
de 0,5 s a 8 kSPS. Há recursos de acesso a amostras e estratégias adicionais,
mas devem ser avaliados como desenvolvimento, não como atendimento pronto
às janelas de 10/12 ciclos e à 50ª exigidas no projeto.

## O isolamento pode mudar a conta

Na placa atual, o ADC de tensão e o ADC de corrente podem ocupar domínios
distintos. Nos AFEs únicos avaliados, as entradas compartilham o domínio
analógico do chip. Com divisores diretamente ligados à rede, revisar também
o domínio das entradas de corrente, blindagens e identificação dos sensores.

Uma barreira SPI entre AFE e MCU protege essa comunicação; não significa,
por si só, que todos os contatos dos conectores de corrente estejam isolados.
Definir os transdutores e interfaces antes de fechar qualquer esquema de AFE
único. Resistores, TVS e software não substituem uma barreira de isolamento.

Essa revisão pode consumir parte da economia obtida ao substituir dois ADCs
por um AFE. Ainda não existe demonstração de que a BOM total fique menor.

## Processadores e tela

No caminho recomendado:

- S3: aquisição, processamento, relógio, identificação dos sensores e serviços
  Wi-Fi/MQTT. Validar tempos de pior caso, filas e perdas com o algoritmo completo.
- P4: LVGL, gráficos, touch, histórico e exportação. O P4 não tem rádio integrado;
  reutilizar os serviços do S3 em vez de presumir necessidade de um terceiro rádio.
- Uma PCB própria, com fontes e layout separados por função e domínio elétrico.
- Interface em C/C++/LVGL. O PySide6 continua no aplicativo de PC; portar todas
  as funções necessárias ao uso independente do instrumento.
- Tela equivalente de 7 polegadas com BSP/driver validado. A Touch Display 2
  existente precisa ser testada; ter DSI não comprova compatibilidade.
- RTC com retenção e microSD dimensionado para os registros/eventos.
- Bateria 1S2P mantida como decisão existente; recalcular potência e autonomia.

A UART atual de 921600 baud pode iniciar a integração de comandos e resumos,
mas não sustenta sete canais brutos contínuos de 24 bits a 16 kSPS: seriam
336.000 bytes/s, antes de cabeçalhos, contra até 92.160 bytes/s em 8N1.
Formas de onda para tela devem ter taxa adequada à visualização; gravação
bruta contínua exige outro transporte comprovado ou outra divisão de tarefas.

## Custo: comparação válida

Preços de lista consultados no site ADI em 2026-12-11: ADE9000 a partir de
US$ 10,39 e ADE9430 a partir de US$ 14,54, ambos para 1.000 unidades. Esses
valores não são cotação unitária no Brasil nem o custo da cadeia completa.
Não misturar esse lote com preço varejista de um único ADC para calcular economia.

O alvo de redução é a BOM entregue do aparelho: processador/HMI, memória,
fontes, conectores, tela, sensores, isolamento, PCB, montagem e testes. Somar
o esforço para portar firmware e calibrar. Não há dados suficientes para
prometer uma porcentagem de redução do produto inteiro.

## Escolha por prioridade

| Prioridade | Escolha indicada |
|---|---|
| Concluir o projeto atual preservando a aquisição | 2× ADS131M08 + S3 + P4 |
| Avaliar um AFE de sete canais com foco em 50 harmônicas | ADE9000 + MCU de medição + HMI |
| Priorizar solução dedicada de classe S/flicker | ADE9430 + MCU compatível + ADSW-PQ-CLS; validar 50ª separadamente |
| Fazer um multimedidor de energia com escopo mais simples | ATM90E36A + MCU/HMI, com especificação própria |

Próximo trabalho recomendado: prova conjunta da aquisição existente e de uma
HMI P4, em paralelo à cotação completa do caminho ADE9000. Só trocar o AFE se
a alternativa superar o reaproveitamento em custo total e requisitos medidos.
Este documento não altera a PCB manual nem libera fabricação.

## Referências primárias

- [ADE9000: buffer, reamostragem e preço de lista](https://www.analog.com/en/products/ade9000.html)
- [ADE9430: recursos, biblioteca opcional e preço](https://www.analog.com/en/products/ade9430.html)
- [ADE9430: datasheet, 1024 pontos e pelo menos 40 harmônicas](https://www.analog.com/media/en/technical-documentation/data-sheets/ade9430.pdf)
- [ATM90E36A: nota de aplicação e DFT](https://www.microchip.com/content/dam/mchp/documents/OTH/ApplicationNotes/ApplicationNotes/Atmel-46104-SE-M90E36A-ApplicationNote.pdf)
- [Referência ADE9430: Cortex-M4 e solução de avaliação](https://www.analog.com/en/resources/analog-dialogue/articles/2023/01/13/13/29/power-quality-monitoring-part-2-design-considerations-for-power-quality-meter.html)
- [ESP32-P4: interfaces e rádio auxiliar](https://www.espressif.com/en/products/socs/esp32-p4)
- Requisitos locais: `especificacao-metrologica.md`, firmware `analyzer_esp32s3`
  e `arquitetura-sem-audio.md`.
