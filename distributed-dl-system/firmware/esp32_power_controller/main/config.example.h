#pragma once
/* Copy to config.h; keep secrets out of source control. ESP-IDF 5.5.x. */
#define POWER_WIFI_SSID "replace-with-wifi-ssid"
#define POWER_WIFI_PASSWORD "replace-with-wifi-password"
#define POWER_NODE_ID "pi01"
#define POWER_DEVICE_ID "esp32-pi01"
#define POWER_MQTT_URI "mqtts://mqtt.cluster.internal:8883"
#define POWER_MQTT_USERNAME "esp32-pi01"
#define POWER_MQTT_PASSWORD "replace-with-device-secret"
#define POWER_NTP_SERVER "pool.ntp.org"
#define POWER_RELAY_GPIO 10
/* Verify your relay input interface. Default example assumes active HIGH.
 * Use an EXTERNAL inactive bias / suitable level driver during reset. */
#define POWER_RELAY_ACTIVE_LEVEL 1
#define POWER_COOLDOWN_MS 60000
