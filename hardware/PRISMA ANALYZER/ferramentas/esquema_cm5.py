"""Gera a captura inicial rev E em prisma_cm5, reaproveitando aquisição rev D.

    python esquema_cm5.py ../prisma_cm5/prisma_cm5.kicad_sch

Os blocos da aquisição e do ESP continuam compartilhados com esquema_02.py.
A interface HAT e a EEPROM do HAT não entram nesta revisão.
"""
from pathlib import Path
import sys

import sch_lib
import cm5_base


def between(source, begin, end):
    assert source.count(begin) == 1, begin
    assert source.count(end) == 1, end
    return source[source.index(begin):source.index(end)]


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('uso: python esquema_cm5.py <saida.kicad_sch>')
    out = Path(sys.argv[1]).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    legacy = Path(__file__).with_name('esquema_02.py')
    source = legacy.read_text(encoding='utf-8')
    prefix = source[:source.index('# ============ 9.')]
    prefix = prefix.replace('sch_lib.start("02_medição", "6a1d3c52-8f0b-4c7e-9d2a-3b5e7f1a0c94")',
                            'sch_lib.start("prisma_cm5", "931d694d-369b-48f7-8fd2-bbb44ec65e59")')
    esp = between(source, '# ESP32-S3-WROOM-1-N8R8:', '# EEPROM de identificação do HAT+')
    esp = esp.replace('Os 5 V passam pela barra do Pi: tela 450 mA + placa ~200 mA.',
                      '5 V do sistema: alimentação de bancada nesta etapa; orçamento completo pendente.')
    audio = between(source, 'text("10 · Áudio I2S integrado', 'sch_lib.write(sys.argv[1]')
    tail = source[source.index('# Biblioteca do projeto com o LT5400'):]
    namespace = {'__file__': str(legacy), '__name__': '__cm5_shared__'}
    exec(compile(prefix, str(legacy), 'exec'), namespace)
    # Preserva referências de todas as peças já existentes no ESP e no áudio.
    sch_lib.cnt['J'] = 10
    sch_lib.text('9 · ESP32-S3 ligado ao CM5 pela UART (sem conector HAT)', 571.5, 45.72, 1.8, True)
    sch_lib.pwr_flag('+5V', 581.66, 76.2)
    exec(compile(esp, str(legacy), 'exec'), namespace)
    sch_lib.cnt.update({'U': 12, 'C': 54, 'R': 79, 'TP': 1})
    exec(compile(audio, str(legacy), 'exec'), namespace)
    cm5_base.capture()
    sch_lib.write(str(out), 'A0', 'PRISMA ANALYZER — CM5 (rev E inicial)',
                  '2026-12-11', 'E-dev', 'Captura inicial; bateria e roteamento ainda pendentes')
    exec(compile(tail, str(legacy), 'exec'), namespace)
    cm5_base.install_libraries(out)
