# Redução de custo do computador de interface

**Estudo histórico de Linux:** a pesquisa posterior e a autorização de tela
800 × 480 resultaram na [decisão de dois S3 para pequena produção](../../../docs/analyzer/decisao-baixo-custo.md).
Os valores e hipóteses abaixo são o estudo anterior de CM5/CM3. O registro
novo de preços está em `custos-arquiteturas-2026-12-11.json`.

Avaliação em 2026-12-11. O pedido “fazer” foi tratado como autorização para
avaliar a redução de custo, começando pelo Radxa CM3. Não é uma aprovação
de equivalência entre módulos. O roteamento manual do usuário foi preservado.

## Resultado

Ainda não há evidência suficiente para substituir o CM5 pelo CM3 preservando
todas as funções e reduzindo o custo total. A opção de menor risco é primeiro
medir o aplicativo num CM5 de 2 GB. Isso conserva o projeto elétrico atual.
Se o CM5 já cotado for de 2 GB, essa troca de capacidade não oferece economia.

Para uma alternativa externa à Raspberry Pi, o candidato é Radxa CM3 com
2 GB de RAM e 16 GB de eMMC. Sua adoção depende de cotação entregue no Brasil,
validação da tela e execução do aplicativo no hardware real.

## Preços encontrados

| Módulo | Memória/armazenamento | Preço de referência | Condição |
|---|---|---:|---|
| CM5 sem rádio | 2 GB / 16 GB | US$ 92,50 | tabela oficial, novembro/2026, antes de tributos |
| CM5 sem rádio | 4 GB / 16 GB | US$ 125,00 | mesma tabela e condição |
| CM4 sem rádio | 2 GB / 16 GB | US$ 82,50 | tabela oficial, julho/2026, antes de tributos |
| Radxa CM3 RM116-D2E16W0 | 2 GB / 16 GB, sem rádio | €72,96 | LEDXess, inclui 19% de IVA alemão; frete adicional |

Os preços são de consultas diferentes, não propostas com entrega ao Brasil.
Não comparar diretamente euros com dólares nem ignorar tributos e frete.
Na mesma tabela oficial, reduzir CM5 de 4 GB para 2 GB economiza US$ 32,50
(26% do módulo). Trocar CM5 2 GB por CM4 equivalente economiza somente US$ 10
no preço de lista. A capacidade exata do módulo do PRISMA ainda não foi fixada.

## Compatibilidade do Radxa CM3

| Item | Evidência ou trabalho necessário |
|---|---|
| Computador | RK3566, ARM64, Linux/Debian, eMMC opcional, interfaces DSI/I2S/UART: presentes na documentação oficial |
| Aplicativo | PRISMA exige Python 3.11+, NumPy, PySide6 e pyqtgraph; não foi executado num CM3 nesta avaliação |
| Conectores | CM3 tem três conectores de 100 contatos; conferir a revisão real do módulo. Compatibilidade com algumas bases CM4 não implica equivalência de pinagem |
| Tela de 7 polegadas | Ter DSI não comprova suporte à Touch Display 2. Validar driver do painel, toque, inicialização e orientação; não assumir os overlays da Raspberry |
| Aquisição | Manter ADS131M08, referências, isolação e ESP32. A UART deve ser mapeada e configurada no novo host |
| Áudio e voz | Conferir I2S, clocks, níveis, ALSA, MAX98357A, ICS-43434 e reconhecimento Vosk em português |
| Energia e boot | Revisar alimentação, desligamento, recuperação USB e GPIOs. Não reutilizar sinais de boot/fan/USB-C do CM5 apenas pelo número de pino |
| Térmica | Página comercial do CM3 recomenda ambiente de 0–50 °C. O PRISMA assume 0–45 °C em sua especificação de medição; ainda é preciso avaliar a temperatura dentro da caixa |

A precisão não pode ser declarada equivalente apenas por conservar o ADC.
Após trocar host ou alimentação, repetir verificações de ruído, interferência,
temperatura, continuidade dos dados e calibração no protótipo.

## Custo total e quantidade

Economia líquida por unidade = custo entregue do conjunto atual menos custo
entregue do conjunto alternativo. Inclua módulo, conectores, tela, alimentação,
refrigeração e montagem. Desconte os custos recorrentes adicionais.

Quantidade de equilíbrio = custo adicional de engenharia/validação dividido
pela economia líquida por unidade. Sem economia líquida positiva não há ponto
de equilíbrio. Sem cotação, quantidade e custo de desenvolvimento informados,
não há uma estimativa financeira confiável para trocar a placa agora.

## Coleta de desempenho preparada

Foi criado `scripts/avaliar_hmi.py`. No computador alvo, com as dependências
do PRISMA instaladas e sessão gráfica aberta, executar a partir do repositório:

```bash
python scripts/avaliar_hmi.py --duracao 120 --alvo cm5-2gb --saida resultados/cm5-2gb.json
python scripts/avaliar_hmi.py --duracao 120 --alvo radxa-cm3-2gb --saida resultados/cm3-2gb.json
```

Execute cada comando no hardware correspondente, não ambos no PC. O coletor
abre o painel real em DEMO a 1280 × 720, alterna páginas e registra CPU,
RSS no Linux e atraso do timer Qt. Isola preferências em uma pasta temporária.
O campo de alvo é um rótulo informado pelo operador; não detecta nem comprova
o modelo físico. Compare também a plataforma registrada no JSON.

O modo `--offscreen` verifica somente o coletor: não comprova renderização,
driver da tela, capacidade de RAM de outro computador ou fluidez no alvo.
Voz, comunicação real, bateria e gravação não estão incluídas no ensaio DEMO.

O coletor foi exercitado no Windows local com `--offscreen`. Esse resultado
verifica a execução do script e não foi usado para aprovar CM3 ou CM5 de 2 GB.

Antes de adotar outro módulo, medir também voz e gravação contínua com o
aparelho, verificar perdas de quadros e observar temperatura/consumo com caixa
fechada. A migração será justificada por resultados e custo entregue.

## Fontes consultadas

- [CM5, tabela oficial novembro/2026](https://pip-assets.raspberrypi.com/categories/944-raspberry-pi-compute-module-5/documents/RP-008181-DS-13-cm5-product-brief.pdf)
- [CM4, tabela oficial julho/2026](https://pip-assets.raspberrypi.com/categories/634-raspberry-pi-compute-module-4/documents/RP-008169-DS-8-cm4-product-brief.pdf)
- [Radxa CM3, produto e interfaces](https://radxa.com/products/cm/cm3/)
- [Radxa CM3, documentação e aviso de compatibilidade de pinagem](https://docs.radxa.com/en/som/cm/cm3/getting-started/introduction)
- [Cotação LEDXess do RM116-D2E16W0](https://www.ledxess.de/Radxa-CM3-Model-A-Rock3-RK3566-Compute-module-2GB-RAM-/16GB-EMMC-no-Wifi-RM116-D2E16W0)
- Requisitos locais: `pyproject.toml`, `src/prisma/core/speech.py` e `docs/analyzer/especificacao-metrologica.md`.
