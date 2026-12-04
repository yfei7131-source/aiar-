#ifndef ZYD_HALO_HAL_TYPES_H
#define ZYD_HALO_HAL_TYPES_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* Sentinel for all unfrozen board GPIO / ADC / I2C mappings. */
#define HALO_PIN_UNASSIGNED (-1)
#define HALO_I2C_ADDR_UNCONFIRMED (0x00u)

typedef enum {
    HALO_OK = 0,
    HALO_ERR_INVALID_ARG = -1,
    HALO_ERR_NOT_READY = -2,
    HALO_ERR_BUSY = -3,
    HALO_ERR_TIMEOUT = -4,
    HALO_ERR_IO = -5,
    HALO_ERR_NO_SPACE = -6,
    HALO_ERR_UNSUPPORTED = -7,
    HALO_ERR_HW_UNFROZEN = -8,
    HALO_ERR_SAFETY_LOCKOUT = -9,
    HALO_ERR_PRIVACY_LOCKOUT = -10,
    HALO_ERR_AUTH = -11
} halo_status_t;

typedef enum {
    HALO_CELL_RIGHT_BASE = 0,
    HALO_CELL_RIGHT_DETACHABLE = 1,
    HALO_CELL_LEFT_BASE = 2,
    HALO_CELL_LEFT_DETACHABLE = 3,
    HALO_CELL_COUNT = 4
} halo_cell_slot_t;

typedef enum {
    HALO_CELL_ROLE_BASE = 0,
    HALO_CELL_ROLE_DETACHABLE = 1
} halo_cell_role_t;

/* Hardware protection IC (BQ29700/BQ29703 + TLV7031/TPS22919) status bits. */
#define HALO_HW_PROT_NONE       (0x0000u)
#define HALO_HW_PROT_OV         (1u << 0)
#define HALO_HW_PROT_UV         (1u << 1)
#define HALO_HW_PROT_OC         (1u << 2)
#define HALO_HW_PROT_SC         (1u << 3)
#define HALO_HW_PROT_REV_BLOCK  (1u << 4)
#define HALO_HW_PROT_WET_CUTOFF (1u << 5)

typedef enum {
    HALO_EXT_ACC_NONE = 0,
    HALO_EXT_ACC_DAILY_MINI = 1,
    HALO_EXT_ACC_PACK_EXT_NECKBAND = 2
} halo_ext_accessory_t;

typedef enum {
    HALO_SIG_BTN_MAIN = 0,
    HALO_SIG_DET_L_REM,
    HALO_SIG_DET_R_REM,
    HALO_SIG_WET_FAULT_L,
    HALO_SIG_WET_FAULT_R,
    HALO_SIG_CHG_EN_BASE_R,
    HALO_SIG_CHG_EN_BASE_L,
    HALO_SIG_CHG_EN_REM_R,
    HALO_SIG_CHG_EN_REM_L,
    HALO_SIG_PRIVACY_LED_SENSE,
    HALO_SIG_CAM_PWDN,
    HALO_SIG_SPK_SD_MODE,
    HALO_SIG_IMU_INT1,
    HALO_SIG_USBC_INT,
    HALO_SIG_OPT_DET,
    HALO_SIG_VSYS_OPT_EN,
    HALO_SIG_COUNT
} halo_gpio_signal_t;

typedef enum {
    HALO_ADC_NTC_CELL_RB = 0,
    HALO_ADC_NTC_CELL_RR = 1,
    HALO_ADC_NTC_CELL_LB = 2,
    HALO_ADC_NTC_CELL_LR = 3,
    HALO_ADC_NTC_SKIN_L = 4,
    HALO_ADC_NTC_SKIN_R = 5,
    HALO_ADC_EXT_ID_L = 6,
    HALO_ADC_EXT_ID_R = 7,
    HALO_ADC_CH_COUNT = 8
} halo_adc_channel_t;

#ifdef __cplusplus
}
#endif

#endif /* ZYD_HALO_HAL_TYPES_H */
