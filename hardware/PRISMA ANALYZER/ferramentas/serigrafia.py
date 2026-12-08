"""Reposiciona as referências na serigrafia para não cobrir pads nem outra serigrafia.

    python.exe serigrafia.py <pcb>

Para cada peça (as maiores primeiro), tenta nesta ordem:
  1. em volta do courtyard: em cima, embaixo, à esquerda, à direita, nos cantos, depois mais longe;
  2. as mesmas posições com o texto a 90°;
  3. sobre o corpo, se o courtyard for grande (CIs, conectores): some depois da montagem.
O texto fica com 0,8 mm de altura e traço de 0,15 mm (mínimo comum dos fabricantes).
Sem lugar livre, a referência vai para a F.Fab (continua no desenho de montagem).

O teste de colisão usa retângulos: pads (com 0,15 mm de folga, a abertura da máscara),
serigrafia das peças e do texto da placa, referências já colocadas e a borda.
"""
import sys
import pcbnew

PCB = sys.argv[1]
MM = pcbnew.FromMM
ALTURA, TRACO = 0.8, 0.15
FOLGA_PAD, FOLGA_SILK, FOLGA_BORDA = 0.15, 0.1, 0.5
DENTRO_MIN = 20.0  # mm² de courtyard a partir do qual o texto pode ficar dentro do corpo

board = pcbnew.LoadBoard(PCB)
borda = board.GetBoardEdgesBoundingBox()
borda.Inflate(-MM(FOLGA_BORDA))


def caixa(item):
    return item.GetBoundingBox()


def inflar(bb, mm):
    b = pcbnew.BOX2I(bb.GetPosition(), bb.GetSize())
    b.Inflate(MM(mm))
    return b


pads, silk = [], []
for fp in board.GetFootprints():
    for p in fp.Pads():
        if p.IsOnLayer(pcbnew.F_Cu) or p.HasHole():
            pads.append(inflar(caixa(p), FOLGA_PAD))
    for g in fp.GraphicalItems():
        if g.GetLayer() == pcbnew.F_SilkS:
            silk.append(g)
for d in board.GetDrawings():
    if d.GetLayer() == pcbnew.F_SilkS:
        silk.append(d)
silk_shapes = [(caixa(g), g.GetEffectiveShape(pcbnew.F_SilkS)) for g in silk]
# Contornos do Edge.Cuts (borda e ranhuras): o texto fica a FOLGA_BORDA deles.
cortes = [(caixa(d), d.GetEffectiveShape(pcbnew.Edge_Cuts)) for d in board.GetDrawings()
          if d.GetLayer() == pcbnew.Edge_Cuts]
colocados = []


def livre(bb):
    if not borda.Contains(bb.GetOrigin()) or not borda.Contains(bb.GetEnd()):
        return False
    if any(bb.Intersects(p) for p in pads) or any(bb.Intersects(c) for c in colocados):
        return False
    rect = pcbnew.SHAPE_RECT(bb.GetPosition(), bb.GetWidth(), bb.GetHeight())
    for gb, shape in silk_shapes:
        if bb.Intersects(inflar(gb, FOLGA_SILK)) and shape.Collide(rect, MM(FOLGA_SILK)):
            return False
    for _, shape in cortes:
        if shape.Collide(rect, MM(FOLGA_BORDA)):
            return False
    return True


def candidatos(cy, w, h):
    """Centros possíveis para um texto de w × h (nm) em volta do courtyard cy."""
    cx, cyy = cy.GetCenter().x, cy.GetCenter().y
    g = MM(0.15)
    for extra in (0, MM(0.6), MM(1.5)):
        yield cx, cy.GetTop() - g - extra - h // 2
        yield cx, cy.GetBottom() + g + extra + h // 2
        yield cy.GetLeft() - g - extra - w // 2, cyy
        yield cy.GetRight() + g + extra + w // 2, cyy
        for sx in (-1, 1):  # cantos: em cima e embaixo, deslocado para os lados
            yield cx + sx * (cy.GetWidth() // 2), cy.GetTop() - g - extra - h // 2
            yield cx + sx * (cy.GetWidth() // 2), cy.GetBottom() + g + extra + h // 2


def tenta(ref, cy, dentro):
    for ang in (0, 90):
        ref.SetTextAngleDegrees(ang)
        ref.SetPosition(cy.GetCenter())
        bb = caixa(ref)
        w, h = bb.GetWidth(), bb.GetHeight()
        pontos = list(candidatos(cy, w, h))
        for x, y in pontos:
            ref.SetPosition(pcbnew.VECTOR2I(int(x), int(y)))
            bb = caixa(ref)
            if livre(bb):
                return bb
    if dentro:  # último recurso: sobre o corpo (some depois da montagem, mas fica no arquivo)
        ref.SetTextAngleDegrees(0)
        ref.SetPosition(cy.GetCenter())
        bb = caixa(ref)
        if livre(bb):
            return bb
    return None


fps = [fp for fp in board.GetFootprints() if fp.Reference().IsVisible() and not fp.GetReference().startswith("H")]
fps.sort(key=lambda fp: -fp.GetCourtyard(pcbnew.F_CrtYd).BBox().GetArea())
movidos = fab = 0
for fp in fps:
    ref = fp.Reference()
    ref.SetLayer(pcbnew.F_SilkS)
    ref.SetTextSize(pcbnew.VECTOR2I(MM(ALTURA), MM(ALTURA)))
    ref.SetTextThickness(MM(TRACO))
    ref.SetKeepUpright(True)
    baixo = fp.IsFlipped()                          # peça na face de baixo (placa 03): serigrafia de baixo
    cy = fp.GetCourtyard(pcbnew.B_CrtYd if baixo else pcbnew.F_CrtYd).BBox()
    if cy.GetWidth() == 0:
        cy = fp.GetBoundingBox(False)
    area = pcbnew.ToMM(cy.GetWidth()) * pcbnew.ToMM(cy.GetHeight())
    bb = tenta(ref, cy, area >= DENTRO_MIN)
    if bb is None:
        ref.SetTextAngleDegrees(0)
        ref.SetPosition(cy.GetCenter())
        ref.SetLayer(pcbnew.B_Fab if baixo else pcbnew.F_Fab)
        fab += 1
    else:
        if baixo:
            ref.SetLayer(pcbnew.B_SilkS)
            ref.SetMirrored(True)
        else:
            colocados.append(inflar(bb, FOLGA_SILK))
        movidos += 1

pcbnew.SaveBoard(PCB, board)
print(f"serigrafia: {movidos} referências reposicionadas, {fab} na F.Fab (sem lugar livre)")
