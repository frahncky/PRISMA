"""Bancada da placa 02 rev B do PRISMA ANALYZER: liga pela USB, escuta e dá o veredito.

Uso:
    uv run python scripts/bancada_analyzer.py COM5 --ambiente 24 --segundos 60 --gravar sessao.log
    uv run python scripts/bancada_analyzer.py --sessao sessao.log --ambiente 24     # rever depois

Pede ``info``, ``config`` e ``sensors``, guarda o que chegar durante ``--segundos`` e
confere os critérios de prisma.core.analyzer_bench (partida, aquisição, autoteste,
sensores). O roteiro completo, com o que só se mede com instrumento, está em
docs/analyzer/bancada-rev-b.md (na tag antes-reorganizacao). Sessão gravada: uma linha
por mensagem, ``segundos<TAB>json``.
Sai com 0 se aprovada, 1 se alguma falha, 2 se faltaram dados.
"""
import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from prisma.core.analyzer import command  # noqa: E402
from prisma.core.analyzer_bench import FAIL, NO_DATA, BenchSession, report  # noqa: E402


def read_session(path: Path, session: BenchSession) -> None:
    for raw in path.read_text(encoding="utf-8").splitlines():
        stamp, _, line = raw.partition("\t")
        try:
            session.feed_line(float(stamp), line)
        except ValueError:
            session.bad_lines += 1


def listen(port: str, seconds: float, session: BenchSession, log: Path | None) -> None:
    import serial  # pyserial

    out = log.open("w", encoding="utf-8") if log else None
    try:
        with serial.Serial(port, 115200, timeout=0.2) as link:
            for name in ("info", "config", "sensors"):
                link.write(command(name))
            start = time.monotonic()
            buffer = b""
            while (now := time.monotonic() - start) < seconds:
                buffer += link.read(4096)
                *lines, buffer = buffer.split(b"\n")
                for line in lines:
                    text = line.decode("utf-8", "replace").strip()
                    if not text:
                        continue
                    session.feed_line(now, text)
                    if out:
                        out.write(f"{now:.3f}\t{text}\n")
                print(f"\r{now:5.0f} s · {len(session.status)} estado(s) · {len(session.selftest)} autoteste(s)",
                      end="", flush=True)
            print()
    finally:
        if out:
            out.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("porta", nargs="?", help="porta USB do aparelho (ex.: COM5)")
    parser.add_argument("--sessao", type=Path, help="rever uma sessão gravada em vez de ligar")
    parser.add_argument("--segundos", type=float, default=60.0, help="duração da escuta (padrão 60 s)")
    parser.add_argument("--ambiente", type=float, help="temperatura ambiente (°C) para conferir os NTCs")
    parser.add_argument("--gravar", type=Path, help="grava a sessão para rever depois")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # °C e µs também quando a saída vai para arquivo
    if bool(args.porta) == bool(args.sessao):
        parser.error("informe a porta ou --sessao")

    session = BenchSession(ambient_c=args.ambiente)
    if args.sessao:
        read_session(args.sessao, session)
    else:
        listen(args.porta, args.segundos, session, args.gravar)
    checks = session.evaluate()
    print(report(checks))
    if session.bad_lines:
        print(f"Linhas que não se leram: {session.bad_lines}.")
    if any(c.result == FAIL for c in checks):
        return 1
    return 2 if any(c.result == NO_DATA for c in checks) else 0


if __name__ == "__main__":
    sys.exit(main())
