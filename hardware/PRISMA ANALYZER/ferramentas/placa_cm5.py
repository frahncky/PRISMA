"""Posicionamento inicial rev E: aquisição compartilhada com placa_02.py.

    Python-do-KiCad placa_cm5.py netlist pcb

Rascunho sem roteamento. Furos do antigo Pi 5 e conector HAT são removidos.
O footprint oficial do CM5 inclui geometria de montagem do módulo.
"""
from pathlib import Path
import sys

if __name__ == '__main__':
    legacy = Path(__file__).with_name('placa_02.py')
    source = legacy.read_text(encoding='utf-8')
    source = source.replace('PI_FUROS = [(55.21, 34.5), (113.21, 34.5), (55.21, 83.5), (113.21, 83.5)]',
                            'PI_FUROS = []  # CM5: usar furos do footprint oficial')
    marker = 'missing = sorted(set(comps) - set(P))'
    assert source.count(marker) == 1
    source = source.replace(marker, '''
# Rev E: saem HAT, EEPROM e passivos exclusivos da identificação do HAT.
for ref in ('J10', 'U12', 'C54', 'R77', 'R78', 'R79', 'TP1'):
    P.pop(ref, None)
for ref in ('J6', 'J7', 'J8', 'J9'):
    x, _, angle = P[ref]
    P[ref] = (x, 14, angle)  # afasta os M8 do parafuso superior esquerdo
P.update({
    'U15': (50, 100, 0), # módulo x46,5–86,5 / y48,5–103,5
    'J13': (95, 70, 0),  # DSI junto ao módulo
    'J14': (47, 111, 0), # recuperação USB-C na borda inferior
    'J15': (12, 83, 90), # entrada temporária de bancada
    'J16': (100, 43, 0), # ventilador
    'JP1': (42, 88, 0),
    'SW3': (62, 111, 0),
    'TP2': (43, 102, 0),
    'C58': (22, 83, 0),
    'U16': (38, 104, 0), # fora do volume do CM5, próximo ao USB
    'C59': (34, 106, 90), # afasta o VBUS das abas aterradas do USB-C
    'U17': (93, 64, 0),  # proteção de baixa capacitância para MIPI/I2C
    'U18': (97, 64, 0),
    'U19': (101, 64, 0),
})
missing = sorted(set(comps) - set(P))''')
    old = 'libpath = str(__import__("pathlib").Path(NET).parent / "PRISMA.pretty") if lib == "PRISMA" else f"{KI}/{lib}.pretty"'
    assert old in source
    source = source.replace(old, 'libpath = str(__import__("pathlib").Path(NET).parent / f"{lib}.pretty") if lib in ("PRISMA", "CM5IO") else f"{KI}/{lib}.pretty"')
    # A PCB precisa existir para o gerador compartilhado ler as configurações.
    import pcbnew
    target = Path(sys.argv[2])
    # Sempre começa do zero: carregar a saída anterior duplicaria footprints,
    # contornos e zonas a cada execução do gerador compartilhado.
    pcbnew.SaveBoard(str(target), pcbnew.BOARD())
    namespace = {'__file__': str(legacy), '__name__': '__cm5_layout__'}
    exec(compile(source, str(legacy), 'exec'), namespace)
    # Reserva visual de área; não representa um circuito de bateria concluído.
    # J15/C58 continuam provisoriamente nesta região para alimentação de bancada.
    namespace['rect'](5, 65, 39, 96, layer=pcbnew.Dwgs_User, width=0.15)
    note = pcbnew.PCB_TEXT(namespace['board'])
    note.SetText('RESERVA ALIMENTACAO\n34 x 31 mm — a dimensionar')
    note.SetLayer(pcbnew.Dwgs_User)
    note.SetPosition(namespace['mm'](22, 70))
    note.SetTextSize(pcbnew.VECTOR2I_MM(1, 1))
    namespace['board'].Add(note)
    pcbnew.SaveBoard(str(target), namespace['board'])
