# PRISMA ANALYZER · Placa de sensores (rev H)

Placa passiva com os **4 M8 das pinças de corrente** (IA, IB, IC, IN), de pé no vão entre a CrowPanel e a
[placa principal](../placa_principal/LEIAME.md), paralela à parede direita da caixa. Nasceu na rev H
(2026-12-16), quando o usuário pediu a tensão numa lateral da caixa e a corrente na outra. O porquê e as
decisões estão em [REV_H.md](../placa_principal/REV_H.md).

Arquivos: `placa_sensores.kicad_sch`, `placa_sensores.pdf`, `placa_sensores.kicad_pcb` e a vista `3d.png`.
Não edite no KiCad: o esquema sai de [ferramentas/esquema_sensores.py](../ferramentas/esquema_sensores.py) e a
placa de [ferramentas/placa_sensores.py](../ferramentas/placa_sensores.py), gerados e instalados aqui por:

```powershell
cd hardware/analyzer/ferramentas
python gerar_pcb.py sensores --instalar
python fabricar.py sensores
```

## A placa

- **64 × 16 mm, 2 camadas**, FR4 de 1,6 mm, GND nas duas faces. Sem furos de fixação.
- **Face F:** os 4 M8 Phoenix SACC-DSI-M8FS-4CON-L180 (1694376), os mesmos da rev G, a cada 16 mm (x 7,5,
  23,5, 39,5 e 55,5), com IA em x 7,5. Na caixa, IA fica em cima.
- **Face B:** o J5, conector de 2 × 8 pinos de 1,27 mm (padrão do Samtec FTSH-108-01-L-DV-K, com chave), entre
  os pinos do IB e do IC.
- **Montagem:** os M8 ficam embutidos, no fundo de um rebaixo da face direita da caixa, e a face F fica 8 mm
  atrás da parede do rebaixo. Sem porca, que não giraria no rebaixo: a placa desce reta por trás em duas guias
  da caixa (entra 1,2 mm em cada uma), com as roscas em rasgos em U de 12,4 mm; o flange de cada M8 encosta na
  parede por dentro. As guias seguram a placa em x, contra o puxão e o empurrão dos plugues.

## Ligação com a placa principal

Cabo plano de 16 vias e 1,27 mm, com IDC nas duas pontas, ligado pino a pino do J5 desta placa ao J6 da
principal (Samtec FFSD-08-D, ≈ 100 mm) [conferir que o cabo liga pino 1 com pino 1].

| Pinos | Sensor | 1.º / 2.º / 3.º / 4.º pino | Pinos do M8 |
|---|---|---|---|
| 1–4 | IA | +, −, ID, GND | 1, 2, 3, 4 |
| 5–8 | IB | +, −, ID, GND | 1, 2, 3, 4 |
| 9–12 | IC | +, −, ID, GND | 1, 2, 3, 4 |
| 13–16 | IN | +, −, ID, GND | 1, 2, 3, 4 |

M8 de 4 pinos com trava, código A: 1 = sinal +, 2 = sinal −, 3 = ID (memória 1-Wire DS28E07 no plugue da
pinça), 4 = GND e blindagem. A placa não tem peças ativas: ESD, polarização de 100 kΩ, filtros e o
multiplexador do 1-Wire ficam na placa principal.

## Resultado

Gerada e instalada em 2026-12-16 por `ferramentas/gerar_pcb.py sensores --instalar`:

- **Placa:** 64 × 16 mm, 2 camadas, 5 peças (4 M8 na face de cima e o J5 na de baixo), 13 redes.
- **Rota:** 72 trilhas e 9 vias; GND nas duas faces, com uma via junto de cada pad de GND do J5. Faixa de 0,7 mm sem cobre na borda.
- **DRC:** sem erros, sem avisos, tudo conectado e paridade com o esquema. ERC só com avisos de biblioteca.

## Pendências [conferir]

- Samtec FTSH-108-01-L-DV-K: pinagem e land pattern contra o footprint `PinHeader_2x08_P1.27mm_Vertical_SMD`.
- Corpo do M8 entre a placa e a parede (8 mm) e o encaixe da placa nas guias (folga de 0,15 mm).
- Comprimento do cabo na montagem e o raio de dobra até o J6.
