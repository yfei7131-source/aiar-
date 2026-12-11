#ifndef ZYD_HALO_ESP32S3_R1D_HAL_H
#define ZYD_HALO_ESP32S3_R1D_HAL_H

#include "halo/bsp/bsp_board_config.h"
#include "halo/hal/hal_i2c_router.h"
#include "halo/hal/hal_interfaces.h"

#ifdef __cplusplus
extern "C" {
#endif

/* TI BQ27427YZFR (SLUSEB5B / SLUUCD5B TRM) Standard Commands & Control Subcommands */
#define HALO_BQ27427_REG_CNTL           (0x00u)
#define HALO_BQ27427_REG_TEMP_0P1K      (0x02u)
#define HALO_BQ27427_REG_VOLT_MV        (0x04u)
#define HALO_BQ27427_REG_FLAGS          (0x06u)
#define HALO_BQ27427_REG_AVG_CURR_MA    (0x10u)
#define HALO_BQ27427_REG_SOC_PCT        (0x1Cu)

/* BQ27427 Control() Subcommands (TI SLUUCD5B TRM):
 * - CONTROL_STATUS (0x0000): reads status word including SS (bit 13 SEALED) & INITCOMP (bit 7).
 * - SOFT_RESET (0x0042): UNSEALED subcommand; triggers async OCV/SOC re-simulation (~0.5..2.0 s)
 *   without wiping RAM config (unlike RESET 0x0041 which resets RAM back to ROM defaults). */
#define HALO_BQ27427_SUBCMD_CTRL_STATUS (0x0000u)
#define HALO_BQ27427_SUBCMD_BAT_INSERT  (0x000Cu)
#define HALO_BQ27427_SUBCMD_SET_CFGUPD  (0x0013u)
#define HALO_BQ27427_SUBCMD_RESET       (0x0041u)
#define HALO_BQ27427_SUBCMD_SOFT_RESET  (0x0042u)

/* BQ27427 CONTROL_STATUS (0x0000) Bit Masks (TI SLUUCD5B TRM) */
#define HALO_BQ27427_CTRL_INITCOMP      (1u << 7)  /* Initialization complete */
#define HALO_BQ27427_CTRL_SS            (1u << 13) /* Sealed State (1=SEALED, 0=UNSEALED) */

/* BQ27427 Flags() (0x06-0x07) Bit Masks (TI SLUUCD5B TRM) */
#define HALO_BQ27427_FLAG_DSG           (1u << 0) /* Discharging detected */
#define HALO_BQ27427_FLAG_BAT_DET       (1u << 3) /* Battery detected */
#define HALO_BQ27427_FLAG_CFGUPMODE     (1u << 4) /* In CONFIG UPDATE mode */
#define HALO_BQ27427_FLAG_ITPOR         (1u << 5) /* Power-on reset / RAM uninitialized */
#define HALO_BQ27427_FLAG_OCVTAKEN      (1u << 7) /* Relaxed OCV measurement completed */
#define HALO_BQ27427_FLAG_CHG           (1u << 8) /* Charging detected */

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
    uint16_t flags;
    uint8_t soc_pct;
    int16_t temp_c_x10;
    bool ocv_taken;
    bool itpor_set;
    bool bat_det;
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
halo_status_t halo_esp32s3_bq27427_read_flags(halo_esp32s3_r1d_driver_t *drv,
                                              bool is_left_bank,
                                              uint16_t *flags_out);
halo_status_t halo_esp32s3_bq27427_read_control_status(halo_esp32s3_r1d_driver_t *drv,
                                                       bool is_left_bank,
                                                       uint16_t *ctrl_status_out);
halo_status_t halo_esp32s3_bq27427_issue_soft_reset(halo_esp32s3_r1d_driver_t *drv,
                                                    bool is_left_bank);
halo_status_t halo_esp32s3_bq27427_request_ocv_resync(halo_esp32s3_r1d_driver_t *drv,
                                                      bool is_left_bank,
                                                      bool *ocv_taken_out);
halo_status_t halo_esp32s3_bind_persist_hal(halo_hal_persist_t *out_persist);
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
