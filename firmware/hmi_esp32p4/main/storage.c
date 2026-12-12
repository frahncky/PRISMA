#include "storage.h"
#include "bsp/esp-bsp.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/task.h"
#include "esp_timer.h"
#include "esp_err.h"
#include "sdkconfig.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/stat.h>

#if CONFIG_BSP_SD_FORMAT_ON_MOUNT_FAIL
#error "PRISMA must never format a user's SD automatically"
#endif
typedef struct {char *line; size_t length;} record_t;
static QueueHandle_t queue;
static portMUX_TYPE lock=portMUX_INITIALIZER_UNLOCKED;
static unsigned dropped,written;
static bool ready,failed;

void hmi_storage_enqueue(const char *line,size_t length,void *context) {
    (void)context;
    taskENTER_CRITICAL(&lock);
    const bool active=ready;
    taskEXIT_CRITICAL(&lock);
    if (!active || !queue) return;
    record_t r={.line=malloc(length+1),.length=length};
    if (r.line) memcpy(r.line,line,length+1);
    if (!r.line || xQueueSend(queue,&r,0)!=pdPASS) {
        free(r.line);
        taskENTER_CRITICAL(&lock); dropped++; taskEXIT_CRITICAL(&lock);
    }
}
void hmi_storage_status(char *out,size_t capacity) {
    taskENTER_CRITICAL(&lock);
    const unsigned d=dropped,w=written;
    const bool r=ready,f=failed;
    taskEXIT_CRITICAL(&lock);
    snprintf(out,capacity,"SD: %s | mensagens gravadas: %u | descartadas: %u",
        f ? "ERRO / GRAVACAO INTERROMPIDA" : r ? "GRAVANDO" : "INDISPONIVEL",w,d);
}
static FILE *open_next(unsigned *index) {
    char path[128];
    struct stat info;
    for (;*index<1000000;++*index) {
        snprintf(path,sizeof path,BSP_SD_MOUNT_POINT "/prisma/log%06u.ndj",*index);
        if (stat(path,&info)==0) continue;
        FILE *f=fopen(path,"wx");
        if (f) ++*index;
        return f;
    }
    return NULL;
}
static void writer(void *arg) {
    (void)arg;
    esp_err_t err=bsp_sdcard_mount();
    if (err!=ESP_OK) {vTaskDelete(NULL); return;}
    mkdir(BSP_SD_MOUNT_POINT "/prisma",0775);
    unsigned index=0;
    FILE *f=open_next(&index);
    taskENTER_CRITICAL(&lock); ready=f!=NULL; failed=!f; taskEXIT_CRITICAL(&lock);
    size_t bytes=0;
    int64_t last_sync=esp_timer_get_time();
    for (;;) {
        record_t r;
        if (xQueueReceive(queue,&r,pdMS_TO_TICKS(250))==pdPASS) {
            bool ok=f && fwrite(r.line,1,r.length,f)==r.length && fputc('\n',f)!=EOF;
            bytes+=r.length+1;
            free(r.line);
            taskENTER_CRITICAL(&lock);
            if (ok) written++; else {dropped++; failed=true; ready=false;}
            taskEXIT_CRITICAL(&lock);
            if (!ok && f) {fclose(f); f=NULL;}
        }
        if (f && esp_timer_get_time()-last_sync>=1000000) {
            if (fflush(f)!=0 || fsync(fileno(f))!=0) {
                taskENTER_CRITICAL(&lock); failed=true; ready=false; taskEXIT_CRITICAL(&lock);
                fclose(f); f=NULL;
            }
            last_sync=esp_timer_get_time();
        }
        if (f && bytes>=4*1024*1024) {
            bool ok=fflush(f)==0 && fsync(fileno(f))==0;
            if (fclose(f)!=0) ok=false;
            f=ok ? open_next(&index) : NULL;
            bytes=0;
            taskENTER_CRITICAL(&lock); ready=f!=NULL; failed=!f; taskEXIT_CRITICAL(&lock);
        }
    }
}
void hmi_storage_start(void) {
    queue=xQueueCreate(24,sizeof(record_t));
    ESP_ERROR_CHECK(queue ? ESP_OK : ESP_ERR_NO_MEM);
    ESP_ERROR_CHECK(xTaskCreate(writer,"hmi_sd",6144,NULL,3,NULL)==pdPASS ? ESP_OK : ESP_ERR_NO_MEM);
}
