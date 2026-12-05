#ifndef ZYD_HALO_ESP32S3_R1D_HAL_H
#define ZYD_HALO_ESP32S3_R1D_HAL_H

#include "halo/bsp/bsp_board_config.h"
#include "halo/hal/hal_i2c_router.h"
#include "halo/hal/hal_interfaces.h"

#ifdef __cplusplus
extern "C" {
#endif

/* TI BQ27427YZFR (SLUSEB5B) Standard Command Registers */
#define HALO_BQ27427_REG_TEMP_0P1K      (0x02u)
#define HALO_BQ27427_REG_VOLT_MV        (0x04u)
#define HALO_BQ27427_REG_AVG_CURR_MA    (0x10u)
#define HALO_BQ27427_REG_SOC_PCT        (0x1Cu)

/* TI TCA6408ARSVR (SCPS217) Registers & Bit Masks (PCB1 U2 @ I2C0 0x20) */
#define HALO_TCA6408A_REG_INPUT         (0x00u)
#define HALO_TCA6408A_REG_OUTPUT        (0x01u)
#define HALO_TCA6408A_REG_POLARITY      (0x02u)
#define HALO_TCA6408A_REG_CONFIG        (0x03u)

#define HALO_U2_BIT_DET_R_REM           (1u << 0) /* P0: input  */
#define HALO_U2_BIT_DET_L_REM           (1u << 1) /* P1: input  */
#define HALO_U2_BIT_PRIVACY_LED_SENSE   (1u << 2) /* P2: input (100k PD) */
#define HALO_U2_BIT_OPT_DET             (1u << 3) /* P3: input (100k PU, active-LOW) */
#define HALO_U2_BIT_VSYS_OPT_EN_MCU     (1u << 4) /* P4: output (100k PD, active-HIGH, gated by D_SHED_OPT) */
#define HALO_U2_BIT_WET_EN_L            (1u << 5) /* P5: input (LOW=left wet cutoff) */
#define HALO_U2_BIT_VBUS_DET            (1u << 6) /* P6: input (100k/150k 1% VBUS divider) */
#define HALO_U2_CONFIG_DIR_MASK         (0xEFu)   /* Only P4 (VSYS_OPT_EN_MCU) is output (0); all others input (1) */

typedef struct {
    uint16_t voltage_mv;
    int16_t avg_current_ma;
    uint8_t soc_pct;
    int16_t temp_c_x10;
    bool series_sense_enabled;
    bool valid;
} halo_bq27427_bank_sample_t;

typedef struct {
    bool det_r_rem_high;
    bool det_l_rem_high;
    bool privacy_led_active;
    bool opt_det_present;
    bool wet_en_l_low;
    bool vbus_det_present;
    uint8_t raw_input_reg;
} halo_tca6408a_inputs_t;

typedef struct {
    const halo_board_config_t *cfg;
    halo_i2c_router_t router;
    bool bound;
    bool hw_shed_n_low_latched;
    uint8_t u2_output_shadow;
    uint32_t wifi_abort_calls;
    uint32_t audio_mute_calls;
    uint32_t opt_shed_calls;
} halo_esp32s3_r1d_driver_t;

/* Legacy guarded entrypoints retained for backward compatibility */
halo_status_t halo_esp32s3_hal_bind_guarded(const halo_board_config_t *cfg, halo_hal_t *out_hal);
halo_status_t halo_esp32s3_bmi270_init_guarded(const halo_board_config_t *cfg,
                                               halo_i2c_router_t *router);

/* IC01-R1-D Real Driver Implementations (eliminating unnecessary stubs) */
halo_status_t halo_esp32s3_r1d_driver_init(halo_esp32s3_r1d_driver_t *drv,
                                           const halo_board_config_t *cfg,
                                           const halo_hal_i2c_t *raw_i2c);
halo_status_t halo_esp32s3_bq27427_read_bank(halo_esp32s3_r1d_driver_t *drv,
                                             bool is_left_bank,
                                             halo_bq27427_bank_sample_t *out);
halo_status_t halo_esp32s3_tca6408a_read_inputs(halo_esp32s3_r1d_driver_t *drv,
                                                halo_tca6408a_inputs_t *out);
halo_status_t halo_esp32s3_tca6408a_set_opt_en(halo_esp32s3_r1d_driver_t *drv,
                                               bool enable,
                                               bool hw_shed_active);
halo_status_t halo_esp32s3_r1d_execute_fast_shed(halo_esp32s3_r1d_driver_t *drv,
                                                 const halo_hal_t *hal,
                                                 bool hw_shed_active);

#ifdef __cplusplus
}
#endif

#endif /* ZYD_HALO_ESP32S3_R1D_HAL_H */
