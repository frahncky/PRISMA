idf_component_register(SRCS "main.c" "telemetry.c" "ui.c" "storage.c"
    INCLUDE_DIRS "."
    REQUIRES json esp_driver_uart esp_timer fatfs espressif__esp32_p4_function_ev_board lvgl__lvgl)
