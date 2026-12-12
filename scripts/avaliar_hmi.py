"""Mede o painel real em DEMO para comparar computadores de interface.

    python scripts/avaliar_hmi.py --duracao 120 --alvo cm5-2gb --saida resultado.json

Não mede precisão elétrica, voz, UART real nem desempenho de armazenamento.
--offscreen serve só para conferir o funcionamento do coletor, não para aprovar hardware.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import statistics
import sys
import tempfile
import time


def memory_kib(path: str) -> dict[str, int]:
    """Leitura sem dependências extras; /proc disponível no alvo Linux."""
    try:
        lines = Path(path).read_text(encoding='utf-8').splitlines()
    except OSError:
        return {}
    result = {}
    for line in lines:
        key, _, value = line.partition(':')
        fields = value.split()
        if len(fields) >= 2 and fields[0].isdigit() and fields[1] == 'kB':
            result[key] = int(fields[0])
    return result


def percentile(values: list[float], q: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[round((len(ordered)-1) * q)]


def hardware_identity() -> dict:
    model = None
    for path in ('/proc/device-tree/model', '/sys/firmware/devicetree/base/model'):
        try:
            model = Path(path).read_text(encoding='utf-8').rstrip('\0\n')
            break
        except OSError:
            continue
    mem = memory_kib('/proc/meminfo')
    return {'device_tree_model': model, 'system_total_kib': mem.get('MemTotal'),
            'machine': platform.machine(), 'system': platform.system()}


def is_cm5_2gb(identity: dict) -> bool:
    # MemTotal é a memória que o Linux pode usar, não a capacidade nominal.
    # A faixa admite reservas normais de firmware; não comprova o SKU/eMMC.
    total = identity.get('system_total_kib')
    return (identity.get('system') == 'Linux'
            and identity.get('machine', '').lower() in ('aarch64', 'arm64')
            and 'Raspberry Pi Compute Module 5' in (identity.get('device_tree_model') or '')
            and isinstance(total, int) and 1.5*1024*1024 <= total <= 2.1*1024*1024)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--duracao', type=float, default=120)
    parser.add_argument('--aquecimento', type=float, default=10)
    parser.add_argument('--alvo', default='nao-identificado')
    parser.add_argument('--saida', type=Path, required=True)
    parser.add_argument('--offscreen', action='store_true')
    parser.add_argument('--exigir-cm5-2gb', action='store_true',
                        help='exigir Linux ARM64, modelo CM5 e memória compatível com 2 GB')
    args = parser.parse_args()
    if args.duracao < 1 or args.aquecimento < 0:
        parser.error('duração deve ser >= 1 s e aquecimento >= 0 s')
    identity = hardware_identity()
    if args.exigir_cm5_2gb:
        if args.offscreen:
            parser.error('o ensaio do CM5 deve usar a tela real, sem --offscreen')
        if not is_cm5_2gb(identity):
            parser.error('alvo não identificado como CM5 ARM64 com RAM compatível com 2 GB: '
                         + json.dumps(identity, ensure_ascii=False))
    if args.offscreen:
        os.environ['QT_QPA_PLATFORM'] = 'offscreen'

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
    from PySide6.QtCore import QSettings, QTimer, Qt
    from PySide6.QtWidgets import QApplication
    from prisma.ui.main_window import MainWindow

    # Isola preferências/calibração: esta execução usa apenas os sinais DEMO.
    with tempfile.TemporaryDirectory(prefix='prisma-hmi-') as settings_dir:
        QSettings.setDefaultFormat(QSettings.Format.IniFormat)
        QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, settings_dir)
        app = QApplication([sys.argv[0]])
        app.setApplicationName('PRISMA avaliação HMI')
        app.setOrganizationName('PRISMA avaliação')
        window = MainWindow()
        window.resize(1280, 720)
        panel = window.open_touch_panel(fullscreen=False)
        panel.resize(1280, 720)
        panel.show()
        # A janela principal fica oculta, mantendo aquisição DEMO e cálculos.
        window.hide()
        interval = 0.05
        start = time.monotonic()
        last_tick = start
        last_cpu = time.process_time()
        samples: list[dict] = []
        tick_delays: list[float] = []
        measured_cpu = 0.0
        measured_wall = 0.0
        next_sample = start
        current_page = -1
        visited_pages: set[int] = set()
        finished = False

        def tick():
            nonlocal last_tick, last_cpu, next_sample, current_page
            nonlocal measured_cpu, measured_wall, finished
            now = time.monotonic()
            cpu = time.process_time()
            elapsed = now-start
            wall_delta, cpu_delta = now-last_tick, cpu-last_cpu
            if elapsed >= args.aquecimento:
                measured_cpu += cpu_delta
                measured_wall += wall_delta
                tick_delays.append(max(0.0, wall_delta-interval)*1000)
                if now >= next_sample:
                    mem = memory_kib('/proc/self/status')
                    system = memory_kib('/proc/meminfo')
                    samples.append({'t_s': round(elapsed, 3), 'rss_kib': mem.get('VmRSS'),
                                    'peak_rss_kib': mem.get('VmHWM'),
                                    'system_available_kib': system.get('MemAvailable'),
                                    'swap_free_kib': system.get('SwapFree')})
                    next_sample = now+1
            last_tick, last_cpu = now, cpu
            page = int(elapsed//5) % panel.pages.count()
            if page != current_page:
                panel.show_page(page)
                current_page = page
                visited_pages.add(page)
            if elapsed >= args.aquecimento+args.duracao:
                finished = True
                app.quit()

        timer = QTimer(app)
        timer.setTimerType(Qt.TimerType.PreciseTimer)
        timer.setInterval(round(interval*1000))
        timer.timeout.connect(tick)
        timer.start()
        code = app.exec()
        timer.stop()
        panel.close()
        window.close()
        rss = [s['rss_kib'] for s in samples if s['rss_kib'] is not None]
        report = {
            'schema_version': 1, 'target': args.alvo,
            'recorded_utc': datetime.now(timezone.utc).isoformat(),
            'platform': platform.platform(), 'machine': platform.machine(),
            'python': platform.python_version(), 'qt_backend': app.platformName(),
            'hardware_identity': identity,
            'cm5_2gb_guard_requested': args.exigir_cm5_2gb,
            'cm5_2gb_guard_passed': is_cm5_2gb(identity) if args.exigir_cm5_2gb else None,
            'offscreen': args.offscreen, 'complete': finished,
            'mode': 'DEMO, painel 1280x720, alternância de páginas a cada 5 s',
            'measurement_s': measured_wall,
            'cpu_percent_one_core': 100*measured_cpu/measured_wall if measured_wall else None,
            'rss_peak_sampled_mib': max(rss)/1024 if rss else None,
            'rss_mean_mib': statistics.mean(rss)/1024 if rss else None,
            'timer_lateness_p95_ms': percentile(tick_delays, .95),
            'timer_lateness_p99_ms': percentile(tick_delays, .99),
            'timer_lateness_max_ms': max(tick_delays) if tick_delays else None,
            'timer_samples': len(tick_delays), 'samples': samples,
            'visited_pages': sorted(visited_pages), 'panel_page_count': panel.pages.count(),
            'limitations': ['Atraso do timer não é FPS nem latência completa do toque.',
                            'Não inclui voz, comunicação real, gravação nem bateria.',
                            'Offscreen não valida tela, driver gráfico ou fluidez real.',
                            'Não aprova automaticamente substituição do computador.'],
        }
        args.saida.parent.mkdir(parents=True, exist_ok=True)
        args.saida.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
        print(f'Relatório: {args.saida} — execução {"completa" if finished else "interrompida"}')
        return code if finished else 2


if __name__ == '__main__':
    raise SystemExit(main())
