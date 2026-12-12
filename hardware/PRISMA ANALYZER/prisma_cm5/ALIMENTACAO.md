# Alimentação integrada — estudo em andamento

Estado em 2026-12-11: o esquema é alimentado por 5 V regulados no J15.
Carregador, proteção da bateria e conversor de potência ainda não foram
capturados. A PCB reserva visualmente uma região de 34 × 31 mm para estudar
essa integração; não há comprovação de que todos os componentes caibam nela.

A decisão anterior de duas 18650 em paralelo (1S2P) permanece como base.
Foi apresentada a alternativa 2S1P, mas o usuário pediu para continuar sem
selecioná-la. A tensão do pack não será alterada por essa instrução genérica.

## Comparação para dimensionamento

Hipóteses de cálculo, sem representar capacidade validada do aparelho:
25 W entregues às cargas, rendimento global de 90%, células a 3,0 V no limite
inferior de operação. Células, proteção e limites reais ainda serão escolhidos.

| Arranjo | Tensão usada no cálculo | Corrente do pack | Corrente por célula |
|---|---:|---:|---:|
| 1S2P | 3,0 V | 9,26 A | 4,63 A (partilha ideal) |
| 2S1P | 6,0 V | 4,63 A | 4,63 A |

Fórmula: corrente do pack = potência / (tensão × rendimento).
Com duas células iguais, a energia nominal é aproximadamente a mesma nos dois
arranjos; ligar em série não aumenta por si só a autonomia. A corrente menor
do pack 2S facilita a distribuição de potência na placa.

O projeto antigo usava BQ25798 e dois TPS61089 com bateria 1S. Não pode ser
copiado para prometer 25 W contínuos: o BATFET do BQ25798 tem limite de 6 A RMS,
menor que os 9,26 A calculados no pack 1S. O limite do conversor do carregador
também precisa ser considerado quando o adaptador fornece a energia.

## Direções de dimensionamento

- **Mantendo 1S2P:** rever a distribuição de potência e o limite de carga do
  CM5 ou selecionar outro circuito; não reutilizar diretamente o estágio antigo.
  BQ25703A com MOSFETs externos e TPS61288 são candidatos a estudo, não peças
  já incorporadas: exigem cálculo completo, partida do host, proteção, térmica
  e adaptação do firmware. O limite de pico do boost não é sua corrente de saída.
- **Com 2S1P:** estudar BQ25798 para carga e distribuição entre fonte/bateria,
  seguido de conversor para 5 V. Confirmar margem de corrente, eficiência,
  tensões de partida, comportamento na descarga e dissipação. O BMS precisa
  proteger e supervisionar as duas células; incluir balanceamento adequado.
- Definir potência real do CM5 na aplicação, brilho da tela, volume de áudio,
  rádio e consumo da aquisição. Os 25 W acima são uma hipótese de cálculo,
  não uma garantia de funcionamento sob qualquer carga.
- Escolher a entrada de energia e, se USB-C PD for usada, projetar a negociação
  de tensão. O USB-C de recuperação atual não faz esse trabalho.
- Manter um caminho de desligamento controlado do Linux, avisos de bateria e
  um estado seguro para o carregador quando o CM5 estiver desligado.
- Avaliar o retorno do firmware de carregador já existente no ESP; sua
  configuração antiga é de bateria 1S e requer revisão para outro arranjo.

## Trabalho independente já acrescentado

- U16 USBLC6-2SC6 e C59 no USB de recuperação.
- U17–U19 TPD4E02B04DQA nos dez sinais MIPI e no I2C da tela.
- Reserva visual da região de alimentação no desenho da PCB.

As proteções precisam de conexões curtas aos conectores e ao plano de GND.
O desempenho ESD do aparelho depende do layout e de ensaios, não apenas dos CIs.

## Fontes

- [BQ25798 — fabricante e datasheet](https://www.ti.com/product/BQ25798)
- [USBLC6-2 — fabricante e datasheet](https://www.st.com/en/protections-and-emi-filters/usblc6-2.html)
- [TPD4E02B04 — fabricante e datasheet](https://www.ti.com/product/TPD4E02B04)
- [BQ25703A — controlador com MOSFETs externos, candidato para estudo](https://www.ti.com/product/BQ25703A)
- [TPS61288 — conversor boost, candidato para estudo](https://www.ti.com/product/TPS61288)
- Histórico interno: `arquivo/analyzer_placa_01/01_alimentação/LEIAME.md` e `AUTONOMIA.md`.
