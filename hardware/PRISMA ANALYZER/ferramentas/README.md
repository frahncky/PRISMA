# Ferramentas do PRISMA ANALYZER (KiCad 10)

Scripts que geram os esquemas e as PCBs das placas [01_alimentação](../01_alimentação/LEIAME.md), [02_medição](../02_medição/LEIAME.md), [03_adaptador_m8](../03_adaptador_m8/LEIAME.md) e [04_audio](../04_audio/LEIAME.md). Cada placa tem dois scripts, `esquema_0X.py` e `placa_0X.py`, e uma pasta no projeto com o resultado instalado: esquema, PDF e PCB. As placas 01 e 02 estão na rev B; a rev A fica no histórico do Git, na tag `placas-rev-a`.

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
python gerar_pcb.py 01 --instalar      # gera e, com DRC limpo, copia esquema, PDF e PCB para 01_alimentação/
python gerar_pcb.py 03                 # placa 03: adaptador dos M8
python gerar_pcb.py 04                 # placa 04: áudio do Pi (I2S)
python fabricar.py 01                  # Gerber, BOM, posição e PDF de montagem da placa gerada

python esquema_01.py saida/teste.kicad_sch   # só o esquema, onde você mandar
```

`gerar_pcb.py` leva ~2 min (placa 02) ou ~5 min (placa 01), quase tudo no Freerouting. As etapas são:

1. **Projeto de trabalho:** o esquema, gerado por `esquema_0X.py`, e uma cópia do `.kicad_pro` com as net classes e as regras de `CLASSES`, `PADROES` e `REGRAS` (e, na placa 02, o `.kicad_dru` com a folga de 3 mm da alta tensão).
2. **Montagem (`placa_0X.py`):** a netlist sai do `kicad-cli`. O script carrega os footprints e liga os pads às redes. Também posiciona cada peça pela tabela `P` (mm a partir do canto superior esquerdo), desenha contorno e furos M3, cria os planos internos e exporta o DSN. Se o posicionamento tiver erro de DRC (sobreposição, curto), o processo para aqui.
3. **Roteamento:** Freerouting, sem interface. Depois `rota.py` importa o SES e enche o GND das camadas externas. Na placa 02, o GND fica separado em GND_ISO e GND, sem cruzar a barreira.
4. **Potência, só na placa 01:**
   - `alargar.py` leva as trilhas de potência a 1,0 / 0,6 / 0,4 mm e recua onde o DRC acusar.
   - `ajustes.py` reduz a 0,2 mm o que ainda violar.
5. **`potencia.py`:**
   - Placa 01: áreas de cobre ao longo das rotas de potência.
   - Placas 01 e 02: vias de costura de GND/SYS (ou GND/GND_ISO) ao lado dos capacitores. Cada via é testada contra colisão, e as que o DRC recusar são removidas.
6. **`serigrafia.py`:** cada referência vai para perto da peça, sem cobrir pad, outra serigrafia nem a borda (0,8 mm de altura, traço 0,15 mm). Sem lugar livre, ela vai para a F.Fab e continua no desenho de montagem.
7. **DRC final**, com paridade do esquema.

Depois, `python fabricar.py 01` (ou `02`, `03`, `04`) lê o esquema e a PCB da pasta da placa e grava em `saida/<placa>/fabricacao/` o `.zip` de Gerber + furação (Excellon, mm, PTH/NPTH separados), `bom.csv` agrupado por valor e footprint, `posicao.csv` (mm, para montagem automática) e `montagem.pdf` (F.Fab + serigrafia, com todas as referências). Ele confere três coisas e recusa a placa, listando os arquivos, se alguma falhar:

- o `drc_final.json` está limpo;
- nenhuma fonte mudou depois da geração: o `fontes.json` guarda o sha256 de cada arquivo de que a placa depende (o `gerar_pcb.py`, os scripts de cada etapa e os módulos locais que eles importam, o `esquema_0X.py` e o `.kicad_pro`);
- o esquema e a PCB da pasta da placa são os da última instalação (`instalado.json`). Isso pega uma edição feita no KiCad e uma geração nova feita sem `--instalar`.

Em qualquer recusa, o caminho é `gerar_pcb.py <placa> --instalar`. Enquanto houver itens **[conferir]** na documentação da placa, esses arquivos são de rascunho.

## Arquivos

| Arquivo | Roda com | O que faz |
|---|---|---|
| `kicad_env.py` | — | caminhos do KiCad e do Freerouting |
| `sch_lib.py` | Python | símbolos das bibliotecas do KiCad, fios, rótulos, GND, PWR_FLAG e escrita do `.kicad_sch` |
| `esquema_01.py` | Python | placa 01 rev B: carregador, boosts, LDO, o RTC DS3231SN + CR2032 e o soquete do ESP32-S3-DevKitC-1 ([LEIAME](../01_alimentação/LEIAME.md)), com o footprint do soquete (e o modelo 3D do DevKit) em `PRISMA.pretty`; posições em `placa_01.py`, cobre de potência em `cobre_fixo_01.py` |
| `esquema_02.py` | Python | placa 02 rev B ([LEIAME](../02_medição/LEIAME.md)), e o símbolo do LT5400 em `PRISMA.kicad_sym`; posições em `placa_02.py` |
| `esquema_03.py` | Python | placa 03, adaptador dos M8 ([LEIAME](../03_adaptador_m8/LEIAME.md)), e o footprint do M8 em `PRISMA.pretty`; PCB com `gerar_pcb.py 03` (posições em `placa_03.py`) |
| `esquema_04.py` | Python | placa 04, áudio do Raspberry Pi 5 ([LEIAME](../04_audio/LEIAME.md)): MAX98357A e ICS-43434 no I2S; PCB com `gerar_pcb.py 04` (posições em `placa_04.py`) |
| `gerar_pcb.py` | Python | orquestra as etapas acima |
| `placa_01.py` … `placa_04.py` | Python do KiCad | montagem e posicionamento de cada placa |
| `cobre_fixo_01.py` | Python do KiCad | cobre de potência da placa 01 desenhado antes do Freerouting (vias, trilhas e zonas travadas), e as saídas apertadas do U1 que o Freerouting não fecha sozinho (PROG, REGN, ACDRV1/2, SDRV, BTST2 e ~INT, este até o DevKit) |
| `rota.py` | Python do KiCad | importa a rota e enche o GND externo |
| `alargar.py`, `ajustes.py` | Python do KiCad | largura das trilhas de potência (placa 01) |
| `potencia.py` | Python do KiCad | áreas de cobre de potência e vias de costura |
| `serigrafia.py` | Python do KiCad | posição das referências na serigrafia |
| `preencher.py` | Python do KiCad | preenche as zonas de novo numa sessão nova, antes do DRC final (tira o cobre isolado) |
| `fabricar.py` | Python | Gerber, furação, BOM, posição e PDF de montagem de uma placa já gerada |
| `lacos_boost.py` | Python do KiCad | mede os laços SW → indutor e VOUT → 100 nF dos boosts (diagnóstico) |
| `vitrine.py` | Python | imagens de como o aparelho vai ficar: render 3D das PCBs instaladas nas pastas das placas e a caixa montada com elas ([caixa/vitrine.scad](../caixa/vitrine.scad)); pede o KiCad e o OpenSCAD |

## Decisões que estão no código

- **Trilhas a 0,2 mm no roteamento, em todas as classes.** Os pinos do BQ25798 têm passo de 0,4 mm, e trilha larga não encosta neles. A corrente alta vai pelos planos internos (SYS e GND) e pelas áreas de cobre.
- **Folga local de 0,12 mm nos FETs (placa 01).** O footprint VSON NexFET da biblioteca tem pads S/G a 0,14 mm e traz folga própria de 0,15 mm.
- **Barreira (placa 02).** `XB` e `BAR` em `placa_02.py` definem a faixa sem cobre (área de regra "barreira de isolação" em todas as camadas). `rota.py` lê a faixa dessa área para separar o GND_ISO do GND; não há valor repetido para manter igual.
