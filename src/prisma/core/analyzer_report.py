"""Relatório de calibração do PRISMA ANALYZER, por número de série.

Sai quando o app grava uma calibração no aparelho (Aquisição → Calibrar…). Registra:
o aparelho (número de série, firmware), as referências aplicadas, cada canal como
encontrado (leitura, erro, dispersão) e os coeficientes antigos e novos, os sensores de
corrente ligados e as condições (frequência, ganhos, temperatura e referência da rev B).

A incerteza da calibração não é declarada aqui: ela depende do padrão usado, que ainda
não está definido (docs/analyzer/calibracao.md). O relatório diz isso no rodapé.
"""
from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from html import escape
from pathlib import Path

from .analyzer import (CHANNELS, AnalyzerConfig, AnalyzerInfo, AnalyzerSelfTest, AnalyzerSensor,
                       CalibrationCheck, CalibrationProposal)

STATES = {"empty": "vazio", "short": "em curto", "foreign": "estranho", "invalid": "registro inválido",
          "identified": "identificado", "bus_error": "erro no barramento"}


def default_dir() -> Path:
    """Pasta dos relatórios: PRISMA_CAL_DIR ou ~/.prisma/calibracoes."""
    env = os.environ.get("PRISMA_CAL_DIR")
    return Path(env) if env else Path.home() / ".prisma" / "calibracoes"


def report_path(base: Path, serial: str, cal_id: str, when: datetime) -> Path:
    """<base>/<série>/<AAAAMMDD-HHMMSS>_<identificação>.html (série ausente: "sem-serie")."""
    safe = re.sub(r"[^0-9A-Za-z._-]+", "-", cal_id).strip("-") or "sem-id"
    return base / (serial or "sem-serie") / f"{when:%Y%m%d-%H%M%S}_{safe}.html"


def _fmt(value: float | None, spec: str, unit: str = "") -> str:
    return "—" if value is None else f"{value:{spec}}{unit}"


def calibration_report(info: AnalyzerInfo | None, config: AnalyzerConfig, proposal: CalibrationProposal,
                       cal_id: str, when: datetime, sensors: dict[int, AnalyzerSensor] | None = None,
                       selftest: AnalyzerSelfTest | None = None, operator: str = "",
                       check: CalibrationCheck | None = None) -> str:
    """HTML autossuficiente. ``config`` é a calibração em uso antes da gravação (como encontrado);
    ``check``, a verificação com janelas medidas depois dela (como deixado)."""
    p = proposal
    serial = info.serial if info and info.serial else "não informado (firmware < 0.13)"
    rows = []
    for ch in sorted(set(p.scale) | set(p.delay_us)):
        ref = p.v_ref if ch < 4 else p.i_ref
        unit = "V" if ch < 4 else "A"
        if ch in p.scale:
            old, new = p.scale[ch]
            read = p.reading.get(ch, ref * old / new if ref else None)
            error = (read / ref - 1) * 100 if ref and read else None
            scale = f"{old:.6g} → <b>{new:.6g}</b>"
            spread = _fmt(p.spread.get(ch, 0) * 100, ".3f", " %")
        else:
            read = error = None
            scale = spread = "—"
        if ch in p.delay_us:
            old_d, new_d = p.delay_us[ch]
            delay = f"{old_d:.2f} → <b>{new_d:.2f}</b>"
            angle = _fmt(p.angle_error.get(ch), "+.3f", "°")
        else:
            delay = angle = "—"
        gain = config.pga[ch] if config.pga else "—"
        left = _fmt(check.error[ch] * 100 if check and ch in check.error else None, '+.3f', ' %')
        left_angle = _fmt(check.angle_error.get(ch) if check else None, '+.3f', '°')
        rows.append(f"<tr><td>{CHANNELS[ch]}</td><td>{_fmt(ref if ch in p.scale else None, '.4f', ' ' + unit)}</td>"
                    f"<td>{_fmt(read, '.4f', ' ' + unit)}</td><td>{_fmt(error, '+.3f', ' %')}</td><td>{spread}</td>"
                    f"<td>{angle}</td><td>{scale}</td><td>{delay}</td><td>{gain}</td>"
                    f"<td>{left}</td><td>{left_angle}</td></tr>")
    sensor_rows = "".join(
        f"<tr><td>{CHANNELS[s.channel]}</td><td>{STATES.get(s.state, escape(s.state))}</td>"
        f"<td>{escape(s.rom) or '—'}</td><td>{escape(s.model) or '—'}</td><td>{escape(s.cert) or '—'}</td>"
        f"<td>{_fmt(s.ratio or None, '.6g')}</td></tr>"
        for s in sorted((sensors or {}).values(), key=lambda s: s.port))
    sensor_table = (f"<h2>Sensores de corrente</h2><table><tr><th>Canal</th><th>Estado</th><th>ROM (série)</th>"
                    f"<th>Modelo</th><th>Certificado</th><th>Razão</th></tr>{sensor_rows}</table>"
                    if sensor_rows else "")
    conditions = [f"Frequência medida: {p.frequency_hz:.3f} Hz", f"Janelas usadas: {p.windows} (sem marcas)"]
    if info:
        conditions.append(f"Udin {info.udin:g} V · ligação {escape(info.wiring)} · relógio {escape(info.clock)}")
    if selftest:
        for side, name in ((0, "tensão"), (1, "corrente")):
            conditions.append(f"ADC da {name}: {_fmt(selftest.temp[side], '.1f', ' °C')}, "
                              f"referência {_fmt(selftest.ref[side], '.5f', ' V')} no pino")
    refs = [f"Tensão fase–N: {_fmt(p.v_ref, '.4f', ' V')}", f"Corrente: {_fmt(p.i_ref, '.4f', ' A')}",
            f"Ângulo da corrente: {_fmt(p.phi_ref_deg, '.3f', '°')}"]
    previous = (datetime.fromtimestamp(config.cal_utc_ms / 1000, timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
                if config.cal_utc_ms else "sem data")
    li = "".join
    return f"""<!doctype html><html lang="pt-BR"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PRISMA ANALYZER {escape(serial)} — calibração {escape(cal_id)}</title>
<style>
body{{font:14px/1.5 system-ui,'Segoe UI',sans-serif;max-width:1000px;margin:32px auto;padding:0 20px;color:#18222f}}
header{{border-bottom:2px solid #0f9fb8;padding-bottom:10px;margin-bottom:18px}}
h1{{margin:0;font-size:22px}} h2{{font-size:16px;margin-top:26px;color:#0b4f5c}}
dl{{display:grid;grid-template-columns:max-content 1fr;gap:4px 16px}} dt{{color:#5d6b7c}} dd{{margin:0}}
table{{border-collapse:collapse;margin:10px 0}} td,th{{border-bottom:1px solid #e1e6ec;padding:6px 10px;text-align:left}}
th{{background:#f2f5f8}} footer{{margin-top:28px;font-size:12px;color:#5d6b7c;border-top:1px solid #e1e6ec;padding-top:10px}}
</style>
<header><h1>PRISMA ANALYZER · Relatório de calibração</h1></header>
<dl>
<dt>Número de série</dt><dd><b>{escape(serial)}</b></dd>
<dt>Firmware</dt><dd>{escape(info.firmware) if info else '—'}</dd>
<dt>Identificação</dt><dd>{escape(cal_id) or '—'}</dd>
<dt>Data</dt><dd>{when.astimezone(timezone.utc):%Y-%m-%d %H:%M:%S} UTC</dd>
<dt>Operador</dt><dd>{escape(operator) or '—'}</dd>
<dt>Calibração anterior</dt><dd>{escape(config.cal_id) or 'nenhuma'} ({previous}){'' if config.saved else ' · não gravada'}</dd>
</dl>
<h2>Referências aplicadas</h2><ul>{li(f"<li>{r}</li>" for r in refs)}</ul>
<h2>Canais: como encontrado e coeficientes</h2>
<p>Como encontrado: leitura com a calibração anterior ÷ referência − 1. Como deixado: o mesmo, com
{f"{check.windows} janelas medidas depois da gravação" if check else "janelas medidas depois da gravação"
 " (<b>verificação não feita</b>: a referência foi desligada antes, ou o aparelho não confirmou a gravação)"}.</p>
<table><tr><th>Canal</th><th>Referência</th><th>Leitura</th><th>Erro</th><th>Dispersão</th><th>Erro de ângulo</th>
<th>Escala</th><th>Atraso (µs)</th><th>PGA</th><th>Erro depois</th><th>Ângulo depois</th></tr>{li(rows)}</table>
{sensor_table}
<h2>Condições</h2><ul>{li(f"<li>{c}</li>" for c in conditions)}</ul>
<footer>Incerteza da calibração: não declarada. Ela é a do padrão de referência somada à dispersão acima, e o
padrão ainda não está definido. Sem a incerteza e a rastreabilidade do padrão, este relatório registra o
ajuste, mas não é um certificado de calibração.</footer>
</html>"""


def write_calibration_report(base: Path, info: AnalyzerInfo | None, config: AnalyzerConfig,
                             proposal: CalibrationProposal, cal_id: str, when: datetime | None = None,
                             **kw) -> Path:
    when = when or datetime.now(timezone.utc)
    path = report_path(base, info.serial if info else "", cal_id, when)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(calibration_report(info, config, proposal, cal_id, when, **kw), encoding="utf-8")
    return path
