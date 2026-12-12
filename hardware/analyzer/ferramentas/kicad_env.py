"""Caminhos do KiCad 10 e do Freerouting, ajustáveis por variável de ambiente.

    KICAD_DIR         pasta de instalação do KiCad 10 (padrão: C:/Program Files/KiCad/10.0)
    FREEROUTING_JAR   caminho do freerouting-2.x.jar (necessário só para rotear)
"""
import os

KICAD_DIR = os.environ.get("KICAD_DIR", "C:/Program Files/KiCad/10.0")
SHARE = f"{KICAD_DIR}/share/kicad"
FOOTPRINTS = f"{SHARE}/footprints"
CLI = f"{KICAD_DIR}/bin/kicad-cli.exe" if os.name == "nt" else "kicad-cli"
PYTHON = f"{KICAD_DIR}/bin/python.exe" if os.name == "nt" else "python3"
FREEROUTING_JAR = os.environ.get("FREEROUTING_JAR", "")
