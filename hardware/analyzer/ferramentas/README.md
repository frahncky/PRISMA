# Ferramentas do PRISMA ANALYZER (KiCad 10)

Scripts que geram o esquema e a PCB da [placa principal](../placa_principal/LEIAME.md), a única placa própria do aparelho, que fica atrás da tela CrowPanel P4. São dois scripts da placa, `esquema_principal.py` e `placa_principal.py`, e uma pasta no projeto com o resultado instalado: esquema, PDF, PCB e vista 3D. A placa está na rev F. As revisões anteriores e as placas que saíram do projeto (01 de alimentação, 03 dos M8, 04 de áudio, CM5) ficam no histórico do Git, nas tags `placas-rev-a`, `placas-rev-b` e `antes-reorganizacao`.

**Atenção:** os scripts geram tudo do zero. Edição feita à mão no KiCad, no esquema ou na PCB, se perde na próxima instalação. Por isso:

- `gerar_pcb.py` trabalha em `ferramentas/saida/placa_principal/` e só copia o resultado para a pasta da placa com `--instalar`, e só se o DRC estiver limpo. Depois da instalação, a pasta de saída fica só com o que não está no projeto: a rota do Freerouting, a netlist, os relatórios de DRC, os registros (`fontes.json`, `instalado.json`) e a fabricação. Cada geração nova apaga os dois registros e a `fabricacao/` da anterior: rode o `fabricar.py` de novo depois de instalar.
- Mude a placa pelos scripts, não pelo KiCad.

## Requisitos

| O quê | Para | Configuração |
|---|---|---|
| KiCad 10 | tudo (símbolos, footprints, `kicad-cli`, Python com `pcbnew`) | `KICAD_DIR` (padrão `C:/Program Files/KiCad/10.0`) |
| Java 17+ e [Freerouting](https://github.com/freerouting/freerouting) 2.x | roteamento | `FREEROUTING_JAR` = caminho do `.jar` |
| Python 3.11+ | esquema e `gerar_pcb.py` | — |

## Uso

```powershell
cd hardware/analyzer/ferramentas
$env:FREEROUTING_JAR = "C:/caminho/freerouting-2.6.0.jar"

python gerar_pcb.py              # gera esquema e PCB em saida/placa_principal/ e mostra o DRC
python gerar_pcb.py --instalar   # gera e, com DRC limpo, instala em ../placa_principal/
python fabricar.py               # Gerber, BOM, posição e PDF de montagem da placa instalada

python esquema_principal.py saida/teste.kicad_sch   # só o esquema, onde você mandar
```

`gerar_pcb.py` leva alguns minutos, quase tudo no Freerouting. As etapas são:

1. **Projeto de trabalho:** o esquema, gerado por `esquema_principal.py`, e uma cópia do `.kicad_pro` com as net classes e as regras de `CLASSES`, `PADROES` e `REGRAS`. O `.kicad_dru` leva a folga de 3 mm da alta tensão e a exceção dos furos de encaixe do USB-C.
2. **Montagem (`placa_principal.py`):** a netlist sai do `kicad-cli`. O script carrega os footprints e liga os pads às redes. Também posiciona cada peça pela tabela `P` (mm a partir do canto superior esquerdo). Desenha o contorno e os furos da CrowPanel, a ilha isolada, os planos internos e as áreas sem cobre, e exporta o DSN. Se o posicionamento tiver erro de DRC (sobreposição, curto), o processo para aqui.
3. **Roteamento:** Freerouting, sem interface. Depois `rota.py` importa o SES e enche as faces externas com os mesmos contornos de GND e GND_ISO da In1.
4. **`potencia.py`:** cobre de potência e vias de costura.
   - As rotas de VBAT, SYS, VBUS, PMID, CHG_SW, BST_SW, +5V_BST e +5V_HMI ganham zonas nas duas faces (as trilhas e os pads da rede, inflados), com prioridade acima do GND. O preenchimento deixa cada trecho tão largo quanto a folga dos vizinhos permite.
   - Cada via dessas redes ganha até mais 3 ao lado, com trilha curta nas duas faces. Num canto sem lugar, as vias vão onde o cobre já preenchido da rede cobre a via inteira nas duas faces, a até 4 mm.
   - Vias de costura de GND e GND_ISO ao lado dos capacitores e CIs.
   - Cada via é testada contra colisão, e as que o DRC recusar são removidas (a via de potência sai com as trilhas dela).
5. **`serigrafia.py`:** cada referência vai para perto da peça, sem cobrir pad, outra serigrafia nem a borda. Sem lugar livre, ela vai para a F.Fab e continua no desenho de montagem.
6. **DRC final**, com paridade do esquema. Com `--instalar`, também a vista 3D (`3d.png`).

O `fabricar.py` lê o esquema e a PCB da pasta da placa e grava em `saida/placa_principal/fabricacao/`:

- o `.zip` de Gerber e furação (Excellon, mm, PTH/NPTH separados);
- o `bom.csv`, agrupado por valor e footprint;
- o `posicao.csv`, para montagem automática;
- o `montagem.pdf`;
- o `pedido.txt` com o empilhamento.

Antes de gravar, ele confere três coisas e recusa a placa se alguma falhar:

- o DRC final está limpo;
- nenhuma fonte mudou depois da geração (`fontes.json`);
- o esquema e a PCB da pasta são os da última instalação (`instalado.json`).

Em qualquer recusa, o caminho é `gerar_pcb.py --instalar`. Enquanto houver itens **[conferir]** na documentação da placa, esses arquivos são de rascunho.

## Arquivos

| Arquivo | Roda com | O que faz |
|---|---|---|
| `kicad_env.py` | — | caminhos do KiCad e do Freerouting |
| `sch_lib.py` | Python | símbolos das bibliotecas do KiCad, fios, rótulos, GND, PWR_FLAG e escrita do `.kicad_sch` |
| `esquema_principal.py` | Python | esquema da rev F e o símbolo do LT5400 em `PRISMA.kicad_sym` |
| `placa_principal.py` | Python do KiCad | posições, contorno, ilha isolada, planos e áreas de regra |
| `gerar_pcb.py` | Python | orquestra as etapas acima |
| `rota.py` | Python do KiCad | importa a rota e enche o cobre das faces externas |
| `potencia.py` | Python do KiCad | cobre de potência, vias em paralelo e vias de costura |
| `serigrafia.py` | Python do KiCad | posição das referências na serigrafia |
| `preencher.py` | Python do KiCad | preenche as zonas de novo numa sessão nova, antes do DRC final (tira o cobre isolado) |
| `fabricar.py` | Python | Gerber, furação, BOM, posição e PDF de montagem da placa instalada |

## Decisões que estão no código

- **Folga mínima global de 0,1 mm** (`REGRAS` em `gerar_pcb.py`). As net classes pedem 0,15 mm ou mais.
- **Ilha isolada.** A rede fica numa ilha cercada por um fosso de 7,2 mm, sem ranhura. `XB`, `YB`, `BAR` e `R_ILHA` em `placa_principal.py` definem:
  - a ilha;
  - o fosso (área de regra "barreira de isolação" em todas as camadas);
  - os planos da In1 e da In2.

  O `rota.py` copia para as faces de fora os contornos de GND e GND_ISO da In1. Ele também confere que todo pad de GND_ISO cai na ilha.
- **Alta tensão.** A classe HV roteia a 2,75 mm, e o `.kicad_dru` exige 3,0 mm entre a alta tensão e o resto. As áreas "alta tensão L1…PE" tiram os planos a 3 mm dos pads de fase. A justificativa está em [REVISAO_PCB.md](../REVISAO_PCB.md).
- **Potência.** As redes da bateria e dos conversores são roteadas em 0,3 mm, porque chegam a pinos de 0,5 mm de passo. O `potencia.py` põe por cima zonas ao longo da rota e vias em paralelo (`POUR`, `VIAS_EXTRA`). Uma zona por pedaço: no KiCad 10, uma zona com vários contornos fica só com o primeiro. O firmware segue com a carga em 960 mA até a bancada medir o aquecimento ([REV_F.md](../placa_principal/REV_F.md)).
