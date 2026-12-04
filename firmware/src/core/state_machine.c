#include "halo/core/state_machine.h"
#include <string.h>

void halo_fsm_init(halo_fsm_t *fsm, uint64_t now_ms) {
    if (!fsm) return;
    memset(fsm, 0, sizeof(*fsm));
    fsm->state = HALO_STATE_BOOT;
    fsm->prev_state = HALO_STATE_BOOT;
    fsm->state_entered_ms = now_ms;
}

bool halo_fsm_can_transition(halo_fsm_state_t from, halo_fsm_state_t to) {
    if (from == to) return true;
    /* Any state may transition immediately into FAULT on safety trip. */
    if (to == HALO_STATE_FAULT) return true;

    switch (from) {
        case HALO_STATE_BOOT:
            return (to == HALO_STATE_STANDBY || to == HALO_STATE_LOW_BATTERY || to == HALO_STATE_RECOVERY);
        case HALO_STATE_STANDBY:
            return (to == HALO_STATE_ACTIVE || to == HALO_STATE_LOW_BATTERY || to == HALO_STATE_OTA_MAINTENANCE);
        case HALO_STATE_ACTIVE:
            return (to == HALO_STATE_STANDBY || to == HALO_STATE_LOW_BATTERY || to == HALO_STATE_OTA_MAINTENANCE);
        case HALO_STATE_LOW_BATTERY:
            return (to == HALO_STATE_RECOVERY || to == HALO_STATE_STANDBY);
        case HALO_STATE_FAULT:
            /* Must pass through RECOVERY before resuming STANDBY. */
            return (to == HALO_STATE_RECOVERY);
        case HALO_STATE_RECOVERY:
            return (to == HALO_STATE_STANDBY || to == HALO_STATE_LOW_BATTERY);
        case HALO_STATE_OTA_MAINTENANCE:
            return (to == HALO_STATE_STANDBY || to == HALO_STATE_RECOVERY || to == HALO_STATE_LOW_BATTERY);
        default:
            return false;
    }
}

halo_status_t halo_fsm_transition(halo_fsm_t *fsm, halo_fsm_state_t target, uint64_t now_ms) {
    if (!fsm) return HALO_ERR_INVALID_ARG;
    if (fsm->state == target) return HALO_OK;
    if (!halo_fsm_can_transition(fsm->state, target)) {
        return HALO_ERR_INVALID_ARG;
    }
    /* Cannot leave FAULT while any fault bit remains asserted. */
    if (fsm->state == HALO_STATE_FAULT && fsm->fault_mask != HALO_FAULT_NONE) {
        return HALO_ERR_SAFETY_LOCKOUT;
    }
    fsm->prev_state = fsm->state;
    fsm->state = target;
    fsm->transition_count++;
    fsm->state_entered_ms = now_ms;
    return HALO_OK;
}

void halo_fsm_set_fault_bits(halo_fsm_t *fsm, uint32_t bits, uint64_t now_ms) {
    if (!fsm || bits == 0u) return;
    fsm->fault_mask |= bits;
    (void)halo_fsm_transition(fsm, HALO_STATE_FAULT, now_ms);
}

void halo_fsm_clear_fault_bits(halo_fsm_t *fsm, uint32_t bits, uint64_t now_ms) {
    if (!fsm) return;
    fsm->fault_mask &= ~bits;
    if (fsm->state == HALO_STATE_FAULT && fsm->fault_mask == HALO_FAULT_NONE) {
        if (halo_fsm_transition(fsm, HALO_STATE_RECOVERY, now_ms) == HALO_OK) {
            (void)halo_fsm_transition(fsm, HALO_STATE_STANDBY, now_ms);
        }
    }
}

void halo_fsm_handle_event(halo_fsm_t *fsm, const halo_event_t *ev) {
    if (!fsm || !ev) return;
    switch (ev->type) {
        case HALO_EV_BOOT_COMPLETE:
            if (fsm->state == HALO_STATE_BOOT) {
                (void)halo_fsm_transition(fsm, HALO_STATE_STANDBY, ev->timestamp_ms);
            }
            break;
        case HALO_EV_ACTIVE_ENTER:
            if (fsm->state == HALO_STATE_STANDBY) {
                (void)halo_fsm_transition(fsm, HALO_STATE_ACTIVE, ev->timestamp_ms);
            }
            break;
        case HALO_EV_ACTIVE_EXIT:
            if (fsm->state == HALO_STATE_ACTIVE) {
                (void)halo_fsm_transition(fsm, HALO_STATE_STANDBY, ev->timestamp_ms);
            }
            break;
        case HALO_EV_LOW_BATTERY:
            if (fsm->state != HALO_STATE_FAULT) {
                (void)halo_fsm_transition(fsm, HALO_STATE_LOW_BATTERY, ev->timestamp_ms);
            }
            break;
        case HALO_EV_BATTERY_RECOVERED:
            if (fsm->state == HALO_STATE_LOW_BATTERY && fsm->fault_mask == HALO_FAULT_NONE) {
                if (halo_fsm_transition(fsm, HALO_STATE_RECOVERY, ev->timestamp_ms) == HALO_OK) {
                    (void)halo_fsm_transition(fsm, HALO_STATE_STANDBY, ev->timestamp_ms);
                }
            }
            break;
        case HALO_EV_WET_FAULT:
            halo_fsm_set_fault_bits(fsm, HALO_FAULT_WET_LEFT | HALO_FAULT_WET_RIGHT, ev->timestamp_ms);
            break;
        case HALO_EV_HW_PROT_FAULT:
            halo_fsm_set_fault_bits(fsm, HALO_FAULT_HW_BAT_PROT, ev->timestamp_ms);
            break;
        case HALO_EV_THERMAL_SHUTDOWN:
            halo_fsm_set_fault_bits(fsm, HALO_FAULT_THERMAL_SHUTDOWN, ev->timestamp_ms);
            break;
        case HALO_EV_FAULT_CLEARED:
            halo_fsm_clear_fault_bits(fsm, ev->param0, ev->timestamp_ms);
            break;
        case HALO_EV_OTA_ENTER:
            if (fsm->state == HALO_STATE_STANDBY || fsm->state == HALO_STATE_ACTIVE) {
                (void)halo_fsm_transition(fsm, HALO_STATE_OTA_MAINTENANCE, ev->timestamp_ms);
            }
            break;
        case HALO_EV_OTA_EXIT:
            if (fsm->state == HALO_STATE_OTA_MAINTENANCE) {
                (void)halo_fsm_transition(fsm, HALO_STATE_STANDBY, ev->timestamp_ms);
            }
            break;
        default:
            break;
    }
}

const char *halo_fsm_state_name(halo_fsm_state_t st) {
    switch (st) {
        case HALO_STATE_BOOT: return "BOOT";
        case HALO_STATE_STANDBY: return "STANDBY";
        case HALO_STATE_ACTIVE: return "ACTIVE";
        case HALO_STATE_LOW_BATTERY: return "LOW_BATTERY";
        case HALO_STATE_FAULT: return "FAULT";
        case HALO_STATE_RECOVERY: return "RECOVERY";
        case HALO_STATE_OTA_MAINTENANCE: return "OTA_MAINTENANCE";
        default: return "FAULT";
    }
}
