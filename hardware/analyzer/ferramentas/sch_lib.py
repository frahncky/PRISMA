"""Funções para escrever um esquema KiCad 10 (.kicad_sch) a partir das bibliotecas instaladas.

Cada símbolo é copiado da biblioteca do KiCad (achatado quando deriva de outro) e cada
pino ganha um toco de fio com um rótulo de rede, um símbolo de GND ou um "não conectado".
Usado pelos esquema_0X.py:

    import sch_lib as s
    s.start("placa_principal", "<uuid da folha>")
    s.R("10k", "SDA", "+3V3", x, y)          # resistor entre duas redes
    s.place("Device", "LED", ...)            # qualquer símbolo, pinos por número ou nome
    s.write("saida.kicad_sch", "A3", "Título", "2026-12-01", "A", "comentário")
"""
import re, uuid, os

from kicad_env import SHARE as KI

PROJECT = ""
ROOT_UUID = ""

def U():
    return str(uuid.uuid4())

_libcache = {}
def libtext(lib):
    if lib not in _libcache:
        _libcache[lib] = open(f"{KI}/symbols/{lib}.kicad_sym", encoding="utf-8").read()
    return _libcache[lib]

def block(t, i):
    d = 0; j = i
    while True:
        c = t[j]
        if c == '"':
            j += 1
            while t[j] != '"':
                if t[j] == '\\': j += 1
                j += 1
        elif c == '(':
            d += 1
        elif c == ')':
            d -= 1
            if d == 0: return t[i:j+1]
        j += 1

def get_sym(lib, name):
    t = libtext(lib)
    i = t.find(f'(symbol "{name}"\n')
    if i < 0: i = t.find(f'(symbol "{name}"')
    assert i >= 0, (lib, name)
    return block(t, i)

def flat_sym(lib, name):
    """Return flattened symbol text named lib:name."""
    s = get_sym(lib, name)
    m = re.search(r'\(extends "([^"]+)"\)', s)
    if m:
        parent = get_sym(lib, m.group(1))
        # child property blocks replace parent blocks entirely (or are inserted)
        body = parent
        for mm in re.finditer(r'\(property "([^"]+)"', s):
            k = mm.group(1)
            cblk = block(s, mm.start())
            pi = body.find(f'(property "{k}"')
            if pi >= 0:
                pblk = block(body, pi)
                body = body[:pi] + cblk + body[pi + len(pblk):]
            else:
                ins = body.find('(symbol "', 5)
                body = body[:ins] + cblk + "\n\t\t" + body[ins:]
        pname = m.group(1)
        body = body.replace(f'(symbol "{pname}_', f'(symbol "{name}_')
        body = body.replace(f'(symbol "{pname}"', f'(symbol "{name}"', 1)
        s = body
    s = s.replace(f'(symbol "{name}"', f'(symbol "{lib}:{name}"', 1)
    return s

def pins_of(symtext):
    res = []
    for m in re.finditer(r'\(pin (\w+) \w+\s*\(at ([-\d.]+) ([-\d.]+) (\d+)\)\s*\(length ([\d.]+)\)(?:\s*\(hide yes\))?\s*\(name "([^"]*)".*?\(number "([^"]*)"', symtext, re.S):
        res.append(dict(type=m.group(1), x=float(m.group(2)), y=float(m.group(3)), ang=int(m.group(4)), name=m.group(6), num=m.group(7)))
    return res

FP = {}
def fp_ok(fp):
    if not fp: return True
    lib, n = fp.split(":")
    return os.path.exists(f"{KI}/footprints/{lib}.pretty/{n}.kicad_mod")

lib_syms = {}
items = []   # strings
parts = []

def q(s): return '"' + s.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n') + '"'

def fmt(v): return ("%.2f" % v).rstrip('0').rstrip('.')

def place(lib, name, ref, value, x, y, nets, fp=None, extra=None, ref_at=None, ds=None, unit=1):
    """nets: {pin number or pin name: net}. Net 'GND' -> power symbol, 'NC' -> no_connect.
    ref_at: (x, y) da referência (o valor vai 2,54 mm abaixo), quando a posição automática colide.
    ds: Datasheet no lugar do que vem do símbolo da biblioteca."""
    lid = f"{lib}:{name}"
    if lid not in lib_syms:
        lib_syms[lid] = flat_sym(lib, name)
    st = lib_syms[lid]
    # Símbolos de várias unidades (por exemplo CM5): cada instância liga somente
    # os pinos da unidade selecionada e os comuns, sem sobrepor as duas metades.
    units = []
    for match in re.finditer(r'\(symbol "[^"\n]+_(\d+)_\d+"', st):
        if int(match.group(1)) in (0, unit):
            units.append(block(st, match.start()))
    pins = pins_of("\n".join(units)) if units else pins_of(st)
    if fp is None:
        mm = re.search(r'\(property "Footprint" "([^"]*)"', st)
        fp = mm.group(1) if mm else ""
    assert fp_ok(fp), (ref, fp)
    if ds is None:
        ds = re.search(r'\(property "Datasheet" "([^"]*)"', st)
        ds = ds.group(1) if ds else ""
    npins = len({p["num"] for p in pins})
    if npins <= 2 and all(p["ang"] in (90, 270) for p in pins):      # vertical 2-pin
        rp, vp = (x + 2.54, y - 1.27), (x + 2.54, y + 1.27)
    elif npins <= 2:                                                 # horizontal 2-pin
        rp, vp = (x - 3.81, y - 3.81), (x - 3.81, y + 5.08)
    else:                                                            # ICs/connectors: above
        top = y - max(p["y"] for p in pins) - 6.35
        left = x + min(p["x"] for p in pins) + 2.54
        rp, vp = (left, top - 2.54), (left, top)
    if ref_at:
        rp, vp = ref_at, (ref_at[0], ref_at[1] + 2.54)
    props = [("Reference", ref, rp[0], rp[1]), ("Value", value, vp[0], vp[1]),
             ("Footprint", fp, x, y), ("Datasheet", ds, x, y)]
    if extra:
        for k, v in extra.items(): props.append((k, v, x, y))
    s = f'\t(symbol\n\t\t(lib_id {q(lid)})\n\t\t(at {fmt(x)} {fmt(y)} 0)\n\t\t(unit 1)\n\t\t(exclude_from_sim no)\n\t\t(in_bom yes)\n\t\t(on_board yes)\n\t\t(dnp no)\n\t\t(uuid {q(U())})\n'
    for i, (k, v, px, py) in enumerate(props):
        hide = "" if i < 2 else "\n\t\t\t\t(hide yes)"
        s += f'\t\t(property {q(k)} {q(v)}\n\t\t\t(at {fmt(px)} {fmt(py)} 0)\n\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n\t\t\t\t(justify left){hide}\n\t\t\t)\n\t\t)\n'
    seen = set()
    for p in pins:
        if p["num"] in seen: continue
        seen.add(p["num"])
        s += f'\t\t(pin {q(p["num"])}\n\t\t\t(uuid {q(U())})\n\t\t)\n'
    s += f'\t\t(instances\n\t\t\t(project {q(PROJECT)}\n\t\t\t\t(path "/{ROOT_UUID}"\n\t\t\t\t\t(reference {q(ref)})\n\t\t\t\t\t(unit 1)\n\t\t\t\t)\n\t\t\t)\n\t\t)\n\t)\n'
    s = s.replace('(unit 1)', f'(unit {unit})')
    items.append(s)
    if not any(part[0] == ref for part in parts):
        parts.append((ref, value, fp))
    # connections
    used = set()
    done_xy = set()
    for p in pins:
        net = nets.get(p["num"], nets.get(p["name"]))
        if net is None:
            raise SystemExit(f"{ref}: pino {p['num']} ({p['name']}) sem rede")
        used.add(p["num"])
        px, py = x + p["x"], y - p["y"]
        key = (round(px, 2), round(py, 2))
        if key in done_xy: continue
        done_xy.add(key)
        if net == "NC":
            items.append(f'\t(no_connect\n\t\t(at {fmt(px)} {fmt(py)})\n\t\t(uuid {q(U())})\n\t)\n')
            continue
        # outward direction
        d = {0: (-1, 0), 180: (1, 0), 90: (0, 1), 270: (0, -1)}[p["ang"]]
        L = 2.54
        ex, ey = px + d[0] * L, py + d[1] * L
        wire(px, py, ex, ey)
        if net in ("GND",):
            power("power:GND", ex, ey, "GND")
        else:
            lang = {(-1, 0): 180, (1, 0): 0, (0, 1): 270, (0, -1): 90}[d]
            label(net, ex, ey, lang)
    for k in nets:
        if not any(k in (p["num"], p["name"]) for p in pins):
            raise SystemExit(f"{ref}: pino {k} inexistente")

def wire(x1, y1, x2, y2):
    items.append(f'\t(wire\n\t\t(pts\n\t\t\t(xy {fmt(x1)} {fmt(y1)}) (xy {fmt(x2)} {fmt(y2)})\n\t\t)\n\t\t(stroke\n\t\t\t(width 0)\n\t\t\t(type default)\n\t\t)\n\t\t(uuid {q(U())})\n\t)\n')

def label(net, x, y, ang):
    just = "left" if ang in (0, 90) else "right"
    items.append(f'\t(label {q(net)}\n\t\t(at {fmt(x)} {fmt(y)} {ang})\n\t\t(effects\n\t\t\t(font\n\t\t\t\t(size 1.27 1.27)\n\t\t\t)\n\t\t\t(justify {just} bottom)\n\t\t)\n\t\t(uuid {q(U())})\n\t)\n')

pwr_n = [0]
def power(lid, x, y, value):
    lib, name = lid.split(":")
    if lid not in lib_syms:
        lib_syms[lid] = flat_sym(lib, name)
    pwr_n[0] += 1
    ref = f"#PWR{pwr_n[0]:03d}"
    items.append(f'\t(symbol\n\t\t(lib_id {q(lid)})\n\t\t(at {fmt(x)} {fmt(y)} 0)\n\t\t(unit 1)\n\t\t(exclude_from_sim no)\n\t\t(in_bom yes)\n\t\t(on_board yes)\n\t\t(dnp no)\n\t\t(uuid {q(U())})\n'
                 f'\t\t(property "Reference" {q(ref)}\n\t\t\t(at {fmt(x)} {fmt(y+6.35)} 0)\n\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n\t\t\t\t(hide yes)\n\t\t\t)\n\t\t)\n'
                 f'\t\t(property "Value" {q(value)}\n\t\t\t(at {fmt(x)} {fmt(y+3.81)} 0)\n\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n\t\t\t\t(hide yes)\n\t\t\t)\n\t\t)\n'
                 f'\t\t(property "Footprint" ""\n\t\t\t(at {fmt(x)} {fmt(y)} 0)\n\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n\t\t\t\t(hide yes)\n\t\t\t)\n\t\t)\n'
                 f'\t\t(pin "1"\n\t\t\t(uuid {q(U())})\n\t\t)\n'
                 f'\t\t(instances\n\t\t\t(project {q(PROJECT)}\n\t\t\t\t(path "/{ROOT_UUID}"\n\t\t\t\t\t(reference {q(ref)})\n\t\t\t\t\t(unit 1)\n\t\t\t\t)\n\t\t\t)\n\t\t)\n\t)\n')

flag_n = [0]
def pwr_flag(net, x, y):
    """PWR_FLAG ligado a um rótulo da rede."""
    power("power:PWR_FLAG", x, y, "PWR_FLAG")
    wire(x, y, x, y + 2.54)
    label(net, x, y + 2.54, 270)

def text(s, x, y, size=1.27, bold=False):
    b = "\n\t\t\t\t(bold yes)" if bold else ""
    items.append(f'\t(text {q(s)}\n\t\t(exclude_from_sim no)\n\t\t(at {fmt(x)} {fmt(y)} 0)\n\t\t(effects\n\t\t\t(font\n\t\t\t\t(size {size} {size}){b}\n\t\t\t)\n\t\t\t(justify left bottom)\n\t\t)\n\t\t(uuid {q(U())})\n\t)\n')

# ---------- helpers for passives ----------
R0603 = "Resistor_SMD:R_0603_1608Metric"
C0402 = "Capacitor_SMD:C_0402_1005Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"
C0805 = "Capacitor_SMD:C_0805_2012Metric"
C1206 = "Capacitor_SMD:C_1206_3216Metric"
LXAL = "Inductor_SMD:L_Coilcraft_XAL7030-222"

cnt = {"R": 0, "C": 0, "L": 0, "D": 0, "F": 0, "Q": 0, "J": 0, "U": 0, "SW": 0, "TH": 0}
def nref(p):
    cnt[p] += 1
    return f"{p}{cnt[p]}"

def R(val, top, bot, x, y, fp=R0603):
    place("Device", "R", nref("R"), val, x, y, {"1": top, "2": bot}, fp)
def C(val, top, bot, x, y, fp=C0603):
    place("Device", "C", nref("C"), val, x, y, {"1": top, "2": bot}, fp)

def row_caps(specs, x0, y, dx=12.7):
    for i, (val, top, bot, fp) in enumerate(specs):
        C(val, top, bot, x0 + i * dx, y, fp)



def start(project, root_uuid):
    """Começa um esquema novo (zera símbolos, itens e numeração)."""
    global PROJECT, ROOT_UUID
    PROJECT, ROOT_UUID = project, root_uuid
    lib_syms.clear()
    items.clear()
    parts.clear()
    for k in cnt:
        cnt[k] = 0
    pwr_n[0] = 0


def write(out, paper, title, date, rev, comment):
    hdr = ('(kicad_sch\n\t(version 20260306)\n\t(generator "eeschema")\n\t(generator_version "10.0")\n'
           f'\t(uuid {q(ROOT_UUID)})\n\t(paper "{paper}")\n')
    hdr += (f'\t(title_block\n\t\t(title {q(title)})\n\t\t(date "{date}")\n\t\t(rev "{rev}")\n'
            f'\t\t(comment 1 {q(comment)})\n\t)\n')
    libs = "\t(lib_symbols\n" + "".join("\t\t" + v.replace("\n", "\n\t\t").rstrip() + "\n"
                                     for v in lib_syms.values()) + "\t)\n"
    tail = '\t(sheet_instances\n\t\t(path "/"\n\t\t\t(page "1")\n\t\t)\n\t)\n\t(embedded_fonts no)\n)\n'
    open(out, "w", encoding="utf-8", newline="\n").write(hdr + libs + "".join(items) + tail)
    print("ok", len(parts), "componentes ->", out)
