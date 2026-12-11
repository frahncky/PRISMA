// ESTUDO (2026-12-10): tela de 7" deitada e uma placa de medição só, encaixada no Pi 5 como HAT.
// Só volumes, para ver a disposição; não é peça de impressão. A caixa em uso continua no caixa.scad.
//
//   openscad conceito_hat_7.scad                      caixa translúcida com tudo dentro
//   openscad -D explodir=1 conceito_hat_7.scad        camadas afastadas para trás
//   openscad -D corte=true conceito_hat_7.scad        sem a metade de cima da caixa
//   openscad -D mostrar=1 -D caixa_alpha=0 conceito_hat_7.scad   só a tela e a camada do Pi
//
// Coordenadas como no caixa.scad: vista de FRENTE, x da esquerda para a direita, y de CIMA para baixo,
// z = profundidade a partir da face da frente. at() converte para o OpenSCAD.
//
// Fontes: Touch Display 2 7" (product brief RP-010429, "Physical specification"); Raspberry Pi 5
// (desenho mecânico RP-008347); Active Cooler (product brief RP-008188); HAT+ (RP-008281, cap. 7).
// O que não sai desses desenhos está marcado [conferir] ou [proposta]. Relatório: conceito_hat_7.md.

explodir = 0;        // 0 = montado; 1 = camadas afastadas 35 mm cada
corte = false;       // true: tira a metade de cima da caixa
caixa_alpha = 0.25;  // transparência da caixa
mostrar = 3;         // 1 = tela e camada do Pi; 2 = + placa de medição; 3 = + chapa V-0

// --- caixa: a frente segue a tela, com 0,5 mm de folga para as paredes ---
t = 2.5;  tf = 2.5;  tl = 2.5;  r_ext = 6;

// --- tela: Touch Display 2 de 7", deitada; o lado de cima do retrato fica à ESQUERDA ---
tela_w = 189.32;  tela_h = 120.24;  tela_d = 14.92;    // contorno; espessura sem a película
vis_w = 155.36;   vis_h = 87.74;                       // área visível, centrada no contorno
chapa_d = 8.5;                                         // da frente do vidro à chapa de trás [conferir]
W = ceil(tela_w + 2 * (t + 0.5));                      // 196
H = ceil(tela_h + 2 * (t + 0.5));                      // 127
tela_x = (W - tela_w) / 2;  tela_y = (H - tela_h) / 2;
cy = tela_y + tela_h / 2;                              // a tela é simétrica na altura
chapa = [tela_x + 6.45, tela_y + 10.265, 168.55, 99.71];   // chapa de trás da tela
// abas de fixação nas costas da tela: 140 × 70,71 mm entre furos [conferir a posição no comprimento]
abas = [for (x = [chapa[0] + 18.21, chapa[0] + 18.21 + 140], y = [cy - 35.355, cy + 35.355]) [x, y]];

// --- Pi 5: furos de 58 × 49 nas costas da tela. Visto de frente, a barra de 40 pinos fica EMBAIXO
//     e as USB e a Ethernet à DIREITA (a outra montagem possível é a mesma girada 180°) ---
pi_fx = [chapa[0] + 68, chapa[0] + 68 + 58];
pi_fy = [cy - 24.5, cy + 24.5];
pi = [pi_fx[0] - 3.5, pi_fy[0] - 3.5, 85, 56];
eth = 3;                                               // USB e Ethernet passam 3 mm da borda do Pi
barra = [(pi_fx[0] + pi_fx[1]) / 2 - 25.4, pi_fy[1] - 2.54, 50.8, 5.08];   // 2 × 20, na linha dos furos

// --- camadas em profundidade (z a partir da face da frente) ---
z_tela   = tf;                       // 2,5
z_chapa  = tf + chapa_d;             // 11: chapa de trás da tela
z_pi     = tf + tela_d;              // 17,4: placa do Pi nos espaçadores da tela [conferir]
pi_pcb   = 1.6;
cooler   = 13.7;                     // Active Cooler acima da placa do Pi
vao_hat  = 18;                       // HAT+ pede ≥ 15 (16 ideal com o cooler); 18 porque a placa cobre as USB e a
                                     // Ethernet do Pi (≈ 16 mm de altura) [conferir a altura e a barra fêmea]
z_pm     = z_pi + pi_pcb + vao_hat;  // 37: face da frente da placa de medição
pm_pcb   = 1.6;
pecas    = 2.5;                      // peça mais alta sob os bornes e os M8 (MELF dos divisores: 2,3 mm)
z_bornes = z_pm + pm_pcb + pecas + 0.5 + 7;   // 48,6: eixo dos bornes e dos M8 (Ø 12 e Ø 14), 0,5 mm acima das peças
z_v0     = z_bornes + 8;             // 56,6: chapa V-0 atrás dos bornes (Ø 12,2 com porca)
D  = ceil(z_v0 + 1.5 + 1 + tl);      // 62: profundidade total
Dt = D - tl;

// --- placa de medição (a única placa própria) ---
pm = [(W - 186) / 2, (H - 118) / 2, 186, 118];          // 186 × 118 (placa 02 rev C)
barreira = [pi[0] - 7.2, pm[1], 7.2, pm[3]];            // faixa sem cobre de 7,2 mm, encostada no Pi
lado_rede = barreira[0] - pm[0];                        // ≈ 62 mm (hoje, 78,6 mm)
esp = [pm[0] + pm[2] - 99, pm[1], 18, 25.5];            // ESP32-S3-WROOM-1 da rev C, antena na borda de cima
bornes_y = [for (i = [0 : 4]) cy + (i - 2) * 19];       // L1 L2 L3 N PE na parede da esquerda
m8_x = [for (i = [0 : 3]) 134 + i * 16];                // IA IB IC IN na parede de CIMA, sobre os JST da rev C

// --- camada do Pi: bateria e UPS comprados, ao lado do Pi ---
bat = [pm[0] + 1, cy - 19, 66, 38];                     // 1S2P de 18650 deitado, entre as abas da tela
ups = [pi[0], pi[1] + pi[3] + 2, 85, 28];               // módulo UPS [escolher]: faixa embaixo do Pi

$fn = 40;

module at(x, y, z = 0) translate([W - x, H - y, z]) children();
module bloco_v(x, y, w, h, z0, d) at(x, y, z0) translate([-w, -h, 0]) cube([w, h, d]);
module caixa_arred(w, h, d, r) hull() for (x = [r, w - r], y = [r, h - r]) translate([x, y, 0]) cylinder(r = r, h = d);

function dz(n) = explodir * 35 * n;

module casca() {
    difference() {
        caixa_arred(W, H, D, r_ext);
        translate([t, t, tf]) caixa_arred(W - 2 * t, H - 2 * t, D - tf - tl, r_ext - t);
        bloco_v((W - vis_w) / 2, (H - vis_h) / 2, vis_w, vis_h, -1, tf + 2);                 // janela
        for (y = bornes_y) at(-1, y, z_bornes) rotate([0, -90, 0]) cylinder(d = 12.2, h = t + 2);
        for (x = m8_x) at(x, -1, z_bornes) rotate([90, 0, 0]) cylinder(d = 12.2, h = t + 2);
        // ventilação na camada do Pi, em cima e embaixo, do lado do sistema
        for (x = [84 : 6 : 186]) {
            bloco_v(x - 1.25, -1, 2.5, t + 2, z_pi + 1, 16);
            bloco_v(x - 1.25, H - t - 1, 2.5, t + 2, z_pi + 1, 16);
        }
        // entrada USB-C do UPS na parede de baixo, longe dos bornes
        bloco_v(ups[0] + 10, H - t - 1, 10, t + 2, z_chapa + 4, 4);
    }
}

module conteudo() {
    // 1. tela, com a chapa de trás e as abas
    color("black") bloco_v(tela_x, tela_y, tela_w, tela_h, z_tela, chapa_d);
    color([0.05, 0.25, 0.45]) bloco_v((W - vis_w) / 2, (H - vis_h) / 2, vis_w, vis_h, z_tela - 0.2, 0.3);
    color([0.6, 0.6, 0.62]) bloco_v(chapa[0], chapa[1], chapa[2], chapa[3], z_chapa - 0.5, 0.5);
    for (a = abas) color([0.5, 0.5, 0.52]) bloco_v(a[0] - 4, a[1] - 3, 8, 6, z_chapa, 2);
    // 2. Pi 5 com o Active Cooler, a bateria e o UPS
    translate([0, 0, dz(1)]) {
        for (x = pi_fx, y = pi_fy) color("gold") at(x, y, z_chapa) cylinder(d = 5, h = z_pi - z_chapa);
        color([0.15, 0.45, 0.25]) bloco_v(pi[0], pi[1], pi[2], pi[3], z_pi, pi_pcb);
        color([0.7, 0.7, 0.72]) bloco_v(pi[0] + 85 - 21 + eth, pi[1] + 2, 21, 52, z_pi + pi_pcb, 15.5);  // USB, Ethernet
        color([0.75, 0.76, 0.78]) bloco_v(pi[0] + 12, pi[1] + 8, 63.5, 42.5, z_pi + pi_pcb, cooler);    // cooler
        color("black") bloco_v(barra[0], barra[1], barra[2], barra[3], z_pi + pi_pcb, 8.5);
        color([0.85, 0.75, 0.2]) bloco_v(bat[0], bat[1], bat[2], bat[3], z_chapa + 2, 19.5);
        color([0.2, 0.4, 0.7]) bloco_v(ups[0], ups[1], ups[2], ups[3], z_chapa, 15);
    }
    // 3. placa de medição (rev C): rede à esquerda, sistema à direita, barra fêmea alta na face da frente
    if (mostrar >= 2) translate([0, 0, dz(2)]) {
        color([0.10, 0.35, 0.18]) bloco_v(pm[0], pm[1], pm[2], pm[3], z_pm, pm_pcb);
        color([0.75, 0.15, 0.12], 0.6) bloco_v(pm[0], pm[1], lado_rede, pm[3], z_pm + pm_pcb, 0.3);  // lado da rede
        color("white") bloco_v(barreira[0], barreira[1], barreira[2], barreira[3], z_pm + pm_pcb, 0.4);
        color("black") bloco_v(barra[0], barra[1], barra[2], barra[3], z_pi + pi_pcb + 2.5, vao_hat - 2.5);
        color([0.1, 0.1, 0.12]) bloco_v(esp[0], esp[1], esp[2], esp[3], z_pm + pm_pcb, 3.1);
        color([0.95, 0.95, 0.9], 0.5) bloco_v(pm[0], pm[1], lado_rede, pm[3], z_pm - 0.5, 0.5);  // película isolante
        for (y = bornes_y) color("red") at(0, y, z_bornes) rotate([0, 90, 0]) cylinder(d = 12, h = 30);
        for (x = m8_x) color([0.15, 0.35, 0.8]) at(x, 0, z_bornes) rotate([90, 0, 0]) cylinder(d = 14, h = 13);
    }
    // 4. chapa V-0 atrás do lado da rede e dos bornes
    if (mostrar >= 3) translate([0, 0, dz(3)]) color([0.95, 0.55, 0.10], 0.5) bloco_v(t + 0.5, t + 0.5, barreira[0] + 10, H - 2 * t - 1, z_v0, 1.5);
}

echo(str("caixa ", W, " x ", H, " x ", D, " mm; lado da rede ", lado_rede, " mm; Pi de x ", pi[0], " a ", pi[0] + 85 + eth,
         "; barra de 40 pinos de x ", barra[0], " a ", barra[0] + barra[2], ", y ", barra[1] + barra[3] / 2));

rotate([90, 0, 0]) {
    if (caixa_alpha > 0) color([0.16, 0.17, 0.19], caixa_alpha)
        if (corte) intersection() { casca(); translate([-1, -1, -1]) cube([W + 2, H / 2 + 1, D + 2]); }
        else casca();
    conteudo();
}
