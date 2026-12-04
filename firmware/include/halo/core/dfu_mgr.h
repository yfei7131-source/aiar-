#ifndef ZYD_HALO_DFU_MGR_H
#define ZYD_HALO_DFU_MGR_H

#include "halo/bsp/bsp_board_config.h"
#include "halo/core/battery_mgr.h"
#include "halo/core/power_mgr.h"
#include "halo/core/sha256_hmac.h"
#include "halo/hal/hal_interfaces.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
    halo_dfu_state_t state;
    bool active_session;
    char session_id[32];
    char active_slot[16];
    char target_slot[16];
    char target_version[32];
    char transport[24];

    uint32_t expected_size;
    uint32_t received_bytes;
    uint32_t expected_next_seq;
    char expected_sha256[65];
    char computed_sha256[65];
    halo_sha256_ctx_t sha_ctx;

    bool rollback_armed;
    int last_error_code;
    bool usbc_physical_transport_verified; /* Always false until EVT real hardware verification */
} halo_dfu_mgr_t;

void halo_dfu_init(halo_dfu_mgr_t *dfu, const halo_board_config_t *cfg);

halo_status_t halo_dfu_prepare(halo_dfu_mgr_t *dfu,
                               const halo_board_config_t *cfg,
                               const halo_hal_t *hal,
                               const halo_battery_mgr_t *bm,
                               const halo_power_mgr_t *pm,
                               uint32_t session_epoch,
                               uint32_t req_id,
                               const char *target_version,
                               const char *transport,
                               uint32_t image_size_bytes,
                               const char *image_sha256,
                               int *proto_err_out);

halo_status_t halo_dfu_write_chunk(halo_dfu_mgr_t *dfu,
                                   const halo_hal_t *hal,
                                   const char *session_id,
                                   uint32_t chunk_seq,
                                   uint32_t offset,
                                   const uint8_t *data,
                                   size_t len,
                                   int *proto_err_out);

halo_status_t halo_dfu_commit(halo_dfu_mgr_t *dfu,
                              const halo_hal_t *hal,
                              const char *session_id,
                              const char *expected_sha256,
                              int *proto_err_out);

halo_status_t halo_dfu_confirm_boot(halo_dfu_mgr_t *dfu,
                                    const halo_hal_t *hal,
                                    char *active_slot_out,
                                    size_t cap);

void halo_dfu_abort(halo_dfu_mgr_t *dfu, const halo_hal_t *hal, int err_code);
const char *halo_dfu_state_name(halo_dfu_state_t st);

#ifdef __cplusplus
}
#endif

#endif /* ZYD_HALO_DFU_MGR_H */
