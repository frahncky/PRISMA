#include "telemetry.h"
#include <math.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "cJSON.h"

static bool number(const cJSON *root, const char *key, float *out) {
    const cJSON *x = cJSON_GetObjectItemCaseSensitive(root, key);
    if (!cJSON_IsNumber(x) || !isfinite(x->valuedouble) || fabs(x->valuedouble) > 3.4e38)
        return false;
    *out = (float)x->valuedouble;
    return true;
}

static bool integer(const cJSON *root, const char *key, uint32_t *out) {
    const cJSON *x = cJSON_GetObjectItemCaseSensitive(root, key);
    if (!cJSON_IsNumber(x) || !isfinite(x->valuedouble) || x->valuedouble < 0 ||
        x->valuedouble > UINT32_MAX || floor(x->valuedouble) != x->valuedouble)
        return false;
    *out = (uint32_t)x->valuedouble;
    return true;
}

static bool array(const cJSON *root, const char *key, float *out, int count, bool legacy_v) {
    const cJSON *a = cJSON_GetObjectItemCaseSensitive(root, key);
    const int n = cJSON_GetArraySize(a);
    if (!cJSON_IsArray(a) || (n != count && !(legacy_v && n == 4))) return false;
    for (int i = 0; i < count; ++i) {
        const cJSON *x = cJSON_GetArrayItem(a, i);
        if (!cJSON_IsNumber(x) || !isfinite(x->valuedouble) || fabs(x->valuedouble) > 3.4e38)
            return false;
        out[i] = (float)x->valuedouble;
    }
    return true;
}

static bool text(const cJSON *root, const char *key, char *out, size_t capacity) {
    const cJSON *v = cJSON_GetObjectItemCaseSensitive(root, key);
    if (!cJSON_IsString(v) || strlen(v->valuestring) >= capacity) return false;
    memcpy(out, v->valuestring, strlen(v->valuestring)+1);
    return true;
}

static bool matrix(const cJSON *root, const char *key, float *out, int rows, int cols) {
    const cJSON *a = cJSON_GetObjectItemCaseSensitive(root, key);
    if (!cJSON_IsArray(a) || cJSON_GetArraySize(a) != rows) return false;
    for (int i=0; i<rows; ++i) {
        const cJSON *row = cJSON_GetArrayItem(a,i);
        if (!cJSON_IsArray(row) || cJSON_GetArraySize(row)!=cols) return false;
        for (int j=0; j<cols; ++j) {
            const cJSON *v=cJSON_GetArrayItem(row,j);
            if (!cJSON_IsNumber(v) || !isfinite(v->valuedouble) || fabs(v->valuedouble)>3.4e38) return false;
            out[i*cols+j]=(float)v->valuedouble;
        }
    }
    return true;
}

static int digit(char c) {
    if (c>='A' && c<='Z') return c-'A';
    if (c>='a' && c<='z') return c-'a'+26;
    if (c>='0' && c<='9') return c-'0'+52;
    return c=='+' ? 62 : c=='/' ? 63 : -1;
}

static bool wave(const cJSON *root, hmi_state_t *s) {
    float scale[8];
    if (!integer(root,"n",&s->wave_n) || !s->wave_n || s->wave_n>HMI_WAVE_POINTS ||
        !integer(root,"seq",&s->wave_seq) || !number(root,"fs",&s->wave_fs) || s->wave_fs<=0 ||
        !array(root,"scale",scale,8,false)) return false;
    for (unsigned i=0;i<8;++i) if (scale[i]<=0) return false;
    const cJSON *v=cJSON_GetObjectItemCaseSensitive(root,"data");
    if (!cJSON_IsString(v)) return false;
    const char *b=v->valuestring;
    const size_t bytes=s->wave_n*16, encoded=4*((bytes+2)/3);
    if (strlen(b)!=encoded) return false;
    size_t pos=0;
    uint8_t low=0;
    for (size_t i=0;i<encoded;i+=4) {
        const int a=digit(b[i]), c=digit(b[i+1]);
        const int d=b[i+2]=='=' ? 0 : digit(b[i+2]);
        const int e=b[i+3]=='=' ? 0 : digit(b[i+3]);
        if (a<0 || c<0 || d<0 || e<0) return false;
        const bool pad2=b[i+2]=='=', pad1=b[i+3]=='=';
        if ((pad2 && !pad1) || ((pad1 || pad2) && i+4!=encoded) ||
            (pad2 && (c&15)) || (pad1 && !pad2 && (d&3))) return false;
        const uint8_t decoded[3]={(uint8_t)((a<<2)|(c>>4)),(uint8_t)((c<<4)|(d>>2)),(uint8_t)((d<<6)|e)};
        const unsigned count=pad2 ? 1 : pad1 ? 2 : 3;
        for (unsigned j=0;j<count;++j,++pos) {
            if (pos>=bytes) return false;
            if (!(pos&1)) low=decoded[j];
            else {
                const unsigned channel=(pos/2)%8, point=pos/16;
                if (channel!=3) {
                    const unsigned mapped=channel<3 ? channel : channel-1;
                    const int raw=(int)(low|((unsigned)decoded[j]<<8));
                    const float value=(raw>=32768 ? raw-65536 : raw)*scale[channel];
                    if (!isfinite(value)) return false;
                    s->wave[mapped][point]=value;
                }
            }
        }
    }
    s->have_wave=pos==bytes;
    return s->have_wave;
}

int hmi_decode(hmi_state_t *state, const char *line, size_t length) {
    if (!state || !line || length == 0 || length > HMI_LINE_MAX ||
        memchr(line, '\0', length) || line[length] != '\0') return -1;
    const char *end = NULL;
    cJSON *root = cJSON_ParseWithLengthOpts(line, length + 1, &end, true);
    if (!cJSON_IsObject(root)) { cJSON_Delete(root); return -1; }
    const cJSON *type = cJSON_GetObjectItemCaseSensitive(root, "type");
    int result = -1;
    if (!cJSON_IsString(type)) goto done;
    if (strcmp(type->valuestring, "pq_info") == 0) {
        uint32_t protocol, boot = 0;
        if (!integer(root, "protocol", &protocol) || protocol != 1) goto done;
        const cJSON *cal = cJSON_GetObjectItemCaseSensitive(root, "calibrated");
        if (!(cJSON_IsBool(cal) || (cJSON_IsNumber(cal) &&
             (cal->valuedouble == 0 || cal->valuedouble == 1)))) goto done;
        if (cJSON_HasObjectItem(root, "boot") && (!integer(root, "boot", &boot) || boot == 0)) goto done;
        if (boot) {
            // Outra partida do S3: a sequencia recomeca sem contar janelas perdidas.
            if (state->have_boot && boot != state->boot) {
                state->restarted++;
                state->have_seq = false;
                state->energy_incomplete = true;
            }
            state->boot = boot;
            state->have_boot = true;
        }
        state->calibrated = cJSON_IsTrue(cal) || (cJSON_IsNumber(cal) && cal->valuedouble == 1);
        state->have_info = true;
        result = 2;
    } else if (strcmp(type->valuestring, "pq_window") == 0) {
        // The large wave/history state must never be copied onto a task's stack.
        hmi_state_t *next = malloc(sizeof *next);
        if (!next) goto done;
        *next=*state;
        bool ok=array(root,"v",next->voltage,3,true) && array(root,"i",next->current,4,false) &&
            array(root,"p",next->power,3,false) && number(root,"hz",&next->hz) &&
            integer(root,"seq",&next->seq) && integer(root,"flags",&next->flags);
        for (unsigned i=0;i<3;++i) if (next->voltage[i]<0) ok=false;
        for (unsigned i=0;i<4;++i) if (next->current[i]<0) ok=false;
        if (next->hz<0) ok=false;
        const char *keys[]={"q1","s","thd_v","thd_i","vll"};
        float *outputs[]={next->q,next->apparent,next->thd_v,next->thd_i,next->vll};
        for (unsigned i=0;i<5;++i)
            if (cJSON_HasObjectItem(root,keys[i]) && !array(root,keys[i],outputs[i],3,false)) ok=false;
        if (cJSON_HasObjectItem(root,"fund")) {
            float f[8][2];
            if (!matrix(root,"fund",&f[0][0],8,2)) ok=false;
            else {
                for (unsigned i=0;i<7;++i) memcpy(next->fundamental[i],f[i<3 ? i : i+1],sizeof f[0]);
                next->have_fundamental=true;
            }
        }
        float duration=0;
        if (cJSON_HasObjectItem(root,"dur") && (!number(root,"dur",&duration) || duration<=0 || duration>2)) ok=false;
        if (!ok) {free(next); goto done;}
        bool contiguous=true;
        if (state->have_seq) {
            const uint32_t delta = next->seq - state->seq;
            if (delta == 0) { free(next); result = 0; goto done; }
            contiguous=delta==1;
            if (delta < UINT32_C(0x80000000)) next->missing += delta - 1;
            else {
                next->restarted++;
                next->calibrated = false;
            }
        }
        if (!contiguous || duration==0 || next->flags) next->energy_incomplete=true;
        if (duration>0 && !next->flags) {
            // Each valid window carries its own duration; never interpolate a gap.
            for (unsigned i=0;i<3;++i) {
                double wh=(double)next->power[i]*duration/3600.0;
                if (wh>=0) next->import_wh+=wh; else next->export_wh-=wh;
            }
        }
        next->valid = next->have_seq = true;
        next->windows++;
        *state = *next;
        free(next);
        result = 1;
    } else if (strcmp(type->valuestring,"pq_agg")==0 || strcmp(type->valuestring,"pq_wave")==0) {
        hmi_state_t *next=malloc(sizeof *next);
        if (!next) goto done;
        *next=*state;
        bool ok;
        if (strcmp(type->valuestring,"pq_wave")==0) ok=wave(root,next);
        else {
            ok=matrix(root,"h_v",&next->harmonics_v[0][0],3,50) &&
               matrix(root,"h_i",&next->harmonics_i[0][0],3,50) &&
               text(root,"level",next->aggregate_level,sizeof next->aggregate_level);
            for (unsigned i=0;i<3;++i) for (unsigned j=0;j<50;++j)
                if (next->harmonics_v[i][j]<0 || next->harmonics_i[i][j]<0) ok=false;
            next->have_harmonics=ok;
        }
        if (ok) {*state=*next; result=2;}
        free(next);
    } else if (strcmp(type->valuestring,"pq_event")==0) {
        hmi_event_t event={0};
        if (!text(root,"kind",event.kind,sizeof event.kind) ||
            (strcmp(event.kind,"dip") && strcmp(event.kind,"swell") && strcmp(event.kind,"interruption")) ||
            !integer(root,"channel",&event.channel) || event.channel>2 ||
            !number(root,"duration_ms",&event.duration_ms) || event.duration_ms<0 ||
            !number(root,"extreme_pct",&event.extreme_pct) || event.extreme_pct<0) goto done;
        state->events[state->event_count%HMI_EVENTS]=event;
        state->event_count++;
        result=2;
    } else if (strcmp(type->valuestring,"pq_ack")==0) {
        char command[24],error[96]="";
        uint32_t ok;
        if (!text(root,"cmd",command,sizeof command) || !integer(root,"ok",&ok) || ok>1 ||
            (cJSON_HasObjectItem(root,"error") && !text(root,"error",error,sizeof error))) goto done;
        memcpy(state->ack_command,command,sizeof command);
        memcpy(state->ack_error,error,sizeof error);
        state->ack_ok=ok!=0;
        state->ack_count++;
        result=2;
    } else if (strcmp(type->valuestring,"pq_power")==0) {
        char event[12],why[64]="";
        uint32_t in_s=0,on=2;
        if (!text(root,"event",event,sizeof event) ||
            (strcmp(event,"button") && strcmp(event,"off") && strcmp(event,"cancel") &&
             strcmp(event,"refused") && strcmp(event,"hmi")) ||
            (cJSON_HasObjectItem(root,"why") && !text(root,"why",why,sizeof why)) ||
            (cJSON_HasObjectItem(root,"in_s") && (!integer(root,"in_s",&in_s) || in_s>3600)) ||
            (cJSON_HasObjectItem(root,"on") && (!integer(root,"on",&on) || on>1)) ||
            (!strcmp(event,"off") && !cJSON_HasObjectItem(root,"in_s"))) goto done;
        memcpy(state->power_event,event,sizeof event);
        memcpy(state->power_why,why,sizeof why);
        state->power_in_s=in_s;
        state->power_on=on<2 ? (int8_t)on : -1;
        if (!strcmp(event,"off")) state->power_off=true;
        else if (!strcmp(event,"cancel")) state->power_off=false;
        state->power_count++;
        result=2;
    } else result = 0;
done:
    cJSON_Delete(root);
    return result;
}

uint32_t hmi_crc32(const void *data, size_t length) {
    const uint8_t *p = data;
    uint32_t crc = 0xFFFFFFFFu;
    for (size_t i = 0; i < length; ++i) {
        crc ^= p[i];
        for (int b = 0; b < 8; ++b) crc = (crc >> 1) ^ (0xEDB88320u & (0u - (crc & 1u)));
    }
    return ~crc;
}

int hmi_link_check(const char *line, size_t *length) {
    const size_t n = *length;
    if (n < HMI_CRC_SUFFIX || line[n - HMI_CRC_SUFFIX] != '\t') return 0;
    uint32_t want = 0;
    for (size_t i = n - 8; i < n; ++i) {
        const char c = line[i];
        const int v = c >= '0' && c <= '9' ? c - '0' : c >= 'A' && c <= 'F' ? c - 'A' + 10 :
                      c >= 'a' && c <= 'f' ? c - 'a' + 10 : -1;
        if (v < 0) return -1;
        want = (want << 4) | (uint32_t)v;
    }
    if (hmi_crc32(line, n - HMI_CRC_SUFFIX) != want) return -1;
    *length = n - HMI_CRC_SUFFIX;
    return 1;
}

size_t hmi_frame_command(const char *json, char *out, size_t capacity) {
    const size_t n = strlen(json);
    if (!n || memchr(json, '\t', n) || memchr(json, '\n', n) || n + HMI_CRC_SUFFIX + 2 > capacity) return 0;
    const int w = snprintf(out, capacity, "%s\t%08lX\n", json, (unsigned long)hmi_crc32(json, n));
    return w > 0 && (size_t)w < capacity ? (size_t)w : 0;
}

unsigned hmi_feed(hmi_stream_t *stream, hmi_state_t *state, const char *data, size_t length) {
    unsigned applied = 0;
    for (size_t i = 0; i < length; ++i) {
        const char ch = data[i];
        if (ch == '\n') {
            if (!stream->discard && stream->used) {
                if (stream->line[stream->used-1] == '\r') stream->used--;
                size_t used = stream->used;
                const int link = hmi_link_check(stream->line, &used);
                if (link < 0) state->crc_errors++;
                else if (link == 0 && stream->require_crc) state->crc_missing++;
                else {
                    stream->line[used] = '\0';
                    const int r = hmi_decode(state, stream->line, used);
                    if (r < 0) state->invalid++;
                    if (r == 1) applied++;
                    if (r >= 0 && stream->on_message) stream->on_message(stream->line,used,stream->context);
                }
            }
            stream->used = 0;
            stream->discard = false;
        } else if (!stream->discard) {
            if (stream->used == HMI_LINE_MAX) {
                stream->discard = true;
                state->oversized++;
            } else stream->line[stream->used++] = ch;
        }
    }
    return applied;
}
