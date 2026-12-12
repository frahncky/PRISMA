#include "bsp/esp-bsp.h"
#include "waveshare_rgb_lcd_port.h"
#include "esp_vfs_fat.h"
#include "sdmmc_cmd.h"
#include "driver/sdspi_host.h"

static bool display_ready;

lv_display_t *bsp_display_start(void) {
    esp_lcd_panel_handle_t panel=NULL;
    esp_lcd_touch_handle_t touch=NULL;
    ESP_ERROR_CHECK(waveshare_esp32_s3_rgb_lcd_init(
        ESP_LV_ADAPTER_TEAR_AVOID_MODE_DOUBLE_DIRECT, ESP_LV_ADAPTER_ROTATE_0, &panel, &touch));
    esp_lv_adapter_config_t adapter=ESP_LV_ADAPTER_DEFAULT_CONFIG();
    adapter.task_stack_size=12*1024;
    ESP_ERROR_CHECK(esp_lv_adapter_init(&adapter));
    esp_lv_adapter_display_config_t config=ESP_LV_ADAPTER_DISPLAY_RGB_DEFAULT_CONFIG(
        panel,NULL,EXAMPLE_LCD_H_RES,EXAMPLE_LCD_V_RES,ESP_LV_ADAPTER_ROTATE_0);
    config.profile.use_psram=true;
    config.tear_avoid_mode=ESP_LV_ADAPTER_TEAR_AVOID_MODE_DOUBLE_DIRECT;
    lv_display_t *display=esp_lv_adapter_register_display(&config);
    if (!display) return NULL;
    esp_lv_adapter_touch_config_t input=ESP_LV_ADAPTER_TOUCH_DEFAULT_CONFIG(display,touch);
    if (!esp_lv_adapter_register_touch(&input)) return NULL;
    ESP_ERROR_CHECK(esp_lv_adapter_start());
    display_ready=true;
    return display;
}
esp_err_t bsp_display_backlight_on(void) {return waveshare_rgb_lcd_backlight_on();}
bool bsp_display_lock(uint32_t timeout_ms) {return esp_lv_adapter_lock(timeout_ms)==ESP_OK;}
void bsp_display_unlock(void) {esp_lv_adapter_unlock();}

esp_err_t bsp_sdcard_mount(void) {
    if (!display_ready) return ESP_ERR_INVALID_STATE;
    // CH422G EXIO4 is SD_CS. Preserve LCD/touch/backlight outputs (0x1e).
    // CS remains asserted: this SPI bus is dedicated to the card.
    uint8_t outputs=0x0e;
    esp_err_t err=i2c_master_write_to_device(I2C_MASTER_NUM,0x38,&outputs,1,pdMS_TO_TICKS(1000));
    if (err!=ESP_OK) return err;
    sdmmc_host_t host=SDSPI_HOST_DEFAULT();
    host.slot=SPI2_HOST;
    spi_bus_config_t bus={.mosi_io_num=11,.miso_io_num=13,.sclk_io_num=12,
        .quadwp_io_num=-1,.quadhd_io_num=-1,.max_transfer_sz=4000};
    err=spi_bus_initialize(host.slot,&bus,SPI_DMA_CH_AUTO);
    if (err!=ESP_OK) return err;
    sdspi_device_config_t slot=SDSPI_DEVICE_CONFIG_DEFAULT();
    slot.host_id=host.slot;
    slot.gpio_cs=GPIO_NUM_NC;
    const esp_vfs_fat_sdmmc_mount_config_t mount={
        .format_if_mount_failed=false,.max_files=5,.allocation_unit_size=16*1024};
    sdmmc_card_t *card=NULL;
    err=esp_vfs_fat_sdspi_mount(BSP_SD_MOUNT_POINT,&host,&slot,&mount,&card);
    if (err!=ESP_OK) spi_bus_free(host.slot);
    return err;
}
