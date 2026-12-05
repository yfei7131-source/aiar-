#include "halo/core/dfu_mgr.h"
#include <stdio.h>
#include <string.h>

static void hex_from_digest(const uint8_t digest[32], char out_hex[65]) {
    static const char lut[] = "0123456789abcdef";
    for (size_t i = 0; i < 32u; ++i) {
        out_hex[i * 2u] = lut[(digest[i] >> 4) & 0x0Fu];
        out_hex[i * 2u + 1u] = lut[digest[i] & 0x0Fu];
    }
    out_hex[64] = '\0';
}

void halo_dfu_init(halo_dfu_mgr_t *dfu, const halo_board_config_t *cfg) {
    if (!dfu) return;
    memset(dfu, 0, sizeof(*dfu));
    dfu->state = HALO_DFU_IDLE;
    snprintf(dfu->active_slot, sizeof(dfu->active_slot), "ota_0");
    dfu->rollback_armed = true;
    dfu->usbc_physical_transport_verified = cfg ? cfg->usbc_physical_transport_verified : false;
}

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
                               int *proto_err_out) {
    if (!dfu || !bm || !image_sha256) return HALO_ERR_INVALID_ARG;
    if (proto_err_out) *proto_err_out = 0;
    dfu->usbc_physical_transport_verified = cfg ? cfg->usbc_physical_transport_verified : false;

    if (!halo_bat_is_safe_for_ota(bm)) {
        dfu->last_error_code = 1604;
        if (proto_err_out) *proto_err_out = 1604;
        return HALO_ERR_SAFETY_LOCKOUT;
    }
    if (pm && (pm->thermal_state == HALO_THERM_CRITICAL_THROTTLE || pm->thermal_state == HALO_THERM_SHUTDOWN)) {
        dfu->last_error_code = 1402;
        if (proto_err_out) *proto_err_out = 1402;
        return HALO_ERR_SAFETY_LOCKOUT;
    }
    if (image_size_bytes == 0u || strlen(image_sha256) != 64u) {
        dfu->last_error_code = 1002;
        if (proto_err_out) *proto_err_out = 1002;
        return HALO_ERR_INVALID_ARG;
    }
    uint32_t max_slot = cfg ? cfg->max_ota_slot_bytes : 1572864u;
    if (image_size_bytes > max_slot) {
        dfu->last_error_code = 1602;
        if (proto_err_out) *proto_err_out = 1602;
        return HALO_ERR_NO_SPACE;
    }
    if (transport && strcmp(transport, "ble_control") == 0) {
        dfu->last_error_code = 1501;
        if (proto_err_out) *proto_err_out = 1501;
        return HALO_ERR_UNSUPPORTED;
    }

    char slot_name[16] = "ota_1";
    if (hal && hal->usbc.ota_begin) {
        if (hal->usbc.ota_begin(hal->usbc.ctx, image_size_bytes, image_sha256,
                                slot_name, sizeof(slot_name)) != HALO_OK) {
            dfu->last_error_code = 1609;
            if (proto_err_out) *proto_err_out = 1609;
            return HALO_ERR_IO;
        }
    }

    dfu->active_session = true;
    dfu->state = HALO_DFU_PREPARED;
    dfu->expected_size = image_size_bytes;
    dfu->received_bytes = 0u;
    dfu->expected_next_seq = 0u;
    dfu->last_error_code = 0;
    dfu->rollback_armed = true;
    dfu->computed_sha256[0] = '\0';
    halo_sha256_init(&dfu->sha_ctx);

    snprintf(dfu->expected_sha256, sizeof(dfu->expected_sha256), "%s", image_sha256);
    snprintf(dfu->target_slot, sizeof(dfu->target_slot), "%s", slot_name);
    snprintf(dfu->target_version, sizeof(dfu->target_version), "%s",
             (target_version && target_version[0]) ? target_version : "0.0.0-candidate");
    snprintf(dfu->transport, sizeof(dfu->transport), "%s",
             (transport && transport[0]) ? transport : "wifi_media");
    snprintf(dfu->session_id, sizeof(dfu->session_id), "ota-%u-%u",
             (unsigned)session_epoch, (unsigned)req_id);
    return HALO_OK;
}

halo_status_t halo_dfu_write_chunk(halo_dfu_mgr_t *dfu,
                                   const halo_hal_t *hal,
                                   const char *session_id,
                                   uint32_t chunk_seq,
                                   uint32_t offset,
                                   const uint8_t *data,
                                   size_t len,
                                   int *proto_err_out) {
    if (!dfu || !session_id || !data) return HALO_ERR_INVALID_ARG;
    if (proto_err_out) *proto_err_out = 0;

    if (!dfu->active_session || strcmp(dfu->session_id, session_id) != 0) {
        if (proto_err_out) *proto_err_out = 1601;
        return HALO_ERR_NOT_READY;
    }
    if (chunk_seq != dfu->expected_next_seq || offset != dfu->received_bytes) {
        dfu->last_error_code = 1605;
        if (proto_err_out) *proto_err_out = 1605;
        return HALO_ERR_DFU_SEQ;
    }
    if (len == 0u || (uint64_t)dfu->received_bytes + (uint64_t)len > (uint64_t)dfu->expected_size) {
        dfu->last_error_code = 1602;
        if (proto_err_out) *proto_err_out = 1602;
        return HALO_ERR_NO_SPACE;
    }
    if (hal && hal->usbc.ota_write_chunk) {
        if (hal->usbc.ota_write_chunk(hal->usbc.ctx, data, len) != HALO_OK) {
            halo_dfu_abort(dfu, hal, 1609);
            if (proto_err_out) *proto_err_out = 1609;
            return HALO_ERR_IO;
        }
    }

    halo_sha256_update(&dfu->sha_ctx, data, len);
    dfu->received_bytes += (uint32_t)len;
    dfu->expected_next_seq++;
    dfu->state = HALO_DFU_RECEIVING;
    return HALO_OK;
}

halo_status_t halo_dfu_commit(halo_dfu_mgr_t *dfu,
                              const halo_hal_t *hal,
                              const char *session_id,
                              const char *expected_sha256,
                              int *proto_err_out) {
    if (!dfu || !session_id || !expected_sha256) return HALO_ERR_INVALID_ARG;
    if (proto_err_out) *proto_err_out = 0;

    if (!dfu->active_session || strcmp(dfu->session_id, session_id) != 0) {
        if (proto_err_out) *proto_err_out = 1601;
        return HALO_ERR_NOT_READY;
    }

    dfu->state = HALO_DFU_VERIFYING;
    uint8_t digest[32];
    halo_sha256_final(&dfu->sha_ctx, digest);
    hex_from_digest(digest, dfu->computed_sha256);

    bool size_ok = (dfu->received_bytes == dfu->expected_size) && (dfu->received_bytes > 0u);
    bool req_matches_plan = halo_consttime_streq(expected_sha256, dfu->expected_sha256);
    bool bytes_match_plan = halo_consttime_streq(dfu->computed_sha256, dfu->expected_sha256);

    if (!size_ok || !req_matches_plan || !bytes_match_plan) {
        halo_dfu_abort(dfu, hal, 1603);
        if (proto_err_out) *proto_err_out = 1603;
        return HALO_ERR_AUTH;
    }

    if (hal && hal->usbc.ota_commit) {
        if (hal->usbc.ota_commit(hal->usbc.ctx, dfu->expected_sha256) != HALO_OK) {
            halo_dfu_abort(dfu, hal, 1609);
            if (proto_err_out) *proto_err_out = 1609;
            return HALO_ERR_IO;
        }
    }

    dfu->active_session = false;
    dfu->rollback_armed = true;
    dfu->last_error_code = 0;
    dfu->state = HALO_DFU_READY_TO_REBOOT;
    snprintf(dfu->active_slot, sizeof(dfu->active_slot), "%s", dfu->target_slot);
    return HALO_OK;
}

halo_status_t halo_dfu_confirm_boot(halo_dfu_mgr_t *dfu,
                                    const halo_hal_t *hal,
                                    char *active_slot_out,
                                    size_t cap) {
    if (!dfu || !active_slot_out || cap == 0u) return HALO_ERR_INVALID_ARG;
    if (hal && hal->usbc.ota_confirm_boot) {
        (void)hal->usbc.ota_confirm_boot(hal->usbc.ctx, dfu->active_slot, sizeof(dfu->active_slot));
    }
    snprintf(active_slot_out, cap, "%s", dfu->active_slot);
    if (dfu->state == HALO_DFU_READY_TO_REBOOT ||
        dfu->state == HALO_DFU_PENDING_CONFIRM ||
        dfu->state == HALO_DFU_ROLLBACK_ARMED) {
        dfu->state = HALO_DFU_IDLE;
    }
    return HALO_OK;
}

void halo_dfu_abort(halo_dfu_mgr_t *dfu, const halo_hal_t *hal, int err_code) {
    if (!dfu) return;
    if (hal && hal->usbc.ota_abort) {
        (void)hal->usbc.ota_abort(hal->usbc.ctx);
    }
    dfu->active_session = false;
    dfu->rollback_armed = true;
    dfu->last_error_code = err_code;
    dfu->state = HALO_DFU_FAILED_RECOVERED;
}

const char *halo_dfu_state_name(halo_dfu_state_t st) {
    switch (st) {
        case HALO_DFU_IDLE: return "IDLE";
        case HALO_DFU_PREPARED: return "PREPARED";
        case HALO_DFU_RECEIVING: return "RECEIVING";
        case HALO_DFU_VERIFYING: return "VERIFYING";
        case HALO_DFU_READY_TO_REBOOT: return "READY_TO_REBOOT";
        case HALO_DFU_PENDING_CONFIRM: return "PENDING_CONFIRM";
        case HALO_DFU_ROLLBACK_ARMED: return "ROLLBACK_ARMED";
        case HALO_DFU_FAILED_RECOVERED: return "FAILED_RECOVERED";
        default: return "FAILED_RECOVERED";
    }
}
