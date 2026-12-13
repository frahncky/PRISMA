#include "ui.h"
#include "lvgl.h"
#include "sdkconfig.h"
#include <math.h>
#include <stdio.h>
#include <string.h>

static lv_obj_t *status, *values, *summary, *energy, *events, *diagnostics, *phasors, *tabs;
static lv_obj_t *wave_status;
static lv_obj_t *wave_chart[2], *harm_chart[2], *harm_status;
static lv_chart_series_t *wave_series[7], *harm_series[6];
static hmi_command_fn send_command;
static uint32_t shown_wave_seq;
static bool shown_wave;
static const uint32_t colors[]={0x43b5ff,0xffc857,0xff6b7b,0x92db90};

static lv_obj_t *label(lv_obj_t *parent,const char *text) {
    lv_obj_t *obj=lv_label_create(parent);
    lv_obj_set_width(obj,LV_PCT(100));
    lv_label_set_text(obj,text);
    return obj;
}
static lv_obj_t *tab(lv_obj_t *tabs,const char *name) {
    lv_obj_t *page=lv_tabview_add_tab(tabs,name);
    lv_obj_set_flex_flow(page,LV_FLEX_FLOW_COLUMN);
    lv_obj_set_style_pad_all(page,8,0);
    lv_obj_set_style_pad_row(page,6,0);
    return page;
}
static void command_event(lv_event_t *event) {
    const char *cmd=lv_event_get_user_data(event);
    if (send_command) send_command(cmd);
}
static void button(lv_obj_t *page,const char *name,const char *cmd) {
    lv_obj_t *b=lv_button_create(page);
    lv_obj_set_size(b,LV_PCT(95),44);
    lv_label_set_text(lv_label_create(b),name);
    lv_obj_add_event_cb(b,command_event,LV_EVENT_CLICKED,(void *)cmd);
}
static lv_obj_t *chart(lv_obj_t *page,unsigned points,lv_chart_type_t type) {
    lv_obj_t *c=lv_chart_create(page);
    lv_obj_set_size(c,LV_PCT(95),0);
    lv_obj_set_style_min_height(c,70,0);
    lv_obj_set_flex_grow(c,1);
    lv_chart_set_type(c,type);
    lv_chart_set_point_count(c,points);
    lv_chart_set_range(c,LV_CHART_AXIS_PRIMARY_Y,-100,100);
    return c;
}
void hmi_ui_create(hmi_command_fn command) {
    send_command=command;
    lv_obj_t *root=lv_screen_active();
    lv_obj_set_style_bg_color(root,lv_color_hex(0x101923),0);
    lv_obj_set_style_text_color(root,lv_color_hex(0xffffff),0);
    lv_obj_set_flex_flow(root,LV_FLEX_FLOW_COLUMN);
    lv_obj_set_style_pad_all(root,8,0);
    lv_obj_set_style_pad_row(root,4,0);
    label(root,"PRISMA ANALYZER | 3V + 4I");
    status=label(root,"SEM DADOS");
    tabs=lv_tabview_create(root);
    lv_obj_set_width(tabs,LV_PCT(100));
    lv_obj_set_flex_grow(tabs,1);
    lv_tabview_set_tab_bar_size(tabs,44);
    lv_obj_t *page=tab(tabs,"Medidas");
    values=lv_table_create(page);
    lv_obj_set_width(values,LV_PCT(100));
    lv_obj_set_style_pad_top(values,2,LV_PART_ITEMS);
    lv_obj_set_style_pad_bottom(values,2,LV_PART_ITEMS);
#if LV_FONT_MONTSERRAT_20
    lv_obj_set_style_text_font(values,&lv_font_montserrat_20,LV_PART_ITEMS);
#endif
    const int column_width=(lv_display_get_horizontal_resolution(NULL)-48)/4;
    const char *headers[]={"Grandeza","Fase A","Fase B","Fase C"};
    const char *metrics[]={"U [V]","I [A]","P [W]","Q1 [var]","S [VA]","THD U [%]","THD I [%]"};
    for (unsigned c=0;c<4;++c) {
        lv_table_set_column_width(values,c,column_width);
        lv_table_set_cell_value(values,0,c,headers[c]);
    }
    for (unsigned r=0;r<7;++r) {
        lv_table_set_cell_value(values,r+1,0,metrics[r]);
        for (unsigned c=1;c<4;++c) lv_table_set_cell_value(values,r+1,c,"--");
    }
    summary=label(page,"Aguardando janelas do S3");
    energy=label(page,"Energia da sessao recebida: --");
    page=tab(tabs,"Ondas");
    wave_status=label(page,"Ondas: A azul | B amarela | C vermelha | IN verde");
    for (unsigned k=0;k<2;++k) {
        wave_chart[k]=chart(page,HMI_WAVE_POINTS,LV_CHART_TYPE_LINE);
        for (unsigned j=0;j<(k ? 4u : 3u);++j)
            wave_series[k ? j+3 : j]=lv_chart_add_series(wave_chart[k],lv_color_hex(colors[j]),LV_CHART_AXIS_PRIMARY_Y);
    }
    button(page,"Solicitar ondas (a cada 10 janelas)","{\"cmd\":\"wave\",\"every\":10}");
    page=tab(tabs,"Harmonicas");
    harm_status=label(page,"Aguardando agregado; ordens 2..50 em % da fundamental");
    for (unsigned k=0;k<2;++k) {
        label(page,k ? "Correntes A/B/C" : "Tensoes A/B/C");
        harm_chart[k]=chart(page,49,LV_CHART_TYPE_BAR);
        for (unsigned j=0;j<3;++j)
            harm_series[k*3+j]=lv_chart_add_series(harm_chart[k],lv_color_hex(colors[j]),LV_CHART_AXIS_PRIMARY_Y);
    }
    page=tab(tabs,"Fasores");
    phasors=label(page,"Aguardando fundamentais; angulos relativos a VA");
    page=tab(tabs,"Eventos");
    events=label(page,"Nenhum evento recebido nesta sessao");
    page=tab(tabs,"Sistema");
    diagnostics=label(page,"Inicializando");
    button(page,"Atualizar identificacao","{\"cmd\":\"info\"}");
    button(page,"Consultar configuracao","{\"cmd\":\"config\"}");
    button(page,"Consultar sensores","{\"cmd\":\"sensors\"}");
    button(page,"Pausar formas de onda","{\"cmd\":\"wave\",\"every\":0}");
    // Modo de transporte: o S3 recusa com a fonte USB ligada; o botao fisico cancela em 10 s.
    button(page,"Desligar aparelho","{\"cmd\":\"power\",\"off\":1}");
    label(page,"Calibracao deve ser feita com referencia rastreavel pela ferramenta de bancada.");
}

void hmi_ui_update(const hmi_state_t *s,bool stale,const char *storage,const char *notice) {
    char buf[4096];
#if CONFIG_PRISMA_HMI_DEMO
    lv_label_set_text(status,"DEMONSTRACAO | DADOS SINTETICOS");
#else
    if (notice && notice[0]) lv_label_set_text(status,notice);
    else lv_label_set_text(status,stale ? "SEM DADOS ATUAIS | valores retidos" :
        s->flags ? "JANELA COM MARCAS | consultar diagnostico" :
        s->calibrated ? "DADOS RECEBIDOS | calibracao informada pelo S3" : "CALIBRACAO NAO CONFIRMADA");
#endif
    const float *rows[]={s->voltage,s->current,s->power,s->q,s->apparent,s->thd_v,s->thd_i};
    for (unsigned r=0;r<7;++r) for (unsigned c=0;c<3;++c) {
        if (s->valid) snprintf(buf,sizeof buf,r==1 ? "%.3f" : "%.2f",rows[r][c]);
        else snprintf(buf,sizeof buf,"--");
        lv_table_set_cell_value(values,r+1,c+1,buf);
    }
    snprintf(buf,sizeof buf,"IN: %.3f A | Frequencia: %.3f Hz\nUAB / UBC / UCA: %.2f / %.2f / %.2f V",
        s->current[3],s->hz,s->vll[0],s->vll[1],s->vll[2]);
    lv_label_set_text(summary,s->valid ? buf : "Aguardando janelas do S3");
    snprintf(buf,sizeof buf,"Energia das janelas recebidas nesta sessao: importada %.4f Wh | exportada %.4f Wh%s",
        s->import_wh,s->export_wh,s->energy_incomplete ? " | REGISTRO INCOMPLETO" : "");
    lv_label_set_text(energy,buf);
    float peaks[2]={1,1};
    if (s->have_wave && lv_tabview_get_tab_active(tabs)==1 &&
        (!shown_wave || shown_wave_seq!=s->wave_seq)) {
      for (unsigned k=0;k<2;++k) {
        float peak=1;
        for (unsigned c=0;c<(k ? 4u : 3u);++c) for (unsigned i=0;i<s->wave_n;++i)
            peak=fmaxf(peak,fabsf(s->wave[k ? c+3 : c][i]));
        peaks[k]=peak;
        // Fixed 1000 counts represent the peak displayed in physical units.
        lv_chart_set_range(wave_chart[k],LV_CHART_AXIS_PRIMARY_Y,-1100,1100);
        lv_chart_set_point_count(wave_chart[k],s->wave_n);
        for (unsigned c=0;c<(k ? 4u : 3u);++c) for (unsigned i=0;i<s->wave_n;++i)
            lv_chart_set_value_by_id(wave_chart[k],wave_series[k ? c+3 : c],i,
                (int32_t)(1000*s->wave[k ? c+3 : c][i]/peak));
      }
      snprintf(buf,sizeof buf,"A azul | B amarela | C vermelha | IN verde\n1000 = %.3f V (superior) / %.3f A (inferior) | fs %.0f Hz",
          peaks[0],peaks[1],s->wave_fs);
      lv_label_set_text(wave_status,buf);
      shown_wave_seq=s->wave_seq;
      shown_wave=true;
    }
    if (s->have_harmonics && lv_tabview_get_tab_active(tabs)==2) {
        snprintf(buf,sizeof buf,"Agregado: %s | ordens 2..50 | %% da fundamental; escala em 0,1 %%",s->aggregate_level);
        lv_label_set_text(harm_status,buf);
        for (unsigned k=0;k<2;++k) {
            int32_t maximum=100;
            for (unsigned c=0;c<3;++c) for (unsigned h=1;h<50;++h) {
                const float *row=k ? s->harmonics_i[c] : s->harmonics_v[c];
                const float ratio=row[0]>1e-9f ? 1000*row[h]/row[0] : -1;
                int32_t val=ratio<0 ? LV_CHART_POINT_NONE : (int32_t)fminf(ratio,1000000);
                if (val!=LV_CHART_POINT_NONE && val>maximum) maximum=val;
                lv_chart_set_value_by_id(harm_chart[k],harm_series[k*3+c],h-1,val);
            }
            lv_chart_set_range(harm_chart[k],LV_CHART_AXIS_PRIMARY_Y,0,maximum+maximum/10);
        }
    }
    if (s->have_fundamental) {
        const float ref=atan2f(s->fundamental[0][1],s->fundamental[0][0]);
        size_t n=0;
        for (unsigned c=0;c<7;++c) {
            const float re=s->fundamental[c][0],im=s->fundamental[c][1];
            float degrees=(atan2f(im,re)-ref)*180/3.14159265358979323846;
            degrees=remainderf(degrees,360);
            n+=(size_t)snprintf(buf+n,sizeof buf-n,"%s: %.3f %s | %.2f graus relativos a VA\n",
                (const char *[]) {"VA","VB","VC","IA","IB","IC","IN"}[c],hypotf(re,im),c<3 ? "V" : "A",degrees);
        }
        lv_label_set_text(phasors,buf);
    }
    if (s->event_count) {
        size_t used=0;
        const unsigned count=s->event_count<HMI_EVENTS ? s->event_count : HMI_EVENTS;
        for (unsigned i=0;i<count;++i) {
            const hmi_event_t *e=&s->events[(s->event_count-1-i)%HMI_EVENTS];
            used+=(size_t)snprintf(buf+used,sizeof buf-used,"%s | fase %c | %.1f ms | %.2f %% de Udin\n",
                e->kind,'A'+e->channel,e->duration_ms,e->extreme_pct);
        }
        lv_label_set_text(events,buf);
    }
    snprintf(buf,sizeof buf,
        "%s\nJanelas: %llu | perdidas: %llu | reinicios/recuos: %llu\n"
        "Invalidas: %llu | longas: %llu | CRC errado/ausente: %llu/%llu | S3 boot %lu\n"
        "flags: 0x%08lx%s | Ultimo ACK: %s | %s %s",
        storage,(unsigned long long)s->windows,(unsigned long long)s->missing,(unsigned long long)s->restarted,
        (unsigned long long)s->invalid,(unsigned long long)s->oversized,(unsigned long long)s->crc_errors,
        (unsigned long long)s->crc_missing,(unsigned long)s->boot,(unsigned long)s->flags,
        stale ? " | SEM DADOS ATUAIS" : "",s->ack_command,s->ack_count ? (s->ack_ok ? "OK" : "ERRO") : "--",s->ack_error);
    lv_label_set_text(diagnostics,buf);
}
