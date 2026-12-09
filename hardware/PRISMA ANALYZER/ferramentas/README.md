# Ferramentas do PRISMA ANALYZER (KiCad 10)

Scripts que geraram os esquemas e as PCBs das placas [01_alimentação](../01_alimentação/LEIAME.md), [02_medição](../02_medição/LEIAME.md), [03_adaptador_m8](../03_adaptador_m8/LEIAME.md) e [04_audio](../04_audio/LEIAME.md). Servem para regenerar a PCB quando o esquema mudar e para documentar cada decisão de posicionamento e de regra.

**Atenção:** os scripts geram tudo do zero. Edição feita à mão no KiCad, no esquema ou na PCB, se perde se o arquivo do projeto for sobrescrito. Por isso:

- `gerar_pcb.py` grava em `ferramentas/saida/` e só substitui a PCB do projeto com `--instalar`, e só se o DRC estiver limpo. A placa anterior fica em `.kicad_pcb.anterior`.
- `esquema_0X.py` gravam onde você mandar. Não aponte para o esquema do projeto se ele tiver edições manuais.

Depois que a PCB passar a ser editada à mão no KiCad, o caminho normal é **Ferramentas → Atualizar PCB a partir do esquema**, e não estes scripts.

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

python gerar_pcb.py 02                 # gera em saida/02_medição/ e mostra o DRC
python gerar_pcb.py 01 --instalar      # gera e, com DRC limpo, substitui a PCB do projeto
python gerar_pcb.py 01b                # rev B da placa 01 (com o RTC): esquema e PCB em saida/01_alimentação_revB/
python gerar_pcb.py 02b                # rev B da placa 02: esquema e PCB em saida/02_medição_revB/

python esquema_01.py saida/01_alimentação.kicad_sch   # esquema da placa 01, do zero
python esquema_01b.py saida/01_alimentação_revB/01_alimentação.kicad_sch   # rev B da placa 01 (com o RTC)
python esquema_02b.py saida/02_medição_revB/02_medição.kicad_sch   # proposta da rev B da placa 02
python gerar_pcb.py 03                                              # placa 03: adaptador dos M8
python gerar_pcb.py 04                                              # placa 04: áudio do Pi (I2S)
```

`gerar_pcb.py` leva ~2 min (placa 02) ou ~5 min (placa 01), quase tudo no Freerouting. As etapas são:

1. **Projeto de trabalho:** cópia do esquema e do `.kicad_pro`, com as net classes e as regras de `CLASSES`, `PADROES` e `REGRAS`.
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

Depois, `python fabricar.py 02b` (ou `01`, `01b`, `02`) grava em `saida/<placa>/fabricacao/` o `.zip` de Gerber + furação (Excellon, mm, PTH/NPTH separados), `bom.csv` agrupado por valor e footprint, `posicao.csv` (mm, para montagem automática) e `montagem.pdf` (F.Fab + serigrafia, com todas as referências). Ele só roda se o `drc_final.json` estiver limpo e for mais novo que a PCB, e se nenhuma fonte da placa mudou depois da geração. O `gerar_pcb.py` grava em `fontes.json`, ao lado da PCB, o sha256 de cada arquivo de que ela depende: ele mesmo, os scripts de cada etapa e os módulos locais que eles importam, o esquema e o `.kicad_pro`. O `fabricar.py` recusa a placa e lista os arquivos que mudaram; uma placa gerada antes desse registro também é recusada. Enquanto houver itens **[conferir]** na documentação da placa, esses arquivos são de rascunho.

## Arquivos

| Arquivo | Roda com | O que faz |
|---|---|---|
| `kicad_env.py` | — | caminhos do KiCad e do Freerouting |
| `sch_lib.py` | Python | símbolos das bibliotecas do KiCad, fios, rótulos, GND, PWR_FLAG e escrita do `.kicad_sch` |
| `esquema_01.py`, `esquema_02.py` | Python | o desenho de cada esquema (blocos, valores, ligações) |
| `esquema_01b.py` | Python | rev B proposta da placa 01: a rev A (`esquema_01.desenhar`) mais o RTC DS3231SN + CR2032 ([LEIAME](../01_alimentação/LEIAME.md#rev-b-rtc-com-bateria)); PCB com `gerar_pcb.py 01b` (posições em `placa_01.py`) |
| `esquema_02b.py` | Python | rev B proposta da placa 02 ([REV_B.md](../02_medição/REV_B.md)); PCB com `gerar_pcb.py 02b` (posições em `placa_02b.py`) |
| `esquema_03.py` | Python | placa 03, adaptador dos M8 ([LEIAME](../03_adaptador_m8/LEIAME.md)), e o footprint do M8 em `PRISMA.pretty`; PCB com `gerar_pcb.py 03` (posições em `placa_03.py`) |
| `esquema_04.py` | Python | placa 04, áudio do Raspberry Pi 5 ([LEIAME](../04_audio/LEIAME.md)): MAX98357A e ICS-43434 no I2S; PCB com `gerar_pcb.py 04` (posições em `placa_04.py`) |
| `gerar_pcb.py` | Python | orquestra as etapas acima |
| `placa_01.py`, `placa_02.py`, `placa_02b.py`, `placa_03.py`, `placa_04.py` | Python do KiCad | montagem e posicionamento de cada placa (a 01b usa `placa_01.py`) |
| `rota.py` | Python do KiCad | importa a rota e enche o GND externo |
| `alargar.py`, `ajustes.py` | Python do KiCad | largura das trilhas de potência (placa 01) |
| `potencia.py` | Python do KiCad | áreas de cobre de potência e vias de costura |
| `serigrafia.py` | Python do KiCad | posição das referências na serigrafia |
| `preencher.py` | Python do KiCad | preenche as zonas de novo numa sessão nova, antes do DRC final (tira o cobre isolado) |
| `fabricar.py` | Python | Gerber, furação, BOM, posição e PDF de montagem de uma placa já gerada |
| `lacos_boost.py` | Python do KiCad | mede os laços SW → indutor e VOUT → 100 nF dos boosts (diagnóstico) |
| `vitrine.py` | Python | imagens de como o aparelho vai ficar: render 3D das placas geradas (rev B, 03 e 04) e a caixa montada com elas ([caixa/vitrine.scad](../caixa/vitrine.scad)); pede o KiCad e o OpenSCAD |

## Decisões que estão no código

- **Trilhas a 0,2 mm no roteamento, em todas as classes.** Os pinos do BQ25798 têm passo de 0,4 mm, e trilha larga não encosta neles. A corrente alta vai pelos planos internos (SYS e GND) e pelas áreas de cobre.
- **Folga local de 0,12 mm nos FETs (placa 01).** O footprint VSON NexFET da biblioteca tem pads S/G a 0,14 mm e traz folga própria de 0,15 mm.
- **Jack P2 (placa 02).** O footprint traz um recorte de borda; ele é removido, e a frente do jack fica na borda reta da placa.
- **Barreira (placa 02, rev A e B).** `XB` e `BAR` em `placa_02.py` / `placa_02b.py` definem a faixa sem cobre (área de regra "barreira de isolação" em todas as camadas). `rota.py` lê a faixa dessa área para separar o GND_ISO do GND; não há valor repetido para manter igual.
