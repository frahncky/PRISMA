# PRISMA ANALYZER — bancada da placa 02 rev B

**Estado:** roteiro pronto, 2026-12-05. A placa rev B ainda não foi fabricada ([REV_B.md](../../hardware/PRISMA%20ANALYZER/02_medição/REV_B.md): só o esquema). O firmware 0.10 (`ANALYZER_REV_B=1`) e os critérios automáticos foram testados no PC contra ADCs, barramento 1-Wire e sinais simulados. Este roteiro é o que falta: a primeira placa de verdade.

As etapas vão da mais segura para a mais arriscada. Não pule etapas: cada uma protege a seguinte.

## Equipamento

- Fonte de bancada com limite de corrente (5 V para a placa 01, ou 3,3 V direto no J10).
- Multímetro e osciloscópio de 2 canais (≥ 100 MHz para o SCLK).
- ESP32-S3 DevKitC-1 com o firmware 0.10 ou mais novo.
- Um DS28E07 em branco num plugue M8, um sensor (TC ou bobina) com certificado, um plugue com o pino de identificação em curto.
- Gerador de funções (baixa tensão) para as entradas de corrente.
- Para as tensões: transformador isolador e variac, com fonte limitada. Só depois da etapa 7.
- Para a temperatura: estufa simples ou caixa com resistor de aquecimento e termômetro de referência.

## Etapa 0 — sem energia

1. **Inspeção:** solda, polaridade dos ADR4525, orientação do ISOW7741/ISO7762, ranhura da barreira limpa.
2. **Continuidade e curtos:** 3V3–GND, VISO–GND_ISO, nenhum caminho entre GND e GND_ISO. Isolação (multímetro na maior escala de resistência, ou megômetro a 500 V se houver) > 100 MΩ.
3. **Divisores:** resistência de cada fase até o N ≈ 1,998 MΩ (4 × 499 kΩ + 2,10 kΩ).

## Etapa 1 — energia, sem o ESP

1. Alimente o 3V3 do J10 pela fonte com limite de 100 mA. Consumo esperado < 60 mA **[conferir]** (os dois ADCs, os isoladores, o isoPower).
2. **VISO** = 3,3 V ± 5 % entre VISO e GND_ISO **[conferir: VSEL]**. O EN/FLT do ISOW7741 fica alto.
3. **Referências:** 2,500 V em cada ADR4525; 0,833 V no canal 4 de cada ADC.
4. **Clock:** 8,192 MHz nos dois lados do ISO7762 (o atraso entre os lados é só fase, não muda a amostragem).

## Etapa 2 — firmware

O mapa de pinos do ESP na rev B ainda não está definido. Compile com os pinos reais:

```bash
cd firmware/analyzer_esp32s3
PLATFORMIO_BUILD_FLAGS="-DANALYZER_REV_B=1 -DANALYZER_PIN_SCLK_V=12 -DANALYZER_PIN_MOSI_V=11 -DANALYZER_PIN_SDA=1 -DANALYZER_PIN_SCL=2" pio run -t upload
```

Troque os números pelos do chicote. Os demais pinos (`ANALYZER_PIN_SCLK`, `_MOSI`, `_MISO_I`, `_MISO_V`, `_CS_I`, `_CS_V`, `_DRDY_I`, `_SYNC`) estão no [README do firmware](../../firmware/analyzer_esp32s3/README.md#pinos-j10-da-placa-02_medição--esp32-s3-devkitc-1).

## Etapa 3 — conferência automática (entradas em aberto)

Com a placa ligada pelo J10 e nada nas entradas:

```bash
uv run python scripts/bancada_analyzer.py COM5 --ambiente 24 --segundos 60 --gravar placa-001.log
```

O script pede `info`, `config` e `sensors`, escuta 60 s e dá o veredito por item. Sai com 0 se aprovada, 1 com falha e 2 se faltaram dados. Guarde o `.log` com o número de série: `--sessao placa-001.log` refaz a análise depois.

| Etapa | Critério | Limite (`prisma.core.analyzer_bench`) |
|---|---|---|
| 1 partida | firmware | ≥ 0.10 |
| | ADCs | `"ADC OK"`, ID 0x28xx nos dois (ADS131M08) |
| 2 aquisição | CRC, ~DRDY, sincronismo, ganho, fila, saída | nenhum contador sobe durante a sessão |
| | leitura dos dois SPI (`acq_max_us`) | < 80 % do período (50 µs a 16 kSPS); esperado ≈ 32 µs |
| | SCLK (`spi_hz_*`) | ≥ 1 MHz (o driver desce até onde o isolador permite) |
| 3 autoteste | blocos de diagnóstico | 10/s ± 10 %, nenhuma amostra descartada |
| | referências (`ref`) | 0,8333 V ± 1 % **[conferir]**; as duas concordam em 0,3 % **[conferir]** |
| | NTCs (`t`) | entre 2 °C abaixo e 8 °C acima do ambiente; os dois concordam em 5 °C **[conferir]** |
| | canais em curto | offset ≤ 500 µV, ruído ≤ 15 µV RMS **[conferir]** |
| 4 sensores | conectores | nenhum em `bus_error` |

Os limites **[conferir]** são de projeto. Depois de 3 a 5 placas, aperte-os pela dispersão medida (média ± 4 desvios) e registre aqui.

Se algo falhar:
- **ID 0x0000 ou `ADC NAO RESPONDE`:** SPI, ~CS, VISO ou clock. Confira com o osciloscópio (etapa 4).
- **CRC subindo só no lado da tensão:** atraso do isolador. Aumente `ANALYZER_ISO_DELAY_NS` ou baixe `ANALYZER_SPI_HZ_V`.
- **`acq_max_us` alto:** os dois SPI não estão em paralelo, ou o SCLK caiu. Veja `spi_hz_*`.
- **Referência fora em um lado só:** ADR4525, rede casada ou o ADC daquele lado (a comparação cruzada localiza).
- **NTC `null`:** NTC aberto ou em curto, ou referência ausente (sem referência não há temperatura).
- **Ruído alto só no lado da tensão:** EMI do isoPower. Confira a costura GND–GND_ISO e as ferrites.

## Etapa 4 — osciloscópio no SPI

1. **SCLK_V e MISO_V** depois do ISOW7741: o atraso de ida e volta deve ser menor que `ANALYZER_ISO_DELAY_NS` (150 ns). Ajuste se preciso.
2. **Leitura simultânea:** ~CS_I e ~CS_V baixam juntos, por ≈ 30 µs a 8 MHz, logo depois de ~DRDY.
3. **~SYNC:** o pulso curto da partida chega aos dois ADCs (dos dois lados do ISO7762).

## Etapa 5 — identificação dos sensores

1. **DS28E07 em branco** no I1: `pq_sensor` com `state` = `invalid` e `why` = `sem registro PRISMA`. A ROM tem família 0x2D. Isso confirma o valor **[conferir]** de `sensor::kFamily`.
2. **Gravar:** no app, Aquisição → Gravar o registro do sensor de corrente…, com os dados do certificado. O `pq_ack` de `sensor_write` sai ok em ≈ 1 s, e o conector vira `identified` em ≈ 4 s. Se a cópia não confirmar, aumente `sensor::kProgUs` (tPROG **[conferir]**).
3. **Curto no pino de identificação:** `state` = `short`, na hora.
4. **Tirar e pôr o plugue** dez vezes: nenhum `bus_error`. O sensor só volta a valer depois de duas leituras iguais.
5. Rode o script de novo: a etapa 4 lista os conectores.

## Etapa 6 — sinal nas correntes (baixa tensão)

1. Gerador com 0,5 V de pico, 60 Hz, no conector I1 (entre os pinos de sinal, sem sensor).
2. No app, o RMS de I1 (em volts × escala nominal) e a frequência em `pq_window`. As janelas não saem marcadas.
3. Com o sensor gravado e o canal em `from_sensor`, o RMS sai na escala do sensor, e `lin_points` mostra os pontos do certificado.

## Etapa 7 — tensões

Só depois da revisão de isolação da placa 02 (LEIAME e REV_B.md, "Barreira de isolação"). Use o transformador isolador e a fonte limitada. Depois disso, siga a calibração ([calibracao.md](calibracao.md)): o `save` grava `t_cal` e `r_cal` do autoteste.

## Etapa 8 — temperatura

1. Calibre a 100 % de Udin a ~20 °C (`save`).
2. Aqueça a ~35 °C e espere estabilizar (o `t` do autoteste para de subir).
3. **Divisor:** a leitura da mesma tensão muda Δ. O coeficiente `div_tc` = Δ / (T − t_cal) em ppm/°C vai para `{"cmd":"set","div_tc":K}` + `save`. Repita a 35 °C: o erro some.
4. **Referência:** `g` dos dois lados fica dentro de ±0,05 %. Isso é o que permite, depois, aplicar `g` como correção.

## Registro

Por placa (número de série): o `.log` da etapa 3, as medidas das etapas 1 e 4, o resultado das etapas 5 a 8 e quem fez. Os itens **[conferir]** confirmados vão para o REV_B.md e para as constantes do código, com a data.
