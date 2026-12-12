#!/usr/bin/env bash
# Executar na sessão gráfica do CM5, a partir de qualquer diretório.
# Uso: scripts/validar_cm5_2gb.sh [arquivo.json]
# Python do ambiente pode ser escolhido com PRISMA_PYTHON=/caminho/python.
set -euo pipefail

PRISMA_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
PRISMA_PYTHON="${PRISMA_PYTHON:-$PRISMA_ROOT/.venv/bin/python}"
if [[ ! -x "$PRISMA_PYTHON" ]]; then
  echo "Python do PRISMA não encontrado: $PRISMA_PYTHON" >&2
  echo "Instale o projeto no ambiente virtual ou defina PRISMA_PYTHON." >&2
  exit 1
fi
if [[ -z "${DISPLAY:-}" && -z "${WAYLAND_DISPLAY:-}" ]]; then
  echo "Execute na sessão gráfica do CM5 com a tela conectada." >&2
  exit 1
fi

PRISMA_RESULT="${1:-$PRISMA_ROOT/resultados/cm5-2gb.json}"
exec "$PRISMA_PYTHON" "$PRISMA_ROOT/scripts/avaliar_hmi.py" \
  --exigir-cm5-2gb --alvo cm5-2gb --duracao 120 --aquecimento 10 --saida "$PRISMA_RESULT"
