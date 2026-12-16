// Caixa do PRISMA ANALYZER para a CrowPanel Advance 7" ESP32-P4 com a placa principal atrás dela.
// Protótipo impresso na Bambu Lab P2S (mesa de 256 × 256 mm), OpenSCAD 2021.01.
//
//   openscad -D 'peca="frente"' -o stl/frente.stl caixa.scad   frente e paredes, bordas rentes à tela
//   openscad -D 'peca="berco"'  -o stl/berco.stl  caixa.scad   berço do pack, entre as placas
//   openscad -D 'peca="tampa"'  -o stl/tampa.stl  caixa.scad   tampa traseira (entra por dentro das paredes)
//   openscad -D 'peca="teste"'  -o stl/teste.stl  caixa.scad   faixa de teste dos furos (imprimir antes)
//   openscad -D 'peca="montagem"' caixa.scad                   conjunto com as placas, só para ver
//   openscad -D 'peca="conferencia"' -o x.stl caixa.scad       interseção das peças com as placas: tem de sair vazia
//   openscad -D 'peca="conferencia_pecas"' -o x.stl caixa.scad berço contra a frente e a tampa: tem de sair vazia
//   openscad -D 'peca="conferencia_v0"' -o x.stl caixa.scad    chapa V-0 contra as peças da placa: tem de sair vazia
//   (vazia: o OpenSCAD diz "Current top level object is empty", não grava o STL e sai com código 1)
//   openscad -D 'vista="frente"' -D alfa_frente=1 --camera=88.4,-50,-24,0,0,0,560
//            --projection=o --imgsize=1400,1000 --colorscheme=Tomorrow -o img/frente.png caixa.scad
//            (frente opaca; as outras vistas estão no LEIAME)
//
// Coordenadas ("vista F"): olhando o aparelho de frente, x da esquerda para a direita e y de CIMA para BAIXO,
// em mm, a partir do canto de cima à esquerda da placa da CrowPanel; z é a profundidade, a partir da face de
// fora da frente. É um sistema destro (como o de uma câmera), então as peças saem certas sem espelhar.
// No visualizador do OpenSCAD o aparelho aparece de costas para cima: a frente fica em z = 0, na mesa.
//
// O aparelho fica girado 180° em relação à vista do KiCad: a ilha da rede (canto de baixo à esquerda no
// KiCad) fica em cima à esquerda, junto dos bornes. Na vista F, x = x do KiCad e y = 104 − y do KiCad.
// A imagem da tela gira por software (LVGL). Medidas a conferir na peça estão marcadas [conferir].
//
// Bordas rentes à tela (pedido do usuário, 2026-12-12): não há faixa em cima. Os bornes e o pack ficam no
// vão entre a CrowPanel e a placa principal.
// Rev G da placa (2026-12-13, placa_principal/REV_G.md): os bornes Cliff FCR7370 vão soldados na face de baixo
// da placa, na borda da ilha, e a gola passa pela parede de cima. Saíram os fios e o compartimento da rede do
// berço, que ficou só com o pack; o vão caiu de 32 para 25 mm.

include <volumes.scad>   // caixas envolventes das peças das duas placas (gerado por volumes.py)

peca = "montagem";
vista = "";                // "frente": só para gerar imagens (gira a montagem)
mostrar_frente = true;  mostrar_tampa = true;  mostrar_berco = true;  explodir = 0;
alfa_frente = 0.35;        // transparência da frente na montagem; 1 na imagem de frente (senão as paredes aparecem)
alfa_tampa = 0.5;          // transparência da tampa na montagem; 1 na imagem de trás fechada

// --- placas: a da CrowPanel e a principal têm o mesmo contorno e os mesmos furos ---
PW = 176.9;  PH = 104;                                     // .brd da Elecrow
furos = [[3, 3], [173.9, 3], [3, 101], [173.9, 101]];       // M3 da CrowPanel; a placa principal (rev G) não tem
FURO_ILHA = 0;                                               // o [3, 3] (furo da ilha): o borne do L1 ocupa o canto.
                                                             // Ali a CrowPanel vai presa por um parafuso M3 × 6 curto.
orelhas = [1, 3];                                            // furos com a orelha do berço (os dois da direita)

// --- CrowPanel (STEP da Elecrow, 2025-12-29) ---
vidro = [6, 2, 164.9, 100];                                 // x, y, largura, altura (centrado na placa)
aba = 1.5;                                                   // a frente cobre 1,5 mm da borda do vidro
jan_c = [vidro[0] + vidro[2] / 2, vidro[1] + vidro[3] / 2];
jan = [vidro[2] - 2 * aba, vidro[3] - 2 * aba];             // o vidro inteiro aparece: a borda preta dele em volta
                                                             // da área ativa (155 × 87) faz parte da tela [conferir]
chanfro_jan = 1.5;                                           // chanfro de 45° na borda de fora da janela
pilha_vidro = 6.0;                                           // frente do vidro até a frente da placa (STEP)
folga_vidro = 0.3;                                           // o vidro não é apertado; fita de espuma de 0,5 mm na borda

// --- pilha, de frente para trás (z) ---
tf = 2.5;                                                    // frente
t = 2.5;                                                     // paredes
tt = 2.5;                                                    // tampa
z_crow = tf + pilha_vidro + folga_vidro;                     // frente da placa da CrowPanel (topo dos ressaltos)
z_crow_costas = z_crow + 1.7;
vao = 25;                                                    // entre as placas: bornes (na placa) e o berço do pack.
                                                             // Furos da direita: M-F M3 × 6, orelha do berço (4 mm) e
                                                             // M-F M3 × 15; furo de baixo à esquerda: M-F M3 × 25
z_placa = z_crow_costas + vao;                               // face de baixo da placa principal
z_topo = z_placa + 1.6;
esp_tampa = 8;                                               // espaçador M-F M3 × 8 da placa até a tampa (os M8)
z_tampa = z_topo + esp_tampa;                                // face de dentro da tampa
D = z_tampa + tt;                                            // profundidade total

// --- interior: folgas em volta das placas ---
fe = 0.6;                                                    // esquerda
fd = 1.5;                                                    // direita: a USB-C da CrowPanel vai até x 177,9; os plugues
                                                             // de 90° (J11, J13, J14, J15) ficam sobre a placa
fc = 0.6;                                                    // em cima
fb = 6;                                                      // embaixo: plugue do J10 (até y 107), que dá a volta até o
                                                             // J2 da CrowPanel [conferir a dobra dos fios]
IX0 = -fe;  IX1 = PW + fd;  IY0 = -fc;  IY1 = PH + fb;
X0 = IX0 - t;  X1 = IX1 + t;  Y0 = IY0 - t;  Y1 = IY1 + t;
W = X1 - X0;  H = Y1 - Y0;
r_ext = 4;  r_int = r_ext - t;

// --- separação da rede (CAT III 300 V; reforçada: 6,5 mm no ar) ---
// Fosso da ilha na placa (vista F): x 78,4–85,6 para y ≤ 69,2 e y 62–69,2 para x ≤ 85,6, canto arredondado.
fosso_x = 82;  fosso_y = 65.6;  fosso_r = 8.6;               // linha de centro da nervura da tampa

// --- chapa V-0 sobre a ilha (protótipo em PLA): PC V-0 ou FR4 sem cobre, colada na tampa entre a nervura e
// as paredes ---
v0_esp = 1.5;
module chapa_v0_2d() difference() {
    square([fosso_x - 1.3, fosso_y - 1.3]);
    translate([fosso_x - fosso_r, fosso_y - fosso_r]) difference() {   // canto da nervura
        square(fosso_r + 2); circle(r = fosso_r - 1.3, $fn = 96);
    }
}
module chapa_v0() translate([0, 0, z_tampa - v0_esp]) linear_extrude(v0_esp) chapa_v0_2d();

// --- berço do pack (entre as placas) ---
b_folga = 0.3;                                               // do berço até as paredes da frente
b_z0 = z_crow_costas + 1;                                    // face de baixo do piso: sob o pack, as costas da CrowPanel
                                                             // são lisas (só o cabo flexível, 0,2 mm)
b_piso = 1.5;  b_parede = 2;
orelha = 4;                                                  // orelhas nos furos da direita, entre os espaçadores
z_orelha = z_crow_costas + 6;                                // em cima do M-F M3 × 6

// --- bornes: Cliff FCR7370 soldados na face de baixo da placa (rev G) ---
borne_d = 11.5;                                              // gola de Ø 11 mm; sem porca, o borne fica preso na placa
// x, na face de cima: os mesmos da placa (passo de 16 mm); da esquerda para a direita, olhando de frente
bornes = [["L1", 8], ["L2", 24], ["L3", 40], ["PE", 56], ["N", 72]];
borne_gola = [11, 14];                                       // Ø e comprimento à frente do flange ("nível X")
borne_corpo = [12, 12.3, 19];                                // flange (x, z) e corpo atrás dele (y), datasheet S16N-2PC
z_borne = z_placa - 6.3;                                     // eixo, 6,3 mm abaixo da placa
y_flange = IY0;                                              // o flange passa 0,6 mm da borda da placa e encosta na parede
// Botão liga/desliga de 8 mm na face DIREITA, no meio do vão entre as placas, entre as duas USB-C da CrowPanel
// (y 46–58).
botao = [52, z_crow_costas + vao / 2, 8.2, 13, 20];          // y, z, furo, porca, corpo [conferir]
m8_x = [112, 128, 144, 160];  m8_y = 9;                      // J6–J9, saem pela tampa
m8_d = 12.4;                                                 // rosca M12 × 1; furo redondo: o conector é soldado na placa
usb = [134, 13, 8, z_topo + 1.24];                            // USB-C J12 na parede de baixo: x, largura, altura, z do centro

// --- pack 1S2P (2 × 18650 com BMS), deitado no berço, na parte lisa das costas da CrowPanel [conferir] ---
pack = [112, 12, 37, 70, 18.5];                              // x, y, largura (x), comprimento (y), espessura (z)
z_pack = b_z0 + b_piso + 1;                                  // apoiado em 3 trilhos de 1 mm
pack_x1 = pack[0] + pack[2];  pack_y1 = pack[1] + pack[3];

// --- fixação ---
piloto = 2.6;                                                // furo para a rosca macho do espaçador M-F (M3 × 6)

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
module texto_cima(s, tam, x, z, prof = 0.6)   // gravado na face de cima, legível de cima (o pé da letra na frente)
    translate([x, Y0 + prof, z]) rotate([90, 0, 0]) linear_extrude(prof + 0.01)
        text(s, size = tam, halign = "center", valign = "center", font = "Liberation Sans:style=Bold");

// furo passante na parede de cima (eixo y), na profundidade z
module furo_cima(x, z, d) translate([x, Y0 - 1, z]) rotate([-90, 0, 0]) cylinder(d = d, h = t + 2);

// linha de centro do fosso, com largura 2, a partir de y_ini
module fosso_2d(y_ini) {
    translate([fosso_x - 1, y_ini]) square([2, fosso_y - fosso_r - y_ini]);
    translate([IX0 + b_folga, fosso_y - 1]) square([fosso_x - fosso_r - IX0 - b_folga, 2]);
    translate([fosso_x - fosso_r, fosso_y - fosso_r]) intersection() {
        difference() { circle(r = fosso_r + 1, $fn = 96); circle(r = fosso_r - 1, $fn = 96); }
        square(fosso_r + 2);
    }
}
module nervura_fosso(z0, z1) translate([0, 0, z0]) linear_extrude(z1 - z0) fosso_2d(IY0 + b_folga);

// ----------------------------------------- volumes de fora (compra) ----------------------------------------
module vol_m8(x) {
    translate([x, m8_y, z_tampa - 4.5]) cylinder(d = 16.2, h = 4.5, $fn = 6);    // flange sextavada de 14 mm
    translate([x, m8_y, z_tampa]) cylinder(d = 12, h = 10);                      // rosca M12 × 1
    translate([x, m8_y, D]) cylinder(d = 17, h = 2.5, $fn = 6);                  // porca chata [conferir]
}
module vol_borne(x) {
    bloco(x - borne_corpo[0] / 2, y_flange, z_placa - borne_corpo[1], x + borne_corpo[0] / 2, y_flange + borne_corpo[2], z_placa);
    translate([x, y_flange - borne_gola[1], z_borne]) rotate([-90, 0, 0]) cylinder(d = borne_gola[0], h = borne_gola[1]);
}
module vol_botao() {
    translate([IX1 - 3, botao[0], botao[1]]) rotate([0, 90, 0]) cylinder(d = botao[3], h = 3);
    translate([IX1 - botao[4], botao[0], botao[1]]) rotate([0, 90, 0]) cylinder(d = botao[2] - 0.4, h = botao[4]);
    translate([X1, botao[0], botao[1]]) rotate([0, 90, 0]) cylinder(d = 11, h = 4);       // por fora
}
// plugues dos conectores [x0, y0, z0, x1, y1, z1] (estimados pelo catálogo) [conferir]
// Os de 90° da borda direita abrem para dentro: plugue e dobra dos fios na faixa livre de peças da placa.
plugues = [[157.0, 38.0, z_topo + 0.3, 164.7, 49.5, z_topo + 6.0],     // J11 (XH 4 vias): 5 V da tela
           [157.0, 73.0, z_topo + 0.3, 164.7, 84.5, z_topo + 6.0],     // J14 (XH 4 vias): pack
           [161.0, 20.3, z_topo + 0.3, 168.7, 25.7, z_topo + 4.8],     // J13 (PH 2): botão
           [161.0, 28.3, z_topo + 0.3, 168.7, 33.7, z_topo + 4.8],     // J15 (PH 2): NTC
           [13.5, 103.0, z_topo + 0.3, 22.5, 107.0, z_topo + 4.8],     // J10 (PH 4): UART até a CrowPanel
           [13.0, 96.0, z_crow_costas, 23.0, 101.8, z_crow_costas + 11.5],   // plugue no J2 da CrowPanel (HY2.0)
           [169.4, 13.8, z_crow_costas, 174.7, 25.8, z_crow_costas + 11.5]]; // plugue no J10 da CrowPanel (XH)
module vol_pack() bloco(pack[0], pack[1], z_pack, pack_x1, pack_y1, z_pack + pack[4]);
module vol_fora() {
    for (x = m8_x) vol_m8(x);
    for (b = bornes) vol_borne(b[1]);
    vol_botao();
    for (p = plugues) bloco(p[0], p[1], p[2], p[3], p[4], p[5]);
    vol_pack();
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
        }
        // janela do vidro, com chanfro por fora
        hull() {
            translate([jan_c[0] - jan[0] / 2, jan_c[1] - jan[1] / 2, -1]) cube([jan[0], jan[1], tf + 2]);
            translate([jan_c[0] - jan[0] / 2 - chanfro_jan, jan_c[1] - jan[1] / 2 - chanfro_jan, -1])
                cube([jan[0] + 2 * chanfro_jan, jan[1] + 2 * chanfro_jan, 1 + 0.01]);
        }
        for (b = bornes) furo_cima(b[1], z_borne, borne_d);
        translate([IX1 - 1, botao[0], botao[1]]) rotate([0, 90, 0]) cylinder(d = botao[2], h = t + 2);
        // USB-C do aparelho (J12): abertura para a capa do plugue entrar [conferir com o cabo]
        translate([usb[0] - usb[1] / 2, IY1 - 0.1, usb[3] - usb[2] / 2])
            cube([usb[1], t + 1, usb[2]]);
        // ventilação: entrada embaixo e saída em cima, no vão entre as placas, só do lado de baixa tensão
        for (x = [102 : 4 : 126]) translate([x, IY1 - 0.1, z_crow_costas + 3]) cube([2, t + 1, vao - 6]);
        for (x = [144 : 4 : 172]) translate([x, IY1 - 0.1, z_crow_costas + 3]) cube([2, t + 1, vao - 6]);
        for (x = [116 : 4 : 148]) translate([x, Y0 - 1, z_crow_costas + 3]) cube([2, t + 2, vao - 6]);
        marcacoes_frente();
        marcacoes_cima();
    }
}

module marcacoes_frente() {   // gravadas na frente; na montagem também aparecem pintadas, para a imagem
    texto("PRISMA ANALYZER", 5, jan_c[0], (jan_c[1] + jan[1] / 2 + chanfro_jan + Y1) / 2);
    texto("I/O", 3, (jan_c[0] + jan[0] / 2 + chanfro_jan + X1) / 2, botao[0]);   // o botão fica na face direita
}
module marcacoes_cima() {     // na face de cima, entre os bornes e a frente
    for (b = bornes) texto_cima(b[0], 4.5, b[1], z_borne - 12.5);
    texto_cima("CAT III 300 V", 4, 96, z_borne - 12.5);
}

// ----------------------------------------------------- berço ----------------------------------------------
// Fica no vão entre as placas, sob o pack, preso pelas orelhas nos 2 furos da direita, entre os espaçadores.
// Piso 1 mm acima das costas da CrowPanel, 3 trilhos de 1 mm e paredes de 10 mm em volta do pack, com
// passagem para 2 abraçadeiras. Os braços até as orelhas passam por cima das peças da borda da CrowPanel
// (até 5,5 mm). Imprimir com o piso na mesa.
// As pontas do piso e das paredes passam sobre peças da CrowPanel fora da faixa lisa (x 141–149, até 5,5 mm):
// as peças das costas dela viram rebaixos com 0,5 mm de folga. O berço é cortado pelo contorno de dentro da
// caixa, para as orelhas não entrarem nos cantos arredondados.
module berco() intersection() {
    berco_bruto();
    translate([0, 0, b_z0 - 1]) linear_extrude(z_placa - b_z0 + 2)
        ret(IX0 + b_folga, IY0 + b_folga, IX1 - IX0 - 2 * b_folga, IY1 - IY0 - 2 * b_folga, max(r_int - b_folga, 0.5));
}
module berco_bruto() {
    x0 = pack[0] - 0.5 - b_parede;  y0 = pack[1] - 0.5 - b_parede;
    x1 = pack_x1 + 0.5 + b_parede;  y1 = pack_y1 + 0.5 + b_parede;
    zp = b_z0 + b_piso;                                                       // face de cima do piso
    xo = IX1 - b_folga;                                                       // borda de fora das orelhas
    difference() {
        union() {
            bloco(x0, y0, b_z0, x1, y1, zp);                                  // piso
            for (dy = [6, 33, 60]) bloco(pack[0] + 2, pack[1] + dy, zp - 0.01, pack_x1 - 2, pack[1] + dy + 4, z_pack);
            difference() {
                bloco(x0, y0, zp - 0.01, x1, y1, zp + 10);
                bloco(x0 + b_parede, y0 + b_parede, zp - 1, x1 - b_parede, y1 - b_parede, zp + 11);
            }
            // braços e orelhas: de cima (y 0) até o canto do berço e do canto de baixo até a orelha de baixo
            bloco(x1 - b_parede, IY0 + b_folga, z_orelha, xo, y0 + b_parede, z_orelha + orelha);
            bloco(169, IY0 + b_folga, z_orelha, xo, 7.5, z_orelha + orelha);
            bloco(x1 - b_parede, y1 - b_parede, z_orelha, xo, y1, z_orelha + orelha);
            bloco(169, y1 - b_parede, z_orelha, xo, furos[3][1] + 4, z_orelha + orelha);
            bloco(x1 - b_parede, y0, zp, x1, y1, z_orelha + orelha);          // a parede da direita sobe até os braços
        }
        for (i = orelhas) translate([furos[i][0], furos[i][1], z_orelha - 1]) cylinder(d = 3.3, h = orelha + 2);
        // passagens das 2 abraçadeiras nas paredes da esquerda e da direita; cortadas aqui, depois do
        // reforço da parede da direita, para ele não fechá-las
        for (dy = [16, 50]) bloco(x0 - 1, pack[1] + dy, zp + 3, x1 + 1, pack[1] + dy + 5, zp + 7);
        for (v = VC) bloco(v[0] - 0.5, v[1] - 0.5, v[2] - 0.5, v[3] + 0.5, v[4] + 0.5, v[5] + 0.5);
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
            // nervura sobre o fosso da ilha (os componentes no caminho viram rebaixos)
            difference() {
                nervura_fosso(z_placa - 0.2, z_tampa + 0.01);
                for (v = VP) bloco(v[0] - 0.5, v[1] - 0.5, v[2] - 0.5, v[3] + 0.5, v[4] + 0.5, v[5] + 0.5);
                bloco(-1, -0.5, z_placa - 0.5, PW + 1, PH + 0.5, z_topo + 0.5);
            }
        }
        for (i = [0 : 3]) if (i != FURO_ILHA) escareado(furos[i][0], furos[i][1]);
        for (x = m8_x) translate([x, m8_y, z_tampa - 1]) cylinder(d = m8_d, h = tt + 2);
    }
}

// ----------------------------------------------- faixa de teste --------------------------------------------
// Pedaços da parede de cima (em pé, como na caixa) e da tampa, com os furos e o ressalto da CrowPanel.
module teste() {
    difference() {
        union() {
            cube([90, 30, t]);                                          // parede, impressa em pé
            translate([0, 30, 0]) cube([90, 2, 20]);                    // pé
            translate([82, 8, 0]) cylinder(d = 7, h = z_crow - tf + t);
        }
        translate([15, 15, -1]) cylinder(d = borne_d, h = 10);
        translate([40, 15, -1]) cylinder(d = botao[2], h = 10);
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
    color([0.2, 0.3, 0.8]) vol_pack();
    color([0.9, 0.9, 0.9]) for (p = plugues) bloco(p[0], p[1], p[2], p[3], p[4], p[5]);
    color([0.95, 0.85, 0.3, 0.8]) chapa_v0();
    color([0.85, 0.85, 0.8]) for (i = [0 : 3]) if (i != FURO_ILHA) {   // espaçadores; o furo da ilha só tem o parafuso
        f = furos[i];
        translate([f[0], f[1], z_crow_costas]) cylinder(d = 6.35, h = vao, $fn = 6);
        translate([f[0], f[1], z_topo]) cylinder(d = 6.35, h = esp_tampa, $fn = 6);
    }
    color([0.85, 0.85, 0.8]) translate([furos[FURO_ILHA][0], furos[FURO_ILHA][1], z_crow_costas]) cylinder(d = 5.5, h = 2);
}

if (peca == "frente") frente();
else if (peca == "berco") berco();
else if (peca == "tampa") tampa();
else if (peca == "teste") teste();
else if (peca == "conferencia") intersection() {
    union() { frente(); berco(); tampa(); }
    union() {
        for (v = concat(VC, VP))
            bloco(v[0] + 0.05, v[1] + 0.05, v[2] + 0.05, v[3] - 0.05, v[4] - 0.05, v[5] - 0.05);
        // o que é de compra, menos as faces de apoio de propósito (porcas, flanges, roscas nos furos)
        for (p = plugues) bloco(p[0] + 0.05, p[1] + 0.05, p[2] + 0.05, p[3] - 0.05, p[4] - 0.05, p[5] - 0.05);
        bloco(pack[0] + 0.05, pack[1] + 0.05, z_pack + 0.05, pack_x1 - 0.05, pack_y1 - 0.05, z_pack + pack[4] - 0.05);
        for (x = m8_x) translate([x, m8_y, z_tampa - 4.45]) cylinder(d = 16.1, h = 4.4, $fn = 6);
        for (b = bornes) {   // o flange encosta na parede de dentro de propósito
            bloco(b[1] - borne_corpo[0] / 2 + 0.05, y_flange + 0.05, z_placa - borne_corpo[1] + 0.05,
                  b[1] + borne_corpo[0] / 2 - 0.05, y_flange + borne_corpo[2], z_placa - 0.05);
            translate([b[1], y_flange - borne_gola[1], z_borne]) rotate([-90, 0, 0])
                cylinder(d = borne_gola[0] - 0.1, h = borne_gola[1] - 0.05);
        }
        translate([IX1 - 2.95, botao[0], botao[1]]) rotate([0, 90, 0]) cylinder(d = botao[3] - 0.1, h = 2.9);
        translate([IX1 - botao[4] + 0.05, botao[0], botao[1]]) rotate([0, 90, 0])
            cylinder(d = botao[2] - 0.5, h = botao[4] - 3.1);
        bloco(0.05, 0.05, z_placa + 0.05, PW - 0.05, PH - 0.05, z_topo - 0.05);
        // espaçadores fora das orelhas; no furo da ilha, a cabeça do parafuso
        for (i = [0 : 3]) if (i != FURO_ILHA) {
            f = furos[i];
            o = len(search(i, orelhas)) > 0;
            translate([f[0], f[1], z_crow_costas + 0.05]) cylinder(d = 6.4, h = (o ? 6 : vao) - 0.1);
            if (o) translate([f[0], f[1], z_orelha + orelha + 0.05]) cylinder(d = 6.4, h = z_placa - z_orelha - orelha - 0.1);
        }
        translate([furos[FURO_ILHA][0], furos[FURO_ILHA][1], z_crow_costas + 0.05]) cylinder(d = 5.5, h = 1.9);
    }
}
else if (peca == "conferencia_pecas") {   // berço contra a frente e a tampa: tem de sair vazia
    intersection() { berco(); frente(); }
    intersection() { berco(); tampa(); }
}
else if (peca == "conferencia_v0") intersection() {   // a chapa V-0 contra as peças da placa
    chapa_v0();
    union() for (v = VP) bloco(v[0], v[1], v[2], v[3], v[4], v[5]);
}
else {   // montagem; vista = "frente" gira 180° em x, para a câmera padrão do OpenSCAD ver o aparelho de pé
    rotate([vista == "frente" ? 180 : 0, 0, 0]) {
        if (mostrar_frente) color([0.92, 0.92, 0.9, alfa_frente]) frente();
        if (mostrar_frente) color([0.25, 0.25, 0.28]) {                   // fundo do rebaixo das gravações
            translate([0, 0, 0.3]) marcacoes_frente();
            translate([0, 0.3, 0]) marcacoes_cima();
        }
        if (mostrar_berco) color([0.95, 0.6, 0.2]) berco();
        if (mostrar_tampa) color([0.6, 0.62, 0.66, alfa_tampa]) translate([0, 0, explodir]) tampa();
        placas();
    }
}
