# DEMOEM (arquivada)

Placa de bancada usada nas fases 1 a 5 do PRISMA: a **DEMOEM** da NXP com o ColdFire MCF51EM256, o gateway ESP32-S3 que a ligava à rede e o bootloader serial. O aparelho do projeto agora é o **PRISMA ANALYZER** ([firmware](../../firmware/analyzer_esp32s3/README.md), [especificação](../../docs/analyzer/especificacao-metrologica.md)), que não usa nada daqui.

O código fica guardado como estava, para consulta e para quem ainda tiver a placa. Não recebe mais desenvolvimento. Os caminhos citados nos documentos e scripts desta pasta (`firmware/…`, `scripts/…`, `docs/…`, `examples/…`) são relativos a `arquivo/demoem/`.

| Pasta | Conteúdo |
|---|---|
| `firmware/` | Encoder C, contrato HAL, simulador host e projetos CodeWarrior 6.3 (`EM256 Demo`, `EM256 Boot`, `EM256 App`) |
| `gateway/esp32s3/` | Gateway PlatformIO: ponte USB, painel web, MQTT/TLS e atualização da DEMOEM por Wi-Fi |
| `scripts/` | Compilar e gravar pelo CodeWarrior/PEmicro, atualizar pelo bootloader, calibrar o trim do oscilador |
| `docs/` | Bancada, ligações, revisão de seis canais, bootloader/OTA e toolchain |
| `examples/` | Perfis de conexão (CH340, PEmicro) e projetos de toolchain |

## O que continua no app

O app PRISMA ainda entende a DEMOEM: JSON por linha, rajadas, resumos `0x02`, comandos e o gravador pelo bootloader (`prisma.core.bootloader`). Os testes em `tests/` compilam o código C daqui no PC (`test_firmware.py`, `test_meter_firmware.py`, `test_binary_protocol.py`, `test_board_commands.py`, `test_bootloader.py`, `test_gateway.py`), então ele continua compilando.

Para usar a placa:

```powershell
.\.venv\Scripts\python.exe -m prisma --port COM4 --profile arquivo\demoem\examples\profiles\demoem-ch340.json --connect
.\arquivo\demoem\scripts\compilar_demoem.ps1          # compilar (só por este script: o CmdIDE /b /q trava o IDE)
.\arquivo\demoem\scripts\gravar_demoem.ps1 -Build     # compilar e gravar pela PEmicro
```

## Estado em que ficou

- Rajada AD4/AD5/AD6 a ~1995 Hz pelo CH340 (115200 8N1): validada em bancada.
- Firmware rev 3 gravado; os comandos do app não chegam porque o TXD do CH340 não chega ao PTC0 (RX3).
- Gateway ESP32-S3 e bootloader: compilados e testados no PC, nunca gravados.
