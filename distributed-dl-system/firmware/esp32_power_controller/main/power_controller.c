/* ESP-IDF 5.5.x example. No network event directly activates the relay.
 * Physical reset safety also requires external inactive bias / verified driver. */
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/time.h>
#include <time.h>
#include <math.h>
#include <stdatomic.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/queue.h"
#include "driver/gpio.h"
#include "esp_event.h"
#include "esp_netif.h"
#include "esp_random.h"
#include "esp_sntp.h"
#include "esp_timer.h"
#include "esp_wifi.h"
#include "mqtt_client.h"
#include "nvs.h"
#include "nvs_flash.h"
#include "cJSON.h"
#include "config.h"
#include "power_protocol.h"

extern const char ca_start[] asm("_binary_broker_ca_pem_start");
static esp_mqtt_client_handle_t mqtt;
static QueueHandle_t commands;
static esp_timer_handle_t release_timer;
static nvs_handle_t dedupe;
static char boot_id[33], session_id[33], last_request[37], active_request[37];
static char cmd_topic[128], ack_topic[128], heartbeat_topic[128], availability_topic[128];
static bool connected, busy;
static atomic_bool link_up;
static int64_t last_pulse_us;
static int64_t last_sync_us;
static portMUX_TYPE sync_lock=portMUX_INITIALIZER_UNLOCKED;
typedef struct { int kind; bool retained; char payload[1024]; } power_event_t;
enum { CONNECTED = 1, DISCONNECTED, COMMAND, RELEASED };

static void inactive(void) { gpio_set_level(POWER_RELAY_GPIO, !POWER_RELAY_ACTIVE_LEVEL); }
static double wall_time(void) { struct timeval v; gettimeofday(&v,NULL); return v.tv_sec + v.tv_usec/1000000.0; }
static bool clock_trusted(void) {
    portENTER_CRITICAL(&sync_lock);int64_t synced_at=last_sync_us;portEXIT_CRITICAL(&sync_lock);
    return synced_at > 0 && esp_timer_get_time() - synced_at < 7200LL*1000000 && wall_time() > 1704067200;
}
static void synced(struct timeval *value) {
    (void)value;int64_t now=esp_timer_get_time();
    portENTER_CRITICAL(&sync_lock);last_sync_us=now;portEXIT_CRITICAL(&sync_lock);
}
static void random_id(char *out) { for(int i=0;i<4;i++) snprintf(out+i*8,9,"%08lx",(unsigned long)esp_random()); }
static void iso_now(char *out, size_t length) {
    struct timeval now; gettimeofday(&now,NULL); struct tm tm; gmtime_r(&now.tv_sec,&tm);
    char seconds[24];strftime(seconds,sizeof(seconds),"%Y-%m-%dT%H:%M:%S",&tm);
    snprintf(out,length,"%s.%06ldZ",seconds,(long)now.tv_usec);
}
static const char *text(cJSON *root, const char *key) {
    cJSON *v=cJSON_GetObjectItemCaseSensitive(root,key); return cJSON_IsString(v)?v->valuestring:NULL;
}
static double timestamp(const char *value) {
    if(!value || strlen(value)<20 || strlen(value)>32) return 0;
    int y,m,d,h,min,sec,used=0;
    if(sscanf(value,"%4d-%2d-%2dT%2d:%2d:%2d%n",&y,&m,&d,&h,&min,&sec,&used)!=6) return 0;
    const char *tail=value+used; double fraction=0,scale=0.1;
    if(*tail=='.') { tail++; if(!isdigit((unsigned char)*tail)) return 0;
        while(isdigit((unsigned char)*tail)) { fraction+=(*tail-'0')*scale; scale/=10; tail++; } }
    if(strcmp(tail,"Z") || y<2024 || y>2100 || m<1 || m>12 || d<1 || d>31 || h>23 || min>59 || sec>59) return 0;
    struct tm tm={.tm_year=y-1900,.tm_mon=m-1,.tm_mday=d,.tm_hour=h,.tm_min=min,.tm_sec=sec,.tm_isdst=0};
    time_t result=mktime(&tm);
    if(tm.tm_year!=y-1900 || tm.tm_mon!=m-1 || tm.tm_mday!=d) return 0;
    return result+fraction;
}
static void publish_status(const char *topic,const char *status,const char *request_id) {
    if(!connected || !atomic_load(&link_up)) return;
    char timestamp_value[32]; iso_now(timestamp_value,sizeof(timestamp_value));
    cJSON *root=cJSON_CreateObject();
    cJSON_AddStringToObject(root,"node_id",POWER_NODE_ID); cJSON_AddStringToObject(root,"device_id",POWER_DEVICE_ID);
    cJSON_AddStringToObject(root,"boot_id",boot_id); cJSON_AddStringToObject(root,"session_id",session_id);
    cJSON_AddStringToObject(root,"timestamp",timestamp_value); cJSON_AddStringToObject(root,"status",status);
    cJSON_AddBoolToObject(root,"clock_synced",clock_trusted());
    if(request_id) cJSON_AddStringToObject(root,"request_id",request_id);
    char *payload=cJSON_PrintUnformatted(root);
    if(payload) { esp_mqtt_client_publish(mqtt,topic,payload,0,0,0); free(payload); }
    cJSON_Delete(root);
}
static void release_relay(void *arg) {
    (void)arg; inactive();  /* Release does not wait for MQTT or the command task. */
    power_event_t event={.kind=RELEASED};
    xQueueSend(commands,&event,0); /* If queue is full, no receipt; never pulse again. */
}
static void mqtt_event(void *arg,esp_event_base_t base,int32_t id,void *data) {
    (void)arg; (void)base;
    esp_mqtt_event_handle_t e=data; power_event_t event={0};
    if(id==MQTT_EVENT_CONNECTED) { atomic_store(&link_up,true);event.kind=CONNECTED; }
    else if(id==MQTT_EVENT_DISCONNECTED) { atomic_store(&link_up,false);inactive(); event.kind=DISCONNECTED; }
    else if(id==MQTT_EVENT_DATA) {
        if(e->topic_len!=(int)strlen(cmd_topic) || memcmp(e->topic,cmd_topic,e->topic_len) ||
           e->current_data_offset!=0 || e->total_data_len!=e->data_len || e->data_len<=0 || e->data_len>=sizeof(event.payload)) return;
        event.kind=COMMAND; event.retained=e->retain;
        memcpy(event.payload,e->data,e->data_len); event.payload[e->data_len]=0;
    } else return;
    xQueueSend(commands,&event,0); /* Dropped commands are safe; never replay. */
}
static void wifi_event(void *arg,esp_event_base_t base,int32_t id,void *data) {
    (void)arg; (void)data;
    if(base==WIFI_EVENT && (id==WIFI_EVENT_STA_START || id==WIFI_EVENT_STA_DISCONNECTED)) esp_wifi_connect();
}
static void execute(char *payload,bool retained) {
    cJSON *root=cJSON_Parse(payload); if(!root || !cJSON_IsObject(root)) { cJSON_Delete(root); return; }
    cJSON *duration=cJSON_GetObjectItemCaseSensitive(root,"duration_ms");
    power_command_t c={.request_id=text(root,"request_id"),.node_id=text(root,"node_id"),.device_id=text(root,"device_id"),
        .boot_id=text(root,"boot_id"),.session_id=text(root,"session_id"),.action=text(root,"action"),
        .issued_at=timestamp(text(root,"issued_at")),.expires_at=timestamp(text(root,"expires_at")),
        .duration_ms=cJSON_IsNumber(duration) && isfinite(duration->valuedouble) && duration->valuedouble>=100 && duration->valuedouble<=500 && floor(duration->valuedouble)==duration->valuedouble?duration->valueint:0};
    int64_t now_us=esp_timer_get_time();
    bool valid=connected && atomic_load(&link_up) && power_command_valid(&c,POWER_NODE_ID,POWER_DEVICE_ID,boot_id,session_id,wall_time(),
        clock_trusted(),retained,busy,c.request_id && !strcmp(c.request_id,last_request),now_us/1000,
        last_pulse_us?(now_us-last_pulse_us)/1000:now_us/1000,POWER_COOLDOWN_MS);
    if(!valid) { if(power_uuid(c.request_id)) publish_status(ack_topic,"rejected",c.request_id); cJSON_Delete(root); return; }
    /* Persist deduplication BEFORE energising. Flash failure means no pulse. */
    if(nvs_set_str(dedupe,"last_request",c.request_id)!=ESP_OK || nvs_commit(dedupe)!=ESP_OK) {
        publish_status(ack_topic,"rejected",c.request_id); cJSON_Delete(root); return;
    }
    strcpy(last_request,c.request_id); strcpy(active_request,c.request_id);
    busy=true;last_pulse_us=now_us;
    publish_status(ack_topic,"accepted",active_request);
    /* Recheck expiry after flash/network operations, never execute a stale command. */
    if(!connected || !atomic_load(&link_up) || !clock_trusted() || wall_time()+c.duration_ms/1000.0>=c.expires_at) {
        busy=false;publish_status(ack_topic,"rejected",active_request);cJSON_Delete(root);return;
    }
    gpio_set_level(POWER_RELAY_GPIO,POWER_RELAY_ACTIVE_LEVEL);
    if(esp_timer_start_once(release_timer,c.duration_ms*1000)!=ESP_OK) {
        inactive();busy=false;publish_status(ack_topic,"rejected",active_request);
    }
    cJSON_Delete(root);
}
void app_main(void) {
    /* GPIO latch is set before output enable. External bias covers reset/boot ROM. */
    inactive(); ESP_ERROR_CHECK(gpio_set_direction(POWER_RELAY_GPIO,GPIO_MODE_OUTPUT));
    ESP_ERROR_CHECK(nvs_flash_init()); ESP_ERROR_CHECK(nvs_open("dl-power",NVS_READWRITE,&dedupe));
    size_t size=sizeof(last_request); esp_err_t found=nvs_get_str(dedupe,"last_request",last_request,&size);
    if(found!=ESP_OK && found!=ESP_ERR_NVS_NOT_FOUND) ESP_ERROR_CHECK(found);
    random_id(boot_id);setenv("TZ","UTC0",1);tzset();
    commands=xQueueCreate(8,sizeof(power_event_t));configASSERT(commands);
    esp_timer_create_args_t timer={.callback=release_relay,.name="relay-release"};
    ESP_ERROR_CHECK(esp_timer_create(&timer,&release_timer));
    ESP_ERROR_CHECK(esp_netif_init()); ESP_ERROR_CHECK(esp_event_loop_create_default()); esp_netif_create_default_wifi_sta();
    wifi_init_config_t wifi_init=WIFI_INIT_CONFIG_DEFAULT(); ESP_ERROR_CHECK(esp_wifi_init(&wifi_init));
    ESP_ERROR_CHECK(esp_event_handler_register(WIFI_EVENT,ESP_EVENT_ANY_ID,wifi_event,NULL));
    wifi_config_t wifi={0};
    snprintf((char *)wifi.sta.ssid,sizeof(wifi.sta.ssid),"%s",POWER_WIFI_SSID);
    snprintf((char *)wifi.sta.password,sizeof(wifi.sta.password),"%s",POWER_WIFI_PASSWORD);
    wifi.sta.threshold.authmode=WIFI_AUTH_WPA2_PSK;
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA)); ESP_ERROR_CHECK(esp_wifi_set_config(WIFI_IF_STA,&wifi)); ESP_ERROR_CHECK(esp_wifi_start());
    esp_sntp_setoperatingmode(SNTP_OPMODE_POLL);esp_sntp_setservername(0,POWER_NTP_SERVER);
    sntp_set_time_sync_notification_cb(synced);esp_sntp_init();
    snprintf(cmd_topic,sizeof(cmd_topic),"cluster/power/%s/cmd",POWER_NODE_ID);
    snprintf(ack_topic,sizeof(ack_topic),"cluster/power/%s/ack",POWER_NODE_ID);
    snprintf(heartbeat_topic,sizeof(heartbeat_topic),"cluster/power/%s/heartbeat",POWER_NODE_ID);
    snprintf(availability_topic,sizeof(availability_topic),"cluster/power/%s/availability",POWER_NODE_ID);
    /* No retained online assertion. Controller also requires fresh synced heartbeats. */
    char will[256];snprintf(will,sizeof(will),"{\"node_id\":\"%s\",\"device_id\":\"%s\",\"status\":\"offline\"}",POWER_NODE_ID,POWER_DEVICE_ID);
    esp_mqtt_client_config_t cfg={.broker.address.uri=POWER_MQTT_URI,.broker.verification.certificate=ca_start,
        .credentials.client_id=POWER_DEVICE_ID,.credentials.username=POWER_MQTT_USERNAME,
        .credentials.authentication.password=POWER_MQTT_PASSWORD,.session.protocol_ver=MQTT_PROTOCOL_V_5,
        .session.keepalive=15,.session.disable_clean_session=false,
        .session.last_will={.topic=availability_topic,.msg=will,.qos=0,.retain=false}};
    mqtt=esp_mqtt_client_init(&cfg);configASSERT(mqtt);
    ESP_ERROR_CHECK(esp_mqtt_client_register_event(mqtt,ESP_EVENT_ANY_ID,mqtt_event,NULL));
    /* TLS certificate checks need a credible clock before connecting. */
    while(!clock_trusted()) vTaskDelay(pdMS_TO_TICKS(500));
    ESP_ERROR_CHECK(esp_mqtt_client_start(mqtt));
    int64_t last_heartbeat=0;
    while(true) {
        power_event_t event;
        if(xQueueReceive(commands,&event,pdMS_TO_TICKS(200))) {
            if(event.kind==CONNECTED) {
                inactive();busy=false;esp_timer_stop(release_timer);random_id(session_id);connected=true;
                esp_mqtt_client_subscribe(mqtt,cmd_topic,0);publish_status(heartbeat_topic,"online",NULL);
            } else if(event.kind==DISCONNECTED) { connected=false;busy=false;inactive();esp_timer_stop(release_timer); }
            else if(event.kind==COMMAND) execute(event.payload,event.retained);
            else if(event.kind==RELEASED && busy) { busy=false;publish_status(ack_topic,"pulse_executed",active_request); }
        }
        if(connected && esp_timer_get_time()-last_heartbeat>5000000) {
            publish_status(heartbeat_topic,"online",NULL);last_heartbeat=esp_timer_get_time();
        }
    }
}
