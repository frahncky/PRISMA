"""Gera a PCB de uma placa do PRISMA ANALYZER a partir do esquema do projeto.

    python gerar_pcb.py 01|01b|02|02b|03|04 [--passadas N] [--instalar]

01b, 02b: rev B das placas 01 (com o RTC) e 02 (ADS131M08, barreira reforçada, sensores
identificados). O esquema sai de esquema_0Xb.py, e não do projeto; o resultado fica em
ferramentas/saida/<placa>_revB/ (sem --instalar). A 01b usa placa_01.py; a 02b, placa_02b.py.

Etapas (cada uma imprime um resumo):
  1. pasta de trabalho em ferramentas/saida/<placa>/ com o esquema do projeto e um
     .kicad_pro com as net classes e regras da placa (ver CLASSES / REGRAS);
  2. netlist (kicad-cli) -> placa_0X.py: footprints, posições, contorno, planos, DSN;
  3. Freerouting (FREEROUTING_JAR) -> rota.py: importa a rota e enche o GND externo;
  4. placa 01: alargar.py e ajustes.py (trilhas de potência);
  5. potencia.py: áreas de cobre de potência (01) e vias de costura (01 e 02);
  6. serigrafia.py: referências fora de pads e de outra serigrafia (as sem lugar vão para a F.Fab);
  7. preencher.py (zonas de novo, numa sessão nova: tira o cobre isolado) e DRC final
     com paridade do esquema.

Sem --instalar, nada no projeto muda: o resultado fica em ferramentas/saida/<placa>/.
Com --instalar, a .kicad_pcb e a .kicad_pro do projeto são substituídas (a placa
anterior vai para <nome>.kicad_pcb.anterior). Edições feitas à mão na PCB se perdem.

Precisa de: KiCad 10 (KICAD_DIR), Java e Freerouting 2.x (FREEROUTING_JAR).
"""
import argparse, collections, hashlib, json, os, re, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from kicad_env import CLI, FREEROUTING_JAR, PYTHON  # noqa: E402

PROJETOS = {"01": "01_alimentação", "01b": "01_alimentação", "02": "02_medição", "02b": "02_medição",
            "03": "03_adaptador_m8", "04": "04_audio"}
REVISOES = {"01b": ("esquema_01b.py", "01_alimentação_revB"),   # esquema gerado, pasta de trabalho
            "02b": ("esquema_02b.py", "02_medição_revB"),
            "03": ("esquema_03.py", "03_adaptador_m8"),
            "04": ("esquema_04.py", "04_audio")}
BASE = {"01b": "01"}                                              # mesma placa, mesmas regras e scripts

# Net classes: todas roteiam a 0,2 mm (passo de 0,4 mm no BQ25798); a corrente alta vai
# pelos planos e pelas áreas de cobre de potencia.py. Na placa 02 a classe HV mantém
# 1,5 mm de folga em volta dos nós dos divisores de tensão.
CLASSES = {
    "01": [("Power", 0.2, 0.15, 0.8, 0.4), ("HighCurrent", 0.2, 0.15, 0.8, 0.4)],
    "02": [("HV", 0.3, 1.5, 0.6, 0.3), ("Power", 0.3, 0.15, 0.6, 0.3)],
}
# Rev B (revisão de 2026-12-09): a classe HV afasta as trilhas das outras redes 2,75 mm, o
# máximo abaixo do vão de 2,8 mm dentro de cada MELF; placa_02b.py tira os planos e as áreas
# de cobre a 3 mm dos pads de alta tensão.
CLASSES["02b"] = [("HV", 0.3, 2.75, 0.6, 0.3), ("Power", 0.3, 0.15, 0.6, 0.3)]
# Regras extras do DRC (arquivo .kicad_dru ao lado da placa). Na 02b, a classe HV roteia a
# 2,75 mm (o vão do MELF entre nós HV vizinhos é 2,8 mm), mas a CAT III 300 V pede 3,0 mm no
# ar entre a alta tensão e o resto: o DRC recusa a placa se algo de outra classe ficar mais perto.
# Exceção: pad contra pad dentro de um componente que liga uma rede HV a uma que não é (o último
# MELF de cada divisor, entre H3 e DIV): o vão é do próprio componente, que tem tensão nominal.
DRU_HV = 3.0


def regras_dru(placa, netlist):
    """Texto do .kicad_dru da placa, ou None se ela não tem regras extras."""
    hv = {n for c, n in PADROES.get(placa, []) if c == "HV"}
    if placa != "02b" or not hv:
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
    return "(version 1)\n" + "\n".join(regras) + "\n"


CLASSES["03"] = []                       # adaptador dos M8: só sinal e GND, tudo na classe padrão
CLASSES["04"] = [("Power", 0.3, 0.15, 0.6, 0.3)]  # áudio: 0,3 mm entra de ponta nos pads de 0,25 mm do TQFN
PADROES = {
    "01": [("HighCurrent", n) for n in ("/SYS", "/BAT", "/BAT_PACK", "/SW1", "/SW2", "/SW_H", "/SW_A", "/+5V_HMI")]
    + [("Power", n) for n in ("/VBUS", "/PMID", "/VIN_DC", "/VIN_DC_J", "/VIN_USB", "/SRC1", "/SRC2", "/+5V_AUX",
                              "/+3V3", "GND")],
    "02": [("HV", f"/{ph}_{s}") for ph in ("L1", "L2", "L3", "PE") for s in ("IN", "H1", "H2", "H3", "H4", "H5")]
    + [("Power", n) for n in ("/+3V3", "/VISO", "/AVDD_ISO", "/AVDD_I", "GND", "/GND_ISO")],
}
# Rev B: divisor de 4 MELF (L*_H1–H3); VISO_OUT e GNDP_ISO são a saída do isoPower antes das ferrites.
PADROES["02b"] = ([("HV", f"/{ph}_{s}") for ph in ("L1", "L2", "L3", "PE") for s in ("IN", "H1", "H2", "H3")]
                  + [("Power", n) for n in ("/+3V3", "/VISO", "/VISO_OUT", "/AVDD_ISO", "/AVDD_I", "GND", "/GND_ISO", "/GNDP_ISO")])
PADROES["03"] = []
PADROES["04"] = [("Power", n) for n in ("/+5V", "/SPK_P", "/SPK_N", "GND")]  # ~0,9 A de pico no alto-falante
# Folga mínima global de 0,1 mm: os pads S/G do footprint VSON NexFET (placa 01) ficam a
# 0,14 mm; placa_01.py dá a esses footprints folga local de 0,12 mm.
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


def fontes_mudadas(work):
    """Arquivos que mudaram (ou sumiram) desde a geração da placa em work; None sem registro."""
    arq = os.path.join(work, "fontes.json")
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


def drc(pcb, out, parity=False):
    cmd = [CLI, "pcb", "drc", "--format", "json", "-o", out, pcb]
    if parity:
        cmd.insert(3, "--schematic-parity")
    subprocess.run(cmd, capture_output=True)
    return json.load(open(out, encoding="utf-8"))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("placa", choices=sorted(PROJETOS))
    ap.add_argument("--passadas", type=int, default=None,
                    help="passadas do Freerouting (padrão 12; 20 na placa 01, que com 12 às vezes deixa o INT sem rota)")
    ap.add_argument("--instalar", action="store_true", help="substitui a PCB do projeto pelo resultado")
    a = ap.parse_args()
    if not FREEROUTING_JAR or not os.path.exists(FREEROUTING_JAR):
        sys.exit("Defina FREEROUTING_JAR com o caminho do freerouting-2.x.jar")

    nome = PROJETOS[a.placa]
    placa = BASE.get(a.placa, a.placa)
    if a.passadas is None:
        a.passadas = 20 if placa == "01" else 12
    if a.placa in REVISOES and a.instalar:
        sys.exit("esta placa ainda não tem esquema no projeto do KiCad: o resultado fica em ferramentas/saida/")
    proj = os.path.join(os.path.dirname(HERE), nome)
    work = os.path.join(HERE, "saida", REVISOES[a.placa][1] if a.placa in REVISOES else nome)
    os.makedirs(work, exist_ok=True)
    sch, pro, pcb = (os.path.join(work, f"{nome}.{ext}") for ext in ("kicad_sch", "kicad_pro", "kicad_pcb"))
    net, dsn, ses = (os.path.join(work, f"{nome}.{ext}") for ext in ("net", "dsn", "ses"))
    if os.path.exists(os.path.join(work, "fontes.json")):
        os.remove(os.path.join(work, "fontes.json"))
    registrar(__file__)

    print(f"1. pasta de trabalho: {work}")
    if a.placa in REVISOES:
        registrar(os.path.join(HERE, REVISOES[a.placa][0]))
        run([sys.executable, os.path.join(HERE, REVISOES[a.placa][0]), sch], cwd=HERE)
    else:
        registrar(os.path.join(proj, f"{nome}.kicad_sch"))
        shutil.copy(os.path.join(proj, f"{nome}.kicad_sch"), sch)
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
    kpy("rota.py", pcb, ses, placa, cwd=work)

    if placa == "01":
        print("4. trilhas de potência")
        kpy("alargar.py", pcb, cwd=work)
        drc(pcb, os.path.join(work, "drc_alargar.json"))
        kpy("ajustes.py", pcb, os.path.join(work, "drc_alargar.json"), cwd=work)

    print("5. áreas de potência e vias de costura")
    kpy("potencia.py", pcb, placa, cwd=work)

    print("6. serigrafia")
    kpy("serigrafia.py", pcb, cwd=work)
    kpy("preencher.py", pcb, cwd=work)

    print("7. DRC final")
    d = drc(pcb, os.path.join(work, "drc_final.json"), parity=True)
    registrar(sch)                                     # o esquema de trabalho, de onde sai a BOM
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
        alvo = os.path.join(proj, f"{nome}.kicad_pcb")
        if os.path.exists(alvo):
            shutil.copy(alvo, alvo + ".anterior")
        shutil.copy(pcb, alvo)
        shutil.copy(pro, os.path.join(proj, f"{nome}.kicad_pro"))
        print(f"instalada em {alvo} (anterior em {nome}.kicad_pcb.anterior)")
        # o .kicad_pro do projeto agora é a cópia configurada: o registro passa a valer para ela
        FONTES[os.path.abspath(os.path.join(proj, f"{nome}.kicad_pro"))] = _sha(pro)
        gravar_fontes(work)
    return 0 if limpo else 1


if __name__ == "__main__":
    sys.exit(main())
