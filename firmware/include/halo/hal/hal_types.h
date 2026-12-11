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
    HALO_ERR_AUTH = -11,
    HALO_ERR_I2C_ADDR_CONFLICT = -12,
    HALO_ERR_LEVEL_MISMATCH = -13,
    HALO_ERR_DFU_SEQ = -14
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

/* IC01-R1-C Four-Battery Real-Time Safety Tiers (CANDIDATE THRESHOLDS — NOT FROZEN). */
typedef enum {
    HALO_TIER_0CELL_LOCKOUT = 0,     /* 0 healthy cells or wet/HW-prot lockout -> 0 mW shutdown */
    HALO_TIER_1CELL_EMERGENCY = 1,   /* 1 active cell -> <=120 mW candidate safe shutdown */
    HALO_TIER_2CELL_DEGRADED = 2,    /* 2 active cells -> <=220 mW / <=0.5 ms candidate (needs HW assist) */
    HALO_TIER_3CELL_DEGRADED = 3,    /* 3 active cells -> <=320 mW / <=2.0 ms candidate */
    HALO_TIER_4CELL_NORMAL = 4       /* 4 active cells -> PACK-142 <=400 mW / PACK-149 <=545 mW candidate */
} halo_cell_tier_t;

/* Real-time safety trigger reason bitmask (O(1) deterministic IRQ / fault path). */
#define HALO_RT_TRIG_NONE              (0x0000u)
#define HALO_RT_TRIG_DET_R_REM_IRQ     (1u << 0)
#define HALO_RT_TRIG_DET_L_REM_IRQ     (1u << 1)
#define HALO_RT_TRIG_WET_INT_IRQ       (1u << 2)
#define HALO_RT_TRIG_CELL_LOSS         (1u << 3)
#define HALO_RT_TRIG_I2C_COMM_FAULT    (1u << 4)
#define HALO_RT_TRIG_ADC_SENSOR_FAULT  (1u << 5)
#define HALO_RT_TRIG_WATCHDOG_FAULT    (1u << 6)
#define HALO_RT_TRIG_THERMAL_CRITICAL  (1u << 7)
#define HALO_RT_TRIG_HW_PROT_FAULT     (1u << 8)
#define HALO_RT_TRIG_HW_SHED_N_IRQ     (1u << 9)   /* R1-D U1.40 / GPIO35 active-LOW HW fast-shed */
#define HALO_RT_TRIG_U2_INT_N_IRQ      (1u << 10)  /* R1-D U1.39 / GPIO34 active-LOW TCA6408A IRQ */

/* IC01-R1-D Hardware-First Fast-Shed & Safe-Recovery State Machine */
typedef enum {
    HALO_SHED_STATE_NORMAL = 0,             /* No active HW/FW shed; normal candidate power cap */
    HALO_SHED_STATE_HW_ACTIVE = 1,          /* HW_SHED_N LOW: HW protection primary, non-essential loads locked OFF */
    HALO_SHED_STATE_RECOVERY_HOLD = 2,      /* HW_SHED_N HIGH: awaiting dwell + voltage + cell hysteresis */
    HALO_SHED_STATE_EMERGENCY_SHUTDOWN = 3  /* 1-cell <=100 mW / 0-cell / wet / WDT safe shutdown latched */
} halo_shed_state_t;

/* Explicit observability state (FW-02): NEVER disguise estimates/unavail as real measurements. */
typedef enum {
    HALO_MEAS_MEASURED = 0,
    HALO_MEAS_ESTIMATED = 1,
    HALO_MEAS_UNAVAILABLE = 2
} halo_meas_state_t;

/* IC01-R1-F M01 Explicit SOC Source Provenance (FW02-R1E-GAP-01).
 * Maps cleanly onto DEVICE_PROTOCOL.json v1.1.0 soc_source ("measured"/"estimated"/"unknown")
 * without breaking APP v0.2.1 compatibility:
 *   MEASURED  -> "measured"
 *   ESTIMATED -> "estimated"
 *   STALE     -> "estimated" (or "unknown" if ADC1 unavailable; NEVER "measured"!)
 *   INVALID   -> "unknown" */
typedef enum {
    HALO_SOC_PROV_MEASURED = 0,   /* Real relaxed/discharge BQ27427 measurement (OCVTAKEN=1, synced) */
    HALO_SOC_PROV_ESTIMATED = 1,  /* 4-ch ADC1 OCV estimate (e.g. during charge-blind VBUS charging) */
    HALO_SOC_PROV_STALE = 2,      /* Post-charge awaiting >=60s/<=5mA OCV re-sync, or dual-FG desync */
    HALO_SOC_PROV_INVALID = 3     /* I2C error, abnormal voltage (<2.5V/>4.45V), or ITPOR/no-BAT_DET */
} halo_soc_provenance_t;

/* IC01-R1-H Non-Blocking Per-Bank BQ27427 Async OCV Re-Sync State (CE-FW-01..04). */
typedef enum {
    HALO_OCV_SYNC_IDLE = 0,            /* No re-sync pending (fresh discharge state) */
    HALO_OCV_SYNC_WAIT_RELAX = 1,      /* Awaiting >=60s quiet dwell (|I|<=5mA, |dV|<=4mV) */
    HALO_OCV_SYNC_POLLING = 2,         /* SOFT_RESET (0x0042) sent once; polling Flags() async */
    HALO_OCV_SYNC_BACKOFF = 3,         /* Timed out or I2C transient; waiting bounded backoff */
    HALO_OCV_SYNC_DONE = 4,            /* Verified fresh OCV measurement for current session */
    HALO_OCV_SYNC_FAILED_FALLBACK = 5  /* Bounded retries exhausted or SEALED; STALE/ADC1 fallback */
} halo_ocv_sync_state_t;

/* IC01-R1-F / R1-H M02 Reset Cause & Persistence Record Flags (FW02-R1E-GAP-02 / CE-FW-05..06). */
typedef enum {
    HALO_RESET_NORMAL = 0,
    HALO_RESET_SW = 1,
    HALO_RESET_WDT = 2,
    HALO_RESET_BROWNOUT = 3,
    HALO_RESET_POWER_LOSS = 4,
    HALO_RESET_UNKNOWN = 5
} halo_reset_reason_t;

#define HALO_PERSIST_MAGIC              (0x48414C31u) /* "HAL1" */
#define HALO_PERSIST_VERSION            (1u)
#define HALO_PERSIST_FLAG_EMERG_ACTIVE  (1u << 0)
#define HALO_PERSIST_FLAG_WDT_PANIC     (1u << 1)
#define HALO_PERSIST_FLAG_LOW_CELL_SD   (1u << 2)
#define HALO_PERSIST_FLAG_REC_CLEARED   (1u << 3)
#define HALO_PERSIST_FLAG_IRQ_LATCHED   (1u << 4)

typedef struct {
    uint32_t magic;
    uint16_t version;
    uint16_t flags;
    uint32_t seq;
    uint32_t reset_boot_count;
    uint16_t last_vsys_mv;
    uint8_t last_healthy_cells;
    uint8_t last_reset_reason;
    uint32_t trigger_mask;
    uint32_t crc32;
} halo_persist_emerg_record_t;

typedef enum {
    HALO_CHG_UNKNOWN = 0,
    HALO_CHG_IDLE = 1,
    HALO_CHG_CHARGING = 2,
    HALO_CHG_DONE = 3,
    HALO_CHG_FAULT = 4,
    HALO_CHG_THERMAL_PAUSED = 5
} halo_charger_state_t;

/* Per-cell channel validity bitmask */
#define HALO_CELL_VALID_NONE     (0x00u)
#define HALO_CELL_VALID_VOLTAGE  (1u << 0)
#define HALO_CELL_VALID_CURRENT  (1u << 1)
#define HALO_CELL_VALID_SOC      (1u << 2)
#define HALO_CELL_VALID_TEMP     (1u << 3)
#define HALO_CELL_VALID_HW_PROT  (1u << 4)
#define HALO_CELL_VALID_CHARGER  (1u << 5)
#define HALO_CELL_VALID_ALL      (0x3Fu)

/* Hardware protection IC (BQ29700/BQ29703 + TLV7031/TPS22919) status bits. */
#define HALO_HW_PROT_NONE       (0x0000u)
#define HALO_HW_PROT_OV         (1u << 0)
#define HALO_HW_PROT_UV         (1u << 1)
#define HALO_HW_PROT_OC         (1u << 2)
#define HALO_HW_PROT_SC         (1u << 3)
#define HALO_HW_PROT_REV_BLOCK  (1u << 4)
#define HALO_HW_PROT_WET_CUTOFF (1u << 5)

/* Structured fault codes synchronized with DEVICE_PROTOCOL.json v1.1.0 (2001..2016). */
#define HALO_FCODE_WET_CUTOFF_LEFT       (2001u)
#define HALO_FCODE_WET_CUTOFF_RIGHT      (2002u)
#define HALO_FCODE_HW_PROT_OV            (2003u)
#define HALO_FCODE_HW_PROT_UV            (2004u)
#define HALO_FCODE_HW_PROT_OC            (2005u)
#define HALO_FCODE_HW_PROT_SC            (2006u)
#define HALO_FCODE_LOW_BATTERY_3P20V     (2007u)
#define HALO_FCODE_THERMAL_WARN          (2008u)
#define HALO_FCODE_THERMAL_CRITICAL      (2009u)
#define HALO_FCODE_THERMAL_SHUTDOWN      (2010u)
#define HALO_FCODE_I2C_CONFLICT_0X55     (2011u)
#define HALO_FCODE_CELL_TELEM_UNAVAIL    (2012u)
#define HALO_FCODE_BMI270_LEVEL_FAULT    (2013u)
#define HALO_FCODE_SKIN_NTC_UNAVAIL      (2014u)
#define HALO_FCODE_CHARGER_JEITA_PAUSE   (2015u)
#define HALO_FCODE_HOTSWAP_DERATED       (2016u)

/* I2C topology options for resolving dual BQ27427 fixed 0x55 address collision. */
typedef enum {
    HALO_I2C_TOPO_UNCONFIRMED = 0,
    HALO_I2C_TOPO_DUAL_BUS = 1,      /* Recommended Option A: ESP32-S3 I2C0 (PCB1) + I2C1 (PCB2) */
    HALO_I2C_TOPO_MUX_TCA9543A = 2   /* Alternative Option B: Single I2C + TCA9543A 2-ch mux (0x70) */
} halo_i2c_topo_t;

/* Safe Dual-Bank DFU State Machine (v1.1.0) */
typedef enum {
    HALO_DFU_IDLE = 0,
    HALO_DFU_PREPARED = 1,
    HALO_DFU_RECEIVING = 2,
    HALO_DFU_VERIFYING = 3,
    HALO_DFU_READY_TO_REBOOT = 4,
    HALO_DFU_PENDING_CONFIRM = 5,
    HALO_DFU_ROLLBACK_ARMED = 6,
    HALO_DFU_FAILED_RECOVERED = 7
} halo_dfu_state_t;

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
