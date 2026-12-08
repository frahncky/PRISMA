# PRISMA — Família de instrumentos

O PRISMA é uma família de instrumentos digitais independentes, todos planejados com display touchscreen e identidade visual comum. Cada produto terá hardware, firmware, faixa de medição e documentação adequados à sua função.

![Linha de produtos PRISMA](images/linha-produtos.svg)

## Catálogo proposto

| Produto | Instrumento | Escopo |
|---|---|---|
| **PRISMA VOLT** | Voltímetro | Medição de tensão AC, RMS, frequência e tensões de fase/linha conforme versão |
| **PRISMA AMP** | Amperímetro | Medição de corrente por fase, com sensores/TCs compatíveis |
| **PRISMA POWER** | Wattímetro | Potências ativa, reativa e aparente e fator de potência |
| **PRISMA ENERGY** | Medidor de energia | Energia ativa/reativa, importação/exportação e demanda |
| **PRISMA MULTI** | Multimedidor | Monitoramento integrado de V, A, W, var, VA, FP, Hz e energia |
| **PRISMA ANALYZER** | Medidor, analisador e plataforma inteligente | Medição completa, qualidade de energia, histórico local, NILM local e servidor, touchscreen e OTA |

**PRISMA ANALYZER é o modelo topo de linha.** Ele reúne as funções de medição, análise e qualidade de energia, além de armazenamento, algoritmos NILM e sincronização com servidor. Não haverá um PRISMA QUALITY separado na primeira versão: qualidade de energia faz parte do ANALYZER.

## PRISMA ANALYZER

> [!WARNING]
> **Proposta substituída (2026-12-07).** O ANALYZER em desenvolvimento usa ESP32-S3 com 2× ADS131M04: ver o [firmware](../firmware/analyzer_esp32s3/README.md), as [placas](../hardware/PRISMA%20ANALYZER/) e a [especificação metrológica](analyzer/especificacao-metrologica.md). O texto abaixo, com STM32H753 e ADE9430, fica só como registro.

A arquitetura de hardware desta proposta está documentada em [cad/prisma-analyzer/README.md](../cad/prisma-analyzer/README.md), com [diagrama de blocos](../cad/prisma-analyzer/architecture.svg).

Características planejadas:
- ADE9430 para metrologia polifásica e aquisição de indicadores de qualidade de energia.
- STM32H753IIT6 como processador principal.
- SDRAM externa para buffers, interface gráfica e inferência local.
- eMMC industrial para histórico, eventos, modelos e pacotes de atualização.
- NILM local no equipamento e análises mais pesadas/treinamento no servidor.
- Tela touchscreen, Ethernet, Wi-Fi e RS-485 conforme revisão.
- OTA autenticado para firmware e modelos.

A arquitetura não representa hardware fabricado, testado ou certificado. Entradas, sensores, classe de medição, categoria de instalação, isolamento, retenção de dados e seleção final de componentes ainda precisam de especificação e validação.

## Plataforma e identidade comum

- Identidade visual baseada no símbolo oficial em `src/prisma/ui/assets/prisma.svg`.
- Interface touchscreen com linguagem visual compartilhada.
- Protocolo de comunicação, configuração, registro e diagnóstico padronizados.
- Blocos de alimentação, comunicação e atualização reutilizáveis quando fizer sentido.
- Projetos KiCad independentes por produto, mantendo bibliotecas e regras de design em comum.

## Etapas de desenvolvimento

1. Definir requisitos elétricos, ambientais e metrológicos por modelo.
2. Desenvolver primeiro a plataforma comum de display, alimentação e comunicação.
3. Projetar front-ends de tensão e corrente de acordo com sensores e categoria de instalação.
4. Validar aquisição sincronizada, calibração e qualidade de energia.
5. Implementar histórico, OTA e NILM conforme capacidade de cada equipamento.
6. Validar segurança, EMC, precisão e documentação de conformidade por produto.

## Relação com o projeto existente

O aplicativo desktop PRISMA, a integração experimental com DEMOEM / ColdFire MCF51EM256, a interface AFE-LV A0 e o gateway ESP32-S3 permanecem como parte do histórico técnico e da plataforma de desenvolvimento. Eles não devem ser apresentados como hardware já validado ou certificado para os novos instrumentos.

A AFE-LV A0 é uma interface de baixa tensão em desenvolvimento; não é uma entrada pronta para conexão direta à rede elétrica. Cada novo produto terá revisão de segurança, isolamento e condicionamento antes de fabricação ou ensaio com tensão perigosa.
