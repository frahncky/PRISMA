"""Placa 01: alarga as trilhas de potência onde cabe.

    python.exe alargar.py <pcb>

Põe cada trilha das redes de TARGET na largura-alvo, roda o DRC e reduz um degrau
(1,0 -> 0,6 -> 0,4 -> 0,2 mm) só os trechos que violam folga. Repete até limpar.
"""
import json, os, subprocess, sys, tempfile
import pcbnew

from kicad_env import CLI

PCB = sys.argv[1]
STEPS = [1.0, 0.6, 0.4, 0.2]
TARGET = {}
for n in ("/SYS", "/BAT", "/BAT_PACK", "/+5V_HMI", "/SW_H", "/SW_A", "/SW1", "/SW2"):
    TARGET[n] = 1.0
for n in ("/VBUS", "/PMID", "/VIN_DC", "/VIN_DC_J", "/VIN_USB", "/SRC1", "/SRC2", "/+5V_AUX", "GND"):
    TARGET[n] = 0.6
TARGET["/+3V3"] = 0.4

def drc_bad(path):
    out = os.path.join(tempfile.gettempdir(), "widen_drc.json")
    subprocess.run([CLI, "pcb", "drc", "--format", "json", "--severity-error", "-o", out, path],
                   capture_output=True)
    d = json.load(open(out, encoding="utf-8"))
    bad = set()
    for v in d["violations"]:
        if v["type"] in ("clearance", "tracks_crossing", "copper_edge_clearance", "shorting_items", "hole_clearance",
                         "items_not_allowed"):
            for it in v["items"]:
                bad.add(it["uuid"])
    return bad, len(d["violations"]), len(d["unconnected_items"])

board = pcbnew.LoadBoard(PCB)
level = {}
for t in board.GetTracks():
    if t.GetClass() == "PCB_TRACK" and t.GetNetname() in TARGET and not t.IsLocked():  # travada: cobre_fixo_01.py
        w = TARGET[t.GetNetname()]
        level[t.m_Uuid.AsString()] = STEPS.index(w)
        t.SetWidth(pcbnew.FromMM(w))

for it in range(10):
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(PCB, board)
    bad, nviol, nunc = drc_bad(PCB)
    shrink = [t for t in board.GetTracks()
              if t.GetClass() == "PCB_TRACK" and t.m_Uuid.AsString() in bad and t.m_Uuid.AsString() in level
              and level[t.m_Uuid.AsString()] < len(STEPS) - 1]
    print(f"iteração {it}: {nviol} violações, {nunc} sem conexão, reduzindo {len(shrink)} trechos")
    if not shrink:
        break
    board = pcbnew.LoadBoard(PCB)
    ids = {t.m_Uuid.AsString() for t in shrink}
    for t in board.GetTracks():
        u = t.m_Uuid.AsString()
        if u in ids:
            level[u] += 1
            t.SetWidth(pcbnew.FromMM(STEPS[level[u]]))

hist = {}
for u, l in level.items():
    hist[STEPS[l]] = hist.get(STEPS[l], 0) + 1
print("larguras finais (trechos):", dict(sorted(hist.items(), reverse=True)))
