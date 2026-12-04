#include "halo/core/scheduler.h"
#include <string.h>

void halo_sched_init(halo_scheduler_t *s, uint32_t wdt_timeout_ms, uint64_t now_ms) {
    if (!s) return;
    memset(s, 0, sizeof(*s));
    s->wdt_timeout_ms = (wdt_timeout_ms == 0u) ? 5000u : wdt_timeout_ms;
    s->last_wdt_feed_ms = now_ms;
}

halo_status_t halo_sched_register(halo_scheduler_t *s, const char *name,
                                  halo_task_fn_t fn, void *ctx,
                                  uint32_t period_ms, uint64_t now_ms) {
    if (!s || !name || !fn || period_ms == 0u) return HALO_ERR_INVALID_ARG;
    if (s->task_count >= HALO_SCHED_MAX_TASKS) return HALO_ERR_NO_SPACE;
    halo_sched_task_t *t = &s->tasks[s->task_count++];
    t->name = name;
    t->fn = fn;
    t->ctx = ctx;
    t->period_ms = period_ms;
    t->next_run_ms = now_ms + period_ms;
    t->run_count = 0u;
    t->enabled = true;
    return HALO_OK;
}

halo_status_t halo_sched_set_enabled(halo_scheduler_t *s, const char *name, bool enabled) {
    if (!s || !name) return HALO_ERR_INVALID_ARG;
    for (size_t i = 0; i < s->task_count; ++i) {
        if (strcmp(s->tasks[i].name, name) == 0) {
            s->tasks[i].enabled = enabled;
            return HALO_OK;
        }
    }
    return HALO_ERR_NOT_READY;
}

uint32_t halo_sched_tick(halo_scheduler_t *s, uint64_t now_ms) {
    if (!s) return 0u;
    uint32_t executed = 0u;
    for (size_t i = 0; i < s->task_count; ++i) {
        halo_sched_task_t *t = &s->tasks[i];
        if (!t->enabled || now_ms < t->next_run_ms) continue;
        if (now_ms > t->next_run_ms + t->period_ms) {
            s->overrun_count++;
        }
        t->fn(t->ctx, now_ms);
        t->run_count++;
        t->next_run_ms = now_ms + t->period_ms;
        executed++;
    }
    s->last_wdt_feed_ms = now_ms;
    return executed;
}

bool halo_sched_wdt_ok(const halo_scheduler_t *s, uint64_t now_ms) {
    if (!s) return false;
    if (now_ms < s->last_wdt_feed_ms) return true;
    return (now_ms - s->last_wdt_feed_ms) <= s->wdt_timeout_ms;
}
