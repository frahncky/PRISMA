"""PlatformIO, depois do build: bootloader, partições, boot_app0 e firmware numa imagem só,
gravada a partir de 0x0 (na rev C, pelo script de gravação do Pi, removido na reorganização de 2026-12-12).

Saída: .pio/build/<ambiente>/<ambiente>_completa.bin. Usa o esptool da plataforma (merge-bin).
"""
Import("env")  # noqa: F821  (SCons)

APP_BIN = "$BUILD_DIR/${PROGNAME}.bin"


def juntar(target, source, env):  # SCons chama a ação com (alvo, fonte, ambiente)
    partes = []
    for offset, caminho in env.get("FLASH_EXTRA_IMAGES", []):
        partes += [offset, env.subst(caminho)]
    partes += [env.subst("$ESP32_APP_OFFSET"), env.subst(APP_BIN)]
    saida = env.subst("$BUILD_DIR/${PIOENV}_completa.bin")
    cmd = ['"$OBJCOPY"', "--chip", env.BoardConfig().get("build.mcu", "esp32s3"), "merge-bin", "-o", f'"{saida}"']
    cmd += [f'"{p}"' for p in partes]
    env.Execute(env.VerboseAction(" ".join(cmd), f"Imagem completa: {saida}"))


env.AddPostAction(APP_BIN, juntar)  # noqa: F821
