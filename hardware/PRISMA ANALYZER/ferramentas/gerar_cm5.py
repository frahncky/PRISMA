"""Gera captura CM5 e reaproveita as rotas compatíveis da aquisição.

    python gerar_cm5.py

Não executa Freerouting nem produz uma PCB pronta para fabricação.
As rotas da aquisição são aceitas somente após DRC e paridade. Saída: prisma_cm5/.
"""
from pathlib import Path
import json
import subprocess
import sys
import shutil

from kicad_env import CLI, PYTHON
from gerar_pcb import regras_dru

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = ROOT / 'prisma_cm5'


def run(args):
    subprocess.run([str(a) for a in args], check=True, timeout=300)


def cm5_dru(netlist):
    # O footprint USB4105 oficial tem 0,1944 mm entre seus próprios pads GND
    # e os furos de posicionamento. Exceção local, sujeita à fabricação aceitar
    # 0,19 mm; todas as demais distâncias mantêm as regras da aquisição.
    return regras_dru('02', str(netlist)) + '''
(rule "USB4105: furo de posicionamento interno (fabricante deve aceitar 0.19 mm)"
  (condition "A.memberOfFootprint('J14') && B.memberOfFootprint('J14')")
  (constraint hole_clearance (min 0.19mm)))
'''


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True)
    run([sys.executable, HERE / 'esquema_cm5.py', OUT / 'prisma_cm5.kicad_sch'])
    project = json.loads((ROOT / '02_medição/02_medição.kicad_pro').read_text(encoding='utf-8'))
    project.setdefault('meta', {})['filename'] = 'prisma_cm5.kicad_pro'
    project.setdefault('erc', {})['erc_exclusions'] = []
    # As regras da aquisição continuam valendo. Nenhuma regra de impedância é
    # inventada aqui: precisa do empilhamento do fabricante e do layout final.
    (OUT / 'prisma_cm5.kicad_pro').write_text(
        json.dumps(project, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    run([CLI, 'sch', 'export', 'netlist', '--format', 'kicadsexpr',
         '-o', OUT / 'prisma_cm5.net', OUT / 'prisma_cm5.kicad_sch'])
    # Conserva também as regras explícitas de afastamento da alta tensão.
    dru = cm5_dru(OUT / 'prisma_cm5.net')
    if dru:
        (OUT / 'prisma_cm5.kicad_dru').write_text(dru, encoding='utf-8')
    run([PYTHON, HERE / 'placa_cm5.py', OUT / 'prisma_cm5.net', OUT / 'prisma_cm5.kicad_pcb'])
    run([CLI, 'sch', 'erc', '-o', OUT / 'erc.rpt', OUT / 'prisma_cm5.kicad_sch'])
    shutil.copyfile(OUT / 'prisma_cm5.kicad_pcb', OUT / 'prisma_cm5_posicionamento.kicad_pcb')
    run([PYTHON, HERE / 'rotas_cm5.py'])
    candidate = OUT / 'prisma_cm5_rotas.kicad_pcb'
    run([PYTHON, HERE / 'preencher.py', candidate])
    run([CLI, 'pcb', 'drc', '--format', 'json', '--severity-error', '--schematic-parity',
         '-o', OUT / 'drc_rotas.json', candidate])
    report = json.loads((OUT / 'drc_rotas.json').read_text(encoding='utf-8'))
    errors = [v for v in report.get('violations', []) if v.get('severity') == 'error']
    if errors or report.get('schematic_parity'):
        raise SystemExit('Rotas não incorporadas: revise drc_rotas.json e prisma_cm5_rotas.kicad_pcb.')
    shutil.copyfile(candidate, OUT / 'prisma_cm5.kicad_pcb')
    manifest = OUT / 'prisma_cm5_rotas.rotas.json'
    data = json.loads(manifest.read_text(encoding='utf-8'))
    data.update(status='Rotas parciais incorporadas após DRC filtrado por erros e paridade.',
                unconnected_items=len(report.get('unconnected_items', [])))
    manifest.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'Rotas incorporadas; {len(report.get("unconnected_items", []))} itens desconectados permanecem.')
