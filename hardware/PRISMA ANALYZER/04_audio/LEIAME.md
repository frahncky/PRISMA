# Placa 04: áudio

> **Fora da caixa desde 2026-12-08.** A placa, o alto-falante e o furo do microfone saíram da frente da caixa, que ficou lisa embaixo da tela e baixou de 210 para 207 mm. Depois, com a tela centralizada, a caixa foi a 173 mm, e a faixa de baixo da frente deixou de existir. O projeto da placa continua aqui, pronto para fabricar, mas hoje o PRISMA ANALYZER não tem som nem microfone.

O Raspberry Pi 5 não tem saída de áudio analógica, e a frente da caixa não tinha por onde sair som. Esta placa dá ao Pi um alto-falante e um microfone pelo I2S, para a voz (pergunta e resposta) do medidor.

![placa 04 em 3D, face dos componentes](3d.png)

<sub>Face F, a dos componentes, que fica virada para dentro da caixa. A face B, lisa, encosta nas colunas da frente.</sub>

## O que é

- **U1 MAX98357A:** amplificador classe D mono de 3 W com entrada I2S, sem MCLK. Liga direto no alto-falante de 28 mm e 8 Ω (J2), que precisa aguentar ≈ 1,8 W (ver as pendências).
  - Ganho de 6 dB (GAIN_SLOT no VDD). O volume fica no Pi.
  - ~SD_MODE vem do GPIO 16 por 680 kΩ. Com o pull-down interno de 100 kΩ, 3,3 V viram 0,42 V, na faixa que soma os dois canais ((L+R)/2). Com o GPIO em 0, ou solto durante a partida, o amplificador fica desligado. **[conferir]** a faixa e o pull-down no datasheet (19-7267).
- **U2 ICS-43434:** microfone MEMS I2S de 24 bits com a porta embaixo. O furo de 0,5 mm do footprint atravessa a placa. LR no GND = canal esquerdo, com 100 kΩ no SD como pede o datasheet.
- **Placa:** 60 × 22 × 1,6 mm, 2 camadas, todos os componentes na face F. GND preenchido nas duas faces.
  - 2 furos M3 a ±26 mm do centro, com Ø 7 mm sem trilha em volta, para a cabeça do parafuso.
  - Na face B, Ø 5 mm em volta da porta do microfone sem trilha nem via, só GND, para uma junta de espuma assentar lisa e vedar. A caixa não tem mais o tubo que encostava ali (ver abaixo).

É o mesmo arranjo do Google AIY Voice HAT: MAX98357A e microfone I2S no mesmo barramento, com ~SD_MODE no GPIO 16. Por isso o Pi usa o overlay dessa placa.

## Onde ficava na caixa

Até 2026-12-08, na faixa de baixo da frente (x 100–160, y 175–197 mm na vista de frente), presa por 2 parafusos M3 × 6 em colunas de 6,5 mm, com a face B para a frente. O microfone escutava por um furo de Ø 2 mm e um tubo impresso, e o alto-falante de 28 mm ficava ao lado, atrás de uma grade (x 190, y 190). Tudo isso saiu do `caixa.scad`. A placa foi desenhada para essa posição: os 2 furos no eixo, a porta do microfone no centro e o círculo de Ø 5 mm na face B para a junta.

## Ligação ao Raspberry Pi 5

Cabo de 8 vias, de JST PH (J1) até fios Dupont avulsos no conector de 40 pinos do Pi.

| J1 | Sinal | Pino do Pi | |
|---|---|---|---|
| 1 | +5V | 2 ou 4 | o que o cabo de alimentação da tela deixar livre |
| 2 | GND | 39 | |
| 3 | +3V3 | 1 | só o microfone |
| 4 | BCLK | 12 | GPIO 18 |
| 5 | LRCLK | 35 | GPIO 19 |
| 6 | DIN do amplificador | 40 | GPIO 21 (saída do Pi) |
| 7 | SD do microfone | 38 | GPIO 20 (entrada do Pi) |
| 8 | AMP_SD | 36 | GPIO 16 |

No `/boot/firmware/config.txt` do Pi:

```ini
dtoverlay=googlevoicehat-soundcard
```

**[conferir no Pi 5]** que o overlay carrega e controla o GPIO 16. Depois, `aplay -l` e `arecord -l` devem listar a placa. Teste com `speaker-test -c 2 -t wav` e `arecord -f S32_LE -r 48000 -c 2 -d 5 teste.wav` (o microfone fica no canal esquerdo).

## Como gerar

```sh
python gerar_pcb.py 04 --instalar   # esquema_04.py -> placa_04.py -> Freerouting -> DRC; com DRC limpo, copia para esta pasta
python fabricar.py 04      # Gerber (com pasta na face F), furação, BOM, posição e PDF de montagem
```

Nesta pasta ficam o [esquema](04_audio.kicad_sch), o [PDF](04_audio.pdf) e a [PCB](04_audio.kicad_pcb), instalados pelo comando acima; não edite no KiCad.

Estado em 2026-12-08:
- ERC: 0 violações.
- DRC: 0 erros, 0 avisos, nada sem conexão e paridade 0.
- 9 peças, 113 trilhas e 11 vias.

Em 2026-12-10, o J1 e o J2 passaram a JST PH de 90° (S8B e S2B), com a abertura para a borda de baixo: o cabo sai rente à placa, como nas outras ligações entre placas. DRC: 0 erros, nada sem conexão e paridade 0; sobram 12 avisos de serigrafia dos dois JST passando da borda, de propósito (o corpo deles encosta nela). 117 trilhas e 11 vias.

## Montagem

- O MAX98357A (TQFN-16 de 3 × 3 mm, passo de 0,5 mm, pad térmico) e o ICS-43434 (LGA de 3,5 × 2,65 mm) precisam de pasta e de forno ou ar quente. A montagem SMD do fabricante resolve.
- **Não lave a placa depois de montar o microfone,** nem deixe fluxo entrar na porta. Proteja o furo na face B com fita Kapton durante a solda das outras peças, se a solda for à mão.

## Pendências

- [ ] Se o áudio voltar: onde a placa, o alto-falante e a entrada do microfone ficam na caixa, sem a faixa de baixo da frente.
- [ ] Conferir no datasheet do MAX98357A a faixa do ~SD_MODE para (L+R)/2 e o pull-down interno.
- [ ] Conferir no Pi 5 o overlay `googlevoicehat-soundcard` (som, microfone e GPIO 16).
- [ ] Escolher o alto-falante de 28 mm e 8 Ω, para **2 W ou mais**: o MAX98357A entrega ≈ 1,8 W em 8 Ω a 5 V, com o volume do Pi no máximo. Com um alto-falante de 1 W, limite o volume no Pi (ALSA `softvol` com `max_dB`).
- [ ] Gravar uma frase e ouvir, com o microfone na posição nova.
- [ ] Ver de que lado do conector a tela tira o 5 V e o GND, e escolher o pino de +5V (2 ou 4).
