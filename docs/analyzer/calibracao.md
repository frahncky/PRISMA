# PRISMA ANALYZER — rotas de calibração

**Estado:** rascunho, 2026-12-04. O padrão de referência ainda não foi escolhido. Este documento compara as três rotas possíveis e diz o que cada uma exige do aparelho, do firmware e do app. O projeto da rev B ([REV_B.md](../../hardware/PRISMA%20ANALYZER/02_medição/REV_B.md)) não depende da escolha.

## O que precisa ser calibrado

| Parte | Grandezas | Onde fica o resultado |
|---|---|---|
| Instrumento, canais de tensão | escala, offset, atraso de cada canal; coeficiente térmico do divisor (rev B) | flash do ESP32-S3 (`cal::Settings`, com CRC e identificação) |
| Instrumento, canais de corrente | escala, offset, atraso por canal **no ganho do PGA em uso** (`cal_pga`) | flash do ESP32-S3 |
| Referências de autoteste (rev B) | leitura `r_cal` de cada ADR4525 e temperatura da calibração | flash do ESP32-S3 |
| Sensor de corrente | razão, fase e correção por corrente | EEPROM do próprio sensor (rev B) ou certificado do fabricante |

O instrumento e o sensor são calibrados **separadamente**, como a IEC 61000-4-30 trata o sensor. O erro do sistema é a combinação dos dois, e os dois aparecem no relatório. Assim um sensor pode ser trocado sem recalibrar o aparelho.

## Critério para o padrão

A meta da classe S (ver a [especificação](especificacao-metrologica.md), §2) é ±0,5 % em tensão e no instrumento de corrente, com meta interna de ±0,2 %. O padrão precisa de incerteza **≤ ¼ da meta**:
- ≤ 0,05 % em tensão e corrente (sem o sensor);
- ≤ 0,05° em fase, cerca de 3 µs a 50 Hz;
- frequência com 10 mHz de resolução.

## Rota A — laboratório acreditado (RBC/Inmetro)

O aparelho vai a um laboratório acreditado na ISO/IEC 17025, com escopo em tensão e corrente alternadas e potência (de preferência com harmônicas).

- **Rastreabilidade:** direta, com certificado RBC. É a única rota que dá, sozinha, uma declaração formal de conformidade.
- **Procedimento:**
  1. O laboratório aplica os pontos de calibração.
  2. Nós ajustamos o aparelho na hora, pelo assistente do app (Aquisição → Calibrar o PRISMA ANALYZER…).
  3. O laboratório **verifica depois do ajuste**.
- **Exige:** um laboratório que aceite ajuste no local. Se não aceitar, ajustar antes, com outra rota, e levar para a verificação.
- **Custo e prazo:** por unidade e por ciclo (12 meses). Bom para validação de tipo e para poucas unidades; caro para produção.
- **Sensores:** os TCs e as bobinas de Rogowski são calibrados pelo fabricante ou pelo mesmo laboratório. O certificado é gravado na EEPROM do sensor.

## Rota B — calibrador próprio

Um calibrador de potência trifásico com certificado RBC/17025 em vigor, como um calibrador de potência de bancada ou uma mala de ensaio de relés de classe metrológica. As saídas são de tensão e corrente com fase ajustável e harmônicas.

- **Rastreabilidade:** pelo certificado do calibrador. A nossa calibração não é acreditada, mas é rastreável, se seguir procedimento escrito, com registro e incerteza calculada.
- **Procedimento** (o mesmo para cada unidade):
  1. **Aquecimento:** 30 min ligado, com o calibrador também aquecido.
  2. **Tensão:**
     1. Aplicar 10 %, 100 % e 150 % de Udin em fase.
     2. No 100 %, ajustar a escala.
     3. Nos outros pontos, verificar a linearidade.
     4. Aplicar 0 V e ajustar o offset.
  3. **Corrente:** pela entrada de tensão do canal (sem o sensor), com o calibrador em modo tensão de baixo nível:
     1. Ajustar no 50 % FS.
     2. Verificar em 10 % e 100 % FS, em cada ganho do PGA que será usado.
  4. **Fase:**
     1. Aplicar V e I em fase, com cos φ = 1, e ajustar o `delay_us` de cada canal de corrente.
     2. Verificar com φ = 60°.
  5. **Harmônicas e frequência:**
     1. Verificar a 5ª, 25ª e 50ª harmônica com 10 %.
     2. Verificar 49,5 / 50 / 50,5 Hz e 59,5 / 60 / 60,5 Hz.
  6. **Temperatura** (rev B, em cada unidade: os MMB 0207 HV do divisor têm ±50 ppm/°C cada): repetir o 100 % de tensão em 2 temperaturas (ex.: 20 °C e 35 °C, numa estufa simples). Daí sai o coeficiente térmico do divisor.
  7. **Gravar e registrar:**
     1. Gravar com o identificador do certificado (`save`).
     2. Guardar o relatório (pontos, leituras, desvio, incerteza) com o número de série.
- **Exige:** o calibrador, um procedimento escrito e uma planilha de incerteza. Calibração do calibrador a cada 12 meses.
- **Custo:** alto na compra, baixo por unidade. É a rota para produção.

## Rota C — comparação com analisador classe A

As mesmas tensões e correntes vão ao mesmo tempo ao PRISMA ANALYZER e a um analisador classe A (IEC 61000-4-30) com certificado em vigor. As medidas de cada janela de 10/12 ciclos são comparadas.

- **Fonte:** transformador isolador + variac para a tensão. Para a corrente:
  - uma carga resistiva ou indutiva, com o mesmo condutor passando pelos dois sensores;
  - ou uma fonte de corrente de baixa tensão.
- **Rastreabilidade:** pelo certificado do analisador de referência. A incerteza é a do analisador mais a da comparação: estabilidade da fonte e diferença de janela. Por isso é pior que a rota B.
- **Procedimento:**
  1. **Sincronizar** os dois aparelhos no NTP. O PRISMA usa as fronteiras de 10 s e 10 min no relógio UTC.
  2. **Comparar** os agregados de 10 min (ou de 3 s), que são menos sensíveis ao alinhamento das janelas.
  3. **Ajustar:**
     - a escala pela média das razões em ≥ 10 agregados estáveis;
     - a fase pelo fator de potência com carga indutiva.
  4. **Verificar** harmônicas e eventos com cargas não lineares (retificador) e afundamentos de tensão da variac.
- **Exige:** um analisador classe A emprestado ou alugado, e uma fonte estável. Variações da rede durante a medida entram na incerteza.
- **Custo:** baixo. Bom para desenvolvimento e para validar o firmware de ponta a ponta. Pela incerteza, provavelmente **não alcança ¼ da meta** em corrente e fase. Serve de verificação, não de calibração de produção.

## Comparação

| | A — laboratório | B — calibrador próprio | C — analisador classe A |
|---|---|---|---|
| Rastreabilidade | acreditada (RBC) | rastreável, não acreditada | rastreável, indireta |
| Incerteza alcançável | a do laboratório (melhor) | a do calibrador (≤ 0,05 % típico **[conferir]**) | a do analisador + comparação (≈ 0,1–0,2 %) |
| Custo por unidade | alto | baixo | baixo |
| Investimento | nenhum | alto | baixo (aluguel) |
| Serve para | validação de tipo, declaração de conformidade | produção | desenvolvimento, verificação de campo |

**Recomendação provisória:**
- **Desenvolvimento:** rota C.
- **Validação de tipo e primeira declaração:** rota A, com os ensaios da IEC 62586-2.
- **Produção:** rota B, se houver volume. Com poucas unidades, rota A também.

A decisão fica com o usuário: só volto a perguntar quando a declaração de incerteza depender do padrão.

## O que já existe no aparelho e no app

- **Coeficientes por canal** (escala, offset, atraso, ganho do PGA), alterados só pela USB e gravados com CRC e identificação do certificado (`cal_id`). Veja o [protocolo](protocolo.md) (`set`, `save`, `config`).
- **Assistente no app:** Aquisição → Calibrar o PRISMA ANALYZER…. Ele propõe escala e atraso a partir de referências aplicadas e recusa uma referência acima de 95 % do fundo de escala.
- **Diagnóstico:** acusa calibração ausente, vencida (12 meses, com aviso 30 dias antes), canal fora do ganho calibrado e calibração não gravada.

## Falta

- [ ] Procedimento escrito, com a planilha de incerteza, para a rota escolhida.
- [x] Calibração v3 no firmware 0.7: corrente pelos coeficientes do sensor (a calibração do aparelho mede só a entrada), ROM dos sensores, `t_cal`, `r_cal` e coeficiente térmico do divisor; v2 convertida na partida. Correção por corrente pelos pontos da EEPROM no firmware 0.8; temperatura e referência pelos canais 4–7 da rev B no 0.10 (`pq_selftest`). **Falta:** validar na bancada da rev B.
- [x] Ferramenta para gravar o registro do sensor na EEPROM a partir do certificado: Aquisição → Gravar o registro do sensor de corrente… (firmware 0.9, comandos `sensor_data` e `sensor_write`). **Falta:** testar em bancada com a rev B.
- [x] Relatório de calibração gerado pelo app, por número de série (firmware 0.13 manda `serial` no `pq_info`). Ao gravar pelo assistente, o app escreve um HTML em `~/.prisma/calibracoes/<série>/` (ou em `PRISMA_CAL_DIR`). Ele traz as referências, cada canal como encontrado (leitura, erro, dispersão, erro de ângulo), as escalas e atrasos antigos e novos, os sensores ligados (ROM, modelo, certificado) e a temperatura e a referência dos ADCs da rev B. Depois da gravação, com a referência ainda ligada, o app espera o aparelho confirmar a calibração nova (`pq_config` gravado com a mesma identificação), descarta 2 janelas e mede 10. O erro que sobra ("como deixado", escala e ângulo) entra no mesmo relatório. **Falta:** a incerteza, que depende do padrão.
