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
H = 210;          // altura
D = 85;           // profundidade total
t = 2.5;          // parede
tf = 2.5;         // espessura da frente
tl = 2.5;         // espessura da tampa
r_ext = 6;        // raio dos cantos de fora
Dt = D - tl;      // profundidade da bacia

// --- tela: Raspberry Pi Touch Display 2, 10,1" (product brief, "Physical specification") ---
tela_w = 248.1;  tela_h = 166.9;  tela_d = 15.55;      // contorno e espessura total
vis_w = 217.6;   vis_h = 136.4;                         // área visível (centrada)
tela_x = (W - tela_w) / 2;  tela_y = t + 0.5;           // canto de cima à esquerda do vidro
z_tela = tf + tela_d;                                    // costas da tela

// --- inserts térmicos M3 (PLA) ---
ins_d = 4.2;  ins_h = 6;  boss_d = 8;  parafuso_d = 3.4;

// --- placas (vista de frente; componentes virados para a frente) ---
placa_hs = 8;                                  // altura das colunas na tampa
z_placa = Dt - placa_hs;                       // face de trás da placa encosta na coluna
// placa 02 rev B (160 × 120) girada 90° no sentido horário: lado dos bornes para cima, JST dos M8 à esquerda
p02 = [4, 35, 120, 160];                       // x, y, largura, altura na vista de frente
p02_furos = [[7.5, 38.5], [120.5, 38.5], [7.5, 191.5], [120.5, 191.5]];
// placa 01 (120 × 90) girada 180°: USB-C e jack para a direita, XT30 para dentro
p01 = [129, 14, 120, 90];
p01_furos = [[132.5, 17.5], [245.5, 17.5], [132.5, 100.5], [245.5, 100.5]];
// placa 04 (áudio, 60 × 22) na faixa de baixo, presa na FRENTE: face B (sem componentes) para a frente,
// componentes para dentro. O microfone escuta pela própria placa (porta embaixo) e um tubo impresso.
p04 = [100, 175, 60, 22];                      // x, y, largura, altura na vista de frente
p04_furos = [[104, 186], [156, 186]];          // = FUROS do placa_04.py (espelhado: vista pela face F)
p04_hs = 6.5;                                  // colunas na frente: face B da placa em z = tf + p04_hs
z_p04 = tf + p04_hs;
mic_xy = [130, 186];                           // porta do ICS-43434 = centro da placa 04 (MIC do placa_04.py)
mic_d = 2;                                     // furo da frente e do tubo
mic_tubo_d = 5;                                // tubo = junta (JUNTA_D do placa_04.py)
mic_junta = 1;                                 // espuma adesiva entre o tubo e a placa (≈ 1,5 mm antes de apertar)
falante_xy = [190, 190];                       // alto-falante de 28 mm, fio até J2 da placa 04

// --- painel ---
borne_d = 12.2;                                // Hirschmann SEB 2610 F4,8: furo de 12,2 mm
bornes_x = [26, 45, 64, 83, 102];              // L1, L2, L3, N, PE (face de cima, metade esquerda)
z_bornes = 50;
m8_d = 12.2;  m8_chato = 10;                   // Phoenix 1694376: furo Ø 12,2 em "D", chato a 10 mm (datasheet)
m8_passo = 18;                                 // = PASSO no placa_03.py (16 mm não dá: as porcas de M12 encostam)
m8_y = [for (i = [0 : 3]) 129 + i * m8_passo];  // I1, I2, I3, IN (lateral esquerda), soldados na placa 03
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

// --- colunas de fechamento (bacia); [x, y, parede mais próxima] ---
fecho = [[t + 3.5, t + 3.5, "cima"], [W - t - 3.5, t + 3.5, "cima"], [185, t + 3.5, "cima"],
         [t + 3.5, H - t - 3.5, "baixo"], [W - t - 3.5, H - t - 3.5, "baixo"], [127, H - t - 3.5, "baixo"]];
z_fecho = 27;                                  // em cima, as colunas começam atrás da tela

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
    z0 = p[1] < tela_y + tela_h + 2 ? z_fecho : tf;          // embaixo da tela pode descer até a frente
    at(p[0], p[1], z0) cylinder(d = boss_d, h = Dt - z0);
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
                translate([t, t, tf]) caixa_arred(W - 2 * t, H - 2 * t, Dt, r_ext - t);
            }
            // batente embaixo da tela (apoia o vidro e segura o peso)
            bloco_v(t, tela_y + tela_h + 0.5, W - 2 * t, 1.5, tf, 12);
            for (p = fecho) coluna_fecho(p);
            // anel do alto-falante de 28 mm (faixa livre embaixo da tela: ≈ 35 mm) [conferir]
            at(falante_xy[0], falante_xy[1], tf) difference() { cylinder(d = 33, h = 3); translate([0, 0, -1]) cylinder(d = 29, h = 5); }
            // placa 04: colunas com inserto e o tubo do microfone (para antes da placa: espaço da junta)
            for (p = p04_furos) at(p[0], p[1], tf) cylinder(d = boss_d, h = p04_hs);
            at(mic_xy[0], mic_xy[1], tf) cylinder(d = mic_tubo_d, h = p04_hs - mic_junta);
            for (x = bornes_x) reforco_parede("cima", x, z_bornes, 18);
            for (y = m8_y) reforco_parede("esq", y, z_m8, 17, reforco_m8);   // Ø 17 < passo de 18
        }
        // janela da área visível
        bloco_v((W - vis_w) / 2, tela_y + (tela_h - vis_h) / 2, vis_w, vis_h, -1, tf + 2);
        // grade do alto-falante e microfone
        for (i = [-3:3], j = [-3:3]) if (i * i + j * j <= 10)
            at(falante_xy[0] + i * 4, falante_xy[1] + j * 4, -1) cylinder(d = 2, h = tf + 2);
        at(mic_xy[0], mic_xy[1], -1) cylinder(d = mic_d, h = z_p04 + 1);
        for (p = p04_furos) at(p[0], p[1], z_p04 - ins_h) cylinder(d = ins_d, h = ins_h + 1);
        // insertos das colunas de fechamento
        for (p = fecho) at(p[0], p[1], Dt - ins_h) cylinder(d = ins_d, h = ins_h + 1);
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
                caixa_arred(W - 2 * t - 0.6, H - 2 * t - 0.6, 2.01, r_ext - t);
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
        for (p = concat(p02_furos, p01_furos)) at(p[0], p[1], z_placa - 1) cylinder(d = ins_d, h = ins_h + 1);
        // folga das colunas de fechamento no degrau
        for (p = fecho) at(p[0], p[1], Dt - 3) cylinder(d = boss_d + 1, h = 3);
        // parafusos de fechamento, escareados por fora
        for (p = fecho) at(p[0], p[1], Dt - 1) {
            cylinder(d = parafuso_d, h = tl + 2);
            translate([0, 0, 1 + tl - 1.6]) cylinder(d1 = parafuso_d, d2 = 6.6, h = 1.61);
        }
        // ventilação sobre a placa 01 e o Pi
        for (y = [158 : 6 : 200]) bloco_v(150, y - 1.25, 90, 2.5, Dt - 1, tl + 2);  // abaixo do berço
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
    bloco(p04[0], p04[1], z_p04, p04[2], p04[3], 1.6, "darkgreen");                // placa 04 (áudio)
    bloco(p04[0] + 6, p04[1] + 2, z_p04 + 1.6, p04[2] - 12, p04[3] - 4, 6, "white"); // componentes e JST
    color("dimgray", 0.6) at(falante_xy[0], falante_xy[1], tf + 0.5) cylinder(d = 28, h = 5);  // alto-falante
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
