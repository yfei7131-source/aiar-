#ifndef ZYD_HALO_EVENT_QUEUE_H
#define ZYD_HALO_EVENT_QUEUE_H

#include "halo/hal/hal_types.h"

#ifdef __cplusplus
extern "C" {
#endif

#define HALO_EVQ_HIGH_CAPACITY   16u
#define HALO_EVQ_NORMAL_CAPACITY 32u

typedef enum {
    HALO_EV_PRIO_NORMAL = 0,
    HALO_EV_PRIO_HIGH = 1
} halo_event_prio_t;

typedef enum {
    HALO_EV_NONE = 0,
    HALO_EV_BOOT_COMPLETE,
    HALO_EV_BUTTON_SHORT,
    HALO_EV_BUTTON_HOLD_1S_REVOKE,
    HALO_EV_BUTTON_HOLD_3S_PAIRING,
    HALO_EV_BLE_CONNECTED,
    HALO_EV_BLE_DISCONNECTED,
    HALO_EV_BATTERY_HOTSWAP,
    HALO_EV_LOW_BATTERY,
    HALO_EV_BATTERY_RECOVERED,
    HALO_EV_THERMAL_WARN,
    HALO_EV_THERMAL_CRITICAL,
    HALO_EV_THERMAL_SHUTDOWN,
    HALO_EV_WET_FAULT,
    HALO_EV_HW_PROT_FAULT,
    HALO_EV_FAULT_CLEARED,
    HALO_EV_OTA_ENTER,
    HALO_EV_OTA_EXIT,
    HALO_EV_ACTIVE_ENTER,
    HALO_EV_ACTIVE_EXIT
} halo_event_type_t;

typedef struct {
    halo_event_type_t type;
    halo_event_prio_t prio;
    uint64_t timestamp_ms;
    uint32_t param0;
    uint32_t param1;
} halo_event_t;

typedef struct {
    halo_event_t high_buf[HALO_EVQ_HIGH_CAPACITY];
    size_t high_head;
    size_t high_count;

    halo_event_t norm_buf[HALO_EVQ_NORMAL_CAPACITY];
    size_t norm_head;
    size_t norm_count;

    uint32_t drop_count;
} halo_event_queue_t;

void halo_evq_init(halo_event_queue_t *q);
halo_status_t halo_evq_push(halo_event_queue_t *q, const halo_event_t *ev);
bool halo_evq_pop(halo_event_queue_t *q, halo_event_t *out);
size_t halo_evq_count(const halo_event_queue_t *q);

#ifdef __cplusplus
}
#endif

#endif /* ZYD_HALO_EVENT_QUEUE_H */
