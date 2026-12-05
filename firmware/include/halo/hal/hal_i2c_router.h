#ifndef ZYD_HALO_I2C_ROUTER_H
#define ZYD_HALO_I2C_ROUTER_H

#include "halo/bsp/bsp_board_config.h"
#include "halo/hal/hal_interfaces.h"

#ifdef __cplusplus
extern "C" {
#endif

/* Logical I2C devices mapped dynamically onto either:
 *  - Option A: Dual ESP32-S3 hardware I2C controllers (I2C0=PCB1, I2C1=PCB2)
 *  - Option B: Single I2C controller + TCA9543A 2-channel mux (0x70)
 *
 * Explicitly detects and rejects single-bus dual BQ27427 0x55 address collisions
 * and protects BMI270 against the R2 1.8V VDDIO / 3.3V bus overvoltage hazard.
 */
typedef enum {
    HALO_I2C_DEV_BQ27427_RIGHT = 0,
    HALO_I2C_DEV_BQ27427_LEFT = 1,
    HALO_I2C_DEV_TCA6408A = 2,
    HALO_I2C_DEV_BMI270 = 3,
    HALO_I2C_DEV_TUSB320L = 4,
    HALO_I2C_DEV_COUNT = 5
} halo_i2c_device_t;

typedef struct {
    const halo_board_config_t *cfg;
    const halo_hal_i2c_t *bus;
    uint8_t active_mux_mask;
    bool conflict_0x55_detected;
    bool bmi270_level_fault;
    uint32_t mux_switch_count;
    uint32_t tx_count;
    uint32_t err_count;
} halo_i2c_router_t;

halo_status_t halo_i2c_router_init(halo_i2c_router_t *r,
                                   const halo_board_config_t *cfg,
                                   const halo_hal_i2c_t *bus);

halo_status_t halo_i2c_router_resolve(const halo_i2c_router_t *r,
                                      halo_i2c_device_t dev,
                                      uint8_t *bus_id_out,
                                      uint8_t *addr_7bit_out,
                                      uint8_t *mux_mask_out);

halo_status_t halo_i2c_router_write_reg(halo_i2c_router_t *r,
                                        halo_i2c_device_t dev,
                                        uint8_t reg,
                                        const uint8_t *data,
                                        size_t len);

halo_status_t halo_i2c_router_read_reg(halo_i2c_router_t *r,
                                       halo_i2c_device_t dev,
                                       uint8_t reg,
                                       uint8_t *data_out,
                                       size_t len);

const char *halo_i2c_dev_name(halo_i2c_device_t dev);

#ifdef __cplusplus
}
#endif

#endif /* ZYD_HALO_I2C_ROUTER_H */
