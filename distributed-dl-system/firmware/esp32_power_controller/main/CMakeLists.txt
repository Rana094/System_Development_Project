idf_component_register(SRCS "power_controller.c" INCLUDE_DIRS "."
    REQUIRES mqtt esp_wifi esp_event esp_netif nvs_flash esp_timer driver json
    EMBED_TXTFILES "../broker_ca.pem")
