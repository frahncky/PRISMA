#!/usr/bin/env bash
# Grava o firmware do PRISMA ANALYZER rev C a partir do Raspberry Pi 5 em que a placa de
# medição está encaixada. Usa a UART da barra de 40 pinos e dois GPIOs do Pi:
#
#   GPIO4  (pino 7)  -> EN do ESP32-S3 (reset), por 1 kΩ
#   GPIO5  (pino 29) -> IO0 do ESP32-S3 (modo de gravação), por 1 kΩ
#   GPIO14/15 (pinos 8 e 10) <-> UART0 do ESP32-S3 (GPIO44/43), /dev/ttyAMA0
#
# Uso:
#   scripts/gravar_analyzer_pi.sh <imagem.bin> [porta]
#   scripts/gravar_analyzer_pi.sh --reiniciar        # só reinicia o ESP (pulso no EN)
#
# A imagem é a analyzer_revc_completa.bin que o PlatformIO gera no PC
# (pio run -e analyzer_revc; fica em firmware/analyzer_esp32s3/.pio/build/analyzer_revc/):
# bootloader, partições, boot_app0 e o firmware numa imagem só, gravada a partir de 0x0.
#
# Precisa de: Raspberry Pi OS com o pinctrl (Pi 5), a UART0 ligada (dtparam=uart0=on no
# /boot/firmware/config.txt) e o esptool 5 ou mais novo (pip install "esptool>=5"). O app PRISMA
# não pode estar com a porta aberta: feche o quiosque antes.
#
# Sem validação em hardware: a placa rev C ainda não foi montada.
set -euo pipefail

PINO_EN=4
PINO_BOOT=5
BAUD="${BAUD:-921600}"

soltar() {  # os dois GPIOs voltam a entrada sem pull: em uso normal o Pi não mexe no ESP
  pinctrl set "$PINO_BOOT" ip pn
  pinctrl set "$PINO_EN" ip pn
}

reiniciar() {  # pulso de 50 ms no EN; o RC da placa (10 kΩ, 1 µF) sobe em ~50 ms
  pinctrl set "$PINO_EN" op dl
  sleep 0.05
  pinctrl set "$PINO_EN" ip pn
  sleep 0.1
}

if ! command -v pinctrl >/dev/null; then
  echo "falta o pinctrl (Raspberry Pi OS, pacote raspi-utils)" >&2
  exit 1
fi

if [ "${1:-}" = "--reiniciar" ]; then
  soltar
  reiniciar
  echo "ESP32-S3 reiniciado"
  exit 0
fi

IMAGEM="${1:?uso: $0 <imagem.bin> [porta] | --reiniciar}"
PORTA="${2:-/dev/ttyAMA0}"
[ -f "$IMAGEM" ] || { echo "não achei a imagem $IMAGEM" >&2; exit 1; }
[ -e "$PORTA" ] || { echo "não achei $PORTA: ligue a UART0 (dtparam=uart0=on) e reinicie o Pi" >&2; exit 1; }
if command -v fuser >/dev/null && fuser "$PORTA" >/dev/null 2>&1; then
  echo "$PORTA está aberta por outro programa (o quiosque do PRISMA?): feche-o antes" >&2
  exit 1
fi

if command -v esptool >/dev/null; then
  ESPTOOL=(esptool)
else
  ESPTOOL=(python3 -m esptool)
fi
VERSAO="$("${ESPTOOL[@]}" version 2>/dev/null | grep -oE '[0-9]+\.[0-9]+' | head -1 || true)"
if [ -z "$VERSAO" ] || [ "${VERSAO%%.*}" -lt 5 ]; then
  echo "precisa do esptool 5 ou mais novo (achei: ${VERSAO:-nenhum}): pip install \"esptool>=5\"" >&2
  exit 1
fi

trap 'soltar; reiniciar' EXIT   # sai sempre com o ESP rodando o firmware, mesmo se a gravação falhar

echo "ESP32-S3 em modo de gravação (IO0 baixo e reset)"
pinctrl set "$PINO_BOOT" op dl
reiniciar

"${ESPTOOL[@]}" --chip esp32s3 --port "$PORTA" --baud "$BAUD" \
  --before no-reset --after no-reset write-flash 0x0 "$IMAGEM"

echo "gravado; reiniciando no firmware"
