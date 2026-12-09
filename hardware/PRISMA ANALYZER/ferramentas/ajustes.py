"""Reduz a 0,2 mm as trilhas que ainda violam folga ou encostam em outra rede.

    python.exe ajustes.py <pcb> <drc.json>

O drc.json é o relatório do kicad-cli (--format json). O Freerouting às vezes estreita a
trilha junto de um pino abaixo do mínimo da placa (0,15 mm): esses trechos sobem a 0,15 mm.
Se ainda sobrar violação de folga, as trilhas dela descem a 0,15 mm (até 3 rodadas de DRC). Depois
enche as zonas de novo. Trilhas travadas (cobre_fixo_01.py) não mudam.
"""
import json, os, subprocess, sys, tempfile
import pcbnew

from kicad_env import CLI

PCB, DRC = sys.argv[1], sys.argv[2]
TIPOS = ("clearance", "shorting_items", "tracks_crossing", "items_not_allowed")
MIN = pcbnew.FromMM(0.15)


def ruins(violacoes):
    bad = set()
    for v in violacoes:
        if v["severity"] == "error" and v["type"] in TIPOS:
            bad |= {i["uuid"] for i in v["items"]}
    return bad


def drc(path):
    out = os.path.join(tempfile.gettempdir(), "ajustes_drc.json")
    subprocess.run([CLI, "pcb", "drc", "--format", "json", "--severity-error", "-o", out, path], capture_output=True)
    return json.load(open(out, encoding="utf-8"))["violations"]


bad = ruins(json.load(open(DRC, encoding="utf-8"))["violations"])
b = pcbnew.LoadBoard(PCB)
n = 0
for t in b.GetTracks():
    if (t.GetClass() == "PCB_TRACK" and t.m_Uuid.AsString() in bad and not t.IsLocked()
            and t.GetWidth() > pcbnew.FromMM(0.2)):
        t.SetWidth(pcbnew.FromMM(0.2))
        n += 1
fino = 0
for t in b.GetTracks():
    if t.GetClass() == "PCB_TRACK" and t.GetWidth() < MIN:
        t.SetWidth(MIN)
        fino += 1
estreitas = 0
for it in range(3):
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(PCB, b)
    bad = ruins(drc(PCB))
    alvo = [t for t in b.GetTracks() if t.GetClass() == "PCB_TRACK" and t.m_Uuid.AsString() in bad
            and not t.IsLocked() and t.GetWidth() > MIN]
    if not alvo:
        break
    for t in alvo:
        t.SetWidth(MIN)
    estreitas += len(alvo)
else:
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(PCB, b)
print(f"ajustes: {n} trechos reduzidos a 0,2 mm, {fino} levados ao mínimo de 0,15 mm, "
      f"{estreitas} vizinhos estreitados a 0,15 mm")
