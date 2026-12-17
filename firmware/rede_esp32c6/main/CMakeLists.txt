idf_component_register(
  SRCS "main.cpp"
  PRIV_REQUIRES c6_core c6_link esp_driver_sdio esp_wifi esp_netif esp_event esp_timer nvs_flash mqtt
                mbedtls app_update)
