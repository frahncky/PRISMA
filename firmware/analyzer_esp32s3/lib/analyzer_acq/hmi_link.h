#pragma once
// Enlace da UART com a HMI (rev F: UART0 do S3 até o P4 da CrowPanel).
//
// Cada linha JSON leva no fim um TAB e o CRC-32 dela em 8 dígitos hexadecimais:
//
//   {"type":"pq_window",...}\t1A2B3C4D\r\n
//
// O CRC (CRC-32/ISO-HDLC, o do zlib) cobre só os bytes do JSON, sem o TAB. JSON válido
// não tem TAB cru, então o sufixo não é ambíguo. Vale nos dois sentidos; a USB e o TCP
// continuam sem sufixo (o transporte já detecta erro). Ver docs/analyzer/protocolo.md.
// Sem Arduino: testado no PC (acq_check link).
#include <stddef.h>
#include <stdint.h>

namespace hmilink {

constexpr size_t kSuffix = 9;  // TAB + 8 hex

uint32_t crc32(const void *data, size_t n);

// Escreve o sufixo de line[0..n) em out (TAB + 8 hex maiúsculos, sem NUL).
void suffix(const char *line, size_t n, char out[kSuffix]);

enum class Check : uint8_t { Ok, Missing, Bad };
// Linha recebida, sem o fim de linha. Ok: o CRC confere e n passa a excluir o sufixo.
// Missing: sem sufixo (ex.: mensagens do ROM na partida). Bad: CRC errado ou malformado.
Check verify(const char *line, size_t &n);

// data: linhas inteiras terminadas em \n (com ou sem \r antes). Cada linha sai sem o fim
// de linha original, com o sufixo e \r\n. framedSize dá o total, para conferir o espaço na
// UART antes de mandar.
typedef void (*Write)(const uint8_t *data, size_t n, void *context);
size_t framedSize(const uint8_t *data, size_t len);
void frame(const uint8_t *data, size_t len, Write write, void *context);

}  // namespace hmilink
