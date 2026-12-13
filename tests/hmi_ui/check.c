#include <assert.h>
#include <stdio.h>
#include "lvgl.h"
#include "ui.h"

static uint16_t pixels[800*480];
static void flush(lv_display_t *display,const lv_area_t *area,uint8_t *data) {
    (void)area; (void)data;
    lv_display_flush_ready(display);
}
static void inside(lv_obj_t *object,lv_obj_t *page) {
    lv_area_t child,parent;
    lv_obj_get_coords(object,&child);
    lv_obj_get_coords(page,&parent);
    if (child.x1<parent.x1 || child.x2>parent.x2 || child.y1<parent.y1 || child.y2>parent.y2) {
        fprintf(stderr,"Outside page: child %ld,%ld..%ld,%ld page %ld,%ld..%ld,%ld\n",
            (long)child.x1,(long)child.y1,(long)child.x2,(long)child.y2,
            (long)parent.x1,(long)parent.y1,(long)parent.x2,(long)parent.y2);
        assert(0);
    }
}
int main(void) {
    lv_init();
    lv_display_t *display=lv_display_create(800,480);
    lv_display_set_buffers(display,pixels,NULL,sizeof pixels,LV_DISPLAY_RENDER_MODE_FULL);
    lv_display_set_flush_cb(display,flush);
    hmi_ui_create(NULL);
    hmi_state_t state={.valid=true,.hz=60,.have_wave=true,.wave_n=240,
        .wave_seq=1,.wave_fs=16000,.have_harmonics=true};
    for (unsigned c=0;c<3;++c) {state.voltage[c]=127;state.current[c]=5;}
    lv_obj_t *tabs=lv_obj_get_child(lv_screen_active(),2);
    lv_obj_t *content=lv_tabview_get_content(tabs);
    for (unsigned t=0;t<3;++t) {
        lv_tabview_set_active(tabs,t,LV_ANIM_OFF);
        hmi_ui_update(&state,false,"SD: teste no computador",t==2 ? "DESLIGANDO EM 10 s | toque no botao para cancelar" : "");
        lv_obj_update_layout(lv_screen_active());
        lv_obj_t *page=lv_obj_get_child(content,t);
        for (uint32_t i=0;i<lv_obj_get_child_count(page);++i)
            inside(lv_obj_get_child(page,i),page);
    }
    puts("HMI layout: measurements, waveforms and harmonics fit 800x480: OK");
    lv_display_delete(display);
    lv_deinit();
    return 0;
}
