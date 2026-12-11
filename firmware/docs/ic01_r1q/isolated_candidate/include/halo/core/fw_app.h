#ifndef ZYD_HALO_FW_APP_H
#define ZYD_HALO_FW_APP_H

#include "halo/bsp/bsp_board_config.h"
#include "halo/core/battery_mgr.h"
#include "halo/core/event_queue.h"
#include "halo/core/power_mgr.h"
#include "halo/core/protocol_engine.h"
#include "halo/core/scheduler.h"
#include "halo/core/state_machine.h"
#include "halo/hal/hal_interfaces.h"

#ifdef __cplusplus
extern "C" {
#endif

/* IC01-R1-P / R1-Q (PF1 / QF1 / GAP-R1O-02 / R1P-GPT-FW-01) Unified NV Flash Write Admission Denial Bitmask
 * (ISOLATED CANDIDATE — NOT DEPLOYED / NOT FROZEN; all thresholds are proposals pending D08-B ruling). */
#define HALO_NV_DENY_NONE                 (0x0000u)
#define HALO_NV_DENY_INVALID_CTX          (1u << 0)  /* Null app/hal/write_nv_slot callback */
#define HALO_NV_DENY_ISR_CONTEXT          (1u << 1)  /* Strict ISR guard: ZERO Flash in ISR */
#define HALO_NV_DENY_WET_FAULT            (1u << 2)  /* Wet-state cutoff active (no USB/clear bypass) */
#define HALO_NV_DENY_HW_PROT_FAULT        (1u << 3)  /* Hardware battery protection tripped */
#define HALO_NV_DENY_HW_SHED_ACTIVE       (1u << 4)  /* HW_SHED_N LOW or HALO_SHED_STATE_HW_ACTIVE */
#define HALO_NV_DENY_THERMAL_SHUTDOWN     (1u << 5)  /* Thermal shutdown active */
#define HALO_NV_DENY_TELEM_UNKNOWN        (1u << 6)  /* Unpolled/unknown/I2C-conflict/abnormal/sensor-fault */
#define HALO_NV_DENY_UNDERVOLTAGE         (1u << 7)  /* VSYS below candidate safe minimum (3450 mV proposal) */
#define HALO_NV_DENY_LOW_BATTERY_LATCHED  (1u << 8)  /* Battery low-voltage lockout latched */
#define HALO_NV_DENY_INSUFFICIENT_CELLS   (1u << 9)  /* <2 healthy cells (ZYD HALO has no battery-less VBUS bypass) */
#define HALO_NV_DENY_USB_UNSAFE           (1u << 10) /* USB attached/present but <500 mA proposal or unverified */
#define HALO_NV_DENY_INSUFFICIENT_MARGIN  (1u << 11) /* Actual branch path capacity minus load < candidate Flash surge */
#define HALO_NV_DENY_SUPPLY_UNSTABLE      (1u << 12) /* Source-bound stability dwell (<200 ms or <2 polls) unsatisfied */
#define HALO_NV_DENY_SOURCE_CHANGED       (1u << 13) /* Supply source, cell mask, USB session/current, or hotswap changed */
#define HALO_NV_DENY_TIME_ANOMALY         (1u << 14) /* Non-monotonic clock regression or stale unpolled gap */
#define HALO_NV_DENY_USB_PATH_UNVERIFIED  (1u << 15) /* USB lacks direct VBUS->VSYS bypass; cannot substitute for cells */

/* Source-bound supply tracking modes for stability evidence (R1P-GPT-FW-01). */
#define HALO_NV_SRC_NONE                  (0u)
#define HALO_NV_SRC_BAT_ONLY              (1u)
#define HALO_NV_SRC_USB_ASSISTED          (2u)

typedef struct {
    halo_board_config_t board_cfg;
    const halo_hal_t *hal;
    halo_event_queue_t evq;
    halo_scheduler_t sched;
    halo_battery_mgr_t bat;
    halo_power_mgr_t pwr;
    halo_fsm_t fsm;
    halo_proto_engine_t proto;

    /* IC01-R1-F / R1-H M02 Cross-Reset & Non-Volatile Emergency Protection State (CE-FW-05..06) */
    halo_reset_reason_t boot_reset_reason;
    bool persist_emerg_restored;
    bool persist_restored_from_nv;
    bool persist_restored_from_rtc;
    bool persist_corrupt_detected;
    bool persist_nv_write_degraded;
    bool persist_power_loss_unrecorded;
    bool in_isr_context;
    bool persist_nv_flush_pending;
    bool persist_emerg_committed_rtc;
    bool persist_emerg_committed_nv;
    uint8_t persist_nv_corrupt_slot_mask;
    uint32_t persist_pending_trigger_mask;
    uint32_t persist_seq;
    uint32_t persist_boot_emerg_count;
    uint32_t persist_write_error_count;
    uint32_t persist_irq_rtc_latch_count;
    uint32_t persist_task_nv_flush_count;

    /* IC01-R1-P / R1-Q Unified NV Safety Admission, Source-Bound Stability & Deferred Clear State */
    bool persist_supply_polled;
    bool persist_supply_stable_valid;
    bool persist_nv_clear_pending;
    bool persist_usbc_query_ok;
    bool persist_time_fault_latched;
    uint8_t persist_stable_source_mode;
    uint8_t persist_stable_healthy_mask;
    uint16_t persist_stable_usb_max_ma;
    uint32_t persist_stable_usb_session_id;
    uint32_t persist_stable_poll_count;
    halo_usbc_status_t persist_last_usbc;
    uint64_t persist_supply_stable_since_ms;
    uint64_t persist_last_poll_ms;
    uint32_t persist_last_nv_deny_mask;
    halo_status_t persist_last_nv_status;
    uint32_t persist_nv_defer_count;

    bool initialized;
} halo_fw_app_t;

uint32_t halo_persist_crc32(const halo_persist_emerg_record_t *rec);
bool halo_persist_record_valid(const halo_persist_emerg_record_t *rec);
bool halo_fw_app_eval_nv_write_safety(const halo_fw_app_t *app, uint32_t *deny_reason_mask_out);
halo_status_t halo_fw_app_latch_rtc_emergency_isr(halo_fw_app_t *app, uint32_t trigger_mask);
halo_status_t halo_fw_app_flush_pending_persistence(halo_fw_app_t *app);
halo_status_t halo_fw_app_persist_emergency_state(halo_fw_app_t *app, bool active, uint32_t trigger_mask);

halo_status_t halo_fw_app_init(halo_fw_app_t *app, const halo_board_config_t *cfg,
                               const halo_hal_t *hal, const char *device_id,
                               const char *shared_secret);
void halo_fw_app_step(halo_fw_app_t *app);
void halo_fw_app_button_action(halo_fw_app_t *app, halo_event_type_t btn_ev);
void halo_fw_app_on_ble_disconnect(halo_fw_app_t *app);
void halo_fw_app_set_i2c_faults(halo_fw_app_t *app, bool conflict_0x55, bool bmi270_level_fault);
void halo_fw_app_on_rt_safety_irq(halo_fw_app_t *app, bool det_r_present, bool det_l_present, bool wet_int_active);
void halo_fw_app_on_hw_shed_n_irq(halo_fw_app_t *app, bool hw_shed_n_low);
void halo_fw_app_on_u2_int_n_irq(halo_fw_app_t *app);
void halo_fw_app_on_watchdog_or_sensor_fault(halo_fw_app_t *app, uint32_t trigger_bits);
void halo_fw_app_set_audio_backpressure(halo_fw_app_t *app, uint8_t rx_buffer_pct, bool force_pause);
size_t halo_fw_app_handle_protocol(halo_fw_app_t *app, const char *req_json, size_t req_len,
                                   char *resp_json, size_t resp_cap);

#ifdef __cplusplus
}
#endif

#endif /* ZYD_HALO_FW_APP_H */
