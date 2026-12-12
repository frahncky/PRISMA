"""Preenche de novo todas as zonas de uma placa, numa sessão nova do pcbnew.

    python preencher.py placa.kicad_pcb

Última etapa antes do DRC final do gerar_pcb.py. Preenchidas na mesma sessão em que
foram criadas (potencia.py), as zonas guardam ilhas que o DRC aponta como cobre
isolado ("isolated_copper"): a remoção de ilhas usa a conectividade daquela sessão.
Carregando a placa salva, a conectividade sai completa e as ilhas são removidas.
"""
import sys

import pcbnew

PCB = sys.argv[1]
board = pcbnew.LoadBoard(PCB)
board.BuildConnectivity()
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(PCB, board)
print(f"  {len(board.Zones())} zonas preenchidas")
