// Caixa do PRISMA ANALYZER para a CrowPanel Advance 7" ESP32-P4 com a placa principal atrás dela.
// Protótipo impresso na Bambu Lab P2S (mesa de 256 × 256 mm), OpenSCAD 2021.01.
//
//   openscad -D 'peca="frente"' -o stl/frente.stl caixa.scad   frente, paredes, faixa dos bornes e do pack
//   openscad -D 'peca="tampa"'  -o stl/tampa.stl  caixa.scad   tampa traseira (entra por dentro das paredes)
//   openscad -D 'peca="teste"'  -o stl/teste.stl  caixa.scad   faixa de teste dos furos (imprimir antes)
//   openscad -D 'peca="montagem"' caixa.scad                   conjunto com as placas, só para ver
//   openscad -D 'peca="conferencia"' -o x.stl caixa.scad       interseção das peças com as placas: tem de sair vazia
//
// Coordenadas ("vista F"): olhando o aparelho de frente, x da esquerda para a direita e y de CIMA para BAIXO,
// em mm, a partir do canto de cima à esquerda da placa da CrowPanel; z é a profundidade, a partir da face de
// fora da frente. É um sistema destro (como o de uma câmera), então as peças saem certas sem espelhar.
// No visualizador do OpenSCAD o aparelho aparece de costas para cima: a frente fica em z = 0, na mesa.
//
// O aparelho fica girado 180° em relação à vista do KiCad: a ilha da rede (canto de baixo à esquerda no
// KiCad) fica em cima à esquerda, junto dos bornes. Na vista F, x = x do KiCad e y = 104 − y do KiCad.
// A imagem da tela gira por software (LVGL). Medidas a conferir na peça estão marcadas [conferir].

include <volumes.scad>   // caixas envolventes das peças das duas placas (gerado por volumes.py)

peca = "montagem";
vista = "";                // "frente": só para gerar imagens (gira a montagem)
mostrar_frente = true;  mostrar_tampa = true;  explodir = 0;

// --- placas: a da CrowPanel e a principal têm o mesmo contorno e os mesmos furos ---
PW = 176.9;  PH = 104;                                     // .brd da Elecrow
furos = [[3, 3], [173.9, 3], [3, 101], [173.9, 101]];       // M3; [3, 3] é o furo da ilha (náilon)
FURO_ILHA = 0;                                               // índice em furos

// --- CrowPanel (STEP da Elecrow, 2025-12-29) ---
vidro = [6, 2, 164.9, 100];                                 // x, y, largura, altura (centrado na placa)
jan_c = [PW / 2, PH / 2];                                    // centro da área ativa [conferir: suposta no centro]
jan = [157, 89];                                             // área ativa de 155 × 87 mais 1 mm de cada lado
chanfro_jan = 1.5;                                           // chanfro de 45° na borda de fora da janela
pilha_vidro = 6.0;                                           // frente do vidro até a frente da placa (STEP)
folga_vidro = 0.3;                                           // o vidro não é apertado; fita de espuma de 0,5 mm na borda

// --- pilha, de frente para trás (z) ---
tf = 2.5;                                                    // frente
t = 2.5;                                                     // paredes
tt = 2.5;                                                    // tampa
z_crow = tf + pilha_vidro + folga_vidro;                     // frente da placa da CrowPanel (topo dos ressaltos)
z_crow_costas = z_crow + 1.7;
vao = 15;                                                    // espaçador M-F M3 × 15 entre as placas: o J2 e o J10
                                                             // da CrowPanel são verticais e o plugue vem para trás
z_placa = z_crow_costas + vao;                               // face de baixo da placa principal
z_topo = z_placa + 1.6;
esp_tampa = 8;                                               // espaçador M-F M3 × 8 da placa até a tampa
z_tampa = z_topo + esp_tampa;                                // face de dentro da tampa
D = z_tampa + tt;                                            // profundidade total

// --- interior: folgas em volta das placas e faixa de cima (bornes e pack) ---
fe = 0.6;                                                    // esquerda
fd = 12;                                                     // direita: plugues de 90° do J11, J13 e J15 além da borda
fb = 8;                                                      // embaixo: plugue do J10, que dá a volta até o J2 da CrowPanel
faixa = 41;                                                  // em cima: pack 1S2P (37 mm) e corpo dos bornes
IX0 = -fe;  IX1 = PW + fd;  IY0 = -faixa;  IY1 = PH + fb;
X0 = IX0 - t;  X1 = IX1 + t;  Y0 = IY0 - t;  Y1 = IY1 + t;
W = X1 - X0;  H = Y1 - Y0;
r_ext = 4;  r_int = r_ext - t;

// --- separação da rede (CAT III 300 V; reforçada: 6,5 mm no ar) ---
xb = 101;                                                    // parede entre o compartimento dos bornes e o do pack
yb = -1.5;                                                   // parede entre os bornes e a borda de cima da CrowPanel
// Fosso da ilha na placa (vista F): x 78,4–85,6 para y ≤ 59,2 e y 52–59,2 para x ≤ 85,6, canto arredondado.
fosso_x = 82;  fosso_y = 55.6;  fosso_r = 8.6;               // linha de centro da nervura da tampa

// --- chapa V-0 sobre a ilha (protótipo em PLA): PC V-0 ou FR4 sem cobre, colada na tampa entre a nervura e
// as paredes, com recorte no espaçador de náilon do furo da ilha ---
v0_esp = 1.5;
module chapa_v0_2d() difference() {
    square([fosso_x - 1.3, fosso_y - 1.3]);
    translate([furos[FURO_ILHA][0], furos[FURO_ILHA][1]]) circle(d = 8);
    translate([fosso_x - fosso_r, fosso_y - fosso_r]) difference() {   // canto da nervura
        square(fosso_r + 2); circle(r = fosso_r - 1.3, $fn = 96);
    }
}
module chapa_v0() translate([0, 0, z_tampa - v0_esp]) linear_extrude(v0_esp) chapa_v0_2d();

// --- painel ---
borne_d = 12.2;                                              // Hirschmann SEB 2610: furo de 12,2 mm, painel até 6 mm
bornes = [["L1", 10], ["L2", 30], ["L3", 50], ["N", 70], ["PE", 90]];  // x, na face de cima; passo de 20 mm (porcas)
borne_porca = 19.5;  borne_corpo = [12, 34];                 // Ø da porca e corpo (Ø, comprimento) por dentro [conferir]
z_borne = (tf + z_tampa) / 2;
reforco = 1.5;                                               // parede de 4 mm em volta dos furos de painel
botao = [182.4, 10.2, 13, 23];                               // x, furo, porca, corpo: botão de 10 mm na face de cima [conferir]
m8_x = [112, 128, 144, 160];  m8_y = 9;                      // J6–J9, saem pela tampa
m8_d = 12.4;                                                 // rosca M12 × 1; furo redondo: o conector é soldado na placa
usb = [134, 13, 8, z_topo + 1.24];                            // USB-C J12 na parede de baixo: x, largura, altura, z do centro

// --- pack 1S2P (2 × 18650 com BMS), deitado na faixa, à direita da parede da rede [conferir] ---
pack = [xb + 2 + 0.6, IY0 + 1.5, 70, 37, 18.5];              // x, y, comprimento, altura, espessura
z_pack = tf + 2;                                             // apoiado em 3 trilhos de 2 mm

// --- fixação ---
ins_d = 4.2;  ins_h = 6;                                     // inserto M3 de latão
piloto = 2.6;                                                // furo para a rosca macho do espaçador M-F (M3 × 6)
coluna = [IX1 - 4, -8];                                      // coluna da tampa na faixa, no compartimento do pack

$fn = 48;

// volumes das placas na pilha (o volumes.scad traz z relativo a cada placa)
function desl(v, dz) = [v[0], v[1], v[2] + dz, v[3], v[4], v[5] + dz, v[6]];
VC = [for (v = vol_crowpanel) desl(v, z_crow_costas)];
VP = [for (v = vol_placa) desl(v, z_placa)];

// ---------------------------------------------------------------------------------------------------------
module ret(x0, y0, w, h, r) { translate([x0 + r, y0 + r]) offset(r = r) square([w - 2 * r, h - 2 * r]); }
module bloco(x0, y0, z0, x1, y1, z1) translate([x0, y0, z0]) cube([x1 - x0, y1 - y0, z1 - z0]);
module texto(s, tam, x, y, prof = 0.6)   // gravado na face da frente, legível de frente
    translate([x, y, -0.01]) linear_extrude(prof + 0.01) mirror([0, 1, 0])
        text(s, size = tam, halign = "center", valign = "center", font = "Liberation Sans:style=Bold");

// furo passante na parede de cima (eixo y), na profundidade z
module furo_cima(x, z, d) translate([x, Y0 - 1, z]) rotate([-90, 0, 0]) cylinder(d = d, h = t + reforco + 2);
module reforco_cima(x, z, d) translate([x, IY0 - 0.01, z]) rotate([-90, 0, 0]) cylinder(d = d, h = reforco);

// nervura de largura 2 ao longo da linha de centro do fosso
module nervura_fosso(z0, z1) {
    translate([0, 0, z0]) linear_extrude(z1 - z0) {
        translate([fosso_x - 1, -2.5]) square([2, fosso_y - fosso_r + 2.5]);
        translate([IX0, fosso_y - 1]) square([fosso_x - fosso_r - IX0, 2]);
        translate([fosso_x - fosso_r, fosso_y - fosso_r]) intersection() {
            difference() { circle(r = fosso_r + 1, $fn = 96); circle(r = fosso_r - 1, $fn = 96); }
            square(fosso_r + 2);
        }
        translate([fosso_x - 1, -3.5]) square([xb - fosso_x, 2]);   // até a parede da faixa
    }
}

// ----------------------------------------- volumes de fora (compra) ----------------------------------------
module vol_m8(x) {
    translate([x, m8_y, z_tampa - 4.5]) cylinder(d = 16.2, h = 4.5, $fn = 6);    // flange sextavada de 14 mm
    translate([x, m8_y, z_tampa]) cylinder(d = 12, h = 10);                      // rosca M12 × 1
    translate([x, m8_y, D]) cylinder(d = 17, h = 2.5, $fn = 6);                  // porca chata [conferir]
}
module vol_borne(x) {
    translate([x, IY0 + reforco, z_borne]) rotate([-90, 0, 0]) cylinder(d = borne_porca, h = 4, $fn = 6);
    translate([x, IY0, z_borne]) rotate([-90, 0, 0]) cylinder(d = borne_corpo[0], h = borne_corpo[1]);
    translate([x, Y0 - 12, z_borne]) rotate([-90, 0, 0]) cylinder(d = 15, h = 12);  // por fora
}
module vol_botao() {
    translate([botao[0], IY0 + reforco, z_borne]) rotate([-90, 0, 0]) cylinder(d = botao[2], h = 3, $fn = 6);
    translate([botao[0], IY0, z_borne]) rotate([-90, 0, 0]) cylinder(d = botao[1] - 0.4, h = botao[3]);
}
// plugues dos conectores [x0, y0, z0, x1, y1, z1] (estimados pelo catálogo) [conferir]
plugues = [[176.3, 38.0, z_topo + 0.3, 183.5, 49.5, z_topo + 6.0],     // J11 (XH 4 vias): 5 V da tela
           [176.3, 69.3, z_topo + 0.3, 181.0, 74.6, z_topo + 4.8],     // J13 (PH 2): botão
           [176.3, 78.4, z_topo + 0.3, 181.0, 83.6, z_topo + 4.8],     // J15 (PH 2): NTC
           [13.5, 103.0, z_topo + 0.3, 22.5, 107.0, z_topo + 4.8],     // J10 (PH 4): UART até a CrowPanel
           [13.0, 96.0, z_crow_costas, 23.0, 101.8, z_crow_costas + 11.5],   // plugue no J2 da CrowPanel (HY2.0)
           [169.4, 13.8, z_crow_costas, 174.7, 25.8, z_crow_costas + 11.5],  // plugue no J10 da CrowPanel (XH)
           [162.0, 89.0, z_topo, 170.5, 97.0, z_topo + 6.0]];               // J14 sem o header: fios do pack
                                                                            // soldados nos furos (o B2P-VH tem 9,4 mm
                                                                            // e 16,5 com o plugue; não cabe)
module vol_fora() {
    for (x = m8_x) vol_m8(x);
    for (b = bornes) vol_borne(b[1]);
    vol_botao();
    for (p = plugues) bloco(p[0], p[1], p[2], p[3], p[4], p[5]);
    bloco(pack[0], pack[1], z_pack, pack[0] + pack[2], pack[1] + pack[3], z_pack + pack[4]);
    bloco(0, 0, z_placa, PW, PH, z_topo);                                    // placa principal
    chapa_v0();
}

// ---------------------------------------------------- frente ----------------------------------------------
module ressalto(f) {    // apoio da placa da CrowPanel no furo, cortado onde passa o vidro
    difference() {
        intersection() {
            hull() {
                translate([f[0], f[1], tf - 0.01]) cylinder(d = 7, h = z_crow - tf + 0.01);
                translate([f[0] < PW / 2 ? IX0 : IX1 - 1, f[1] - 3.5, tf - 0.01]) cube([1, 7, z_crow - tf + 0.01]);
            }
            translate([f[0] < PW / 2 ? IX0 - 1 : vidro[0] + vidro[2] + 0.5, -50, 0])
                cube([f[0] < PW / 2 ? vidro[0] - 0.5 - IX0 + 1 : 50, 300, 50]);
        }
        translate([f[0], f[1], z_crow - 5.5]) cylinder(d = piloto, h = 6);
    }
}

module frente() {
    difference() {
        union() {
            difference() {
                linear_extrude(D) ret(X0, Y0, W, H, r_ext);
                translate([0, 0, tf]) linear_extrude(D) ret(IX0, IY0, IX1 - IX0, IY1 - IY0, r_int);
            }
            for (f = furos) ressalto(f);
            // paredes da rede: entre bornes e pack (até a tampa) e sobre a borda de cima da CrowPanel
            bloco(xb, IY0 - 0.01, tf - 0.01, xb + 2, yb, z_tampa);
            bloco(IX0 - 0.01, yb - 2, tf - 0.01, xb + 2, yb, z_placa - 0.5);
            // reforço dos furos de painel
            for (b = bornes) reforco_cima(b[1], z_borne, borne_d + 10);
            reforco_cima(botao[0], z_borne, botao[1] + 8);
            // coluna da tampa no compartimento do pack
            translate([coluna[0], coluna[1], tf - 0.01]) cylinder(d = 8.5, h = z_tampa - tf + 0.01);
            translate([coluna[0], coluna[1] - 4.25, tf - 0.01]) cube([IX1 - coluna[0] + 0.01, 8.5, z_tampa - tf + 0.01]);
            // berço do pack: 3 trilhos de 2 mm e paredes de 10 mm (a parede da rede faz o lado esquerdo)
            for (i = [0 : 2]) bloco(pack[0] + 8 + i * 25, pack[1] + 2, tf - 0.01, pack[0] + 12 + i * 25,
                                    pack[1] + pack[3] - 2, z_pack);
            difference() {
                bloco(pack[0] - 0.6, pack[1] - 0.01 - 1.5, tf - 0.01, pack[0] + pack[2] + 2.5,
                      pack[1] + pack[3] + 2.5, tf + 10);
                bloco(pack[0] - 1, pack[1] - 2, tf - 1, pack[0] + pack[2] + 0.5, pack[1] + pack[3] + 0.5, tf + 11);
                for (i = [0 : 1]) bloco(pack[0] + 20 + i * 30, pack[1] - 3, tf + 3, pack[0] + 25 + i * 30,
                                        pack[1] + pack[3] + 3, tf + 7);   // passagem das abraçadeiras
            }
            // borda de cima: as abas da tampa entram por baixo dela
            bloco(IX0, IY0 - 0.01, z_tampa + 1, IX1, IY0 + 1.2, D);
        }
        // janela da tela, com chanfro por fora
        hull() {
            translate([jan_c[0] - jan[0] / 2, jan_c[1] - jan[1] / 2, -1]) cube([jan[0], jan[1], tf + 2]);
            translate([jan_c[0] - jan[0] / 2 - chanfro_jan, jan_c[1] - jan[1] / 2 - chanfro_jan, -1])
                cube([jan[0] + 2 * chanfro_jan, jan[1] + 2 * chanfro_jan, 1 + 0.01]);
        }
        for (b = bornes) furo_cima(b[1], z_borne, borne_d);
        furo_cima(botao[0], z_borne, botao[1]);
        translate([coluna[0], coluna[1], z_tampa - ins_h - 3]) cylinder(d = ins_d, h = ins_h + 3.1);
        // USB-C do aparelho (J12): abertura para a capa do plugue entrar [conferir com o cabo]
        translate([usb[0] - usb[1] / 2, IY1 - 0.1, usb[3] - usb[2] / 2])
            cube([usb[1], t + 1, usb[2]]);
        // ventilação embaixo (entrada), só do lado de baixa tensão
        for (x = [102 : 4 : 126]) translate([x, IY1 - 0.1, tf + 6]) cube([2, t + 1, 16]);
        for (x = [144 : 4 : 172]) translate([x, IY1 - 0.1, tf + 6]) cube([2, t + 1, 16]);
        // marcações
        for (b = bornes) texto(b[0], 4.5, b[1], IY0 + 6);
        texto("CAT III 300 V", 5, 50, IY0 + 15);
        texto("PRISMA ANALYZER", 6, 145, IY0 + 20);
        texto("I/O", 3.5, botao[0], IY0 + 6);
    }
}

// ----------------------------------------------------- tampa ----------------------------------------------
module escareado(x, y) {   // parafuso M3 escareado, cabeça rente à face de fora
    translate([x, y, z_tampa - 1]) cylinder(d = 3.4, h = tt + 2);
    translate([x, y, D - 1.8]) cylinder(d1 = 3.4, d2 = 6.8, h = 1.81);
}

module tampa() {
    folga = 0.3;
    difference() {
        union() {
            translate([0, 0, z_tampa]) linear_extrude(tt)
                ret(IX0 + folga, IY0 + folga, IX1 - IX0 - 2 * folga, IY1 - IY0 - 2 * folga, max(r_int - folga, 0.5));
            // nervura sobre o fosso da ilha e até a parede da faixa (os componentes no caminho viram rebaixos)
            difference() {
                nervura_fosso(z_placa - 0.2, z_tampa + 0.01);
                for (v = VP) bloco(v[0] - 0.5, v[1] - 0.5, v[2] - 0.5, v[3] + 0.5, v[4] + 0.5, v[5] + 0.5);
                bloco(-1, -0.5, z_placa - 0.5, PW + 1, PH + 0.5, z_topo + 0.5);
            }
            // canaleta sobre a parede da rede (o caminho pela junta passa de 6,5 mm)
            for (x = [xb - 0.3 - 1.5, xb + 2 + 0.3]) bloco(x, IY0 + folga, z_tampa - 3, x + 1.5, yb, z_tampa + 0.01);
        }
        // a faixa de cima fica com 1 mm, por baixo da borda da parede
        bloco(IX0 - 1, IY0 - 1, z_tampa + 1, IX1 + 1, IY0 + 1.2 + 0.3, D + 1);
        for (f = furos) escareado(f[0], f[1]);
        escareado(coluna[0], coluna[1]);
        for (x = m8_x) translate([x, m8_y, z_tampa - 1]) cylinder(d = m8_d, h = tt + 2);
        // ventilação (saída) no alto do compartimento do pack, longe da rede
        for (y = [IY0 + 6 : 4 : IY0 + 30]) translate([pack[0] + 6, y, z_tampa - 1]) cube([pack[2] - 12, 2, tt + 2]);
    }
}

// ----------------------------------------------- faixa de teste --------------------------------------------
// Pedaços da parede de cima (em pé, como na caixa) e da tampa, com os furos e o ressalto da CrowPanel.
module teste() {
    difference() {
        union() {
            cube([90, 30, t]);                                          // parede, impressa em pé
            translate([15, 15, t - 0.01]) cylinder(d = borne_d + 10, h = reforco);
            translate([40, 15, t - 0.01]) cylinder(d = botao[1] + 8, h = reforco);
            translate([0, 30, 0]) cube([90, 2, 20]);                    // pé
            translate([82, 8, 0]) cylinder(d = 7, h = z_crow - tf + t);
        }
        translate([15, 15, -1]) cylinder(d = borne_d, h = 10);
        translate([40, 15, -1]) cylinder(d = botao[1], h = 10);
        translate([63, 15, -1]) cylinder(d = m8_d, h = 10);
        translate([82, 8, z_crow - tf + t - 5.5]) cylinder(d = piloto, h = 6);
    }
    // pedaço da parede de baixo com a abertura do USB-C, em pé ao lado
    translate([95, 0, 0]) difference() {
        cube([30, 20, t]);
        translate([15 - usb[1] / 2, 10 - usb[2] / 2, -1]) cube([usb[1], usb[2], t + 2]);
    }
}

// ---------------------------------------------------- saída -----------------------------------------------
module placas() {
    for (v = VC) color(v[6] == "vidro" ? [0.1, 0.1, 0.15] : [0.2, 0.45, 0.25])
        bloco(v[0], v[1], v[2], v[3], v[4], v[5]);
    for (v = VP) color([0.75, 0.7, 0.55]) bloco(v[0], v[1], v[2], v[3], v[4], v[5]);
    color([0.15, 0.35, 0.2]) bloco(0, 0, z_placa, PW, PH, z_topo);
    color([0.6, 0.6, 0.65]) for (x = m8_x) vol_m8(x);
    color([0.8, 0.1, 0.1]) for (b = bornes) vol_borne(b[1]);
    color([0.3, 0.3, 0.3]) vol_botao();
    color([0.2, 0.3, 0.8]) bloco(pack[0], pack[1], z_pack, pack[0] + pack[2], pack[1] + pack[3], z_pack + pack[4]);
    color([0.9, 0.9, 0.9]) for (p = plugues) bloco(p[0], p[1], p[2], p[3], p[4], p[5]);
    color([0.95, 0.85, 0.3, 0.8]) chapa_v0();
    color([0.85, 0.85, 0.8]) for (f = furos) {          // espaçadores (o da ilha é de náilon)
        translate([f[0], f[1], z_crow_costas]) cylinder(d = 6.35, h = vao, $fn = 6);
        translate([f[0], f[1], z_topo]) cylinder(d = 6.35, h = esp_tampa, $fn = 6);
    }
}

if (peca == "frente") frente();
else if (peca == "tampa") tampa();
else if (peca == "teste") teste();
else if (peca == "conferencia") intersection() {
    union() { frente(); tampa(); }
    union() {
        for (v = concat(VC, VP))
            bloco(v[0] + 0.05, v[1] + 0.05, v[2] + 0.05, v[3] - 0.05, v[4] - 0.05, v[5] - 0.05);
        // o que é de compra, menos as faces de apoio de propósito (porcas, flanges, roscas nos furos)
        for (p = plugues) bloco(p[0] + 0.05, p[1] + 0.05, p[2] + 0.05, p[3] - 0.05, p[4] - 0.05, p[5] - 0.05);
        bloco(pack[0] + 0.05, pack[1] + 0.05, z_pack + 0.05, pack[0] + pack[2] - 0.05, pack[1] + pack[3] - 0.05,
              z_pack + pack[4] - 0.05);
        for (x = m8_x) translate([x, m8_y, z_tampa - 4.45]) cylinder(d = 16.1, h = 4.4, $fn = 6);
        for (b = bornes) translate([b[1], IY0 + reforco + 4.05, z_borne]) rotate([-90, 0, 0])
            cylinder(d = borne_corpo[0], h = borne_corpo[1] - 4.1 - reforco);
        translate([botao[0], IY0 + reforco + 3.05, z_borne]) rotate([-90, 0, 0])
            cylinder(d = botao[1] - 0.5, h = botao[3] - 3.1 - reforco);
        bloco(0.05, 0.05, z_placa + 0.05, PW - 0.05, PH - 0.05, z_topo - 0.05);
    }
}
else if (peca == "conferencia_v0") intersection() {   // a chapa V-0 contra as peças da placa
    chapa_v0();
    union() for (v = VP) bloco(v[0], v[1], v[2], v[3], v[4], v[5]);
}
else {   // montagem; vista = "frente" gira 180° em x, para a câmera padrão do OpenSCAD ver o aparelho de pé
    rotate([vista == "frente" ? 180 : 0, 0, 0]) {
        if (mostrar_frente) color([0.92, 0.92, 0.9, 0.35]) frente();
        if (mostrar_tampa) color([0.6, 0.62, 0.66, 0.5]) translate([0, 0, explodir]) tampa();
        placas();
    }
}
