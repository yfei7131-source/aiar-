#ifndef ZYD_HALO_STATE_MACHINE_H
#define ZYD_HALO_STATE_MACHINE_H

#include "halo/core/event_queue.h"
#include "halo/hal/hal_types.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    HALO_STATE_BOOT = 0,
    HALO_STATE_STANDBY = 1,
    HALO_STATE_ACTIVE = 2,
    HALO_STATE_LOW_BATTERY = 3,
    HALO_STATE_FAULT = 4,
    HALO_STATE_RECOVERY = 5,
    HALO_STATE_OTA_MAINTENANCE = 6
} halo_fsm_state_t;

#define HALO_FAULT_NONE             (0u)
#define HALO_FAULT_WET_LEFT         (1u << 0)
#define HALO_FAULT_WET_RIGHT        (1u << 1)
#define HALO_FAULT_HW_BAT_PROT      (1u << 2)
#define HALO_FAULT_THERMAL_SHUTDOWN (1u << 3)
#define HALO_FAULT_I2C_BUS          (1u << 4)

typedef struct {
    halo_fsm_state_t state;
    halo_fsm_state_t prev_state;
    uint32_t fault_mask;
    uint32_t transition_count;
    uint64_t state_entered_ms;
} halo_fsm_t;

void halo_fsm_init(halo_fsm_t *fsm, uint64_t now_ms);
bool halo_fsm_can_transition(halo_fsm_state_t from, halo_fsm_state_t to);
halo_status_t halo_fsm_transition(halo_fsm_t *fsm, halo_fsm_state_t target, uint64_t now_ms);
void halo_fsm_handle_event(halo_fsm_t *fsm, const halo_event_t *ev);
void halo_fsm_set_fault_bits(halo_fsm_t *fsm, uint32_t bits, uint64_t now_ms);
void halo_fsm_clear_fault_bits(halo_fsm_t *fsm, uint32_t bits, uint64_t now_ms);
const char *halo_fsm_state_name(halo_fsm_state_t st);

#ifdef __cplusplus
}
#endif

#endif /* ZYD_HALO_STATE_MACHINE_H */
