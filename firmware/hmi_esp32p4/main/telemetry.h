#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define HMI_LINE_MAX 10240
#define HMI_WAVE_POINTS 400
#define HMI_EVENTS 24
// Enlace da UART com o S3: cada linha termina em TAB + CRC-32 (zlib) do JSON em 8 hex.
#define HMI_CRC_SUFFIX 9

typedef struct {
    char kind[16];
    uint32_t channel;
    float duration_ms, extreme_pct;
} hmi_event_t;

typedef struct {
    float voltage[3], current[4], power[3], hz;
    uint32_t seq, flags;
    bool valid, calibrated, have_seq;
    uint64_t windows, missing, restarted, invalid, oversized;
    float q[3], apparent[3], thd_v[3], thd_i[3], vll[3];
    float fundamental[7][2];
    bool have_fundamental, have_harmonics, have_wave;
    float harmonics_v[3][50], harmonics_i[3][50];
    char aggregate_level[16];
    float wave[7][HMI_WAVE_POINTS], wave_fs;
    uint32_t wave_n, wave_seq;
    hmi_event_t events[HMI_EVENTS];
    uint32_t event_count;
    double import_wh, export_wh;
    bool energy_incomplete;
    uint32_t ack_count;
    bool ack_ok;
    char ack_command[24], ack_error[96];
    // Enlace: linhas descartadas por CRC errado ou ausente; partida do S3 (boot do pq_info).
    uint64_t crc_errors, crc_missing;
    uint32_t boot;
    bool have_boot, have_info;
    // Liga/desliga (pq_power, rev F): ultimo evento; power_off = o pack desliga em power_in_s
    // (ate um cancel). power_count muda a cada evento, para quem age so uma vez por evento.
    uint32_t power_count, power_in_s;
    char power_event[12], power_why[64];
    int8_t power_on;  // hmi: 1 ou 0; -1 sem
    bool power_off;
} hmi_state_t;

typedef struct {
    char line[HMI_LINE_MAX + 1];
    size_t used;
    bool discard;
    bool require_crc;  // true: linha sem TAB + CRC e descartada (as do ROM do S3 na partida)
    void (*on_message)(const char *line, size_t length, void *context);
    void *context;
} hmi_stream_t;

// 1: janela aplicada; 2: identificacao aplicada; 0: tipo nao tratado; -1: invalido.
// Uma mensagem invalida nao substitui as grandezas da ultima janela valida.
// line deve ter length bytes seguidos de terminador NUL acessivel.
int hmi_decode(hmi_state_t *state, const char *line, size_t length);
// Alimentar bytes de UART; aceita fragmentacao e descarta linha longa ate '\n'.
// Retorna quantidade de janelas aplicadas neste bloco.
unsigned hmi_feed(hmi_stream_t *stream, hmi_state_t *state, const char *data, size_t length);
// CRC-32/ISO-HDLC (zlib).
uint32_t hmi_crc32(const void *data, size_t length);
// 1: CRC confere e *length passa a excluir o sufixo; 0: sem sufixo; -1: CRC errado ou malformado.
int hmi_link_check(const char *line, size_t *length);
// Comando para o S3: json + TAB + CRC + "\n" em out. Retorna o comprimento, ou 0 se nao couber.
size_t hmi_frame_command(const char *json, char *out, size_t capacity);
