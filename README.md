<div align="center">

<img src="docs/images/banner.svg" alt="PRISMA" width="100%">

### Plataforma de Registro, Instrumentação, Sinais, Medição e Análise

Analisador de energia trifásico em português: tensões, correntes, potências, FP, energia, demanda,<br>
formas de onda, fasores e harmônicas. O **PRISMA ANALYZER** usa ESP32-S3 com 2× ADS131M08 e a tela CrowPanel 7" (ESP32-P4),<br>
medição pelo método da IEC 61000-4-30 classe S.

[![Testes PRISMA](https://github.com/frahncky/PRISMA/actions/workflows/ci.yml/badge.svg)](https://github.com/frahncky/PRISMA/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/downloads/)
[![PySide6](https://img.shields.io/badge/UI-PySide6-41CD52?logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)
![Versão](https://img.shields.io/badge/vers%C3%A3o-0.2.0-6f42c1)
![Plataforma](https://img.shields.io/badge/Windows-11-0078D4?logo=windows&logoColor=white)
![Hardware](https://img.shields.io/badge/ESP32--S3%20%2B%20P4-2%C3%97%20ADS131M08-e35d6a)

**[Linha de produtos](#-linha-de-produtos-prisma)** ·
**[Começar](#-começar-em-1-minuto)** ·
**[Recursos](#-recursos)** ·
**[Hardware](#-hardware)** ·
**[Estado](#-estado-do-projeto)** ·
**[Documentação](#-documentação)**

<br>

<img src="docs/images/prisma-demo.png" alt="Interface do PRISMA em modo demonstração: quadro de medições por fase e trifásico, frequência, THD, energia, desequilíbrio, osciloscópio, fasores e harmônicas" width="92%">

<sub>Captura real do aplicativo em modo demonstração · sinais sintéticos</sub>

</div>

<br>

> [!NOTE]
> **Protótipo v0.2.0.** Abre em modo demonstração e funciona sem aparelho. O firmware do PRISMA ANALYZER compila e o núcleo de medição foi testado no PC com sinais simulados; ainda não foi gravado num ESP32-S3 nem calibrado. A placa de bancada anterior (DEMOEM / ColdFire) saiu para um repositório próprio; o app ainda fala com ela.

## 🧭 Linha de produtos PRISMA

O PRISMA é planejado como uma família de instrumentos com tela touch e identidade visual comum: **VOLT, AMP, POWER, ENERGY, MULTI e ANALYZER**. O ANALYZER é o modelo topo de linha e o único em desenvolvimento.

<p align="center">
  <img src="docs/images/linha-produtos.svg" alt="Família PRISMA de instrumentos de medição elétrica com touchscreen" width="100%">
</p>

Catálogo em [linha de produtos](docs/linha-produtos.md). A
[arquitetura atual](docs/analyzer/decisao-baixo-custo.md) usa um ESP32-S3 de
medição com dois ADS131M08 e, como interface, a tela Elecrow CrowPanel Advance
7" (ESP32-P4, 1024 × 600, com um ESP32-C6 para Wi-Fi e MQTT). As revisões
anteriores (Raspberry Pi 5, CM5, STM32) ficam no histórico do Git, na tag
`antes-reorganizacao`.

## ⚡ Começar em 1 minuto

```powershell
git clone https://github.com/frahncky/PRISMA.git
cd PRISMA
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m prisma
```

Requer **Windows 11** e **Python 3.11+**. O app abre direto em demonstração: 2400 amostras/s, três fases de 127 V RMS a 60 Hz e 2,5 % de 3ª harmônica na fase A.

Com o aparelho (USB ou rede):

```powershell
.\.venv\Scripts\python.exe -m prisma --port COM4 --connect
.\.venv\Scripts\python.exe -m prisma --port prisma.local --connect
.\.venv\Scripts\python.exe -m prisma --last          # reusa a última porta, perfil e monitor
.\.venv\Scripts\python.exe -m prisma --ligacao mono   # experimento monofásico (bi, tri); também no seletor do topo
.\.venv\Scripts\python.exe -m prisma --painel --screen 2   # painel touch em tela cheia no 2º monitor (ou F10)
.\scripts\criar_atalho.ps1                             # atalho "PRISMA" na área de trabalho
```

Pela rede (Wi-Fi), sem cabo entre o aparelho e a tela: o app conecta no ANALYZER (`prisma.local`, porta TCP 3333) ou na ponte do PC, que serve uma porta serial em TCP. Na lista de portas, escolha **Gateway na rede…**, ou passe o endereço:

```powershell
uv run python scripts\ponte_tcp.py COM3                 # neste PC: a serial COM3 na porta TCP 3333
uv run python scripts\ponte_tcp.py --demo               # sem placa: demonstração de 6 canais pela rede
.\.venv\Scripts\python.exe -m prisma --port 192.168.0.20:3333 --connect --painel   # em outro PC ou na tela
```

O app reconecta sozinho se o Wi-Fi cair. Pela rede só passam os comandos de identificar, de rajada e de autocalibração; a atualização de firmware continua local ([protocolo](docs/protocolo.md#pela-rede-tcp)).

## ✨ Recursos

<table>
  <tr>
    <td width="33%" valign="top">
      <h3>📈 Medições</h3>
      Quadro de multimedidor por fase e trifásico (V, tensão de linha, I, P, Q, S, FP Indut./Capac.), osciloscópio Va/Vb/Vc, fasores com a fase A em 0°, harmônicas até h15 com THD, desequilíbrio e sequência de fases.
    </td>
    <td width="33%" valign="top">
      <h3>🔋 Energia e demanda</h3>
      Energia ativa importada/exportada e reativa, demanda de 15 min e máxima com horário, mínimos e máximos por fase. Calibração ganho/offset por canal.
    </td>
    <td width="33%" valign="top">
      <h3>📡 Aquisição serial</h3>
      JSON por linha via COM, perfis por placa, plugins de protocolo (JSON/CSV) e diagnóstico USB/serial do Windows.
    </td>
  </tr>
  <tr>
    <td valign="top">
      <h3>💾 Histórico</h3>
      Registro CSV contínuo e sessões SQLite com filtro temporal e exportação, sempre com origem e coeficientes de calibração.
    </td>
    <td valign="top">
      <h3>🔧 Build e gravação</h3>
      Projetos JSON com toolchain configurável, log, mapa de memória, hash do artefato e confirmação antes de gravar. Build CodeWarrior por linha de comando.
    </td>
    <td valign="top">
      <h3>📝 Editor e relatórios</h3>
      Editor de firmware C (<code>.c</code>/<code>.h</code>) e relatório HTML autossuficiente da análise, pronto para imprimir em PDF.
    </td>
  </tr>
</table>

<p align="center">
  <img src="docs/images/prisma-painel.png" alt="Painel touch em tela cheia: visão geral com valores por fase, indicadores, formas de onda, fasores e harmônicas" width="92%"><br>
  <sub><b>Painel touch</b> (<code>--painel</code> ou F10): Visão geral, Valores, Formas de onda, Fasores e harmônicas, Energia e demanda e Tendências, com alvos grandes para toque</sub>
</p>

<p align="center">
  <img src="docs/images/painel-1280x800-visao-geral.png" alt="Painel touch em 1280×800: quadro de valores por fase, indicadores, tensões, fasores e harmônicas numa tela só" width="70%"><br>
  <sub><b>Tela de referência: 10,1" com 1280×800, IPS e toque capacitivo.</b> O painel cabe inteiro, sem rolagem: o layout pede no mínimo 1179×636, ou 1179×688 com a faixa de avisos, que junta conexão e alertas numa faixa só. <a href="docs/images/painel-1280x800-todas.png">Ver as seis abas nesse tamanho</a> · <a href="docs/images/painel-1280x800-faixa-visao-geral.png">com a faixa de avisos</a></sub>
</p>

<table>
  <tr>
    <td align="center" width="50%"><img src="docs/images/painel-1280x720-visao-geral.png" alt="Painel touch em 1280×720: visão geral com valores por fase, indicadores, formas de onda, fasores e harmônicas"><br><sub>Visão geral</sub></td>
    <td align="center" width="50%"><img src="docs/images/painel-1280x720-valores.png" alt="Painel touch em 1280×720: aba Valores com doze blocos, números do mesmo tamanho e sem corte"><br><sub>Valores: os números diminuem juntos até caber</sub></td>
  </tr>
</table>

<p align="center">
  <sub><b>Tela de 7" (1280×720, Touch Display 2 deitada):</b> as seis abas cabem sem rolagem, também com a faixa de avisos. As outras: <a href="docs/images/painel-1280x720-formas-de-onda.png">Formas de onda</a> · <a href="docs/images/painel-1280x720-fasores-harmonicas.png">Fasores e harmônicas</a> · <a href="docs/images/painel-1280x720-energia-demanda.png">Energia e demanda</a> · <a href="docs/images/painel-1280x720-tendencias.png">Tendências</a></sub>
</p>

<table>
  <tr>
    <td align="center" width="50%"><img src="docs/images/painel-1280x720-faixa-visao-geral.png" alt="Painel touch em 1280×720 com a faixa de avisos: conexão perdida, THD da fase A em 11,8 % e desequilíbrio de 4,07 %"><br><sub>Visão geral com a faixa de avisos</sub></td>
    <td align="center" width="50%"><img src="docs/images/painel-1280x720-faixa-valores.png" alt="Aba Valores em 1280×720 com a faixa de avisos: THD e desequilíbrio acima do limite do PRODIST"><br><sub>Valores com a faixa de avisos</sub></td>
  </tr>
</table>

<p align="center">
  <sub><b>Faixa de avisos na tela de 7":</b> conexão perdida (amarelo) e alertas de medição (vermelho) dividem uma faixa só, acima das abas. Com alerta, a moldura fica vermelha. Um texto longo quebra em duas linhas, sem separar número e unidade, e as abas continuam sem rolagem. Situação simulada: sinais sintéticos com THD alto e tensões desequilibradas, e a placa de rede caída.</sub>
</p>

<table>
  <tr>
    <td align="center" width="50%"><img src="docs/images/prisma-analise.png" alt="Configuração de análise e tabela de potências por fase"><br><sub>Análise, calibração e potências AC</sub></td>
    <td align="center" width="50%"><img src="docs/images/prisma-build.png" alt="Compilação com hash do artefato e mapa de memória"><br><sub>Build com hash e mapa de memória</sub></td>
  </tr>
</table>

## 🧩 Como tudo se conecta

```mermaid
flowchart LR
    S["Divisores de tensão<br/>e sensores de corrente"] --> A["2× ADS131M08<br/>24 bits · 16 kSPS<br/>(tensão isolada)"]
    A -->|"SPI"| B["ESP32-S3<br/>medição IEC 61000-4-30 classe S"]
    B -.->|"UART · linhas pq_*"| H["📟 CrowPanel 7&quot; P4<br/>(interface; C6: Wi-Fi e MQTT)"]
    B -.->|"USB-C · linhas pq_*"| P["🖥️ App PRISMA no PC"]
    B -.->|"Wi-Fi · TCP 3333"| P
```

<sub>Tracejado: código publicado e testado no PC, ainda sem teste físico. Protocolo em [docs/analyzer/protocolo.md](docs/analyzer/protocolo.md).</sub>

## 🔌 Hardware

<p align="center">
  <img src="hardware/analyzer/placa_principal/3d.png" alt="Placa principal rev G em 3D: ilha isolada da rede no canto de baixo à esquerda, com os pads dos cinco bornes na borda, ESP32-S3 em cima, alimentação à direita e quatro conectores M8 embaixo" width="80%"><br>
  <sub>Placa principal rev G (176,9 × 104 mm), vista pela face dos componentes. Fica atrás da tela, com o mesmo contorno dela; os bornes de tensão vão soldados na borda de baixo da ilha.</sub>
</p>

| PRISMA ANALYZER | |
| --- | --- |
| **Medição** | [Placa principal](hardware/analyzer/placa_principal/LEIAME.md) rev G: 2× ADS131M08 (24 bits, 16 kSPS), lado de tensão numa ilha isolada (CAT III 300 V) com bornes Cliff FCR7370 soldados ([REV_G](hardware/analyzer/placa_principal/REV_G.md)), V1 V2 V3 VPE e I1 I2 I3 IN por pinças com M8 (TC ou Rogowski, identificadas) |
| **Processamento** | ESP32-S3 soldado na placa: janelas de 10/12 ciclos, agregações, eventos e frequência de 10 s ([firmware](firmware/analyzer_esp32s3/README.md)) |
| **Tela** | Elecrow CrowPanel Advance 7" ESP32-P4 V2.0, 1024 × 600, touch ([firmware da HMI](firmware/hmi_esp32p4/README.md)); o ESP32-C6 dela cuida do Wi-Fi, do MQTT e das atualizações |
| **Alimentação** | Na placa: USB-C, carregador BQ25895 e pack 1S2P 18650 (≈ 2 h), boost de 5 V para a tela, relógio DS3231 ([REV_F](hardware/analyzer/placa_principal/REV_F.md); sem mudança na rev G) |
| **Saída** | Linhas JSON `pq_*` pela UART da tela, pela USB-C no PC ou pela rede ([protocolo](docs/analyzer/protocolo.md)) |

> [!WARNING]
> Nunca ligue tensão de rede direto ao ADC ou aos pinos do microcontrolador. Medições reais exigem transdutores **isolados** e condicionamento. Sem calibração rastreável, os valores exibidos são estimativas.

Guias: [especificação metrológica](docs/analyzer/especificacao-metrologica.md) · [protocolo do ANALYZER](docs/analyzer/protocolo.md) · [firmware do ANALYZER](firmware/analyzer_esp32s3/README.md) · [esquemas e PCBs](hardware/analyzer/ferramentas/README.md)

## 🗺️ Estado do projeto

| Entrega | Estado |
| --- | --- |
| Interface, instrumentos e editor em demonstração | ✅ Pronto |
| Análise local: frequência, janelas, harmônicas, potência, calibração | ✅ Pronto em software |
| Histórico CSV / SQLite e relatórios | ✅ Pronto |
| Núcleo de medição classe S (IEC 61000-4-30) | ✅ Testado no PC com sinais simulados |
| Firmware ESP32-S3 do ANALYZER e protocolo `pq_*` com o app | 🧪 Compila no PlatformIO; cadeia testada no PC; não gravado num ESP; falta a parte da rev F (bateria, relógio, tela) |
| Placa principal rev G, atrás da CrowPanel, e caixa impressa | 🧪 Esquema e PCB gerados (ERC e DRC limpos), ilha isolada sem ranhura, bornes soldados na placa; caixa de 47,6 mm conferida contra as placas; falta a revisão manual, a amostra dos bornes e imprimir |
| Firmware da HMI (CrowPanel P4) e da rede (C6) | 🧪 Interface no P4 em andamento; [firmware do C6](firmware/rede_esp32c6/README.md) (Wi-Fi, MQTT/TLS, NTP, enlace SDIO) com a lógica testada no PC, sem compilar no ESP-IDF; falta o lado do P4 |
| Calibração rastreável e homologação física | ⏳ Pendente |
| DEMOEM / ColdFire e gateway antigo | 📦 Saíram para um repositório próprio |

Detalhes por fase no [roadmap](docs/roadmap.md) e no [histórico de versões](CHANGELOG.md).

<details>
<summary><b>💾 Registrar amostras em CSV e SQLite</b></summary>

<br>

Com o modo demo ativo ou a serial recebendo amostras, use **Aquisição → Iniciar registro CSV…**. O arquivo traz `t_s`, `va_V`, `vb_V`, `vc_V`, `ia_A`, `ib_A`, `ic_A` e `origem` (UTF-8, vírgula como separador, ponto decimal). O registro continua além da janela dos gráficos sem manter tudo em memória e é encerrado ao trocar de fonte, desconectar ou fechar o app.

Em **Dados e dispositivos → Iniciar histórico SQLite…**, as sessões ficam no mesmo banco; **Consultar histórico SQLite…** exporta uma sessão inteira ou filtrada por tempo para CSV.

</details>

<details>
<summary><b>📐 Análise e relatórios</b></summary>

<br>

Na aba **Análise**, escolha 50 Hz, 60 Hz ou automático (40–70 Hz), janela retangular/Hann e a referência dos fasores. Clique na ponta de um fasor para inspecioná-lo. As harmônicas exibidas ficam sempre abaixo de Nyquist, conforme o maior intervalo entre amostras.

Na demonstração, as correntes são de 5 A RMS com FP 0,9. Na serial, as potências exigem `ia`, `ib` e `ic` sincronizadas. Métodos e limites em [instrumentação](docs/instrumentacao.md).

</details>

<details>
<summary><b>🔧 Compilação, gravação e depuração</b></summary>

<br>

Abra um projeto JSON na aba **Build / depuração**. Exemplos:

Os exemplos de projeto estão em `examples/` (os da DEMOEM foram com ela para o repositório próprio). A gravação exige comando configurado e confirmação explícita. O firmware do ANALYZER compila e grava pelo PlatformIO ([firmware](firmware/analyzer_esp32s3/README.md)).

</details>

<details>
<summary><b>🧱 Arquitetura e estrutura do repositório</b></summary>

<br>

A interface roda na thread principal do Qt e a leitura serial em uma `QThread` própria. O núcleo separa protocolo, buffer de amostras e cálculos.

| Camada | Tecnologia |
| --- | --- |
| Aplicativo | Python 3.11+, PySide6 |
| Gráficos | pyqtgraph |
| Processamento | NumPy |
| Comunicação | pyserial, JSON por linha |
| Qualidade | pytest, GitHub Actions |

```text
src/prisma/        app: ui/ (janela, instrumentos, editor) e core/ (protocolo, cálculos, serial)
firmware/analyzer_esp32s3/   firmware do PRISMA ANALYZER (PlatformIO): aquisição, núcleo classe S, protocolo
firmware/hmi_esp32p4/        interface na tela CrowPanel P4 (ESP-IDF, LVGL)
firmware/rede_esp32c6/       rede no C6 da CrowPanel (ESP-IDF): Wi-Fi, MQTT/TLS, NTP, SDIO com o P4
hardware/analyzer/ placa principal (placa_principal/), scripts KiCad (ferramentas/) e pinças (sensores/)
examples/          telemetria, calibração, perfis e projetos de toolchain
docs/              guias, protocolo, roadmap e imagens
scripts/           bancada do ANALYZER, ponte TCP, atalho e modelo de voz
tests/             protocolo, cálculos, núcleo e firmware compilados no PC, interface Qt
```

Mais em [arquitetura](docs/arquitetura.md).

</details>

<details>
<summary><b>🛠️ Desenvolvimento e testes</b></summary>

<br>

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Os testes cobrem protocolo, serial fragmentada, cálculos trifásicos, frequência, potência, calibração, Nyquist, SQLite, relatórios, interface Qt sem tela, firmware host compilado com GCC e o cliente GDB/MI com processos de teste. O [GitHub Actions](https://github.com/frahncky/PRISMA/actions/workflows/ci.yml) roda a suíte a cada push e pull request.

</details>

## 📚 Documentação

| | Guia | Conteúdo |
| :-: | --- | --- |
| 📏 | [Especificação metrológica](docs/analyzer/especificacao-metrologica.md) | Classe S, orçamento de incerteza, calibração, rev B |
| 📨 | [Protocolo do ANALYZER](docs/analyzer/protocolo.md) | Mensagens `pq_*`, marcas e comandos |
| ⚙️ | [Firmware do ANALYZER](firmware/analyzer_esp32s3/README.md) | Aquisição, núcleo, configuração e bancada |
| 🏛️ | [Arquitetura](docs/arquitetura.md) | Camadas do app |
| 📨 | [Protocolo serial genérico](docs/protocolo.md) | JSON por linha e quadros da DEMOEM |
| 📐 | [Instrumentação](docs/instrumentacao.md) | Frequência, harmônicas, potências, calibração |
| 🧩 | [Perfis e plugins](docs/plugins.md) | Adaptadores JSON/CSV e API de protocolos |
| 🗺️ | [Roadmap](docs/roadmap.md) | Fases e pendências físicas |

## 🔒 Licença

Nenhuma licença de uso ou redistribuição foi concedida. O projeto é proprietário.

<div align="center">

<br>

<img src="https://img.shields.io/badge/◈-PRISMA-0b1020?style=for-the-badge" alt="PRISMA">

<sub>Programar · Medir · Analisar</sub>

</div>
