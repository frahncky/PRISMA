"""Gera o esquema e a PCB das placas do PRISMA ANALYZER.

    python gerar_pcb.py [principal|sensores] [--passadas N] [--instalar]

Cada placa tem uma pasta no projeto (placa_principal/, placa_sensores/) e dois scripts aqui:
esquema_<placa>.py (o esquema) e placa_<placa>.py (posições, contorno, planos; na principal, a ilha
isolada). As duas estão na rev H; a placa de sensores (2 camadas, só os M8 e o cabo) nasceu nela.
As revisões anteriores e as placas que saíram do projeto ficam no histórico do Git (tags
placas-rev-a, placas-rev-b e antes-reorganizacao).

Etapas (cada uma imprime um resumo):
  1. pasta de trabalho em ferramentas/saida/<nome>/ com o esquema de esquema_<placa>.py e um
     .kicad_pro com as net classes e regras da placa (ver CLASSES / REGRAS);
  2. netlist (kicad-cli) -> placa_<placa>.py: footprints, posições, contorno, planos, DSN;
  3. Freerouting (FREEROUTING_JAR) -> rota.py: importa a rota e enche o GND externo;
  4. potencia.py (só na principal): cobre de potência (zonas ao longo das rotas da bateria e dos
     conversores, vias em paralelo) e vias de costura;
  5. serigrafia.py: referências fora de pads e de outra serigrafia (as sem lugar vão para a F.Fab);
  6. preencher.py (zonas de novo, numa sessão nova: tira o cobre isolado) e DRC final
     com paridade do esquema.

Sem --instalar, nada no projeto muda: o resultado fica em ferramentas/saida/<nome>/.
Com --instalar (só com o DRC limpo), a pasta da placa no projeto recebe o esquema, o PDF do
esquema, a PCB, a .kicad_pro, as bibliotecas locais e uma vista 3D (3d.png), e essas cópias
saem de saida/<nome>/, que fica só com o que não está no projeto (rota, netlist, relatórios,
fabricação). A versão anterior fica no histórico do Git. Edições feitas à mão no KiCad se
perdem: mude os scripts.

Precisa de: KiCad 10 (KICAD_DIR), Java e Freerouting 2.x (FREEROUTING_JAR).
"""
import argparse, collections, hashlib, json, os, re, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from kicad_env import CLI, FREEROUTING_JAR, PYTHON  # noqa: E402

PROJETOS = {"principal": "placa_principal", "sensores": "placa_sensores"}
POTENCIA = {"principal"}   # placas com a etapa 4 (potencia.py: planos internos, pack e conversores)
# bibliotecas que os scripts gravam ao lado do esquema ou da PCB (vão junto com --instalar)
BIBLIOTECAS = ("sym-lib-table", "PRISMA.kicad_sym", "fp-lib-table", "PRISMA.pretty")

# Net classes de cada placa: (nome, largura, folga, diâmetro da via, furo), em mm; o resto fica
# na classe Default (0,2 mm). A classe HV (revisão de 2026-12-09) afasta as trilhas das outras
# redes 2,75 mm, o máximo abaixo do vão de 2,8 mm dentro de cada MELF; placa_principal.py
# tira os planos e as áreas de cobre a 3 mm dos pads de alta tensão.
CLASSES = {
    "principal": [("HV", 0.3, 2.75, 0.6, 0.3), ("Power", 0.3, 0.15, 0.6, 0.3), ("Power5V", 0.6, 0.15, 0.6, 0.3)],
    "sensores": [],
}
# Regras extras do DRC (arquivo .kicad_dru ao lado da placa). A classe HV roteia a
# 2,75 mm (o vão do MELF entre nós HV vizinhos é 2,8 mm), mas a CAT III 300 V pede 3,0 mm no
# ar entre a alta tensão e o resto: o DRC recusa a placa se algo de outra classe ficar mais perto.
# Exceção: pad contra pad dentro de um componente que liga uma rede HV a uma que não é (o último
# MELF de cada divisor, entre H3 e DIV): o vão é do próprio componente, que tem tensão nominal.
DRU_HV = 3.0


def regras_dru(placa, netlist):
    """Texto do .kicad_dru da placa, ou None se ela não tem regras extras."""
    hv = {n for c, n in PADROES.get(placa, []) if c == "HV"}
    if not hv:
        return None
    redes = {}   # ref -> {é HV?}
    for bloco in re.split(r"\(net\s", open(netlist, encoding="utf-8").read())[1:]:
        nome = re.search(r'\(name "([^"]*)"\)', bloco).group(1)
        for ref in re.findall(r'\(node\s+\(ref "([^"]+)"\)', bloco):
            redes.setdefault(ref, set()).add(nome in hv)
    pontes = sorted(r for r, v in redes.items() if v == {True, False})
    folga = next(c[2] for c in CLASSES[placa] if c[0] == "HV")
    regras = [f'(rule "alta tensao a {DRU_HV:g} mm das outras classes"\n'
              f'  (condition "A.NetClass == \'HV\' && B.NetClass != \'HV\'")\n'
              f'  (constraint clearance (min {DRU_HV:g}mm)))']
    for r in pontes:
        regras.append(f'(rule "vao interno de {r}"\n'
                      f'  (condition "A.Type == \'Pad\' && B.Type == \'Pad\' && A.memberOfFootprint(\'{r}\') '
                      f'&& B.memberOfFootprint(\'{r}\')")\n'
                      f'  (constraint clearance (min {folga:g}mm)))')
    # USB-C GCT USB4105: no desenho do fabricante, os pads de GND ficam a menos de 0,25 mm dos
    # furos de encaixe (NPTH) do próprio conector. Exceção só dentro dele.
    texto = open(netlist, encoding="utf-8").read()
    for r in sorted(re.findall(r'\(comp\s*\(ref "([^"]+)"\)(?:(?!\(comp\s).)*?\(footprint "[^"]*USB4105', texto, re.S)):
        regras.append(f'(rule "furos de encaixe de {r}"\n'
                      f'  (condition "A.memberOfFootprint(\'{r}\') && B.memberOfFootprint(\'{r}\')")\n'
                      f'  (constraint hole_clearance (min 0.1mm)))')
    return "(version 1)\n" + "\n".join(regras) + "\n"


PADROES = {
    # divisor de 4 MELF (L*_H1–H3); VISO_OUT e GNDP_ISO são a saída do isoPower antes das ferrites
    "principal": [("HV", f"/{ph}_{s}") for ph in ("L1", "L2", "L3") for s in ("IN", "H1", "H2", "H3")]
    + [("Power", n) for n in ("/+3V3", "/VISO", "/VISO_OUT", "/AVDD_ISO", "/AVDD_I", "GND", "/GND_ISO", "/GNDP_ISO")]
    # rev F: caminho da bateria e dos conversores. Todas essas redes chegam a pinos de 0,5 mm de
    # passo (BQ25895, TPS61022, TPS63001), onde só entra 0,3 mm; o potencia.py põe por cima
    # áreas de cobre ao longo da rota e vias em paralelo (REV_F.md).
    + [("Power", f"/{n}") for n in ("VBUS", "PMID", "SYS", "VBAT", "CHG_SW", "BST_SW", "+5V_BST", "BB_L1", "BB_L2")]
    # +5V_HMI: da chave Q1 ao conector da tela, ~1,2 A; 0,6 mm na face aguenta ~1,7 A (IPC-2221, +10 °C)
    + [("Power5V", "/+5V_HMI")],
    "sensores": [],
}
# Folga mínima global de 0,1 mm (vinha da placa 01, que saiu do projeto: os FETs VSON dela tinham
# pads a 0,14 mm). As net classes da placa principal pedem 0,15 mm ou mais.
REGRAS = dict(min_track_width=0.15, min_clearance=0.1, min_via_diameter=0.5, min_hole_clearance=0.25,
              min_copper_edge_clearance=0.4, min_through_hole_diameter=0.2, min_resolved_spokes=1)


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)
    out = "\n".join(line for line in (r.stdout + r.stderr).splitlines() if "image handler" not in line)
    if r.returncode != 0:
        sys.exit(f"falhou: {' '.join(map(str, cmd))}\n{out}")
    return out


# Impressão das fontes: sha256 de cada arquivo de que a placa gerada depende (este script, os
# scripts de cada etapa e os módulos locais que eles importam, o esquema e o .kicad_pro). Fica
# em fontes.json, ao lado da PCB; fabricar.py recusa a placa se algum deles mudou depois.
# Os caminhos ficam relativos à pasta PRISMA ANALYZER: mover o repositório não invalida a placa.
FONTES = {}
RAIZ = os.path.dirname(HERE)


def _chave(caminho):
    try:
        rel = os.path.relpath(caminho, RAIZ)
    except ValueError:                                 # outro disco (Windows)
        return caminho
    return caminho if rel.startswith("..") else rel.replace(os.sep, "/")


def _caminho(chave):
    return os.path.normpath(os.path.join(RAIZ, chave))  # chave absoluta continua absoluta


def _sha(caminho):
    with open(caminho, "rb") as f:
        return hashlib.sha256(f.read().replace(b"\r\n", b"\n")).hexdigest()


def registrar(caminho):
    """Anota o arquivo e, se for um script, os módulos desta pasta que ele importa."""
    caminho = os.path.abspath(caminho)
    if caminho in FONTES:
        return
    FONTES[caminho] = _sha(caminho)
    if caminho.endswith(".py"):
        with open(caminho, encoding="utf-8") as f:
            for mod in re.findall(r"^\s*(?:from|import)\s+(\w+)", f.read(), re.M):
                dep = os.path.join(HERE, mod + ".py")
                if os.path.exists(dep):
                    registrar(dep)


def gravar_fontes(work):
    with open(os.path.join(work, "fontes.json"), "w", encoding="utf-8") as f:
        json.dump({_chave(c): h for c, h in FONTES.items()}, f, indent=1, ensure_ascii=False)


def gravar_instalados(work, caminhos):
    """instalado.json: sha256 do esquema e da PCB copiados para a pasta da placa."""
    with open(os.path.join(work, "instalado.json"), "w", encoding="utf-8") as f:
        json.dump({_chave(os.path.abspath(c)): _sha(c) for c in caminhos}, f, indent=1, ensure_ascii=False)


def fontes_mudadas(work, registro="fontes.json"):
    """Arquivos que mudaram (ou sumiram) desde a geração da placa em work; None sem registro.
    Com registro="instalado.json": os arquivos instalados na pasta da placa."""
    arq = os.path.join(work, registro)
    if not os.path.exists(arq):
        return None
    with open(arq, encoding="utf-8") as f:
        reg = json.load(f)
    caminhos = {_caminho(k): h for k, h in reg.items()}
    return sorted(c for c, h in caminhos.items() if not os.path.exists(c) or _sha(c) != h)


def kpy(script, *args, cwd):
    registrar(os.path.join(HERE, script))
    print("  " + run([PYTHON, os.path.join(HERE, script), *map(str, args)], cwd=cwd).strip().replace("\n", "\n  "))


def configurar(pro, placa):
    d = json.load(open(pro, encoding="utf-8"))
    base = d["net_settings"]["classes"][0]
    base.update(name="Default", track_width=0.2, clearance=0.15, via_diameter=0.6, via_drill=0.3)
    classes = [base]
    for prio, (name, w, clr, via, drill) in enumerate(CLASSES[placa]):
        c = dict(base)
        c.update(name=name, track_width=w, clearance=clr, via_diameter=via, via_drill=drill, priority=prio)
        classes.append(c)
    d["net_settings"]["classes"] = classes
    d["net_settings"]["netclass_patterns"] = [{"netclass": c, "pattern": p} for c, p in PADROES[placa]]
    d["board"]["design_settings"]["rules"].update(REGRAS)
    json.dump(d, open(pro, "w", encoding="utf-8"), indent=2, ensure_ascii=False)


def invalidar(work):
    """Uma geração nova invalida o que a anterior deixou na saida: os dois registros e a pasta
    fabricacao/ do fabricar.py, para os Gerbers velhos não passarem pelos da placa nova."""
    for registro in ("fontes.json", "instalado.json"):
        caminho = os.path.join(work, registro)
        if os.path.exists(caminho):
            os.remove(caminho)
    shutil.rmtree(os.path.join(work, "fabricacao"), ignore_errors=True)


def drc(pcb, out, parity=False):
    cmd = [CLI, "pcb", "drc", "--format", "json", "-o", out, pcb]
    if parity:
        cmd.insert(3, "--schematic-parity")
    if os.path.exists(out):   # nunca ler o relatório de uma geração anterior
        os.remove(out)
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0 or not os.path.exists(out):
        sys.exit(f"DRC falhou (código {r.returncode}), sem relatório em {out}:\n{r.stdout}{r.stderr}")
    with open(out, encoding="utf-8") as f:
        return json.load(f)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("placa", nargs="?", default="principal", choices=sorted(PROJETOS))
    ap.add_argument("--passadas", type=int, default=12,
                    help="passadas do Freerouting (padrão 12)")
    ap.add_argument("--instalar", action="store_true", help="substitui a PCB do projeto pelo resultado")
    a = ap.parse_args()
    if not FREEROUTING_JAR or not os.path.exists(FREEROUTING_JAR):
        sys.exit("Defina FREEROUTING_JAR com o caminho do freerouting-2.x.jar")

    placa = a.placa
    nome = PROJETOS[placa]
    proj = os.path.join(os.path.dirname(HERE), nome)
    work = os.path.join(HERE, "saida", nome)
    os.makedirs(work, exist_ok=True)
    sch, pro, pcb = (os.path.join(work, f"{nome}.{ext}") for ext in ("kicad_sch", "kicad_pro", "kicad_pcb"))
    net, dsn, ses = (os.path.join(work, f"{nome}.{ext}") for ext in ("net", "dsn", "ses"))
    invalidar(work)
    registrar(__file__)

    print(f"1. pasta de trabalho: {work}")
    registrar(os.path.join(HERE, f"esquema_{placa}.py"))
    run([sys.executable, os.path.join(HERE, f"esquema_{placa}.py"), sch], cwd=HERE)
    # os footprints próprios (bornes, M8) são copiados pelo esquema: entram no registro, para que mudar um
    # deles torne a placa instalada desatualizada para o fabricar.py
    pretty = os.path.join(HERE, "PRISMA.pretty")
    for arq in sorted(os.listdir(pretty)):
        registrar(os.path.join(pretty, arq))
    registrar(os.path.join(proj, f"{nome}.kicad_pro"))
    shutil.copy(os.path.join(proj, f"{nome}.kicad_pro"), pro)
    configurar(pro, placa)
    with open(pcb, "w", encoding="utf-8") as f:
        f.write('(kicad_pcb (version 20260206) (generator "pcbnew") (generator_version "10.0")\n)\n')

    print("2. netlist e montagem da placa")
    run([CLI, "sch", "export", "netlist", "--format", "kicadsexpr", "-o", net, sch])
    dru, texto = os.path.join(work, f"{nome}.kicad_dru"), regras_dru(placa, net)
    if texto:
        with open(dru, "w", encoding="utf-8") as f:
            f.write(texto)
        print(f"  {os.path.basename(dru)}: {texto.count('(rule ')} regras")
    elif os.path.exists(dru):
        os.remove(dru)
    kpy(f"placa_{placa}.py", net, pcb, dsn, cwd=work)
    d = drc(pcb, os.path.join(work, "drc_posicao.json"))
    erros = [v for v in d["violations"] if v["severity"] == "error"]
    if erros:
        sys.exit("posicionamento com erros de DRC: " + str(collections.Counter(v["type"] for v in erros)))

    print(f"3. Freerouting ({a.passadas} passadas)")
    if os.path.exists(ses):
        os.remove(ses)
    log = run(["java", "-Djava.awt.headless=true", "-jar", FREEROUTING_JAR, "-de", dsn, "-do", ses,
               "-mp", str(a.passadas), "-l", "en", "--gui.enabled=false"], cwd=work)
    open(os.path.join(work, "freerouting.log"), "w", encoding="utf-8").write(log)
    if not os.path.exists(ses):
        sys.exit("o Freerouting não gerou o SES (ver freerouting.log)")
    kpy("rota.py", pcb, ses, cwd=work)

    if placa in POTENCIA:
        print("4. vias de costura")
        kpy("potencia.py", pcb, cwd=work)

    print("5. serigrafia")
    kpy("serigrafia.py", pcb, cwd=work)
    kpy("preencher.py", pcb, cwd=work)

    print("6. DRC final")
    d = drc(pcb, os.path.join(work, "drc_final.json"), parity=True)
    gravar_fontes(work)
    erros = [v for v in d["violations"] if v["severity"] == "error"]
    avisos = collections.Counter(v["type"] for v in d["violations"] if v["severity"] != "error")
    print(f"  erros: {len(erros)}  sem conexão: {len(d['unconnected_items'])}  "
          f"paridade: {len(d['schematic_parity'])}  avisos: {dict(avisos)}")
    for v in erros[:10]:
        print("   ", v["type"], " | ".join(i["description"] for i in v["items"])[:140])
    limpo = not erros and not d["unconnected_items"] and not d["schematic_parity"]

    if a.instalar:
        if not limpo:
            sys.exit("DRC com erros: a placa do projeto NÃO foi substituída")
        pcb_p, sch_p, pro_p = (os.path.join(proj, f"{nome}.{ext}") for ext in ("kicad_pcb", "kicad_sch", "kicad_pro"))
        run([CLI, "sch", "export", "pdf", "-o", os.path.join(proj, f"{nome}.pdf"), sch])
        run([CLI, "pcb", "render", "--side", "top", "--width", "1600", "--height", "1000",
             "--quality", "basic", "--background", "opaque", "-o", os.path.join(proj, "3d.png"), pcb])
        for origem, destino in ((pcb, pcb_p), (sch, sch_p), (pro, pro_p)):
            shutil.copy(origem, destino)
        for lib in BIBLIOTECAS:
            origem, destino = os.path.join(work, lib), os.path.join(proj, lib)
            if os.path.isdir(origem):
                shutil.copytree(origem, destino, dirs_exist_ok=True)
            elif os.path.exists(origem):
                shutil.copy(origem, destino)
        # o .kicad_pro do projeto agora é a cópia configurada: o registro passa a valer para ela
        FONTES[os.path.abspath(pro_p)] = _sha(pro)
        gravar_fontes(work)
        gravar_instalados(work, (pcb_p, sch_p))
        # saida/<nome>/ fica só com o que não está no projeto
        copias = [pcb, sch, pro, os.path.join(work, f"{nome}.kicad_prl"), os.path.join(work, f"{nome}-backups")]
        for c in copias + [os.path.join(work, lib) for lib in BIBLIOTECAS]:
            if os.path.isdir(c):
                shutil.rmtree(c)
            elif os.path.exists(c):
                os.remove(c)
        print(f"instalada em {proj}: esquema, PDF e PCB")
    return 0 if limpo else 1


if __name__ == "__main__":
    sys.exit(main())
