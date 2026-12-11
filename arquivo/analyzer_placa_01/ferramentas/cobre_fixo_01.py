"""Placa 01: cobre de potência desenhado antes do Freerouting (revisão de 2026-12-09).

placa_01.py chama aplicar(board) depois de posicionar os componentes e antes de exportar o
DSN. Cada área é uma zona de cobre (prioridade 20, ligação sólida aos pads) e cada via é
travada: o Freerouting recebe as zonas como planos fixos da rede e só roteia o resto; a
importação do SES mantém o que está travado.

As formas são retângulos em mm locais (canto superior esquerdo da placa). De cada forma
sai o cobre de outras redes (pads, vias e trilhas travadas, zonas fixas já desenhadas)
inflado da folga, e os corredores de fuga listados; o que sobra sem pad nem via da própria
rede é descartado. A ordem importa: quem vem antes fica com o espaço disputado.

Revisão manual: hardware/PRISMA ANALYZER/REVISAO_PCB.md.
"""
import pcbnew

OX, OY = 50.0, 50.0
W, H = 120.0, 90.0
MM = pcbnew.FromMM
ERR = MM(0.005)
FOLGA = 0.2          # zona fixa -> outra rede (a classe HighCurrent pede 0,15)
PRIO = 20            # acima das zonas de potencia.py (10) e do GND das faces (0)
NUCLEO = 0.3         # recuo da área proibida dentro de cada zona fixa
U3_DX = 6.5          # boost +5V_AUX deslocado para a direita (2026-12-10): espaço para o soquete do ESP32
F, B = pcbnew.F_Cu, pcbnew.B_Cu


def p(x, y):
    return pcbnew.VECTOR2I(MM(OX + x), MM(OY + y))


def ret(x1, y1, x2, y2):
    ps = pcbnew.SHAPE_POLY_SET()
    ps.NewOutline()
    for x, y in ((x1, y1), (x2, y1), (x2, y2), (x1, y2)):
        v = p(x, y)
        ps.Append(v.x, v.y)
    return ps


def uniao(formas):
    ps = pcbnew.SHAPE_POLY_SET()
    for f in formas:
        ps.BooleanAdd(f)
    return ps


class Cobre:
    def __init__(self, board):
        self.b = board
        self.zonas = []      # (rede, camada, SHAPE_POLY_SET) das zonas fixas já feitas

    def rede(self, nome):
        n = self.b.FindNet(nome)
        assert n is not None and n.GetNetCode() > 0, nome
        return n

    def via(self, rede, x, y, d=0.6, furo=0.3):
        v = pcbnew.PCB_VIA(self.b)
        v.SetPosition(p(x, y))
        v.SetWidth(MM(d))
        v.SetDrill(MM(furo))
        v.SetNet(self.rede(rede))
        v.SetLocked(True)
        self.b.Add(v)
        return v

    def trilha(self, rede, camada, pts, w=0.2):
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(self.b)
            t.SetStart(p(x1, y1))
            t.SetEnd(p(x2, y2))
            t.SetWidth(MM(w))
            t.SetLayer(camada)
            t.SetNet(self.rede(rede))
            t.SetLocked(True)
            self.b.Add(t)

    def zona(self, rede, camada, formas, sem=(), folga=FOLGA):
        """Zona fixa: união das formas, menos o cobre das outras redes e os corredores."""
        net = self.rede(rede)
        ps = uniao(formas)
        ps.BooleanIntersection(ret(0.5, 0.5, W - 0.5, H - 0.5))
        fora = pcbnew.SHAPE_POLY_SET()
        proprios = pcbnew.SHAPE_POLY_SET()       # cobre da própria rede: decide as ilhas
        for fp in self.b.GetFootprints():
            for pad in fp.Pads():
                no_cobre = pad.IsOnLayer(camada)
                if no_cobre and pad.GetNetname() == rede:
                    pad.TransformShapeToPolygon(proprios, camada, 0, ERR, pcbnew.ERROR_INSIDE)
                elif no_cobre or pad.HasHole():
                    pad.TransformShapeToPolygon(fora, camada, MM(folga), ERR, pcbnew.ERROR_OUTSIDE)
        for t in self.b.GetTracks():
            if not t.IsOnLayer(camada):
                continue
            if t.GetNetname() == rede:
                t.TransformShapeToPolygon(proprios, camada, 0, ERR, pcbnew.ERROR_INSIDE)
            else:
                t.TransformShapeToPolygon(fora, camada, MM(folga), ERR, pcbnew.ERROR_OUTSIDE)
        for r, c, z in self.zonas:
            if c == camada and r != rede:
                zz = pcbnew.SHAPE_POLY_SET(z)
                zz.Inflate(MM(folga), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, ERR)
                fora.BooleanAdd(zz)
        for s in sem:
            fora.BooleanAdd(ret(*s))
        ps.BooleanSubtract(fora)
        ps.Simplify()
        # só as ilhas que tocam cobre da própria rede
        final = pcbnew.SHAPE_POLY_SET()
        for i in range(ps.OutlineCount()):
            ilha = pcbnew.SHAPE_POLY_SET()
            ilha.AddOutline(ps.Outline(i))
            for h in range(ps.HoleCount(i)):
                ilha.AddHole(ps.Hole(i, h))
            toque = pcbnew.SHAPE_POLY_SET(ilha)
            toque.BooleanIntersection(proprios)
            if toque.Area() > MM(0.05) * MM(0.05):
                final.BooleanAdd(ilha)
        assert final.OutlineCount(), f"zona fixa vazia: {rede} {camada}"
        zn = pcbnew.ZONE(self.b)
        zn.SetLayer(camada)
        zn.SetNetCode(net.GetNetCode())
        zn.SetAssignedPriority(PRIO)
        zn.SetMinThickness(MM(0.25))
        zn.SetLocalClearance(MM(folga))
        zn.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        zn.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        zn.SetZoneName(f"fixo {rede} {self.b.GetLayerName(camada)}")
        ol = zn.Outline()
        for i in range(final.OutlineCount()):
            ol.AddOutline(final.Outline(i))
            for h in range(final.HoleCount(i)):
                ol.AddHole(final.Hole(i, h), i)
        self.b.Add(zn)
        self.zonas.append((rede, camada, pcbnew.SHAPE_POLY_SET(final)))
        self.proibir(rede, camada, final)
        return zn

    def proibir(self, rede, camada, forma):
        """Área proibida (sem trilha nem via) sob a zona: o Freerouting não trata um plano de
        outra rede numa face como obstáculo e passaria trilhas por dentro dele. A área fica
        NUCLEO mm para dentro da borda (as trilhas da própria rede encostam na zona por ali) e
        sem os pads e o cobre travado (o Freerouting descarta a área que contém o centro de
        um pad SMD, e o DRC acusaria as vias travadas)."""
        ko = pcbnew.SHAPE_POLY_SET(forma)
        ko.Deflate(MM(NUCLEO), pcbnew.CORNER_STRATEGY_CHAMFER_ALL_CORNERS, ERR)
        livre = pcbnew.SHAPE_POLY_SET()
        for fp in self.b.GetFootprints():
            for pad in fp.Pads():
                if pad.IsOnLayer(camada) or pad.HasHole():
                    pad.TransformShapeToPolygon(livre, camada, MM(NUCLEO), ERR, pcbnew.ERROR_OUTSIDE)
        for t in self.b.GetTracks():
            if t.IsOnLayer(camada):
                t.TransformShapeToPolygon(livre, camada, MM(NUCLEO), ERR, pcbnew.ERROR_OUTSIDE)
        ko.BooleanSubtract(livre)
        ko.Simplify()
        for i in range(ko.OutlineCount()):
            ilha = pcbnew.SHAPE_POLY_SET()
            ilha.AddOutline(ko.Outline(i))
            if ilha.Area() < MM(0.5) * MM(0.5):
                continue
            zn = pcbnew.ZONE(self.b)
            zn.SetIsRuleArea(True)
            zn.SetLayer(camada)
            zn.SetDoNotAllowTracks(True)
            zn.SetDoNotAllowVias(True)
            zn.SetDoNotAllowPads(False)
            zn.SetDoNotAllowFootprints(False)
            zn.SetDoNotAllowZoneFills(False)
            zn.SetZoneName(f"fixo-ko {rede} {self.b.GetLayerName(camada)}")
            ol = zn.Outline()
            ol.AddOutline(ko.Outline(i))
            for h in range(ko.HoleCount(i)):
                ol.AddHole(ko.Hole(i, h), 0)
            self.b.Add(zn)


def aplicar(board):
    c = Cobre(board)

    # ---- BQ25798 (U1 em 56, 25): vias sob o corpo -------------------------------------
    # O pacote não tem pad térmico; entre as fileiras de pads cabem 2 × 3 vias de 0,5 mm
    # para o GND (pino 27) e 2 × 3 para o SYS (pino 25). O SYS desce ao plano In2 e à área
    # de B.Cu que leva aos capacitores; o GND, ao plano In1.
    for y in (24.35, 25.1, 25.85):
        for x in (54.9, 55.6):
            c.via("GND", x, y, 0.5, 0.25)
        for x in (56.45, 57.15):
            c.via("/SYS", x, y, 0.5, 0.25)
    # fugas que passam entre as áreas: STAT (canto de cima à esquerda) e SDRV (à direita)
    c.trilha("/STAT", F, [(54.1, 23.4), (53.35, 22.95)])
    c.via("/STAT", 53.35, 22.95, 0.5, 0.25)
    c.trilha("/SDRV", F, [(57.86, 23.4), (58.3, 23.1), (58.75, 22.75)])
    c.via("/SDRV", 58.75, 22.75, 0.5, 0.25)
    # gates dos FETs de entrada: com as fontes frente a frente, o gate do Q1/Q3 fica em cima
    # e o do Q2/Q4 embaixo, separados pela área da fonte. Cada um sai pelo seu corredor até
    # uma via, e as duas vias se ligam em B.Cu (o Freerouting espremia uma trilha de 0,12 mm
    # entre as fontes e o dreno). O pino do U1 o Freerouting liga a qualquer ponto disso.
    for rede, y in (("/ACDRV1", 29.0), ("/ACDRV2", 15.0)):
        c.trilha(rede, F, [(33.44, y - 0.97), (33.44, y - 2.6)])
        c.via(rede, 33.44, y - 2.6, 0.5, 0.25)
        c.trilha(rede, F, [(38.56, y + 0.97), (38.56, y + 2.0)])
        c.via(rede, 38.56, y + 2.0, 0.5, 0.25)
        c.trilha(rede, B, [(33.44, y - 2.6), (38.56, y + 2.0)])
    # sensores de entrada do U1 (pino 8 = VIN_USB, pino 9 = VIN_DC): trilha fina travada em
    # B.Cu até uma via dentro da zona da rede. O Freerouting nem sempre liga um pino a uma zona.
    c.trilha("/VIN_USB", F, [(54.1, 26.2), (53.3, 26.2)])
    c.via("/VIN_USB", 53.3, 26.2, 0.5, 0.25)
    c.trilha("/VIN_USB", B, [(53.3, 26.2), (49.5, 26.2), (45.0, 21.7), (40.0, 11.4), (32.0, 11.4), (32.0, 12.5)])
    c.via("/VIN_USB", 32.0, 12.5, 0.5, 0.25)
    c.trilha("/VIN_DC", F, [(54.6, 26.85), (53.5, 27.8)])
    c.via("/VIN_DC", 53.5, 27.8, 0.5, 0.25)
    c.trilha("/VIN_DC", B, [(53.5, 27.8), (50.0, 31.3), (40.0, 32.6), (34.6, 32.6), (31.4, 30.8)])
    c.via("/VIN_DC", 31.4, 30.8, 0.5, 0.25)
    # BTST1: pino 4 -> C1 (acima dos capacitores do PMID), por baixo da faixa de VBUS e em B.Cu
    c.trilha("/BTST1", F, [(54.1, 24.6), (50.4, 24.6), (50.4, 24.75)])
    c.via("/BTST1", 50.4, 24.75, 0.5, 0.25)
    c.trilha("/BTST1", B, [(50.4, 24.75), (50.0, 24.35), (50.0, 16.2)])
    c.via("/BTST1", 50.0, 16.2, 0.5, 0.25)
    c.trilha("/BTST1", F, [(50.0, 16.2), (51.4, 15.78)])
    # vias de GND dos capacitores do conversor
    c.via("GND", 53.25, 20.17)                     # C11 (PMID, 100 nF)
    for x in (46.4, 48.7, 51.0):                   # C8–C10 (PMID, 10 µF)
        c.via("GND", x, 17.2)
    for x in (64.6, 67.2):                         # C18–C19 (BAT)
        c.via("GND", x, 21.15)
    # BTST2: o pad de C2 fica entre o SW2 e a faixa de BAT; sai por via para B.Cu
    c.trilha("/BTST2", F, [(61.2, 21.68), (62.1, 21.0)])
    c.via("/BTST2", 62.1, 21.0, 0.5, 0.25)
    # PROG e REGN (2026-12-10): com o soquete do ESP32, o I²C, o ~CE e o ~QON descem do U1 e o
    # Freerouting deixava estes dois sem ligar. É o traçado que ele fez na rev B: o REGN sai à
    # esquerda, passa sob a fileira de baixo do U1 em B.Cu e sobe pela via no pad 1 do R4 (o R6
    # ao lado, em F.Cu; o C3 também pela via no pad); o PROG sai à direita e desce ao R3 por B.Cu.
    c.trilha("/REGN", F, [(54.1, 25.0), (53.5013, 25.0), (53.3388, 25.1625)])
    c.via("/REGN", 53.3388, 25.1625)
    c.via("/REGN", 52.2, 28.075)
    c.trilha("/REGN", B, [(53.3388, 25.1625), (53.8075, 25.6312), (53.8075, 26.4675), (55.665, 28.325),
                          (65.5, 28.325)])
    c.trilha("/REGN", B, [(52.2, 28.075), (53.8075, 26.4675)])
    c.via("/REGN", 65.5, 28.325)
    c.trilha("/REGN", F, [(65.5, 28.325), (68.0, 28.325)])
    c.trilha("/PROG", F, [(57.9, 25.0), (59.067, 25.0), (59.1466, 25.0796), (60.5201, 25.0796),
                          (60.6731, 24.9266)])
    c.via("/PROG", 60.6731, 24.9266)
    c.trilha("/PROG", B, [(60.6731, 24.9266), (60.6731, 26.185), (61.8485, 27.3604)])
    c.via("/PROG", 61.8485, 27.3604)
    c.trilha("/PROG", F, [(61.8485, 27.3604), (62.0354, 27.3604), (63.0, 28.325)])
    # ACDRV1, ACDRV2, SDRV, BTST2 e ~INT (2026-12-10): também como na rev B. Sem isso o Freerouting
    # encostava o ACDRV2 no pino do ACDRV1 e não achava saída para o ~INT, preso entre o BAT, o PROG
    # e o SDRV. O ACDRV2 passa entre os pads do C3; o ~INT desce em B.Cu entre as colunas R4/R5 e
    # R6/R7 e chega ao J1-19 do DevKit (GPIO13) pela direita.
    c.trilha("/ACDRV1", F, [(55.4, 26.9), (55.4, 27.427), (50.746, 32.08), (39.64, 32.08), (38.56, 31.0)])
    c.trilha("/ACDRV2", F, [(55.0, 26.9), (55.0, 27.307), (53.965, 28.343), (53.296, 28.343),
                            (52.932, 27.978), (52.932, 27.6), (52.632, 27.3), (44.965, 27.3)])
    c.via("/ACDRV2", 44.965, 27.3)
    c.trilha("/ACDRV2", B, [(44.965, 27.3), (38.56, 20.895), (38.56, 17.0)])
    c.trilha("/SDRV", B, [(58.75, 22.75), (58.75, 26.23), (60.02, 27.5)])
    c.via("/SDRV", 60.02, 27.5)                    # no pad 1 do C4
    c.trilha("/BTST2", F, [(57.862, 25.4), (57.894, 25.431), (60.398, 25.431), (60.445, 25.478),
                           (61.896, 25.478), (62.1, 25.274)])
    c.via("/BTST2", 62.1, 25.274)
    c.trilha("/BTST2", B, [(62.1, 25.274), (62.1, 21.0)])
    c.trilha("/~{INT}", F, [(57.9, 24.6), (59.303, 24.6), (59.375, 24.528)])
    c.via("/~{INT}", 59.375, 24.528)
    c.trilha("/~{INT}", B, [(59.375, 24.528), (59.539, 24.364), (60.891, 24.364), (61.225, 24.698),
                            (61.225, 25.187), (62.492, 26.454), (66.75, 26.454), (66.75, 36.6),
                            (61.07, 42.28), (58.23, 42.28)])

    c.zona("GND", F, [ret(54.6, 24.0, 55.95, 26.4), ret(55.85, 23.7, 56.15, 24.1)])
    c.zona("/SYS", F, [ret(56.15, 24.0, 57.4, 26.4), ret(56.75, 23.7, 57.05, 24.1)])

    # PMID: pino 29 -> C11 (encostado no canto) -> C8–C10, por baixo do SW1
    c.zona("/PMID", F, [ret(45.5, 20.7, 54.85, 22.55), ret(54.5, 21.9, 55.2, 22.9)])
    # SW1: pino 28 -> L1:1 e C1; o canal sobe entre C11 e o SW2
    c.zona("/SW1", F, [ret(53.75, 11.75, 55.53, 18.25), ret(53.75, 18.0, 55.95, 19.95),
                       ret(55.0, 19.5, 55.95, 22.6), ret(55.4, 22.3, 55.7, 22.9),
                       ret(51.4, 13.8, 53.9, 14.65)])
    # SW2: pino 26 -> L1:2 e C2
    c.zona("/SW2", F, [ret(58.47, 11.75, 60.25, 18.25), ret(56.15, 18.0, 60.5, 22.3),
                       ret(56.3, 22.2, 56.6, 22.9), ret(60.3, 19.7, 61.2, 20.55)])
    # BAT: pinos 22/23 -> C18, C19 -> F2 (faixa larga até o fusível)
    # Até x = 70 a faixa fica acima de y = 24,3: por baixo saem INT, PROG, BTST2, BATP, ILIM, TS.
    c.zona("/BAT", F, [ret(58.0, 23.65, 59.4, 24.3), ret(59.2, 22.5, 70.0, 24.3),
                       ret(61.7, 21.8, 99.72, 24.3), ret(70.0, 21.8, 99.72, 25.6),
                       ret(94.28, 20.4, 99.72, 22.5)])
    # BAT_PACK: J3 (XT30 de 90° na borda y = 0, pino 1 em 84; 11,5) -> F2 (pino 1 em cima) e R8 (sente
    # junto do J3). Uma faixa entre o J3 e o F2, acima dos pads do J8 (y <= 7,5).
    c.zona("/BAT_PACK", F, [ret(82.25, 9.75, 99.72, 13.25), ret(94.28, 9.75, 99.72, 15.57),
                            ret(87.6, 12.0, 88.75, 15.6)])

    # VBUS: Q4 e Q2 (drenos) numa coluna, C5–C7, e uma faixa até os pinos 2/3 do U1.
    # A faixa estreita junto do U1 deixa passar STAT por cima e BTST1/REGN por baixo.
    c.zona("/VBUS", F, [ret(39.44, 13.77, 43.7, 31.8), ret(43.7, 22.9, 51.2, 24.3),
                        ret(51.0, 23.6, 54.0, 24.3)])
    # SRC: fontes de Q3/Q4 e Q1/Q2 frente a frente; o gate de cada FET foge por um corredor
    c.zona("/SRC2", F, [ret(33.1, 12.8, 38.9, 17.0)],
           sem=[(32.9, 11.0, 33.95, 14.1), (38.05, 15.9, 39.1, 17.6)])
    c.zona("/SRC1", F, [ret(33.1, 26.8, 38.9, 31.0)],
           sem=[(32.9, 25.0, 33.95, 28.1), (38.05, 29.9, 39.1, 31.6)])
    # VIN_USB: J1 (A9/B9) -> D1 -> dreno do Q3. CC1/CC2 saem por via, num corredor entre
    # os dois pinos de VBUS do conector.
    for y, n in ((13.5, "/CC1"), (14.5, "/CC2")):
        c.trilha(n, F, [(7.58, y), (9.25, y)])
        c.via(n, 9.25, y, 0.5, 0.25)
    c.zona("/VIN_USB", F, [ret(7.0, 11.9, 32.56, 16.25)], sem=[(6.5, 12.95, 9.75, 15.05)])
    # VIN_DC_J: J2 -> F1; VIN_DC: F1 -> dreno do Q1 e D2
    c.zona("/VIN_DC_J", F, [ret(10.25, 32.3, 22.42, 41.75)])
    c.zona("/VIN_DC", F, [ret(23.85, 27.78, 32.56, 39.4)])

    # SYS: fileira C17, C12–C16 com vias entre os pads; em B.Cu, do corpo do U1 até a fileira
    c.via("/SYS", 63.625, 19.45, 0.5, 0.25)        # entre C17 e C12
    for x in (65.95, 68.45, 70.95, 73.45, 75.9):
        c.via("/SYS", x, 19.45)
    c.zona("/SYS", F, [ret(62.2, 18.9, 76.5, 20.05)])
    c.zona("/SYS", B, [ret(55.9, 16.5, 57.4, 26.4), ret(57.4, 16.5, 59.0, 21.9), ret(59.0, 16.5, 76.5, 20.2)])

    # ---- boosts: SYS nos indutores por fileiras de vias; +5V_HMI até J6/J7 ----------
    # (o U3 e vizinhos ficam U3_DX à direita das posições da rev B; placa_01.py usa o mesmo valor)
    for x0, ref in ((22.75, "L2"), (60.75 + U3_DX, "L3")):
        for k in range(5):
            c.via("/SYS", x0 + 0.55 + 1.2 * k, 49.05)
        cap = x0 - 3.65                             # pad SYS de C23/C24 (C34/C35)
        c.via("/SYS", cap + 0.57, 52.25)
        c.zona("/SYS", F, [ret(cap, 48.4, x0 + 6.5, 51.53), ret(cap, 49.6, cap + 1.15, 54.9)])
    # VCC dos TPS61089 (pino 2 = saída do LDO interno): C21 (C32) colado no pino, com o GND
    # por via ao plano In1. O FSW (pino 1) sobe direto e passa por cima do capacitor até
    # o R14 (R19); o FB (pino 3) sai por baixo dele.
    for dx, n in ((0.0, "H"), (38.0 + U3_DX, "A")):
        c.trilha(f"/VCC_{n}", F, [(24.83 + dx, 61.75), (23.5 + dx, 61.75)])
        c.trilha("GND", F, [(21.925 + dx, 61.45), (20.9 + dx, 61.45)], 0.4)
        c.via("GND", 20.9 + dx, 61.45)
        c.trilha(f"/FSW_{n}", F, [(24.83 + dx, 61.25), (24.83 + dx, 60.2), (22.8 + dx, 60.2)])
    # TLV75733 (U4): C41 (entrada) e C42 (saída) junto dos pinos, GND por via ao plano
    c.trilha("/+5V_AUX", F, [(83.1, 60.44), (83.7, 61.05), (84.86, 61.05)], 0.4)
    c.trilha("GND", F, [(81.95, 62.0), (84.86, 62.0)], 0.4)
    c.via("GND", 81.95, 62.0)
    c.trilha("/+3V3", F, [(87.14, 61.05), (88.9, 61.05)], 0.4)
    c.trilha("GND", F, [(88.9, 62.61), (89.95, 62.61)], 0.4)
    c.via("GND", 89.95, 62.61)

    # nó de chaveamento: L2:2 (L3:2) -> pino 11 do TPS61089, com R14/C20 (R19/C31) nas pontas
    for dx, rede in ((0.0, "/SW_H"), (38.0 + U3_DX, "/SW_A")):
        c.zona(rede, F, [ret(22.75 + dx, 56.0, 29.67 + dx, 59.1), ret(25.45 + dx, 59.0, 26.55 + dx, 60.9)])
    c.zona("/+5V_HMI", F, [ret(26.12, 63.0, 27.22, 65.3), ret(25.3, 65.0, 26.7, 76.0),
                           ret(23.3, 68.9, 28.7, 70.05), ret(23.3, 74.1, 28.7, 75.6),
                           ret(9.0, 75.4, 28.7, 81.5), ret(9.0, 75.4, 11.6, 85.3),     # J6 (10,3; 84)
                           ret(20.5, 75.4, 23.1, 85.3)])                               # J7 (21,8; 84)
    return c
