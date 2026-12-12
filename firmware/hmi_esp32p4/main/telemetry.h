#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define HMI_LINE_MAX 10240
#define HMI_WAVE_POINTS 400
#define HMI_EVENTS 24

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
} hmi_state_t;

typedef struct {
    char line[HMI_LINE_MAX + 1];
    size_t used;
    bool discard;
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
