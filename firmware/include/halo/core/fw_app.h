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

    bool initialized;
} halo_fw_app_t;

uint32_t halo_persist_crc32(const halo_persist_emerg_record_t *rec);
bool halo_persist_record_valid(const halo_persist_emerg_record_t *rec);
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
