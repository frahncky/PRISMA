# PRISMA ANALYZER — CM5, revisão E inicial

Abra `prisma_cm5.kicad_pro` no KiCad 10. O esquema contém a aquisição existente,
ESP32-S3, áudio e o CM5 com eMMC. A PCB tem rotas parciais da aquisição.

Implementado nesta etapa:

- Símbolo oficial CM5IO rev 2 em duas unidades, com um único footprint U15.
- Remoção da barra HAT J10 e da EEPROM/passivos exclusivos do HAT.
- GPIO_VREF ligado ao 3,3 V fornecido pelo CM5; aquisição com regulador próprio.
- UART GPIO14/15, controle EN/BOOT GPIO4/5 e áudio GPIO16/18/19/20/21.
- J13 DSI1 de 22 vias para a tela; I2C pelos GPIO2/3.
- J14 USB-C de recuperação, JP1 nRPIBOOT, SW3 ligar/desligar e J16 ventilador.
- J15 para fonte regulada de 5 V de bancada. O USB-C não alimenta o sistema.
- U16/C59 para proteção ESD dos dados USB; U17–U19 para MIPI/I2C da tela.
- Região de 34 × 31 mm marcada em Dwgs.User para estudar a alimentação.

O [estudo de alimentação](ALIMENTACAO.md) compara 1S2P e 2S1P. Mantém-se a
decisão anterior de 1S2P; a alternativa 2S não foi escolhida. O carregador
ainda não foi capturado.

O ERC atualizado com as proteções em 2026-12-11 retornou zero erros e zero avisos.
Isso valida as conexões capturadas, não o funcionamento ou a segurança do aparelho.

Após reaproveitar as rotas compatíveis, o DRC filtrado por erros e com paridade
retornou **zero violações**, **zero divergências com o esquema** e
**179 itens desconectados** (antes: 499). A PCB tem 189 componentes e quatro
furos de caixa. Foram incorporadas 964 trilhas/vias em 95 redes, comparando
topologia e geometria dos pads com a aquisição da placa 02. Foram preenchidos
os planos de cobre mantendo a barreira. Resultados: `drc_rotas.json` e
`prisma_cm5_rotas.rotas.json`. Avisos de fabricação e serigrafia ainda precisam
de revisão; a placa não está pronta para fabricar.

`prisma_cm5_posicionamento.kicad_pcb` preserva o checkpoint anterior às rotas.
`prisma_cm5_rotas.kicad_pcb` preserva a candidata verificada, já incorporada à
PCB principal. As interfaces novas, os M8 e a alimentação ainda exigem trabalho.

## Como regenerar

Na pasta `ferramentas`:

```powershell
python gerar_cm5.py
```

O gerador reconstrói esquema e PCB, reaproveita as rotas compatíveis, preenche
os planos e verifica DRC/paridade antes de incorporar as rotas. Alterações
manuais na saída serão perdidas;
mude `cm5_base.py`, `esquema_cm5.py` ou `placa_cm5.py`. Os blocos de aquisição
continuam compartilhados com os geradores da placa 02. As bibliotecas oficiais
necessárias são copiadas para este projeto.

## Próximas etapas

1. Definir bateria, orçamento de potência, autonomia e variante exata do CM5.
2. Projetar carregamento, proteção e comutação das fontes, com desligamento
   controlado do Linux. A entrada de bancada não substitui esses circuitos.
3. Conferir proteção ESD de USB/DSI, alimentação do ventilador, orientação do
   cabo da tela e configuração de recuperação USB/boot no CM5.
4. Rever mecânica, dissipador e ventilação; o CM5 ocupa uma área diferente do Pi 5.
5. Rotear com o empilhamento do fabricante: USB 90 Ω e MIPI DSI 100 Ω
   diferenciais conforme documentação oficial. Conferir isolamento da aquisição,
   DRC, correspondência esquema/PCB e validar em protótipo.

O USB4105 usa o footprint oficial, cujo vão entre os próprios pads e furos de
posicionamento é 0,1944 mm. A regra local aceita 0,19 mm somente dentro do J14;
confirmar essa capacidade com a fábrica ou trocar o conector antes de fabricar.

Sem Ethernet, HDMI, PCIe, USB3 ou microSD nesta captura inicial. O módulo precisa
ter eMMC; CM5 Lite exigirá adicionar armazenamento externo.

Referência: [arquivos oficiais CM5IO rev 2](../referencias/cm5io/ORIGEM.md).
