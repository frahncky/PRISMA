# Arquitetura do PRISMA

O PRISMA separa quatro camadas:

1. Interface Windows em PySide6: editor C, osciloscópio, fasores e harmônicas.
2. Processamento NumPy: RMS, extração fasorial e harmônicos.
3. Aquisição: geração de sinais sintéticos (DEMO) ou porta serial COM com JSON.
4. Aparelho: o **PRISMA ANALYZER** mede ele mesmo e manda grandezas prontas.

Qt roda na thread principal; aquisição serial em QThread. Para altas taxas, implementar processamento em worker e decimação.

## PRISMA ANALYZER

O aparelho tem a placa 01 (alimentação: BQ25798, bateria 1S), a placa 02 (medição: 2× ADS131M04 de 24 bits, lado de tensão isolado) e um ESP32-S3. O ESP32-S3 lê os ADCs a 16 kSPS e calcula tudo pelo método da IEC 61000-4-30 classe S ([especificação](analyzer/especificacao-metrologica.md)): janelas de 10/12 ciclos, agregações de 150/180 ciclos, 10 min e 2 h, eventos e frequência de 10 s. O app (no PC ou num Raspberry) recebe essas grandezas pela USB ou pelo Wi-Fi ([protocolo](analyzer/protocolo.md)) e só exibe, registra e acumula. Quando o aparelho para de mandar janelas, o app volta à análise local das amostras.

O firmware está em [`firmware/analyzer_esp32s3/`](../firmware/analyzer_esp32s3/README.md). A placa de bancada anterior (DEMOEM / ColdFire MCF51EM256), o gateway ESP32-S3 que a acompanhava e o bootloader estão [arquivados](../arquivo/demoem/README.md). O app ainda entende o protocolo deles.

**Limite de segurança:** os valores são estimativas até que o aparelho seja calibrado contra um padrão rastreável.

## Entregas de software v0.2

- `core/history.py`: sessões SQLite e exportação incremental com filtro temporal.
- `core/calibration.py`: transformação de entrada por canal, antes do buffer e do registro.
- `core/measurement.py`: estimação de frequência, ajuste harmônico ponderado, RMS e potência AC.
- `core/devices.py`: perfis declarativos de protocolo/baud e inventário de portas.
- `core/reports.py`: relatório HTML autossuficiente com condições e origem da análise.
- `core/toolchain.py`: projetos, `QProcess` assíncrono, digest e cliente GDB/MI.
- `ui/features.py`: controles de análise, histórico, estados de hardware e desenvolvimento.
- `core/analyzer.py`: mensagens `pq_*` do PRISMA ANALYZER.

Os perfis selecionam PRISMA JSON v1 ou plugins instalados no grupo `prisma.protocols`. A distribuição inclui um plugin CSV trifásico; novos adaptadores são carregados apenas ao selecionar o perfil. Drivers para outros enquadramentos e protocolos proprietários exigem implementação específica. A gravação delega ao executável explicitamente configurado; o aplicativo não implementa o protocolo proprietário BDM nem distribui ferramentas do fabricante. O cliente GDB/MI exige servidor compatível e ainda precisa de validação com o ColdFire da bancada.

CSV e SQLite recebem amostras aceitas já calibradas. Troca de fonte/calibração encerra o registro e limpa a janela. SQLite confirma as transações a cada atualização da interface e no encerramento; uma queda abrupta pode perder a última transação. A gravação e o ajuste ainda rodam na thread de interface: taxas elevadas precisam de medição de desempenho e eventual extração para workers antes de homologação.
