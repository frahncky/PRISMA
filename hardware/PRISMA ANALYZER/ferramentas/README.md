# Ferramentas do PRISMA ANALYZER (KiCad 10)

Scripts que geram os esquemas e as PCBs das placas [02_medição](../02_medição/LEIAME.md), [03_adaptador_m8](../03_adaptador_m8/LEIAME.md) e [04_audio](../04_audio/LEIAME.md). Cada placa tem dois scripts, `esquema_0X.py` e `placa_0X.py`, e uma pasta no projeto com o resultado instalado: esquema, PDF e PCB. A placa 02 está na rev F (a placa única, atrás da tela CrowPanel P4, com o contorno dela); a rev A fica no histórico do Git, na tag `placas-rev-a`.

A placa 01 (alimentação, rev B) foi arquivada em 2026-12-11 em [arquivo/analyzer_placa_01](../../../arquivo/analyzer_placa_01/README.md), junto com os scripts que só ela usava (`esquema_01.py`, `placa_01.py`, `cobre_fixo_01.py`, `alargar.py`, `ajustes.py`, `lacos_boost.py`). Na rev C, o carregador e a bateria são de um UPS comprado.

**Atenção:** os scripts geram tudo do zero. Edição feita à mão no KiCad, no esquema ou na PCB, se perde na próxima instalação. Por isso:

- `gerar_pcb.py` trabalha em `ferramentas/saida/<placa>/` e só copia o resultado para a pasta da placa com `--instalar`, e só se o DRC estiver limpo. Depois da instalação, a `saida/<placa>/` fica só com o que não está no projeto: a rota do Freerouting, a netlist, os relatórios de DRC, os registros (`fontes.json`, `instalado.json`) e a fabricação. Cada geração nova apaga os dois registros e a `fabricacao/` da anterior: rode o `fabricar.py` de novo depois de instalar. A versão anterior da placa fica no histórico do Git.
- Mude a placa pelos scripts, não pelo KiCad. Se um dia a PCB passar a ser editada à mão, o caminho normal passa a ser **Ferramentas → Atualizar PCB a partir do esquema**, e não estes scripts.

## Requisitos

| O quê | Para | Configuração |
|---|---|---|
| KiCad 10 | tudo (símbolos, footprints, `kicad-cli`, Python com `pcbnew`) | `KICAD_DIR` (padrão `C:/Program Files/KiCad/10.0`) |
| Java 17+ e [Freerouting](https://github.com/freerouting/freerouting) 2.x | roteamento | `FREEROUTING_JAR` = caminho do `.jar` |
| Python 3.11+ | esquemas e `gerar_pcb.py` | — |

## Uso

```powershell
cd "hardware/PRISMA ANALYZER/ferramentas"
$env:FREEROUTING_JAR = "C:/caminho/freerouting-2.6.0.jar"

python gerar_pcb.py 02                 # gera esquema e PCB em saida/02_medição/ e mostra o DRC
python gerar_pcb.py 02 --instalar      # gera e, com DRC limpo, copia esquema, PDF e PCB para 02_medição/
python gerar_pcb.py 03                 # placa 03: adaptador dos M8
python gerar_pcb.py 04                 # placa 04: áudio do Pi (I2S)
python fabricar.py 02                  # Gerber, BOM, posição e PDF de montagem da placa gerada

python esquema_02.py saida/teste.kicad_sch   # só o esquema, onde você mandar
```

`gerar_pcb.py` leva alguns minutos na placa 02, quase tudo no Freerouting. As etapas são:

1. **Projeto de trabalho:** o esquema, gerado por `esquema_0X.py`, e uma cópia do `.kicad_pro` com as net classes e as regras de `CLASSES`, `PADROES` e `REGRAS` (e, na placa 02, o `.kicad_dru` com a folga de 3 mm da alta tensão).
2. **Montagem (`placa_0X.py`):** a netlist sai do `kicad-cli`. O script carrega os footprints e liga os pads às redes. Também posiciona cada peça pela tabela `P` (mm a partir do canto superior esquerdo), desenha contorno e furos M3, cria os planos internos e exporta o DSN. Se o posicionamento tiver erro de DRC (sobreposição, curto), o processo para aqui.
3. **Roteamento:** Freerouting, sem interface. Depois `rota.py` importa o SES e enche o GND das camadas externas. Na placa 02, o GND fica separado em GND_ISO e GND, sem cruzar a barreira.
4. **`potencia.py`:** na placa 02, vias de costura de GND e GND_ISO ao lado dos capacitores e CIs. Cada via é testada contra colisão, e as que o DRC recusar são removidas. Nas placas 03 e 04 (2 camadas) não faz nada.
5. **`serigrafia.py`:** cada referência vai para perto da peça, sem cobrir pad, outra serigrafia nem a borda (0,8 mm de altura, traço 0,15 mm). Sem lugar livre, ela vai para a F.Fab e continua no desenho de montagem.
6. **DRC final**, com paridade do esquema.

Depois, `python fabricar.py 02` (ou `03`, `04`) lê o esquema e a PCB da pasta da placa e grava em `saida/<placa>/fabricacao/` o `.zip` de Gerber + furação (Excellon, mm, PTH/NPTH separados), `bom.csv` agrupado por valor e footprint, `posicao.csv` (mm, para montagem automática) e `montagem.pdf` (F.Fab + serigrafia, com todas as referências). Ele confere três coisas e recusa a placa, listando os arquivos, se alguma falhar:

- o `drc_final.json` está limpo;
- nenhuma fonte mudou depois da geração: o `fontes.json` guarda o sha256 de cada arquivo de que a placa depende (o `gerar_pcb.py`, os scripts de cada etapa e os módulos locais que eles importam, o `esquema_0X.py` e o `.kicad_pro`);
- o esquema e a PCB da pasta da placa são os da última instalação (`instalado.json`). Isso pega uma edição feita no KiCad e uma geração nova feita sem `--instalar`.

Em qualquer recusa, o caminho é `gerar_pcb.py <placa> --instalar`. Enquanto houver itens **[conferir]** na documentação da placa, esses arquivos são de rascunho.

## Arquivos

| Arquivo | Roda com | O que faz |
|---|---|---|
| `kicad_env.py` | — | caminhos do KiCad e do Freerouting |
| `sch_lib.py` | Python | símbolos das bibliotecas do KiCad, fios, rótulos, GND, PWR_FLAG e escrita do `.kicad_sch` |
| `esquema_02.py` | Python | placa 02 rev F ([LEIAME](../02_medição/LEIAME.md)), e o símbolo do LT5400 em `PRISMA.kicad_sym`; posições em `placa_02.py` |
| `esquema_03.py` | Python | placa 03, adaptador dos M8 ([LEIAME](../03_adaptador_m8/LEIAME.md)), e o footprint do M8 em `PRISMA.pretty`; PCB com `gerar_pcb.py 03` (posições em `placa_03.py`) |
| `esquema_04.py` | Python | placa 04, áudio do Raspberry Pi 5 ([LEIAME](../04_audio/LEIAME.md)): MAX98357A e ICS-43434 no I2S; PCB com `gerar_pcb.py 04` (posições em `placa_04.py`) |
| `gerar_pcb.py` | Python | orquestra as etapas acima |
| `placa_02.py` … `placa_04.py` | Python do KiCad | montagem e posicionamento de cada placa |
| `rota.py` | Python do KiCad | importa a rota e enche o GND externo |
| `potencia.py` | Python do KiCad | vias de costura (placa 02) |
| `serigrafia.py` | Python do KiCad | posição das referências na serigrafia |
| `preencher.py` | Python do KiCad | preenche as zonas de novo numa sessão nova, antes do DRC final (tira o cobre isolado) |
| `fabricar.py` | Python | Gerber, furação, BOM, posição e PDF de montagem de uma placa já gerada |
| `vitrine.py` | Python | render 3D (`3d.png`) das PCBs instaladas nas pastas das placas. As vistas da caixa montada ([caixa/vitrine.scad](../caixa/vitrine.scad)) eram da caixa da rev B, com a placa 01, e saíram do script em 2026-12-11 (versão anterior no commit `0bc2844`) |

## Decisões que estão no código

- **Folga mínima global de 0,1 mm** (`REGRAS` em `gerar_pcb.py`). Veio da placa 01 (FETs VSON com pads a 0,14 mm). As net classes das placas atuais pedem 0,15 mm ou mais.
- **Barreira (placa 02).** Na rev F, a rede fica numa ilha cercada por um fosso de 7,2 mm, sem ranhura. `XB`, `YB`, `BAR` e `R_ILHA` em `placa_02.py` definem a ilha, o fosso (área de regra "barreira de isolação" em todas as camadas) e os planos da In1/In2. `rota.py` copia para as faces de fora os contornos de GND e GND_ISO da In1 e confere que todo pad de GND_ISO cai na ilha; não há valor repetido para manter igual.
