"""Reaproveita rotas da aquisição cujos pads continuam geometricamente iguais.

Executar com Python do KiCad:
    python rotas_cm5.py

Cria prisma_cm5_rotas.* para revisão. Não altera a PCB principal. Redes novas
ou alteradas ficam sem rotas; a candidata ainda precisa passar pelo DRC.
"""
from collections import defaultdict, Counter
from pathlib import Path
import hashlib
import json
import shutil

import pcbnew

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / '02_medição/02_medição.kicad_pcb'
BASE = ROOT / 'prisma_cm5/prisma_cm5.kicad_pcb'
OUT = BASE.with_name('prisma_cm5_rotas.kicad_pcb')


def fingerprint(board):
    """Topologia e geometria dos pads: não basta o nome da rede coincidir."""
    result = defaultdict(list)
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if not pad.GetNetname():
                continue
            result[pad.GetNetname()].append((
                fp.GetReference(), pad.GetNumber(),
                pad.GetPosition().x, pad.GetPosition().y,
                pad.GetSize().x, pad.GetSize().y,
                pad.GetShape(), pad.GetAttribute(), pad.GetOrientationDegrees(),
                pad.GetDrillSize().x, pad.GetDrillSize().y,
                pad.GetOffset().x, pad.GetOffset().y, pad.GetLayerSet().FmtHex(),
            ))
    return {net: sorted(pads) for net, pads in result.items()}


def prepare():
    source = pcbnew.LoadBoard(str(SOURCE))
    target = pcbnew.LoadBoard(str(BASE))
    assert source.GetCopperLayerCount() == target.GetCopperLayerCount() == 4
    a, b = source.GetBoardEdgesBoundingBox(), target.GetBoardEdgesBoundingBox()
    assert (a.GetX(), a.GetY(), a.GetWidth(), a.GetHeight()) == (b.GetX(), b.GetY(), b.GetWidth(), b.GetHeight())
    if list(target.GetTracks()):
        raise SystemExit('A base CM5 já tem rotas. Revise a base antes de reaplicar o transplante.')
    original, current = fingerprint(source), fingerprint(target)
    compatible = {name for name in original if original[name] == current.get(name)}
    copied = Counter()
    for track in source.GetTracks():
        name = track.GetNetname()
        if name not in compatible:
            continue
        clone = track.Duplicate()
        clone.SetNet(target.FindNet(name))
        target.Add(clone)
        copied[name] += 1

    # Planos externos ajustam-se aos novos pads durante o preenchimento.
    # Mantém a divisão GND/GND_ISO e as áreas de regra da base CM5.
    count = 0
    for zone in source.Zones():
        if (not zone.GetIsRuleArea() and zone.GetLayer() in (pcbnew.F_Cu, pcbnew.B_Cu)
                and zone.GetNetname() in ('GND', '/GND_ISO')):
            clone = pcbnew.Cast_to_ZONE(zone.Duplicate(False))
            clone.SetNet(target.FindNet(zone.GetNetname()))
            target.Add(clone)
            count += 1

    for ext in ('kicad_pro', 'kicad_dru'):
        shutil.copyfile(BASE.with_suffix('.' + ext), OUT.with_suffix('.' + ext))
    schematic = BASE.with_suffix('.kicad_sch').read_text(encoding='utf-8')
    schematic = schematic.replace('(project "prisma_cm5")', '(project "prisma_cm5_rotas")')
    OUT.with_suffix('.kicad_sch').write_text(schematic, encoding='utf-8')
    pcbnew.SaveBoard(str(OUT), target)
    manifest = {
        'source': str(SOURCE.relative_to(ROOT)),
        'source_sha256': hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        'base_sha256': hashlib.sha256(BASE.read_bytes()).hexdigest(),
        'compatible_nets': sorted(compatible),
        'copied_tracks_and_vias': sum(copied.values()),
        'copied_by_net': dict(sorted(copied.items())),
        'external_ground_zones': count,
        'status': 'Candidata: requer preenchimento, DRC e revisão; sem autorização para fabricação.',
    }
    OUT.with_suffix('.rotas.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f'Candidata: {sum(copied.values())} trilhas/vias em {len(copied)} redes, {count} planos externos.')
    print(OUT)


if __name__ == '__main__':
    prepare()
