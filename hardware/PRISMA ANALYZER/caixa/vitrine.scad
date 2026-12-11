// Vitrine do PRISMA ANALYZER: a caixa com as placas reais (STL do KiCad) no lugar dos blocos de montagem().
// Caixa da rev B, com as placas 01 e 02 rev B: a placa 01 foi arquivada (arquivo/analyzer_placa_01/) e o
// vitrine.py parou de gerar estas vistas em 2026-12-11 (versão que gerava: commit 0bc2844).
// Era gerada por ferramentas/vitrine.py, que exporta os STL das placas para ferramentas/saida/vitrine/ e renderiza
// as vistas. A bacia e a tampa vêm de stl/, os mesmos arquivos que vão para a impressora.
// Peças de compra (tela, Raspberry Pi, bornes, M8, pack) continuam como volumes aproximados.
include <caixa.scad>

peca = "nada";       // não desenha a peça padrão do caixa.scad
tampa_on = true;     // false: caixa aberta por trás
tela_on = true;      // false: sem a tela, para ver as placas pela frente
bacia_alpha = 1;     // < 1: bacia transparente

S = "../ferramentas/saida/vitrine/";   // placas
C = "stl/";                            // caixa

module placa(n, m) multmatrix(m) {
    color([0.10, 0.35, 0.18]) import(str(S, n, "_placa.stl"));
    color([0.22, 0.22, 0.24]) import(str(S, n, "_comp.stl"));
}

// KiCad (x; y para cima; z para fora da face de cima, placa entre z = 0 e 1,6) -> coordenadas da caixa.
// Em vista de frente, os componentes ficam virados para a frente e a face de trás da placa encosta em z_placa.
// Placa 02 rev B (KiCad x 50..210, y -170..-50): girada 90° no sentido horário.
m02 = [[0, -1, 0, W - p02[0] - 170], [-1, 0, 0, H - p02[1] + 50], [0, 0, -1, z_placa], [0, 0, 0, 1]];
// Placa 01 rev B (KiCad x 50..170, y -140..-50): girada 180°.
m01 = [[1, 0, 0, W - p01[0] - 170], [0, -1, 0, H - p01[1] - 140], [0, 0, -1, z_placa], [0, 0, 0, 1]];
// Placa 03 (KiCad x 50..120, y -72..-50): em pé na lateral esquerda, face dos M8 contra a parede (x = 13),
// M8 do KiCad y = -64 na profundidade z_m8 e o primeiro M8 (KiCad x = 58) em m8_y[0].
m03 = [[0, 0, 1, W - 14.6], [-1, 0, 0, H - (m8_y[0] - 58)], [0, -1, 0, z_m8 - 64], [0, 0, 0, 1]];

module vitrine() {
    color([0.16, 0.17, 0.19], bacia_alpha) import(str(C, "bacia.stl"));
    if (tampa_on) color([0.20, 0.21, 0.23]) translate([0, 0, D]) rotate([180, 0, 0]) import(str(C, "tampa.stl"));
    if (tela_on) {
        color("black") bloco_v(tela_x, tela_y, tela_w, tela_h, tf, tela_d);
        color([0.05, 0.25, 0.45]) bloco_v(tela_x + (tela_w - vis_w) / 2, tela_y + (tela_h - vis_h) / 2, vis_w, vis_h, tf - 0.2, 0.3);
    }
    color([0.15, 0.45, 0.25]) bloco_v(tela_x + 98, tela_y + 52, 85, 56, z_tela + 5, 22);       // Raspberry Pi 5 (volume)
    placa("p02", m02);
    placa("p01", m01);
    // ESP32-S3-DevKitC-1 no soquete J5 (11 mm acima da placa 01): o modelo dele no KiCad é VRML e não
    // entra no STL das placas, que só leva STEP. Placa do DevKit e módulo com a antena, pelo desenho DXF.
    color([0.10, 0.10, 0.12]) bloco_v(189.5, 14.4, 25.4, 62.9, z_placa - 1.6 - 12.6, 1.6);
    color([0.75, 0.75, 0.78]) bloco_v(193.25, 8.15, 18, 25.5, z_placa - 1.6 - 15.8, 3.2);
    placa("p03", m03);
    color([0.95, 0.55, 0.10], 0.45) difference() {                                            // chapa V-0
        bloco_v(p02[0], p02[1], p02[2], p02[3], z_v0, 1.5);
        bloco_v(p02[0] - 1, p02[1] + p02[3] - 70, 27, 71, z_v0 - 1, 3.5);                      // recorte dos M8
    }
    for (x = bornes_x) color("red") bloco_v(x - 6, 0, 12, 30, z_bornes - 6, 12);                       // bornes
    for (y = m8_y) color([0.15, 0.35, 0.8]) bloco_v(0, y - 7, 13, 14, z_m8 - 7, 14);                  // M8
    color([0.85, 0.75, 0.2]) bloco_v(bat[0], bat[1], bat[2], bat[3], Dt - bat_trilho - bat_d, bat_d);  // pack 1S2P
}

rotate([90, 0, 0]) vitrine();   // cima da caixa = +Z do OpenSCAD; frente para +Y
