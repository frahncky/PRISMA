#pragma once
// Enlace P4 <-> C6 da CrowPanel, sobre o SDIO (o C6 é o escravo).
//
// Os dois lados trocam QUADROS; o SDIO é tratado como um fluxo de bytes, então tanto faz como o
// driver corta os pacotes em buffers. Um quadro:
//
//   0  'P' 'L'            marca
//   2  versão             C6L_VERSION
//   3  tipo               c6l_type_t
//   4  seq                uint16, little-endian (cada lado conta os seus)
//   6  len                uint16, little-endian: bytes da carga (até C6L_MAX_PAYLOAD)
//   8  carga              len bytes
//   8+len  CRC-32         uint32 LE, CRC-32/ISO-HDLC (o do zlib) dos bytes 0 .. 8+len-1
//
// A carga é texto JSON (uma linha, sem o fim de linha). Num quadro C6L_LINE ela é a linha do S3
// como chegou pela UART, sem o sufixo de CRC e sem o CR LF.
// Em C puro: o mesmo arquivo serve ao firmware do P4 (firmware/hmi_esp32p4) e ao do C6.
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define C6L_MAGIC0 0x50u  // 'P'
#define C6L_MAGIC1 0x4Cu  // 'L'
#define C6L_VERSION 1u
#define C6L_HEADER 8u
#define C6L_TRAILER 4u
#define C6L_MAX_PAYLOAD 8448u  // a linha de 8 KB do S3, com folga
#define C6L_MAX_FRAME (C6L_HEADER + C6L_MAX_PAYLOAD + C6L_TRAILER)

typedef enum {
    C6L_HELLO = 0x01,   // P4 -> C6  {"type":"p4_hello","fw":"0.3.0","link":1}
    C6L_INFO = 0x02,    // C6 -> P4  {"type":"c6_info",...}
    C6L_STATUS = 0x03,  // C6 -> P4  {"type":"c6_status",...}
    C6L_TIME = 0x04,    // C6 -> P4  {"type":"c6_time","unix_ms":T,"src":"ntp"}
    C6L_ACK = 0x05,     // C6 -> P4  {"type":"c6_ack","ref":seq,"ok":true}
    C6L_LINE = 0x10,    // P4 -> C6  uma linha JSON do S3, para publicar
    C6L_CONFIG = 0x20,  // P4 -> C6  rede, MQTT e NTP (só os campos que mudam)
    C6L_CMD = 0x21,     // P4 -> C6  {"cmd":"reboot"|"info"|"status"}
    // 0x40-0x4F: atualização (pacote assinado com as três imagens), reservado
} c6l_type_t;

// CRC-32/ISO-HDLC incremental: comece com crc = 0.
uint32_t c6l_crc32(uint32_t crc, const void *data, size_t n);

// Monta um quadro em out. Devolve o tamanho, ou 0 se a carga passa de C6L_MAX_PAYLOAD ou não cabe.
size_t c6l_encode(uint8_t type, uint16_t seq, const void *payload, size_t len, uint8_t *out, size_t cap);

// Quadro recebido: a carga aponta para dentro do decodificador e só vale durante a chamada.
typedef void (*c6l_frame_fn)(void *ctx, uint8_t type, uint16_t seq, const uint8_t *payload, size_t len);

typedef struct {
    uint8_t buf[C6L_MAX_FRAME];
    size_t have;
    uint32_t frames;     // quadros entregues
    uint32_t crc_err;    // quadros com CRC errado
    uint32_t hdr_err;    // cabeçalhos com versão errada ou carga grande demais
    uint32_t skipped;    // bytes descartados para achar a próxima marca
} c6l_decoder_t;

void c6l_decoder_init(c6l_decoder_t *d);
// Entrega cada quadro inteiro e válido a fn. Lixo, quadro cortado ou CRC errado: descarta até a
// próxima marca, conta e continua (um quadro bom logo depois de um ruim não se perde).
void c6l_decoder_feed(c6l_decoder_t *d, const uint8_t *data, size_t n, c6l_frame_fn fn, void *ctx);

#ifdef __cplusplus
}
#endif
