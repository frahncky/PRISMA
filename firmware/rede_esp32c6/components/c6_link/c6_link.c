#include "c6_link.h"

#include <string.h>

// CRC-32/ISO-HDLC (refletido, 0xEDB88320) por nibble: tabela de 16 entradas.
static const uint32_t CRC_NIBBLE[16] = {
    0x00000000u, 0x1DB71064u, 0x3B6E20C8u, 0x26D930ACu, 0x76DC4190u, 0x6B6B51F4u, 0x4DB26158u, 0x5005713Cu,
    0xEDB88320u, 0xF00F9344u, 0xD6D6A3E8u, 0xCB61B38Cu, 0x9B64C2B0u, 0x86D3D2D4u, 0xA00AE278u, 0xBDBDF21Cu,
};

uint32_t c6l_crc32(uint32_t crc, const void *data, size_t n) {
    const uint8_t *p = (const uint8_t *)data;
    crc = ~crc;
    while (n--) {
        crc ^= *p++;
        crc = (crc >> 4) ^ CRC_NIBBLE[crc & 15u];
        crc = (crc >> 4) ^ CRC_NIBBLE[crc & 15u];
    }
    return ~crc;
}

static void put16(uint8_t *p, uint16_t v) {
    p[0] = (uint8_t)v;
    p[1] = (uint8_t)(v >> 8);
}

static void put32(uint8_t *p, uint32_t v) {
    put16(p, (uint16_t)v);
    put16(p + 2, (uint16_t)(v >> 16));
}

static uint16_t get16(const uint8_t *p) { return (uint16_t)(p[0] | (p[1] << 8)); }

static uint32_t get32(const uint8_t *p) { return (uint32_t)get16(p) | ((uint32_t)get16(p + 2) << 16); }

size_t c6l_encode(uint8_t type, uint16_t seq, const void *payload, size_t len, uint8_t *out, size_t cap) {
    if (len > C6L_MAX_PAYLOAD || cap < C6L_HEADER + len + C6L_TRAILER) return 0;
    out[0] = C6L_MAGIC0;
    out[1] = C6L_MAGIC1;
    out[2] = C6L_VERSION;
    out[3] = type;
    put16(out + 4, seq);
    put16(out + 6, (uint16_t)len);
    if (len) memcpy(out + C6L_HEADER, payload, len);
    put32(out + C6L_HEADER + len, c6l_crc32(0, out, C6L_HEADER + len));
    return C6L_HEADER + len + C6L_TRAILER;
}

void c6l_decoder_init(c6l_decoder_t *d) { memset(d, 0, sizeof *d); }

static void drop(c6l_decoder_t *d, size_t k) {
    memmove(d->buf, d->buf + k, d->have - k);
    d->have -= k;
}

// Descarta o primeiro byte e o que vier até a próxima marca possível.
static void resync(c6l_decoder_t *d) {
    size_t i = 1;
    while (i < d->have && d->buf[i] != C6L_MAGIC0) ++i;
    d->skipped += (uint32_t)i;
    drop(d, i);
}

static void parse(c6l_decoder_t *d, c6l_frame_fn fn, void *ctx) {
    while (d->have > 0) {
        if (d->buf[0] != C6L_MAGIC0 || (d->have >= 2 && d->buf[1] != C6L_MAGIC1)) {
            resync(d);
            continue;
        }
        if (d->have < C6L_HEADER) return;
        const size_t len = get16(d->buf + 6);
        if (d->buf[2] != C6L_VERSION || len > C6L_MAX_PAYLOAD) {
            ++d->hdr_err;
            resync(d);
            continue;
        }
        const size_t total = C6L_HEADER + len + C6L_TRAILER;
        if (d->have < total) return;  // cabe sempre: total <= C6L_MAX_FRAME = sizeof buf
        if (c6l_crc32(0, d->buf, C6L_HEADER + len) != get32(d->buf + C6L_HEADER + len)) {
            ++d->crc_err;
            resync(d);
            continue;
        }
        ++d->frames;
        fn(ctx, d->buf[3], get16(d->buf + 4), d->buf + C6L_HEADER, len);
        drop(d, total);
    }
}

void c6l_decoder_feed(c6l_decoder_t *d, const uint8_t *data, size_t n, c6l_frame_fn fn, void *ctx) {
    while (n > 0) {
        const size_t room = sizeof d->buf - d->have;
        const size_t k = n < room ? n : room;
        memcpy(d->buf + d->have, data, k);
        d->have += k;
        data += k;
        n -= k;
        parse(d, fn, ctx);  // com o buffer cheio sempre há um quadro inteiro ou um descarte
    }
}
