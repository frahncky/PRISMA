"""Onde fica a DEMOEM, que saiu deste repositório em 2026-12-12 para um repositório próprio.

O app PRISMA ainda fala com ela (protocolo, comandos, bootloader), e alguns testes compilam o
código C dela no PC. PRISMA_DEMOEM aponta a pasta; sem a variável, procura DEMOEM ao lado do
PRISMA (F:/DevIA/DEMOEM). Sem a pasta, esses testes são pulados.
"""
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DEMOEM = Path(os.environ.get("PRISMA_DEMOEM", ROOT.parent / "DEMOEM"))
INCLUDE = f"-I{DEMOEM / 'firmware' / 'include'}"


def precisa_demoem() -> Path:
    if not (DEMOEM / "firmware" / "include").is_dir():
        pytest.skip(f"DEMOEM não encontrada em {DEMOEM} (defina PRISMA_DEMOEM)")
    return DEMOEM
