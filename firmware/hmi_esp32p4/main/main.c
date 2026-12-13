#include <math.h>
#include <stdio.h>
#include <string.h>
#include "sdkconfig.h"
#include "bsp/esp-bsp.h"
#include "driver/uart.h"
#include "esp_err.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "freertos/task.h"
#include "telemetry.h"
#include "ui.h"
#include "storage.h"

static hmi_state_t state, snapshot;
#if !CONFIG_PRISMA_HMI_DEMO
static hmi_stream_t stream;
#endif
static SemaphoreHandle_t state_lock;
static int64_t last_window_us;

// Liga/desliga (pq_power do S3): "off" fecha o arquivo do SD antes de o pack desligar e mostra
// a contagem; "cancel" volta a gravar; "refused" mostra o motivo; o toque curto no botao
// apaga e acende a luz da tela (a medicao e a gravacao continuam).
static void power_notice(const hmi_state_t *s,int64_t now,char *out,size_t capacity) {
    static uint32_t seen;
    static int64_t off_at,until;
    static char text[96];
    static bool dark;
    if (s->power_count!=seen) {
        seen=s->power_count;
        if (!strcmp(s->power_event,"off")) {
            off_at=now+(int64_t)s->power_in_s*1000000;
            hmi_storage_pause(true);
        } else if (!strcmp(s->power_event,"cancel")) {
            hmi_storage_pause(false);
            snprintf(text,sizeof text,"DESLIGAMENTO CANCELADO%s%s%s",s->power_why[0] ? " (" : "",s->power_why,
                s->power_why[0] ? ")" : "");
            until=now+5000000;
        } else if (!strcmp(s->power_event,"refused")) {
            snprintf(text,sizeof text,"NAO DESLIGOU: %s",s->power_why);
            until=now+5000000;
        } else if (!strcmp(s->power_event,"button") && !s->power_off) {
            dark=!dark;
            if (dark) bsp_display_backlight_off(); else bsp_display_backlight_on();
        }
        if (dark && s->power_off) {dark=false; bsp_display_backlight_on();}
    }
    if (s->power_off) {
        int64_t left=(off_at-now+999999)/1000000;
        snprintf(out,capacity,"DESLIGANDO EM %d s | toque no botao para cancelar",(int)(left>0 ? left : 0));
    } else snprintf(out,capacity,"%s",now<until ? text : "");
}

static bool command(const char *json) {
#if CONFIG_PRISMA_HMI_DEMO
    (void)json;
    return false;
#else
    if (CONFIG_PRISMA_HMI_UART_TX<0) return false;
    char line[127+HMI_CRC_SUFFIX+2];  // o S3 aceita ate 127 bytes de JSON por comando
    const size_t n=hmi_frame_command(json,line,sizeof line);
    return n>0 && uart_write_bytes(UART_NUM_1,line,n)==(int)n;
#endif
}
#if !CONFIG_PRISMA_HMI_DEMO
static void uart_rx(void *arg) {
    (void)arg;
    uint8_t block[512];
    for (;;) {
        int n=uart_read_bytes(UART_NUM_1,block,sizeof block,pdMS_TO_TICKS(100));
        if (n>0) {
            xSemaphoreTake(state_lock,portMAX_DELAY);
            if (hmi_feed(&stream,&state,(const char *)block,(size_t)n)) last_window_us=esp_timer_get_time();
            xSemaphoreGive(state_lock);
        }
    }
}
#else
static void demo(int64_t now) {
    float time=(float)(now/1000000.0);
    for (unsigned c=0;c<3;++c) {
        state.voltage[c]=127*(1+0.005f*sinf(time));
        state.current[c]=5+c;
        state.power[c]=state.voltage[c]*state.current[c]*0.92f;
        state.q[c]=state.voltage[c]*state.current[c]*0.392f;
        state.apparent[c]=state.voltage[c]*state.current[c];
        state.vll[c]=sqrtf(3)*state.voltage[c];
        state.thd_v[c]=2; state.thd_i[c]=5;
        for (unsigned h=0;h<50;++h) {
            state.harmonics_v[c][h]=h ? (h==4 ? 2.54f : 0) : 127;
            state.harmonics_i[c][h]=h ? (h==4 ? 0.05f*state.current[c] : 0) : state.current[c];
        }
    }
    for (unsigned c=0;c<7;++c) {
        float phase=-2*3.14159265358979323846f*(c<3 ? c : (c-3)%3)/3;
        if (c>=3) phase-=0.4f;
        float rms=c<3 ? state.voltage[c] : c==6 ? 0.2f : state.current[c-3];
        state.fundamental[c][0]=rms*cosf(phase);
        state.fundamental[c][1]=rms*sinf(phase);
        for (unsigned i=0;i<240;++i)
            state.wave[c][i]=sqrtf(2)*rms*sinf(4*3.14159265358979323846f*i/240+phase);
    }
    state.current[3]=0.2f;
    state.hz=60; state.valid=true;
    state.have_wave=state.have_harmonics=state.have_fundamental=true;
    state.wave_n=240; state.wave_fs=7200;
    state.wave_seq++;
    strcpy(state.aggregate_level,"DEMO");
    last_window_us=now;
}
#endif

void app_main(void) {
    state_lock=xSemaphoreCreateMutex();
    ESP_ERROR_CHECK(state_lock ? ESP_OK : ESP_ERR_NO_MEM);
#if !CONFIG_PRISMA_HMI_DEMO
    ESP_ERROR_CHECK(CONFIG_PRISMA_HMI_UART_RX>=0 ? ESP_OK : ESP_ERR_INVALID_ARG);
    const uart_config_t cfg={.baud_rate=921600,.data_bits=UART_DATA_8_BITS,
        .parity=UART_PARITY_DISABLE,.stop_bits=UART_STOP_BITS_1,
        .flow_ctrl=UART_HW_FLOWCTRL_DISABLE,.source_clk=UART_SCLK_DEFAULT};
    ESP_ERROR_CHECK(uart_param_config(UART_NUM_1,&cfg));
    ESP_ERROR_CHECK(uart_set_pin(UART_NUM_1,CONFIG_PRISMA_HMI_UART_TX,CONFIG_PRISMA_HMI_UART_RX,
        UART_PIN_NO_CHANGE,UART_PIN_NO_CHANGE));
    ESP_ERROR_CHECK(uart_driver_install(UART_NUM_1,32768,2048,0,NULL,0));
    stream.on_message=hmi_storage_enqueue;
    stream.require_crc=CONFIG_PRISMA_HMI_LINK_CRC;
#endif
    lv_display_t *display=bsp_display_start();
    ESP_ERROR_CHECK(display ? ESP_OK : ESP_FAIL);
    ESP_ERROR_CHECK(bsp_display_backlight_on());
    if (bsp_display_lock(1000)) {
#if CONFIG_PRISMA_HMI_ROTATE_180
        // Na caixa do ANALYZER a tela fica girada 180 graus. O bsp_display_start() liga o sw_rotate
        // do esp_lvgl_port, que gira cada area antes de mandar ao painel; o LVGL 9 converte o toque.
        // Em 180 graus a resolucao logica nao muda (1024 x 600), entao a UI nao muda.
        lv_display_set_rotation(display,LV_DISPLAY_ROTATION_180);
#endif
        hmi_ui_create(command);
        bsp_display_unlock();
    }
    else ESP_ERROR_CHECK(ESP_ERR_TIMEOUT);
#if !CONFIG_PRISMA_HMI_DEMO
    // Initialize shared board I2C/expander before mounting SD.
    hmi_storage_start();
    ESP_ERROR_CHECK(xTaskCreate(uart_rx,"hmi_rx",8192,NULL,6,NULL)==pdPASS ? ESP_OK : ESP_ERR_NO_MEM);
#endif
    ESP_LOGI("prisma_hmi","HMI 3V+4I; sem inicializacao de audio");
    int64_t last_query=-10000000;
    for (;;) {
        int64_t now=esp_timer_get_time();
        xSemaphoreTake(state_lock,portMAX_DELAY);
#if CONFIG_PRISMA_HMI_DEMO
        demo(now);
#endif
        snapshot=state;
        bool stale=!state.valid || now-last_window_us>2000000;
        xSemaphoreGive(state_lock);
        // Sem identificacao (HMI recem-ligada ou S3 calado), pede info a cada 1 s; depois, a cada 10 s.
        if (now-last_query>=(snapshot.have_info ? 10000000 : 1000000)) {
            command("{\"cmd\":\"info\"}");
            command("{\"cmd\":\"wave\",\"every\":10}");
            last_query=now;
        }
        char notice[96];
        power_notice(&snapshot,now,notice,sizeof notice);
        char storage[160];
#if CONFIG_PRISMA_HMI_DEMO
        snprintf(storage,sizeof storage,"DEMONSTRACAO: nenhuma gravacao de dados sinteticos");
#else
        hmi_storage_status(storage,sizeof storage);
#endif
        if (bsp_display_lock(100)) {
            hmi_ui_update(&snapshot,stale,storage,notice);
            bsp_display_unlock();
        }
        vTaskDelay(pdMS_TO_TICKS(200));
    }
}
