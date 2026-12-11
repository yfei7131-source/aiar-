#include "halo/core/event_queue.h"
#include <string.h>

void halo_evq_init(halo_event_queue_t *q) {
    if (!q) return;
    memset(q, 0, sizeof(*q));
}

halo_status_t halo_evq_push(halo_event_queue_t *q, const halo_event_t *ev) {
    if (!q || !ev) return HALO_ERR_INVALID_ARG;
    if (ev->prio == HALO_EV_PRIO_HIGH) {
        if (q->high_count >= HALO_EVQ_HIGH_CAPACITY) {
            q->drop_count++;
            return HALO_ERR_NO_SPACE;
        }
        size_t tail = (q->high_head + q->high_count) % HALO_EVQ_HIGH_CAPACITY;
        q->high_buf[tail] = *ev;
        q->high_count++;
        return HALO_OK;
    }
    if (q->norm_count >= HALO_EVQ_NORMAL_CAPACITY) {
        q->drop_count++;
        return HALO_ERR_NO_SPACE;
    }
    size_t tail = (q->norm_head + q->norm_count) % HALO_EVQ_NORMAL_CAPACITY;
    q->norm_buf[tail] = *ev;
    q->norm_count++;
    return HALO_OK;
}

bool halo_evq_pop(halo_event_queue_t *q, halo_event_t *out) {
    if (!q || !out) return false;
    /* Safety/fault high-priority events always preempt normal events. */
    if (q->high_count > 0u) {
        *out = q->high_buf[q->high_head];
        q->high_head = (q->high_head + 1u) % HALO_EVQ_HIGH_CAPACITY;
        q->high_count--;
        return true;
    }
    if (q->norm_count > 0u) {
        *out = q->norm_buf[q->norm_head];
        q->norm_head = (q->norm_head + 1u) % HALO_EVQ_NORMAL_CAPACITY;
        q->norm_count--;
        return true;
    }
    return false;
}

size_t halo_evq_count(const halo_event_queue_t *q) {
    if (!q) return 0u;
    return q->high_count + q->norm_count;
}
