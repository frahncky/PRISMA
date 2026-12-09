// Caixa impressa do PRISMA ANALYZER (protótipo em PLA, Bambu Lab P2S, mesa 256 × 256 mm).
//
//   openscad -D 'peca="bacia"' -o bacia.stl caixa.scad     frente + paredes (imprimir com a frente na mesa)
//   openscad -D 'peca="tampa"' -o tampa.stl caixa.scad     tampa traseira com as colunas das placas
//   openscad -D 'peca="montagem"' caixa.scad               conjunto com tela, Pi, placas e conectores (conferência)
//
// Coordenadas de projeto: vista de FRENTE, x da esquerda para a direita e y de CIMA para baixo (mm a partir do
// canto de fora, em cima à esquerda); z = profundidade a partir da face da frente. at() converte para o OpenSCAD.
// Peças de compra: o volume delas em montagem() é aproximado; cotas a conferir estão marcadas [conferir].

peca = "montagem";

// --- caixa ---
W = 254;          // largura (mesa de 256)
H = 173;          // altura: tela de 166,9 com a mesma folga dos lados (≈ 0,5 mm), bordas de ≈ 18 mm nos quatro lados
D = 85;           // profundidade total
t = 2.5;          // parede
tf = 2.5;         // espessura da frente
tl = 2.5;         // espessura da tampa
r_int = 1;        // raio dos cantos de dentro: o vidro da tela chega quase nas 4 paredes
r_ext = r_int + t;// raio dos cantos de fora: concêntrico com o de dentro, parede de 2,5 mm também no canto
Dt = D - tl;      // profundidade da bacia

// --- tela: Raspberry Pi Touch Display 2, 10,1" (product brief, "Physical specification") ---
tela_w = 248.1;  tela_h = 166.9;  tela_d = 15.55;      // contorno e espessura total
vis_w = 217.6;   vis_h = 136.4;                         // área visível (centrada)
tela_x = (W - tela_w) / 2;  tela_y = (H - tela_h) / 2;  // canto de cima à esquerda do vidro: centrada na caixa,
                                                         // com ≈ 0,5 mm de folga para as 4 paredes
z_tela = tf + tela_d;                                    // costas da tela

// --- inserts térmicos M3 (PLA) ---
ins_d = 4.2;  ins_h = 6;  boss_d = 8;  parafuso_d = 3.4;

// --- placas (vista de frente; componentes virados para a frente) ---
placa_hs = 8;                                  // altura das colunas na tampa
z_placa = Dt - placa_hs;                       // face de trás da placa encosta na coluna
// placa 02 rev B (160 × 120) girada 90° no sentido horário: lado dos bornes para cima, JST dos M8 à esquerda
p02 = [4, 6.5, 120, 160];                      // x, y, largura, altura na vista de frente (centrada na altura)
p02_furos = [[7.5, 10], [120.5, 10], [7.5, 163], [120.5, 163]];
p02_fecho = [p02_furos[0], p02_furos[2]];      // os 2 furos da esquerda também fecham a caixa (ver fecho)
// placa 01 (120 × 90) girada 180°: USB-C e jack para a direita, XT30 para dentro
p01 = [129, 14, 120, 90];
p01_furos = [[132.5, 17.5], [245.5, 17.5], [132.5, 100.5], [245.5, 100.5]];
// A placa 04 (áudio) e o alto-falante saíram da caixa em 2026-12-08: a frente embaixo da tela fica lisa.

// --- painel ---
borne_d = 12.2;                                // Hirschmann SEB 2610 F4,8: furo de 12,2 mm
bornes_x = [26, 45, 64, 83, 102];              // L1, L2, L3, N, PE (face de cima, metade esquerda)
z_bornes = 38;                                 // na frente da chapa V-0 (z 52), que vai quase até a parede de cima
m8_d = 12.2;  m8_chato = 10;                   // Phoenix 1694376: furo Ø 12,2 em "D", chato a 10 mm (datasheet)
m8_passo = 18;                                 // = PASSO no placa_03.py (16 mm não dá: as porcas de M12 encostam)
m8_y = [for (i = [0 : 3]) 101 + i * m8_passo];  // I1, I2, I3, IN (lateral esquerda), soldados na placa 03; a placa 03
                                               // começa em y 93, 7,9 mm abaixo do fim do cobre da rede (y 85,1)
z_m8 = 40;
reforco = 1.5;                                 // bornes: parede local de 4 mm (painel até 6 mm)
reforco_m8 = 1.0;                              // M8: parede de 3,5 mm (painel até 4,0 mm no datasheet)
usb_y = 14 + 76;  usb_z = z_placa - 1.6 - 1.6; // USB-C (J1 da placa 01) [conferir altura]
jack_y = 14 + 50; jack_z = z_placa - 1.6 - 6.5;// jack 12 V (J2) [conferir altura do centro]
botao_y = 140;  botao_z = 40;  botao_d = 12.2; // botão liga/desliga de painel (fio até o QON) [conferir]

// --- bateria 1S2P (2 × 18650, AUTONOMIA.md da placa 01): berço na tampa, embaixo da placa 01 ---
// O pack (suporte de 2 vias ou células soldadas) apoia em 3 trilhos e é preso por 2 abraçadeiras
// que passam por baixo dele, entre os trilhos, e saem pelos vãos das paredes. [conferir no pack]
bat = [139, 108, 80, 44];                      // vão interno: x, y, largura, altura na vista de frente
bat_d = 20;                                    // espessura do pack
bat_trilho = 2.5;                              // folga embaixo para a abraçadeira
berco_h = 8;  berco_t = 2;                     // parede do berço
bat_abr = [20, 60];                            // abraçadeiras (x a partir de bat[0]), vãos de 6 mm

// --- colunas de fechamento (bacia); [x, y, parede mais próxima, z do topo, z mínimo do pé] ---
// A placa 02 ocupa a altura toda do lado esquerdo, então as 2 colunas desse lado ficam nos furos da esquerda dela
// e o parafuso atravessa tampa, coluna da tampa e placa 02 até o inserto da coluna:
//  - em cima (lado da rede): a coluna para na chapa V-0, que fica presa entre ela e um espaçador; parafuso e
//    espaçador de NÁILON, porque o furo é do lado da rede e a cabeça do parafuso fica na tampa, por fora;
//  - embaixo (lado do sistema, no recorte da chapa V-0): a coluna vai até a placa 02; parafuso de aço.
// As outras 4 vão até a tampa, como antes.
z_fecho = 27;                                  // coluna atrás da tela começa no mínimo aqui
z_v0 = z_placa - 20 - 2.5;                     // face da frente da chapa V-0
z_fecho_m8 = z_m8 + 11;                        // atrás do corpo do M8 de baixo (até z_m8 + 7), com a mão-francesa
fecho = [[W - t - 3.5, t + 3.5, "cima", Dt, z_fecho], [185, t + 3.5, "cima", Dt, z_fecho],
         [W - t - 3.5, H - t - 3.5, "baixo", Dt, z_fecho], [130, H - t - 3.5, "baixo", Dt, z_fecho],
         [p02_fecho[0][0], p02_fecho[0][1], "cima", z_v0, z_fecho],
         [p02_fecho[1][0], p02_fecho[1][1], "baixo", z_placa - 1.6, z_fecho_m8]];

$fn = 48;

module at(x, y, z = 0) translate([W - x, H - y, z]) children();

// caixa (x, y, largura, altura em vista de frente) entre z0 e z0 + d
module bloco_v(x, y, w, h, z0, d) at(x, y, z0) translate([-w, -h, 0]) cube([w, h, d]);

module caixa_arred(w, h, d, r) {
    hull() for (x = [r, w - r], y = [r, h - r]) translate([x, y, 0]) cylinder(r = r, h = d);
}

// furo passante numa parede, eixo perpendicular a ela
// furo redondo, ou em "D" com o chato a `chato` mm do lado oposto (no eixo x local)
module furo_d(d, h, chato = 0) {
    if (chato > 0) intersection() { cylinder(d = d, h = h); translate([-d / 2, -d / 2, -1]) cube([chato, d, h + 2]); }
    else cylinder(d = d, h = h);
}

// furo passante numa parede, eixo perpendicular a ela (no "D", o chato fica para o lado da tampa)
module furo_parede(lado, pos, z, d, chato = 0) {
    h = t + reforco + 2;
    if (lado == "cima")  at(pos, -1, z)    rotate([90, 0, 0]) furo_d(d, h, chato);
    if (lado == "baixo") at(pos, H + 1, z) rotate([-90, 0, 0]) furo_d(d, h, chato);
    if (lado == "esq")   at(-1, pos, z)    rotate([0, -90, 0]) furo_d(d, h, chato);
    if (lado == "dir")   at(W + 1, pos, z) rotate([0, 90, 0]) furo_d(d, h, chato);
}

// disco de reforço por dentro da parede
module reforco_parede(lado, pos, z, d, h = reforco) {
    if (lado == "cima") at(pos, t - 0.01, z) rotate([90, 0, 0]) cylinder(d = d, h = h);
    if (lado == "esq")  at(t - 0.01, pos, z) rotate([0, -90, 0]) cylinder(d = d, h = h);
}

// coluna de fechamento presa na parede, com mão-francesa de 45° por baixo (imprime sem suporte)
module coluna_fecho(p) {
    dy = p[2] == "cima" ? p[1] - t : H - t - p[1];          // distância do centro à parede
    yw = p[2] == "cima" ? t - 0.5 : H - t;
    atras = p[1] + boss_d / 2 > tela_y - 2 && p[1] - boss_d / 2 < tela_y + tela_h + 2;
    // atrás da tela, a mão-francesa começa na parede logo atrás do vidro
    z0 = atras ? max(p[4], z_tela + 0.5 + dy + boss_d / 2) : tf;
    at(p[0], p[1], z0) cylinder(d = boss_d, h = p[3] - z0);
    if (z0 > tf) hull() {
        at(p[0], p[1], z0) cylinder(d = boss_d, h = 0.01);
        bloco_v(p[0] - boss_d / 2, yw, boss_d, 0.5, z0 - dy - boss_d / 2, 0.01);
    }
}

module bacia() {
    difference() {
        union() {
            difference() {
                caixa_arred(W, H, Dt, r_ext);
                translate([t, t, tf]) caixa_arred(W - 2 * t, H - 2 * t, Dt, r_int);
            }
            // sem batentes: as 4 paredes seguram o vidro
            for (p = fecho) coluna_fecho(p);
            for (x = bornes_x) reforco_parede("cima", x, z_bornes, 18);
            for (y = m8_y) reforco_parede("esq", y, z_m8, 17, reforco_m8);   // Ø 17 < passo de 18
        }
        // janela da área visível
        bloco_v((W - vis_w) / 2, tela_y + (tela_h - vis_h) / 2, vis_w, vis_h, -1, tf + 2);
        // insertos das colunas de fechamento, com 4 mm a mais de furo para a ponta do parafuso
        for (p = fecho) at(p[0], p[1], p[3] - ins_h) cylinder(d = ins_d, h = ins_h + 1);
        for (p = fecho) at(p[0], p[1], p[3] - ins_h - 4) cylinder(d = parafuso_d, h = 5);
        // painel
        for (x = bornes_x) furo_parede("cima", x, z_bornes, borne_d);
        for (y = m8_y) furo_parede("esq", y, z_m8, m8_d, m8_chato);
        bloco_v(W - t - 1, usb_y - 5, t + 2, 10, usb_z - 2, 4);                 // USB-C 10 × 4
        furo_parede("dir", jack_y, jack_z, 9);                                   // jack 12 V
        furo_parede("dir", botao_y, botao_z, botao_d);
        // ventilação só do lado direito, longe da rede (em cima e embaixo)
        for (x = [150 : 6 : 240]) if (abs(x - 185) > 7) bloco_v(x - 1.25, -1, 2.5, t + 2, 30, 40);
        for (x = [150 : 6 : 240]) bloco_v(x - 1.25, H - t - 1, 2.5, t + 2, 30, 40);
    }
}

module tampa() {
    difference() {
        union() {
            translate([0, 0, Dt]) caixa_arred(W, H, tl, r_ext);
            // degrau que encaixa por dentro da bacia (centra a tampa)
            translate([t + 0.3, t + 0.3, Dt - 2]) difference() {
                caixa_arred(W - 2 * t - 0.6, H - 2 * t - 0.6, 2.01, r_int);
                translate([1.6, 1.6, -1]) caixa_arred(W - 2 * t - 3.8, H - 2 * t - 3.8, 4, 1);
            }
            // colunas das placas
            for (p = concat(p02_furos, p01_furos)) at(p[0], p[1], z_placa) cylinder(d = boss_d, h = placa_hs);
            // nervura isolante entre a placa 02 (rede) e a placa 01
            bloco_v(125.7, 14, 1.6, 110, Dt - 30, 30);
            // berço do pack 1S2P: moldura e trilhos
            difference() {
                bloco_v(bat[0] - berco_t, bat[1] - berco_t, bat[2] + 2 * berco_t, bat[3] + 2 * berco_t,
                        Dt - berco_h, berco_h);
                bloco_v(bat[0], bat[1], bat[2], bat[3], Dt - berco_h - 1, berco_h + 2);
                for (a = bat_abr) bloco_v(bat[0] + a - 3, bat[1] - berco_t - 1, 6, bat[3] + 2 * berco_t + 2,
                                          Dt - berco_h - 1, berco_h + 2);
            }
            for (x = [4, bat[2] / 2 - 3, bat[2] - 10])
                bloco_v(bat[0] + x, bat[1], 6, bat[3], Dt - bat_trilho, bat_trilho);
        }
        // p02_furos[1] (em cima à direita) é do lado da rede da placa 02: parafuso de NÁILON no inserto
        for (p = concat([p02_furos[1], p02_furos[3]], p01_furos)) at(p[0], p[1], z_placa - 1) cylinder(d = ins_d, h = ins_h + 1);
        // furos da esquerda da placa 02: passantes, para o parafuso de fechamento
        for (p = p02_fecho) at(p[0], p[1], z_placa - 1) cylinder(d = parafuso_d, h = placa_hs + 2);
        // folga das colunas de fechamento no degrau
        for (p = fecho) if (p[3] == Dt) at(p[0], p[1], Dt - 3) cylinder(d = boss_d + 1, h = 3);
        // parafusos de fechamento, escareados por fora
        for (p = fecho) at(p[0], p[1], Dt - 1) {
            cylinder(d = parafuso_d, h = tl + 2);
            translate([0, 0, 1 + tl - 1.6]) cylinder(d1 = parafuso_d, d2 = 6.6, h = 1.61);
        }
        // ventilação sobre a placa 01 e o Pi
        for (y = [158 : 6 : 164]) bloco_v(150, y - 1.25, 90, 2.5, Dt - 1, tl + 2);  // abaixo do berço
    }
}

// --- conferência: volumes aproximados das peças compradas ---
module bloco(x, y, z, w, h, d, cor) color(cor, 0.6) bloco_v(x, y, w, h, z, d);

module montagem() {
    color("gainsboro", 0.35) bacia();
    color("silver", 0.5) tampa();
    bloco(tela_x, tela_y, tf, tela_w, tela_h, tela_d, "black");                    // tela
    bloco(tela_x + 98, tela_y + 52, z_tela + 5, 85, 56, 22, "green");              // Pi 5 com cooler [conferir]
    bloco(p02[0], p02[1], z_placa - 20, p02[2], p02[3], 20, "darkgreen");          // placa 02 + componentes
    bloco(p01[0], p01[1], z_placa - 15, p01[2], p01[3], 15, "olive");              // placa 01 + componentes
    bloco(p02[0], p02[1], z_placa - 20 - 2.5, p02[2], p02[3], 1.5, "orange");      // chapa V-0 sobre a placa 02
    for (x = bornes_x) bloco(x - 6, 0, z_bornes - 6, 12, 30, 12, "red");           // bornes (≈ 28 mm por dentro)
    for (y = m8_y) bloco(0, y - 7, z_m8 - 7, 13, 14, 14, "blue");                  // M8 por dentro (corpo de 9,5 mm)
    bloco(13, m8_y[0] - 8, z_m8 - 14, 1.6, 70, 22, "darkgreen");                  // placa 03 (adaptador), 70 × 22
    for (y = m8_y) bloco(14.6, y - 5, z_m8 - 12.5, 6, 10, 5, "white");            // JST PH na face de baixo
    bloco(bat[0], bat[1], Dt - bat_trilho - bat_d, bat[2], bat[3], bat_d, "yellow");  // pack 1S2P
}

// --- faixa de teste: um pedaço de parede impresso EM PÉ, como a parede da bacia sai na mesa ---
// Linha de baixo: furo do borne e do M8 em 3 medidas (o do meio é o valor em uso); linha de cima: jack, botão e
// USB-C. Por dentro, o reforço de 1,5 mm igual ao da caixa. No pé: uma coluna com inserto (como as das placas e
// do fechamento) e um furo escareado igual ao da tampa. Gravação em mm na face de fora.
teste_passo = 20;
// [diâmetro, rótulo, chato, reforço]
teste_furos = [[borne_d - 0.2, "B", 0, reforco], [borne_d, "B", 0, reforco], [borne_d + 0.2, "B", 0, reforco],
               [m8_d - 0.2, "M8", m8_chato, reforco_m8], [m8_d, "M8", m8_chato, reforco_m8],
               [m8_d + 0.2, "M8", m8_chato + 0.2, reforco_m8]];
teste_L = len(teste_furos) * teste_passo + 10;
teste_H = 46;  teste_pe = 25;  teste_z1 = 14;  teste_z2 = 34;

module rotulo(x, z, txt) translate([x, 0.61, z]) rotate([90, 0, 0])
    linear_extrude(0.62) text(txt, size = 3.2, halign = "center", font = "Liberation Sans:style=Bold");

module furo_y(x, z, d, chato = 0) translate([x, -1, z]) rotate([-90, 0, 0]) furo_d(d, t + reforco + 2, chato);

module teste() {
    xs = [for (i = [0 : len(teste_furos) - 1]) 5 + teste_passo / 2 + i * teste_passo];
    xb = teste_L / 2;
    difference() {
        union() {
            cube([teste_L, t, teste_H]);                                          // parede
            cube([teste_L, teste_pe, tl]);                                        // pé (espessura da tampa)
            for (i = [0 : len(xs) - 1]) translate([xs[i], t - 0.01, teste_z1]) rotate([-90, 0, 0]) cylinder(d = 18, h = teste_furos[i][3]);
            translate([20, 17, 0]) cylinder(d = boss_d, h = tl + placa_hs);       // coluna com inserto
        }
        for (i = [0 : len(teste_furos) - 1]) {
            furo_y(xs[i], teste_z1, teste_furos[i][0], teste_furos[i][2]);
            rotulo(xs[i], 2, str(teste_furos[i][1], " ", teste_furos[i][0]));
        }
        furo_y(xb - 35, teste_z2, 9);                     rotulo(xb - 35, 24, "J 9");
        furo_y(xb, teste_z2, botao_d);                    rotulo(xb, 24, str("BT ", botao_d));
        translate([xb + 35 - 5, -1, teste_z2 - 2]) cube([10, t + 2, 4]);  rotulo(xb + 35, 24, "USB");
        translate([20, 17, tl + placa_hs - ins_h]) cylinder(d = ins_d, h = ins_h + 1);
        translate([teste_L - 20, 17, -1]) {                                       // escareado da tampa, por baixo
            cylinder(d = parafuso_d, h = tl + 2);
            translate([0, 0, 1 - 0.01]) cylinder(d1 = 6.6, d2 = parafuso_d, h = 1.6);
        }
    }
}

if (peca == "teste") teste();
else if (peca == "bacia") bacia();
else if (peca == "tampa") rotate([180, 0, 0]) translate([0, 0, -D]) tampa();      // face de fora na mesa
else if (peca == "montagem") montagem();
