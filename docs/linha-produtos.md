# PRISMA — Linha de produtos

O PRISMA evolui de um projeto centrado em um analisador trifásico para uma **família de instrumentos digitais de medição elétrica**. Cada produto será um equipamento independente, com display touchscreen, hardware específico para sua função e identidade visual comum.

![Linha de produtos PRISMA](images/linha-produtos.svg)

## Catálogo planejado

| Produto | Instrumento | Escopo inicial |
|---|---|---|
| **PRISMA VOLT** | Voltímetro | Medição de tensão AC, RMS, frequência e, conforme a versão, tensões de fase e linha |
| **PRISMA AMP** | Amperímetro | Medição de corrente AC com entradas para sensores/TCs compatíveis |
| **PRISMA POWER** | Wattímetro | Potências ativa, reativa e aparente, fator de potência |
| **PRISMA ENERGY** | Medidor de energia | Energia ativa e reativa, importação/exportação e demanda |
| **PRISMA ANALYZER** | Analisador de energia | Aquisição sincronizada, formas de onda, fasores, potências e harmônicas |
| **PRISMA QUALITY** | Monitor/analisador de qualidade | Indicadores de qualidade, harmônicas, THD e eventos conforme a classe de desempenho definida |
| **PRISMA MULTI** | Multimedidor | Combinação configurável de grandezas V, A, W, var, VA, FP, Hz e energia |

Os nomes são nomes de trabalho da família e podem ser ajustados antes do lançamento comercial.

## Princípios comuns

- **Display em todos os equipamentos:** touchscreen colorido como interface local principal.
- **Identidade visual unificada:** símbolo oficial PRISMA, tipografia, cores, ícones e linguagem de interface consistentes.
- **Produtos independentes:** cada instrumento deve cumprir sua função sem depender de outro equipamento da família.
- **Eletrônica específica:** cada modelo terá seu próprio projeto KiCad, BOM, PCB, conectores, condicionamento e firmware de aquisição.
- **Plataforma de software compartilhada:** componentes reutilizáveis para interface, configuração, registro, diagnóstico, comunicação e atualização.
- **Conectividade por versão:** Wi-Fi, Ethernet e RS-485 serão definidos conforme aplicação, custo, isolamento e requisitos de instalação.
- **OTA segura:** atualização autenticada, integridade do pacote, controle de versão e mecanismo de recuperação. A disponibilidade será declarada por modelo somente após implementação e ensaios.
- **Calibração e rastreabilidade:** cada instrumento terá procedimento de calibração, coeficientes identificados por canal e registro de versão.

## Arquitetura de hardware no KiCad

Estrutura proposta para os projetos eletrônicos:

```text
Hardware/
├── Platform/
│   ├── Display_Touch/
│   ├── Main_Controller/
│   ├── Power_Supply/
│   └── Communication/
├── PRISMA_VOLT/
├── PRISMA_AMP/
├── PRISMA_POWER/
├── PRISMA_ENERGY/
├── PRISMA_ANALYZER/
├── PRISMA_QUALITY/
└── PRISMA_MULTI/
```

A plataforma compartilhada deve ser modular, mas não obriga todos os modelos a usar a mesma PCB. O objetivo é reutilizar blocos validados — alimentação, display, comunicação, armazenamento e programação — mantendo front-ends analógicos e circuitos metrológicos adequados a cada produto.

## Requisitos técnicos transversais

1. Definir grandezas, faixas de entrada, frequência nominal e condições ambientais por modelo.
2. Definir arquitetura de sensores, transformadores de corrente/tensão, isolamento e proteção.
3. Definir ADC/metrology IC, sincronismo de canais, taxa de amostragem e filtros anti-alias.
4. Elaborar esquemático, PCB, BOM, modelos 3D e plano de testes no KiCad.
5. Implementar calibração de ganho, offset e fase, com armazenamento protegido dos coeficientes.
6. Validar erro, repetibilidade, influência térmica, imunidade e segurança elétrica.
7. Definir as normas aplicáveis a cada função e classe pretendida. A conformidade não deve ser declarada antes dos ensaios e avaliações pertinentes.

## Relação com o projeto existente

O aplicativo desktop PRISMA, a integração experimental com a placa DEMOEM / ColdFire MCF51EM256, a interface AFE-LV A0 e o gateway ESP32-S3 permanecem como parte do histórico técnico e da plataforma de desenvolvimento. Eles não devem ser apresentados como hardware já validado ou certificado para todos os novos instrumentos.

A AFE-LV A0 existente é uma interface de baixa tensão em desenvolvimento; não é uma entrada pronta para conexão direta à rede elétrica. Cada novo produto terá revisão de segurança, isolamento e condicionamento antes de qualquer fabricação ou ensaio com tensão perigosa.

## Etapas de desenvolvimento sugeridas

- [ ] Congelar identidade visual e dimensões mecânicas comuns.
- [ ] Definir requisitos e especificações de cada modelo.
- [ ] Desenvolver primeiro a plataforma de display, alimentação e comunicação.
- [ ] Desenvolver e validar os front-ends de tensão e corrente.
- [ ] Implementar a cadeia metrológica sincronizada.
- [ ] Desenvolver VOLT, AMP e POWER como primeiros instrumentos independentes.
- [ ] Integrar ENERGY, MULTI, ANALYZER e QUALITY.
- [ ] Validar OTA, segurança, calibração e documentação de conformidade por modelo.

## Identidade visual oficial

O símbolo oficial é o existente em `docs/images/banner.svg`: três arcos coloridos representando as fases e uma forma de onda branca central. Não substituir por triângulos, prismas geométricos ou logotipos gerados. Novas imagens e renders devem reutilizar esse símbolo fielmente.
