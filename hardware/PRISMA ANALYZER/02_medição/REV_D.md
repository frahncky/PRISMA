# Revisão D — placa principal integrada

**Arquitetura substituída em 2026-12-11:** o usuário escolheu Compute Module.
Veja a [revisão E com CM5](REV_E_CM5.md). Os arquivos gerados da revisão D
continuam como estudo anterior; ainda não contêm os circuitos do CM5.

Decisão de 2026-12-11: integrar áudio e conectores de corrente na PCB principal,
mantendo Raspberry Pi 5, UPS e tela como conjuntos comprados.

Os geradores `esquema_02.py` e `placa_02.py` incluem agora:

- J6–J9: quatro M8 Phoenix 1694376 diretamente na PCB, no lugar dos JST.
- U13: MAX98357A, com saída diferencial no J12 para alto-falante.
- U14: ICS-43434, alimentado pelo 3,3 V do Pi.
- I2S do Pi pelo J10: pinos 12/35/40/38/36 para BCLK/LRCLK/DIN/SD/AMP_SD.

O estudo gerado está em `../ferramentas/saida/integrada_rev_d/`.
Ele contém esquema, netlist, bibliotecas locais e PCB com posicionamento inicial.
Não foi instalado sobre a placa principal anterior: a revisão D ainda requer
roteamento, DRC e revisão mecânica antes de fabricação.

Pendências de integração:

- Conferir pinagem e geometria do footprint M8 na peça real; o footprint herdado
  da placa 03 contém medidas ainda marcadas para conferência.
- Ajustar a caixa: os M8 de pinos retos ficam perpendiculares à PCB, com acesso
  pela tampa traseira, e não pela parede superior do estudo anterior.
- Posicionar abertura acústica e junta do microfone na tampa traseira; manter
  livre a porta inferior do ICS-43434 e a área de vedação.
- Rever alimentação, dissipação e roteamento da saída classe D com o consumo
  adicional do áudio; validar overlay do Pi 5 e controle de desligamento.
- Rotear a nova PCB e conferir interferências, distâncias de isolamento,
  encaixe no Pi, circulação de ar e conexões antes de substituir a revisão C.

As placas 03 e 04 ficam como referência dos circuitos incorporados.
