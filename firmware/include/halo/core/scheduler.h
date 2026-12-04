#ifndef ZYD_HALO_SCHEDULER_H
#define ZYD_HALO_SCHEDULER_H

#include "halo/hal/hal_types.h"

#ifdef __cplusplus
extern "C" {
#endif

#define HALO_SCHED_MAX_TASKS 12u

typedef void (*halo_task_fn_t)(void *ctx, uint64_t now_ms);

typedef struct {
    const char *name;
    halo_task_fn_t fn;
    void *ctx;
    uint32_t period_ms;
    uint64_t next_run_ms;
    uint32_t run_count;
    bool enabled;
} halo_sched_task_t;

typedef struct {
    halo_sched_task_t tasks[HALO_SCHED_MAX_TASKS];
    size_t task_count;
    uint64_t last_wdt_feed_ms;
    uint32_t wdt_timeout_ms;
    uint32_t overrun_count;
} halo_scheduler_t;

void halo_sched_init(halo_scheduler_t *s, uint32_t wdt_timeout_ms, uint64_t now_ms);
halo_status_t halo_sched_register(halo_scheduler_t *s, const char *name,
                                  halo_task_fn_t fn, void *ctx,
                                  uint32_t period_ms, uint64_t now_ms);
halo_status_t halo_sched_set_enabled(halo_scheduler_t *s, const char *name, bool enabled);
uint32_t halo_sched_tick(halo_scheduler_t *s, uint64_t now_ms);
bool halo_sched_wdt_ok(const halo_scheduler_t *s, uint64_t now_ms);

#ifdef __cplusplus
}
#endif

#endif /* ZYD_HALO_SCHEDULER_H */
