"""Reduz a 0,2 mm as trilhas que ainda violam folga ou encostam em outra rede.

    python.exe ajustes.py <pcb> <drc.json>

O drc.json é o relatório do kicad-cli (--format json). Depois enche as zonas de novo.
"""
import json, sys
import pcbnew

PCB, DRC = sys.argv[1], sys.argv[2]
bad = set()
for v in json.load(open(DRC, encoding="utf-8"))["violations"]:
    if v["severity"] == "error" and v["type"] in ("clearance", "shorting_items", "tracks_crossing"):
        bad |= {i["uuid"] for i in v["items"]}
b = pcbnew.LoadBoard(PCB)
n = 0
for t in b.GetTracks():
    if t.GetClass() == "PCB_TRACK" and t.m_Uuid.AsString() in bad:
        t.SetWidth(pcbnew.FromMM(0.2))
        n += 1
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(PCB, b)
print("ajustes:", n, "trechos reduzidos a 0,2 mm")
