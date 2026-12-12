idf_component_register(SRCS "board.c" "waveshare_rgb_lcd_port.c"
    INCLUDE_DIRS "." "include"
    REQUIRES driver esp_lcd fatfs sdmmc esp_timer
             espressif__esp_lvgl_adapter espressif__esp_lcd_touch_gt911)
