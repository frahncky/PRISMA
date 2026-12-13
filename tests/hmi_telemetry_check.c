#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <math.h>
#include "telemetry.h"

static void send_window(hmi_stream_t *stream, hmi_state_t *state, unsigned seq, const char *v) {
    char line[512];
    int n = snprintf(line, sizeof line,
        "{\"type\":\"pq_window\",\"seq\":%u,\"flags\":0,\"hz\":60,"
        "\"v\":%s,\"i\":[1,2,3,4],\"p\":[-10,20,30]}\r\n", seq, v);
    assert(n > 5 && n < (int)sizeof line);
    assert(hmi_feed(stream,state,line,5)==0);
    hmi_feed(stream,state,line+5,(size_t)n-5);
}

int main(void) {
    hmi_state_t state = {0};
    hmi_stream_t stream = {0};
    send_window(&stream,&state,0,"[127,128,129,0.7]");
    assert(state.windows==1 && state.voltage[2]==129 && state.current[3]==4);
    assert(state.power[0]==-10 && !state.calibrated);
    send_window(&stream,&state,2,"[220,221,222]");
    assert(state.windows==2 && state.missing==1 && state.voltage[0]==220);
    send_window(&stream,&state,2,"[900,900,900]");
    assert(state.windows==2 && state.voltage[0]==220); // duplicata nao atualiza valores
    send_window(&stream,&state,3,"[1,null,3]");
    assert(state.invalid==1 && state.windows==2 && state.voltage[0]==220);
    send_window(&stream,&state,3,"[1,2]");
    assert(state.invalid==2 && state.windows==2);
    const char info[]="{\"type\":\"pq_info\",\"protocol\":1,\"calibrated\":1}\n";
    hmi_feed(&stream,&state,info,sizeof info-1);
    assert(state.calibrated);
    const char bad[]="{\"type\":\"pq_info\",\"protocol\":2,\"calibrated\":0}\n";
    hmi_feed(&stream,&state,bad,sizeof bad-1);
    assert(state.calibrated && state.invalid==3);
    char longline[HMI_LINE_MAX+2];
    memset(longline,'X',sizeof longline);
    hmi_feed(&stream,&state,longline,sizeof longline);
    hmi_feed(&stream,&state,"\n",1);
    assert(state.oversized==1);
    send_window(&stream,&state,3,"[127,127,127]");
    assert(state.windows==3 && state.missing==1);
    const char nul[]={ '{','}',0,'x','\n' };
    hmi_feed(&stream,&state,nul,sizeof nul);
    assert(state.invalid==4);
    const char trailing[]="{} lixo\n";
    hmi_feed(&stream,&state,trailing,sizeof trailing-1);
    assert(state.invalid==5);
    state.seq=UINT32_MAX; state.have_seq=true;
    send_window(&stream,&state,0,"[127,127,127]");
    assert(state.missing==1 && state.restarted==0); // wrap correto
    send_window(&stream,&state,100,"[127,127,127]");
    send_window(&stream,&state,1,"[127,127,127]");
    assert(state.restarted==1 && !state.calibrated);
    // Eight channels on the wire: omit VPE (index 3), preserve IN (index 7).
    const char wave[]="{\"type\":\"pq_wave\",\"n\":2,\"seq\":10,\"fs\":16000,"
        "\"scale\":[0.01,0.01,0.01,0.01,0.01,0.01,0.01,0.01],"
        "\"data\":\"ZAA4/ywB5wOQAQz+WAJE/WUAN/8tAeYDkQEL/lkCQ/0=\"}\n";
    for (size_t i=0;i<sizeof wave-1;++i) hmi_feed(&stream,&state,wave+i,1);
    assert(state.have_wave && state.wave_n==2 && state.wave_seq==10);
    assert(fabsf(state.wave[0][0]-1)<1e-5f && fabsf(state.wave[1][0]+2)<1e-5f);
    assert(fabsf(state.wave[3][0]-4)<1e-5f && fabsf(state.wave[6][0]+7)<1e-5f);
    assert(fabsf(state.wave[6][1]+7.01f)<1e-5f);
    hmi_state_t saved=state;
    const char badwave[]="{\"type\":\"pq_wave\",\"n\":2,\"seq\":11,\"fs\":16000,"
        "\"scale\":[1,1,1,1,1,1,1,1],\"data\":\"????\"}";
    assert(hmi_decode(&state,badwave,sizeof badwave-1)==-1);
    assert(memcmp(&saved,&state,sizeof state)==0); // malformed wave is atomic
    const char event[]="{\"type\":\"pq_event\",\"kind\":\"dip\",\"channel\":2,"
        "\"duration_ms\":20,\"extreme_pct\":60}\n";
    for (unsigned i=0;i<HMI_EVENTS+3;++i) hmi_feed(&stream,&state,event,sizeof event-1);
    assert(state.event_count==HMI_EVENTS+3 && state.events[2].channel==2);
    const char ack[]="{\"type\":\"pq_ack\",\"cmd\":\"wave\",\"ok\":0,\"error\":\"busy\"}\n";
    hmi_feed(&stream,&state,ack,sizeof ack-1);
    assert(state.ack_count==1 && !state.ack_ok && strcmp(state.ack_error,"busy")==0);
    // Enlace com CRC-32: vetor padrao, comando enquadrado e volta.
    assert(hmi_crc32("123456789",9)==0xCBF43926u);
    char framed[160];
    size_t fl=hmi_frame_command("{\"cmd\":\"info\"}",framed,sizeof framed);
    assert(fl==14+HMI_CRC_SUFFIX+1 && framed[14]=='\t' && framed[fl-1]=='\n');
    size_t check_len=fl-1;
    assert(hmi_link_check(framed,&check_len)==1 && check_len==14);
    assert(hmi_frame_command("{\"a\":\"\t\"}",framed,sizeof framed)==0);  // TAB no JSON: recusa
    assert(hmi_frame_command("{\"cmd\":\"info\"}",framed,24)==0);         // nao cabe
    hmi_state_t link={0};
    hmi_stream_t strict={0};
    strict.require_crc=true;
    const char *body="{\"type\":\"pq_info\",\"protocol\":1,\"calibrated\":1,\"boot\":5}";
    char line[256];
    int ln=snprintf(line,sizeof line,"%s\t%08lX\r\n",body,(unsigned long)hmi_crc32(body,strlen(body)));
    for (int i=0;i<ln;++i) hmi_feed(&strict,&link,line+i,1);
    assert(link.have_info && link.have_boot && link.boot==5 && link.calibrated && link.crc_errors==0);
    line[3]^=1;  // um bit trocado no JSON
    hmi_feed(&strict,&link,line,(size_t)ln);
    assert(link.crc_errors==1 && link.invalid==0);
    const char rom[]="ESP-ROM:esp32s3-20210327\r\n{\"type\":\"pq_info\",\"protocol\":1,\"calibrated\":0}\n";
    hmi_feed(&strict,&link,rom,sizeof rom-1);
    assert(link.crc_missing==2 && link.calibrated);  // sem CRC: descartadas, nada muda
    // Janelas 0..2 com CRC; o S3 reinicia (boot 6) e recomeca do 0: sem perdidas.
    for (unsigned seq=0;seq<3;++seq) {
        char w[256];
        int wn=snprintf(w,sizeof w,"{\"type\":\"pq_window\",\"seq\":%u,\"flags\":0,\"hz\":60,"
            "\"v\":[127,127,127],\"i\":[1,1,1,0],\"p\":[1,1,1]}",seq);
        wn+=snprintf(w+wn,sizeof w-wn,"\t%08lX\n",(unsigned long)hmi_crc32(w,(size_t)wn));
        hmi_feed(&strict,&link,w,(size_t)wn);
    }
    assert(link.windows==3 && link.missing==0 && link.restarted==0);
    body="{\"type\":\"pq_info\",\"protocol\":1,\"calibrated\":0,\"boot\":6}";
    ln=snprintf(line,sizeof line,"%s\t%08lx\n",body,(unsigned long)hmi_crc32(body,strlen(body)));  // hex minusculo
    hmi_feed(&strict,&link,line,(size_t)ln);
    assert(link.boot==6 && link.restarted==1 && !link.have_seq && !link.calibrated);
    {
        char w[256];
        int wn=snprintf(w,sizeof w,"{\"type\":\"pq_window\",\"seq\":0,\"flags\":0,\"hz\":60,"
            "\"v\":[127,127,127],\"i\":[1,1,1,0],\"p\":[1,1,1]}");
        wn+=snprintf(w+wn,sizeof w-wn,"\t%08lX\n",(unsigned long)hmi_crc32(w,(size_t)wn));
        hmi_feed(&strict,&link,w,(size_t)wn);
    }
    assert(link.windows==4 && link.missing==0 && link.restarted==1);  // reinicio contado uma vez
    const char badboot[]="{\"type\":\"pq_info\",\"protocol\":1,\"calibrated\":1,\"boot\":0}";
    assert(hmi_decode(&link,badboot,sizeof badboot-1)==-1);
    // Liga/desliga (pq_power): desligamento pendente ate o cancel; eventos invalidos recusados.
    const char off[]="{\"type\":\"pq_power\",\"event\":\"off\",\"in_s\":10}";
    assert(hmi_decode(&link,off,sizeof off-1)==2 && link.power_off && link.power_in_s==10 && link.power_count==1);
    const char refused[]="{\"type\":\"pq_power\",\"event\":\"refused\",\"why\":\"fonte USB ligada\"}";
    assert(hmi_decode(&link,refused,sizeof refused-1)==2 && link.power_off && link.power_count==2 &&
           !strcmp(link.power_event,"refused") && !strcmp(link.power_why,"fonte USB ligada"));
    const char cancel[]="{\"type\":\"pq_power\",\"event\":\"cancel\",\"why\":\"botao\"}";
    assert(hmi_decode(&link,cancel,sizeof cancel-1)==2 && !link.power_off && link.power_count==3);
    const char press[]="{\"type\":\"pq_power\",\"event\":\"button\"}";
    assert(hmi_decode(&link,press,sizeof press-1)==2 && link.power_count==4 && !link.power_why[0] && link.power_on==-1);
    const char screen[]="{\"type\":\"pq_power\",\"event\":\"hmi\",\"on\":1}";
    assert(hmi_decode(&link,screen,sizeof screen-1)==2 && link.power_on==1);
    const char *bad_power[]={"{\"type\":\"pq_power\",\"event\":\"reboot\"}",
        "{\"type\":\"pq_power\",\"event\":\"off\"}","{\"type\":\"pq_power\",\"event\":\"hmi\",\"on\":2}",
        "{\"type\":\"pq_power\",\"event\":\"off\",\"in_s\":-1}"};
    for (unsigned k=0;k<sizeof bad_power/sizeof bad_power[0];++k)
        assert(hmi_decode(&link,bad_power[k],strlen(bad_power[k]))==-1);
    assert(link.power_count==5 && !link.power_off);
    puts("HMI telemetry: framing, channels, sequence, wave mapping/atomicity, event ring, ACK, CRC link, boot, power: OK");
    return 0;
}
