# Ensaio do CM5 de 2 GB preparado

Em 2026-12-11, o usuário confirmou que ainda não possui o módulo. Portanto,
não há resultado real de CM5, nem equivalência de desempenho aprovada.
O ensaio do PC Windows serve somente para verificar o coletor.

Quando houver um CM5 com Raspberry Pi OS de 64 bits, dependências do PRISMA
instaladas e tela conectada, abrir um terminal na sessão gráfica e executar:

```bash
bash scripts/validar_cm5_2gb.sh
```

O comando usa o Python de `.venv/bin/python`, aquece por 10 segundos e mede
por 120 segundos. O JSON fica em `resultados/cm5-2gb.json`.

Antes de abrir o painel, o coletor exige modelo CM5 na árvore de dispositivos,
Linux ARM64 e memória total disponível ao Linux compatível com um módulo de
2 GB. Isso não identifica o SKU exato ou a capacidade da eMMC. O modo sem tela
não é aceito nesse comando. O rótulo `--alvo` sozinho nunca comprova o hardware.

O relatório inclui CPU, memória e atrasos do timer, mas não substitui ensaio
com voz, comunicação e gravação reais. A redução de RAM só será aprovada após
avaliar esses resultados e o uso completo do aparelho. Nenhuma mudança de
pinagem ou de roteamento é necessária para avaliar outra capacidade do CM5.

Este preparo não modifica a PCB nem seleciona automaticamente uma variante
de módulo para compra.
