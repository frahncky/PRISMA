// ESTUDO (2026-12-08): placas empilhadas atrás da tela, para a frente ter bordas iguais (≈ 18 mm).
// Só volumes, para ver a disposição; não é peça de impressão. A caixa em uso continua no caixa.scad.
//
//   openscad conceito_empilhado.scad                         caixa translúcida com tudo dentro
//   openscad -D explodir=1 conceito_empilhado.scad           camadas afastadas para trás
//   openscad -D corte=true conceito_empilhado.scad           corte no meio da largura, visto de lado
//
// Coordenadas como no caixa.scad: vista de FRENTE, x da esquerda para a direita, y de CIMA para baixo,
// z = profundidade a partir da face da frente. at() converte para o OpenSCAD.

explodir = 0;        // 0 = montado; 1 = camadas afastadas 45 mm cada
corte = false;       // true: corta a caixa no meio da largura
caixa_alpha = 0.25;  // transparência da caixa

// --- caixa: a frente segue a tela ---
t = 2.5;  tf = 2.5;  tl = 2.5;  r_ext = 6;
tela_w = 248.1;  tela_h = 166.9;  tela_d = 15.55;      // Touch Display 2 de 10,1"
vis_w = 217.6;   vis_h = 136.4;
W = 254;                                              // como hoje (mesa de 256 mm)
H = ceil(tela_h + 2 * (t + 0.5));                     // 173: a tela com 0,5 mm de folga para as paredes
tela_x = (W - tela_w) / 2;  tela_y = (H - tela_h) / 2;

// --- camadas em profundidade (z a partir da face da frente) ---
z_tela = tf;                     // 2,5 .. 18
z_pi   = tf + tela_d + 5;        // 23: Pi 5 nos espaçadores da tela
pi_d   = 22;                     // Pi + cooler [conferir]
ar     = 8;                      // espaço para o ar do cooler
z_p01c = z_pi + pi_d + ar;       // 53: componentes da placa 01, virados para a frente
p01_comp = 15;
z_p01  = z_p01c + p01_comp;      // 68: placa 01
z_band = z_p01 + 1.6;            // 69,6: bandeja impressa da placa 01
band_d = 2.5;
z_v0   = z_band + band_d + 4;    // 76: chapa V-0, barreira entre o sistema e a rede
z_p02c = z_v0 + 1.5 + 2.5;       // 80: componentes da placa 02, virados para a frente
p02_comp = 20;
z_p02  = z_p02c + p02_comp;      // 100: placa 02
col_h  = 8;                      // colunas da tampa
D = z_p02 + 1.6 + col_h + tl;    // ≈ 112: profundidade total
Dt = D - tl;

// --- peças na vista de frente: [x, y, largura, altura] ---
pi   = [tela_x + 98, tela_y + 52, 85, 56];   // mesma posição de hoje em relação à tela [conferir]
bat  = [12, 62, 80, 44];                     // 1S2P ao lado do Pi, na mesma camada
p01  = [W - t - 2 - 120, 38, 120, 90];       // à direita: USB-C, jack e botão na lateral direita
p02  = [45, 40, 160, 120];                   // DEITADA, girada 180° em relação ao KiCad:
                                             // JST dos M8 para cima, lado dos bornes para a direita
m8_x = [for (i = [0 : 3]) 30 + i * 18];      // M8 na face de cima, metade esquerda
bornes_x = [for (i = [0 : 4]) 140 + i * 19]; // bornes na face de cima, metade direita (perto do lado dos bornes)
z_bornes = z_p02c + 8;                       // bornes atrás da chapa V-0, junto da placa 02
z_m8 = z_p02c + 8;

fecho = [[t + 4, t + 4], [W - t - 4, t + 4], [t + 4, H - t - 4], [W - t - 4, H - t - 4],
         [118, t + 4], [127, H - t - 4]];

$fn = 40;

module at(x, y, z = 0) translate([W - x, H - y, z]) children();
module bloco_v(x, y, w, h, z0, d) at(x, y, z0) translate([-w, -h, 0]) cube([w, h, d]);
module caixa_arred(w, h, d, r) hull() for (x = [r, w - r], y = [r, h - r]) translate([x, y, 0]) cylinder(r = r, h = d);

// deslocamento de cada camada quando explodido
function dz(n) = explodir * 45 * n;

module casca() {
    difference() {
        caixa_arred(W, H, D, r_ext);
        translate([t, t, tf]) caixa_arred(W - 2 * t, H - 2 * t, D - tf - tl, r_ext - t);
        bloco_v((W - vis_w) / 2, tela_y + (tela_h - vis_h) / 2, vis_w, vis_h, -1, tf + 2);   // janela
        for (x = bornes_x) at(x, -1, z_bornes) rotate([90, 0, 0]) cylinder(d = 12.2, h = t + 2);
        for (x = m8_x) at(x, -1, z_m8) rotate([90, 0, 0]) cylinder(d = 12.2, h = t + 2);
        // ventilação na camada do Pi, em cima e embaixo, longe da rede
        for (x = [100 : 6 : 190]) if (abs(x - 118) > 7) bloco_v(x - 1.25, -1, 2.5, t + 2, z_pi + 2, 22);
        for (x = [100 : 6 : 190]) if (abs(x - 127) > 7) bloco_v(x - 1.25, H - t - 1, 2.5, t + 2, z_pi + 2, 22);
        // USB-C, jack e botão na lateral direita, na camada da placa 01
        bloco_v(W - t - 1, 60, t + 2, 10, z_p01 - 4, 4);
        at(W + 1, 100, z_p01 - 8) rotate([0, 90, 0]) cylinder(d = 9, h = t + 2);
        at(W + 1, 140, z_pi + 12) rotate([0, 90, 0]) cylinder(d = 12.2, h = t + 2);
    }
    for (p = fecho) at(p[0], p[1], 20) cylinder(d = 8, h = Dt - 20);
}

module conteudo() {
    // 1. tela
    color("black") bloco_v(tela_x, tela_y, tela_w, tela_h, z_tela, tela_d);
    color([0.05, 0.25, 0.45]) bloco_v(tela_x + (tela_w - vis_w) / 2, tela_y + (tela_h - vis_h) / 2, vis_w, vis_h, z_tela - 0.2, 0.3);
    // 2. Pi 5 com cooler e a bateria ao lado
    translate([0, 0, dz(1)]) {
        color([0.15, 0.45, 0.25]) bloco_v(pi[0], pi[1], pi[2], pi[3], z_pi, pi_d);
        color([0.85, 0.75, 0.2]) bloco_v(bat[0], bat[1], bat[2], bat[3], z_pi, 20);
    }
    // 3. placa 01 na bandeja impressa (presa na lateral direita e nas paredes de cima e de baixo)
    translate([0, 0, dz(2)]) {
        color([0.45, 0.45, 0.15]) bloco_v(p01[0], p01[1], p01[2], p01[3], z_p01c, p01_comp);
        color([0.10, 0.35, 0.18]) bloco_v(p01[0], p01[1], p01[2], p01[3], z_p01, 1.6);
        color([0.55, 0.55, 0.6]) {
            bloco_v(p01[0] - 4, p01[1] - 4, p01[2] + 4 + 2, p01[3] + 8, z_band, band_d);
            bloco_v(p01[0] - 4, t, 6, p01[1] - t - 4, z_band, band_d);                 // braço até a parede de cima
            bloco_v(p01[0] - 4, p01[1] + p01[3] + 4, 6, H - t - (p01[1] + p01[3] + 4), z_band, band_d);  // até embaixo
        }
    }
    // 4. chapa V-0 (barreira inteira entre o sistema, na frente, e a rede, atrás)
    translate([0, 0, dz(3)]) color([0.95, 0.55, 0.10], 0.5) bloco_v(t + 0.5, t + 0.5, W - 2 * t - 1, H - 2 * t - 1, z_v0, 1.5);
    // 5. placa 02 deitada, bornes e M8 em cima, placa 03 deitada sob a face de cima
    translate([0, 0, dz(4)]) {
        color([0.10, 0.35, 0.18]) bloco_v(p02[0], p02[1], p02[2], p02[3], z_p02, 1.6);
        color([0.2, 0.3, 0.25]) bloco_v(p02[0] + 3, p02[1] + 3, p02[2] - 6, p02[3] - 6, z_p02c, p02_comp);
        for (x = bornes_x) color("red") bloco_v(x - 6, 0, 12, 30, z_bornes - 6, 12);
        for (x = m8_x) color([0.15, 0.35, 0.8]) bloco_v(x - 7, 0, 14, 13, z_m8 - 7, 14);
        color([0.10, 0.35, 0.18]) bloco_v(m8_x[0] - 9, 13, 70, 1.6, z_m8 - 8, 22);   // placa 03
    }
}

// corte: tira a metade direita da casca (vista de frente) e deixa as peças inteiras
rotate([90, 0, 0]) {
    if (caixa_alpha > 0) color([0.16, 0.17, 0.19], caixa_alpha)
        if (corte) intersection() { casca(); translate([W / 2, -1, -1]) cube([W / 2 + 1, H + 2, D + 2]); }
        else casca();
    conteudo();
}
