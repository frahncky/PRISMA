# Reuse the existing application; only the board support changes.
set(shared "${CMAKE_CURRENT_LIST_DIR}/../../hmi_esp32p4/main")
idf_component_register(
    SRCS "${shared}/main.c" "${shared}/telemetry.c"
         "${shared}/ui.c" "${shared}/storage.c"
    INCLUDE_DIRS "${shared}"
    REQUIRES json esp_driver_uart esp_timer fatfs waveshare_7 lvgl__lvgl)
