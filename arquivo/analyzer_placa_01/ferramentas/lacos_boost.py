"""Placa 01: mede os laços críticos dos boosts (SW -> indutor, VOUT -> 100 nF).

    python.exe lacos_boost.py <pcb> [<pcb> ...]
"""
import math, sys, pcbnew
def pad(b, ref, num):
    for p in b.FindFootprintByReference(ref).Pads():
        if p.GetNumber() == num: return p.GetPosition()
def d(a, c): return pcbnew.ToMM(math.hypot(a.x - c.x, a.y - c.y))
for name in sys.argv[1:]:
    b = pcbnew.LoadBoard(name)
    print(name.split("/")[-1])
    for u, l, co, sw in (("U2", "L2", "C30", "/SW_H"), ("U3", "L3", "C40", "/SW_A")):
        lp = [p for p in b.FindFootprintByReference(l).Pads() if p.GetNetname() == sw][0].GetPosition()
        print(f"  {u}: pino SW -> {l} {d(pad(b,u,'11'), lp):5.1f} mm | VOUT -> {co} (100 nF) {d(pad(b,u,'6'), b.FindFootprintByReference(co).GetPosition()):4.1f} mm")
    sw = sum(pcbnew.ToMM(t.GetLength()) for t in b.GetTracks() if t.GetClass()=="PCB_TRACK" and t.GetNetname() in ("/SW_H",))
    print(f"  comprimento das trilhas SW_H: {sw:.1f} mm")
