# Revisão E — PRISMA com Compute Module

Decisão do usuário em 2026-12-11: substituir o Raspberry Pi 5 pela arquitetura
Compute Module, com uma única placa principal própria. Esta decisão substitui
o uso de Pi 5 e UPS comprado previsto na revisão D.

Base de desenvolvimento: Raspberry Pi Compute Module 5 (CM5). A capacidade de
RAM, eMMC e a variante com rádio ainda não foram escolhidas. Preferir eMMC para
evitar uma placa ou cartão adicional de armazenamento; dimensionar após medir
o uso da interface e dos recursos de voz.

## Conjuntos físicos

- Uma PCB PRISMA que funciona como placa base do CM5 e reúne medição, ESP32-S3,
  áudio, conectores M8 e alimentação com gerenciamento da bateria.
- O próprio CM5, que é um módulo em uma pequena PCB encaixada na placa base.
- A tela Touch Display 2 de 7 polegadas, com sua eletrônica e cabo.
- Bateria, alto-falante e solução térmica.

Portanto, há uma PCB própria e o módulo CM5; a eletrônica da tela também existe.
Não comprar uma CM5 IO Board para incorporar ao aparelho: a PRISMA fará esse papel.

## Interfaces a projetar

| Bloco | Direção para a revisão E |
|---|---|
| CM5 | Dois conectores de alta densidade conforme projeto de referência CM5IO; validar footprint, fixação e volumes |
| Interface gráfica | Touch Display 2 de 7 polegadas por MIPI DSI; conferir pinagem, alimentação, toque e cabo |
| Aquisição | Manter ESP32-S3 e dois ADS131M08; Linux recebe os dados pela UART |
| Gravação do ESP | Preservar UART e comandos EN/IO0, com níveis e sequência de alimentação revisados |
| Áudio | Manter MAX98357A e ICS-43434 por I2S; revisar alimentação, desligamento e configuração no CM5 |
| Alimentação | USB-C, carregamento, proteção, monitoramento de bateria e circuito que distribui energia entre entrada, bateria e cargas |
| Energia do sistema | Dimensionar a linha de 5 V para CM5, tela, aquisição, rádio e áudio; não reutilizar sem cálculo o orçamento do HAT |
| Manutenção | Interface USB de recuperação/gravação do CM5 e acesso às funções de boot conforme referência oficial |
| Resfriamento | Reservar dissipador/ventilação antes de fixar contorno e componentes |
| Rede elétrica | Manter domínio de tensão isolado e revisar distâncias, zonas sem cobre e posição mecânica |

O conector HAT J10 e sua EEPROM de identificação deixam de ser requisitos da
arquitetura; o CM5 exige conectores e circuitos próprios. Não basta substituir
o footprint do Raspberry Pi.

## Estado da implementação

**Iniciada em 2026-12-11:** a captura e o posicionamento inicial da revisão E
estão em [prisma_cm5](../prisma_cm5/LEIAME.md), com geradores próprios. O esquema
inicial passou no ERC sem erros nem avisos. Alimentação por bateria, roteamento
e validação física permanecem pendentes.

Os geradores `esquema_02.py` e `placa_02.py`
e o estudo `ferramentas/saida/integrada_rev_d/` ainda implementam a revisão D,
com conexão HAT ao Pi 5, e não são um projeto elétrico de placa base CM5.

A próxima etapa de engenharia é capturar a placa base a partir do CM5IO oficial,
selecionar a bateria e o circuito de alimentação, distribuir as interfaces e
rever a mecânica. Depois vêm esquema completo, ERC, posicionamento, roteamento
com impedâncias da fabricação, DRC e validação do protótipo.

## Referências oficiais

- [CM5: documentação e arquivos de projeto](https://www.raspberrypi.com/products/compute-module-5/)
- [CM5IO: referência de placa base](https://www.raspberrypi.com/products/compute-module-5-io-board/)
- [Documentação do Compute Module](https://www.raspberrypi.com/documentation/computers/compute-module.html)
