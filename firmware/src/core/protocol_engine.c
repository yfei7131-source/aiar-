#include "halo/core/protocol_engine.h"
#include "halo/core/sha256_hmac.h"
#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* ---- Minimal strict JSON validator & field extractor (malloc-free C11) ---- */

static const char *skip_ws(const char *p, const char *end) {
    while (p < end && (*p == ' ' || *p == '\t' || *p == '\r' || *p == '\n')) p++;
    return p;
}

static const char *parse_json_value(const char *p, const char *end, int depth);

static const char *parse_json_string(const char *p, const char *end) {
    if (p >= end || *p != '"') return NULL;
    p++;
    while (p < end) {
        if (*p == '\\') {
            p++;
            if (p >= end) return NULL;
            p++;
            continue;
        }
        if (*p == '"') return p + 1;
        if ((unsigned char)*p < 0x20u) return NULL;
        p++;
    }
    return NULL;
}

static const char *parse_json_object(const char *p, const char *end, int depth) {
    if (depth > 16 || p >= end || *p != '{') return NULL;
    p = skip_ws(p + 1, end);
    if (p < end && *p == '}') return p + 1;
    while (p < end) {
        p = parse_json_string(p, end);
        if (!p) return NULL;
        p = skip_ws(p, end);
        if (p >= end || *p != ':') return NULL;
        p = skip_ws(p + 1, end);
        p = parse_json_value(p, end, depth + 1);
        if (!p) return NULL;
        p = skip_ws(p, end);
        if (p < end && *p == ',') {
            p = skip_ws(p + 1, end);
            continue;
        }
        if (p < end && *p == '}') return p + 1;
        return NULL;
    }
    return NULL;
}

static const char *parse_json_array(const char *p, const char *end, int depth) {
    if (depth > 16 || p >= end || *p != '[') return NULL;
    p = skip_ws(p + 1, end);
    if (p < end && *p == ']') return p + 1;
    while (p < end) {
        p = parse_json_value(p, end, depth + 1);
        if (!p) return NULL;
        p = skip_ws(p, end);
        if (p < end && *p == ',') {
            p = skip_ws(p + 1, end);
            continue;
        }
        if (p < end && *p == ']') return p + 1;
        return NULL;
    }
    return NULL;
}

static const char *parse_json_value(const char *p, const char *end, int depth) {
    p = skip_ws(p, end);
    if (p >= end) return NULL;
    if (*p == '"') return parse_json_string(p, end);
    if (*p == '{') return parse_json_object(p, end, depth);
    if (*p == '[') return parse_json_array(p, end, depth);
    if ((end - p >= 4) && memcmp(p, "true", 4) == 0) return p + 4;
    if ((end - p >= 5) && memcmp(p, "false", 5) == 0) return p + 5;
    if ((end - p >= 4) && memcmp(p, "null", 4) == 0) return p + 4;
    if (*p == '-' || isdigit((unsigned char)*p)) {
        if (*p == '-') p++;
        if (p >= end || !isdigit((unsigned char)*p)) return NULL;
        while (p < end && isdigit((unsigned char)*p)) p++;
        if (p < end && *p == '.') {
            p++;
            if (p >= end || !isdigit((unsigned char)*p)) return NULL;
            while (p < end && isdigit((unsigned char)*p)) p++;
        }
        if (p < end && (*p == 'e' || *p == 'E')) {
            p++;
            if (p < end && (*p == '+' || *p == '-')) p++;
            if (p >= end || !isdigit((unsigned char)*p)) return NULL;
            while (p < end && isdigit((unsigned char)*p)) p++;
        }
        return p;
    }
    return NULL;
}

static bool json_validate_object(const char *buf, size_t len) {
    const char *end = buf + len;
    const char *p = skip_ws(buf, end);
    if (p >= end || *p != '{') return false;
    p = parse_json_object(p, end, 0);
    if (!p) return false;
    p = skip_ws(p, end);
    return p == end;
}

/* Finds direct child key inside a JSON object span [obj_start, obj_end). */
static bool json_find_key(const char *obj_start, const char *obj_end,
                          const char *key, const char **val_start, const char **val_end) {
    size_t klen = strlen(key);
    const char *p = skip_ws(obj_start, obj_end);
    if (p >= obj_end || *p != '{') return false;
    p = skip_ws(p + 1, obj_end);
    if (p < obj_end && *p == '}') return false;

    while (p < obj_end) {
        if (*p != '"') return false;
        const char *ks = p + 1;
        const char *ke = parse_json_string(p, obj_end);
        if (!ke) return false;
        size_t cur_klen = (size_t)((ke - 1) - ks);
        p = skip_ws(ke, obj_end);
        if (p >= obj_end || *p != ':') return false;
        p = skip_ws(p + 1, obj_end);
        const char *vs = p;
        const char *ve = parse_json_value(p, obj_end, 0);
        if (!ve) return false;
        if (cur_klen == klen && memcmp(ks, key, klen) == 0) {
            *val_start = vs;
            *val_end = ve;
            return true;
        }
        p = skip_ws(ve, obj_end);
        if (p < obj_end && *p == ',') {
            p = skip_ws(p + 1, obj_end);
            continue;
        }
        break;
    }
    return false;
}

static bool json_get_string(const char *os, const char *oe, const char *key, char *out, size_t cap) {
    const char *vs = NULL, *ve = NULL;
    if (!json_find_key(os, oe, key, &vs, &ve)) return false;
    if (ve - vs < 2 || *vs != '"' || *(ve - 1) != '"') return false;
    size_t n = 0;
    for (const char *p = vs + 1; p < ve - 1 && n + 1 < cap; ++p) {
        if (*p == '\\' && p + 1 < ve - 1) {
            p++;
            out[n++] = *p;
        } else {
            out[n++] = *p;
        }
    }
    out[n] = '\0';
    return true;
}

static bool json_get_uint64(const char *os, const char *oe, const char *key, uint64_t *out) {
    const char *vs = NULL, *ve = NULL;
    if (!json_find_key(os, oe, key, &vs, &ve)) return false;
    if (vs >= ve || !isdigit((unsigned char)*vs)) return false;
    uint64_t v = 0;
    for (const char *p = vs; p < ve; ++p) {
        if (!isdigit((unsigned char)*p)) return false;
        v = v * 10u + (uint64_t)(*p - '0');
    }
    *out = v;
    return true;
}

static bool json_get_bool(const char *os, const char *oe, const char *key, bool *out) {
    const char *vs = NULL, *ve = NULL;
    if (!json_find_key(os, oe, key, &vs, &ve)) return false;
    if (ve - vs == 4 && memcmp(vs, "true", 4) == 0) { *out = true; return true; }
    if (ve - vs == 5 && memcmp(vs, "false", 5) == 0) { *out = false; return true; }
    return false;
}

static bool json_array_contains_str(const char *os, const char *oe, const char *key, const char *needle) {
    const char *vs = NULL, *ve = NULL;
    if (!json_find_key(os, oe, key, &vs, &ve)) return false;
    if (vs >= ve || *vs != '[') return false;
    size_t nlen = strlen(needle);
    const char *p = skip_ws(vs + 1, ve);
    while (p < ve && *p != ']') {
        if (*p == '"') {
            const char *se = parse_json_string(p, ve);
            if (!se) return false;
            if ((size_t)((se - 1) - (p + 1)) == nlen && memcmp(p + 1, needle, nlen) == 0) {
                return true;
            }
            p = skip_ws(se, ve);
        } else {
            p = parse_json_value(p, ve, 0);
            if (!p) return false;
            p = skip_ws(p, ve);
        }
        if (p < ve && *p == ',') p = skip_ws(p + 1, ve);
    }
    return false;
}

static size_t base64_decoded_len(const char *b64) {
    size_t len = strlen(b64);
    if (len == 0u || (len % 4u) != 0u) return (size_t)-1;
    size_t pad = 0u;
    if (len >= 1u && b64[len - 1u] == '=') pad++;
    if (len >= 2u && b64[len - 2u] == '=') pad++;
    for (size_t i = 0; i < len - pad; ++i) {
        char c = b64[i];
        bool ok = (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') ||
                  (c >= '0' && c <= '9') || c == '+' || c == '/';
        if (!ok) return (size_t)-1;
    }
    return (len / 4u) * 3u - pad;
}

/* ---- Error Name Lookup (Synced with DEVICE_PROTOCOL.json v1.0.0) ---- */
static const char *proto_err_name(int code, bool *retryable_out) {
    bool retry = false;
    const char *name = "ERR_UNKNOWN";
    switch (code) {
        case 1001: name = "ERR_MALFORMED_FRAME"; break;
        case 1002: name = "ERR_INVALID_FIELD"; break;
        case 1003: name = "ERR_PROTOCOL_VERSION_UNSUPPORTED"; break;
        case 1004: name = "ERR_UNSUPPORTED_OP"; break;
        case 1005: name = "ERR_CHANNEL_NOT_ALLOWED"; break;
        case 1006: name = "ERR_PAYLOAD_TOO_LARGE"; break;
        case 1101: name = "ERR_AUTH_REQUIRED"; break;
        case 1102: name = "ERR_AUTH_FAILED"; retry = true; break;
        case 1103: name = "ERR_AUTH_NONCE_INVALID"; retry = true; break;
        case 1104: name = "ERR_STALE_SESSION_EPOCH"; retry = true; break;
        case 1105: name = "ERR_SESSION_EXPIRED"; retry = true; break;
        case 1201: name = "ERR_INVALID_STATE"; retry = true; break;
        case 1202: name = "ERR_DEVICE_BUSY"; retry = true; break;
        case 1203: name = "ERR_DUPLICATE_REQUEST_ID"; break;
        case 1204: name = "ERR_QUEUE_FULL"; retry = true; break;
        case 1301: name = "ERR_NO_CONSENT"; break;
        case 1302: name = "ERR_PRIVACY_UNVERIFIED"; break;
        case 1303: name = "ERR_PAIRING_WINDOW_REQUIRED"; retry = true; break;
        case 1401: name = "ERR_LOW_BATTERY_LOCKOUT"; retry = true; break;
        case 1402: name = "ERR_THERMAL_THROTTLED"; retry = true; break;
        case 1403: name = "ERR_WET_STATE_FAULT"; break;
        case 1404: name = "ERR_HW_BATTERY_PROTECTION"; break;
        case 1405: name = "ERR_POWER_MODE_LOCKED"; break;
        case 1501: name = "ERR_CHANNEL_BANDWIDTH_EXCEEDED"; break;
        case 1502: name = "ERR_MEDIA_SESSION_NOT_OPEN"; retry = true; break;
        case 1503: name = "ERR_CAMERA_FAILED"; retry = true; break;
        case 1504: name = "ERR_AUDIO_STREAM_NOT_FOUND"; break;
        case 1505: name = "ERR_WIFI_START_FAILED"; retry = true; break;
        case 1601: name = "ERR_OTA_NOT_PREPARED"; break;
        case 1602: name = "ERR_OTA_IMAGE_TOO_LARGE"; break;
        case 1603: name = "ERR_OTA_DIGEST_MISMATCH"; retry = true; break;
        case 1604: name = "ERR_OTA_LOW_BATTERY"; retry = true; break;
        default: break;
    }
    if (retryable_out) *retryable_out = retry;
    return name;
}

static size_t write_err(halo_proto_engine_t *pe, const char *channel, uint32_t req_id,
                        const char *op, uint64_t now_ms, int code, const char *msg,
                        char *out, size_t cap) {
    bool retry = false;
    const char *ename = proto_err_name(code, &retry);
    pe->seq_out++;
    char sess_buf[64];
    if (pe->authenticated && pe->session_id[0] != '\0') {
        snprintf(sess_buf, sizeof(sess_buf), "\"%s\"", pe->session_id);
    } else {
        snprintf(sess_buf, sizeof(sess_buf), "null");
    }
    int n = snprintf(
        out, cap,
        "{\"protocol_version\":\"%s\",\"msg_type\":\"response\",\"channel\":\"%s\","
        "\"request_id\":%u,\"seq\":%u,\"session_id\":%s,\"session_epoch\":%u,"
        "\"timestamp_ms\":%llu,\"op\":\"%s\",\"status\":\"error\",\"payload\":{},"
        "\"error\":{\"code\":%d,\"name\":\"%s\",\"retryable\":%s,\"retry_after_ms\":%u,\"message\":\"%s\",\"details\":{}}}",
        HALO_PROTO_VERSION, channel ? channel : "ble_control",
        (unsigned)req_id, (unsigned)pe->seq_out, sess_buf, (unsigned)pe->session_epoch,
        (unsigned long long)now_ms, op ? op : "",
        code, ename, retry ? "true" : "false", retry ? 1000u : 0u, msg ? msg : ename
    );
    return (n > 0 && (size_t)n < cap) ? (size_t)n : 0u;
}

static size_t write_ok(halo_proto_engine_t *pe, const char *channel, uint32_t req_id,
                       const char *op, uint64_t now_ms, const char *payload_json,
                       char *out, size_t cap) {
    pe->seq_out++;
    char sess_buf[64];
    if (pe->authenticated && pe->session_id[0] != '\0') {
        snprintf(sess_buf, sizeof(sess_buf), "\"%s\"", pe->session_id);
    } else {
        snprintf(sess_buf, sizeof(sess_buf), "null");
    }
    int n = snprintf(
        out, cap,
        "{\"protocol_version\":\"%s\",\"msg_type\":\"response\",\"channel\":\"%s\","
        "\"request_id\":%u,\"seq\":%u,\"session_id\":%s,\"session_epoch\":%u,"
        "\"timestamp_ms\":%llu,\"op\":\"%s\",\"status\":\"ok\",\"payload\":%s,\"error\":null}",
        HALO_PROTO_VERSION, channel, (unsigned)req_id, (unsigned)pe->seq_out,
        sess_buf, (unsigned)pe->session_epoch, (unsigned long long)now_ms, op,
        payload_json ? payload_json : "{}"
    );
    return (n > 0 && (size_t)n < cap) ? (size_t)n : 0u;
}

static bool is_nonce_used(const halo_proto_engine_t *pe, const char *nonce) {
    for (size_t i = 0; i < pe->used_nonce_count; ++i) {
        if (strcmp(pe->used_nonces[i], nonce) == 0) return true;
    }
    return false;
}

static void mark_nonce_used(halo_proto_engine_t *pe, const char *nonce) {
    snprintf(pe->used_nonces[pe->used_nonce_head], 33u, "%s", nonce);
    pe->used_nonce_head = (pe->used_nonce_head + 1u) % HALO_PROTO_USED_NONCE_CAP;
    if (pe->used_nonce_count < HALO_PROTO_USED_NONCE_CAP) pe->used_nonce_count++;
}

static bool check_and_record_req_id(halo_proto_engine_t *pe, uint32_t req_id) {
    if (req_id == 0u) return true;
    for (size_t i = 0; i < pe->recent_req_count; ++i) {
        if (pe->recent_req_ids[i] == req_id) return false;
    }
    pe->recent_req_ids[pe->recent_req_head] = req_id;
    pe->recent_req_head = (pe->recent_req_head + 1u) % HALO_PROTO_DEDUP_CAP;
    if (pe->recent_req_count < HALO_PROTO_DEDUP_CAP) pe->recent_req_count++;
    return true;
}

static void revoke_media_internal(halo_proto_engine_t *pe, const halo_hal_t *hal, halo_power_mgr_t *pm) {
    if (pe->has_frame && hal && hal->camera.release_frame) {
        (void)hal->camera.release_frame(hal->camera.ctx, pe->active_frame.frame_id);
    }
    pe->has_frame = false;
    memset(&pe->active_frame, 0, sizeof(pe->active_frame));
    if (pe->media_active && hal && hal->wireless.wifi_stop_media_ap) {
        (void)hal->wireless.wifi_stop_media_ap(hal->wireless.ctx);
    }
    pe->media_active = false;
    memset(&pe->wifi_info, 0, sizeof(pe->wifi_info));
    pe->media_expires_at_ms = 0u;
    if (pm && pm->current_mode == HALO_PMODE_M1_A0_WIFI4) {
        pm->current_mode = HALO_PMODE_M0_A0_IDLE;
    }
}

void halo_proto_init(halo_proto_engine_t *pe, const char *device_id, const char *shared_secret) {
    if (!pe) return;
    memset(pe, 0, sizeof(*pe));
    snprintf(pe->device_id, sizeof(pe->device_id), "%s", device_id ? device_id : "zyd-halo-a0-fw-001");
    snprintf(pe->firmware_version, sizeof(pe->firmware_version), "0.1.0-a0-c11");
    snprintf(pe->shared_secret, sizeof(pe->shared_secret), "%s",
             shared_secret ? shared_secret : "zyd-halo-a0-sim-dev-secret-do-not-use-in-prod");
    pe->session_epoch = 1u;
}

void halo_proto_on_disconnect(halo_proto_engine_t *pe, const halo_hal_t *hal,
                              halo_fsm_t *fsm, halo_power_mgr_t *pm, uint64_t now_ms) {
    if (!pe) return;
    revoke_media_internal(pe, hal, pm);
    memset(pe->voice_streams, 0, sizeof(pe->voice_streams));
    pe->authenticated = false;
    pe->session_id[0] = '\0';
    pe->has_pending_nonce = false;
    pe->recent_req_count = 0u;
    pe->recent_req_head = 0u;
    pe->session_epoch++;
    if (fsm && fsm->state == HALO_STATE_ACTIVE) {
        (void)halo_fsm_transition(fsm, HALO_STATE_STANDBY, now_ms);
    }
}

void halo_proto_open_pairing_window(halo_proto_engine_t *pe, uint64_t now_ms, uint32_t duration_ms) {
    if (!pe) return;
    pe->pairing_window_until_ms = now_ms + duration_ms;
}

void halo_proto_revoke_consent_and_media(halo_proto_engine_t *pe, const halo_hal_t *hal,
                                         halo_power_mgr_t *pm) {
    if (!pe) return;
    pe->privacy_consent_camera = false;
    pe->privacy_consent_mic = false;
    revoke_media_internal(pe, hal, pm);
    memset(pe->voice_streams, 0, sizeof(pe->voice_streams));
}

void halo_proto_tick(halo_proto_engine_t *pe, const halo_hal_t *hal, halo_power_mgr_t *pm, uint64_t now_ms) {
    if (!pe) return;
    if (pe->media_active && now_ms >= pe->media_expires_at_ms) {
        revoke_media_internal(pe, hal, pm);
    }
    if (pe->has_frame && now_ms >= pe->frame_expires_at_ms) {
        if (hal && hal->camera.release_frame) {
            (void)hal->camera.release_frame(hal->camera.ctx, pe->active_frame.frame_id);
        }
        pe->has_frame = false;
    }
}

static int safety_gate_for_high_power(const halo_battery_mgr_t *bm, const halo_power_mgr_t *pm) {
    if (bm->wet_cutoff_left || bm->wet_cutoff_right) return 1403;
    if (bm->any_hw_prot_tripped) return 1404;
    if (bm->low_battery_latched) return 1401;
    if (pm->thermal_state == HALO_THERM_CRITICAL_THROTTLE || pm->thermal_state == HALO_THERM_SHUTDOWN) return 1402;
    return 0;
}

size_t halo_proto_handle_json(halo_proto_engine_t *pe,
                              const halo_board_config_t *cfg,
                              const halo_hal_t *hal,
                              halo_fsm_t *fsm,
                              halo_battery_mgr_t *bm,
                              halo_power_mgr_t *pm,
                              const char *in_json,
                              size_t in_len,
                              char *out_json,
                              size_t out_cap) {
    uint64_t now_ms = (hal && hal->time.now_ms) ? hal->time.now_ms(hal->time.ctx) : 0u;
    halo_proto_tick(pe, hal, pm, now_ms);

    if (!in_json || in_len == 0u) {
        return write_err(pe, "ble_control", 0u, "", now_ms, 1001, "Empty frame", out_json, out_cap);
    }
    if (in_len > HALO_PROTO_BLE_MAX_ENVELOPE) {
        return write_err(pe, "ble_control", 0u, "", now_ms, 1006, "Envelope exceeds 2048B limit", out_json, out_cap);
    }
    if (!json_validate_object(in_json, in_len)) {
        return write_err(pe, "ble_control", 0u, "", now_ms, 1001, "Malformed JSON frame", out_json, out_cap);
    }

    const char *os = in_json;
    const char *oe = in_json + in_len;

    char pver[16] = {0}, mtype[16] = {0}, chan[24] = {0}, op[48] = {0};
    if (!json_get_string(os, oe, "protocol_version", pver, sizeof(pver)) ||
        !json_get_string(os, oe, "msg_type", mtype, sizeof(mtype)) ||
        !json_get_string(os, oe, "channel", chan, sizeof(chan)) ||
        !json_get_string(os, oe, "op", op, sizeof(op))) {
        return write_err(pe, chan[0] ? chan : "ble_control", 0u, op, now_ms, 1002,
                         "Missing required envelope field", out_json, out_cap);
    }
    uint64_t req_id64 = 0u;
    (void)json_get_uint64(os, oe, "request_id", &req_id64);
    uint32_t req_id = (uint32_t)req_id64;

    if (strcmp(mtype, "request") != 0) {
        return write_err(pe, chan, req_id, op, now_ms, 1002, "msg_type must be request", out_json, out_cap);
    }
    if (strcmp(chan, "ble_control") != 0 && strcmp(chan, "wifi_media") != 0 && strcmp(chan, "usbc_maintenance") != 0) {
        return write_err(pe, chan, req_id, op, now_ms, 1005, "Unsupported channel", out_json, out_cap);
    }
    if (atoi(pver) != 1) {
        return write_err(pe, chan, req_id, op, now_ms, 1003, "Unsupported protocol major version", out_json, out_cap);
    }

    const char *ps = "{}", *pe_end = ps + 2;
    if (json_find_key(os, oe, "payload", &ps, &pe_end)) {
        if (*ps != '{') {
            return write_err(pe, chan, req_id, op, now_ms, 1002, "payload must be object", out_json, out_cap);
        }
    }

    /* ---- 1. Unauthenticated ops: hello, auth.challenge, auth.verify ---- */
    if (strcmp(op, "hello") == 0) {
        char cid[65] = {0}, min_v[16] = "1.0.0", max_v[16] = "1.0.0";
        if (!json_get_string(ps, pe_end, "client_id", cid, sizeof(cid)) || cid[0] == '\0') {
            return write_err(pe, chan, req_id, op, now_ms, 1002, "hello requires client_id", out_json, out_cap);
        }
        (void)json_get_string(ps, pe_end, "min_protocol_version", min_v, sizeof(min_v));
        (void)json_get_string(ps, pe_end, "max_protocol_version", max_v, sizeof(max_v));
        if (!(atoi(min_v) <= 1 && atoi(max_v) >= 1)) {
            return write_err(pe, chan, req_id, op, now_ms, 1003, "Protocol version range incompatible", out_json, out_cap);
        }
        snprintf(pe->client_id, sizeof(pe->client_id), "%s", cid);
        char pay[512];
        snprintf(pay, sizeof(pay),
                 "{\"device_id\":\"%s\",\"firmware_version\":\"%s\",\"hardware_stage\":\"A0_UNFROZEN_CANDIDATE\","
                 "\"hardware_frozen\":%s,\"negotiated_version\":\"%s\",\"session_epoch\":%u,\"auth_required\":true,"
                 "\"granted_features\":[\"a0_voice\",\"a0_camera_wifi\",\"a0_4bat_telemetry\",\"a0_usbc_maintenance\"],"
                 "\"channel_limits\":{\"ble_max_envelope_bytes\":%u,\"ble_max_audio_kbps\":%u,\"wifi_max_chunk_bytes\":%u}}",
                 pe->device_id, pe->firmware_version,
                 (cfg && cfg->pins_frozen) ? "true" : "false",
                 HALO_PROTO_VERSION, (unsigned)pe->session_epoch,
                 (unsigned)HALO_PROTO_BLE_MAX_ENVELOPE,
                 (unsigned)HALO_PROTO_BLE_MAX_AUDIO_KBPS,
                 (unsigned)HALO_PROTO_WIFI_MAX_CHUNK);
        return write_ok(pe, chan, req_id, op, now_ms, pay, out_json, out_cap);
    }

    if (strcmp(op, "auth.challenge") == 0) {
        char cid[65] = {0};
        if (!json_get_string(ps, pe_end, "client_id", cid, sizeof(cid)) || cid[0] == '\0') {
            return write_err(pe, chan, req_id, op, now_ms, 1002, "auth.challenge requires client_id", out_json, out_cap);
        }
        pe->nonce_counter++;
        char seed[128], full_hash[65];
        snprintf(seed, sizeof(seed), "%s|%u|%llu|%u", pe->device_id, (unsigned)pe->session_epoch,
                 (unsigned long long)now_ms, (unsigned)pe->nonce_counter);
        halo_sha256_hex((const uint8_t *)seed, strlen(seed), full_hash);
        memcpy(pe->pending_nonce, full_hash, 32u);
        pe->pending_nonce[32] = '\0';
        snprintf(pe->pending_client, sizeof(pe->pending_client), "%s", cid);
        pe->pending_nonce_exp_ms = now_ms + 5000u;
        pe->has_pending_nonce = true;

        char pay[256];
        snprintf(pay, sizeof(pay),
                 "{\"nonce\":\"%s\",\"key_id\":\"sim-default-k1\",\"algorithm\":\"HMAC-SHA256\",\"expires_in_ms\":5000}",
                 pe->pending_nonce);
        return write_ok(pe, chan, req_id, op, now_ms, pay, out_json, out_cap);
    }

    if (strcmp(op, "auth.verify") == 0) {
        char cid[65] = {0}, nonce[40] = {0}, proof[72] = {0};
        if (!json_get_string(ps, pe_end, "client_id", cid, sizeof(cid)) ||
            !json_get_string(ps, pe_end, "nonce", nonce, sizeof(nonce)) ||
            !json_get_string(ps, pe_end, "proof_hmac", proof, sizeof(proof))) {
            return write_err(pe, chan, req_id, op, now_ms, 1002, "Missing auth.verify fields", out_json, out_cap);
        }
        if (is_nonce_used(pe, nonce)) {
            return write_err(pe, chan, req_id, op, now_ms, 1103, "Nonce already consumed", out_json, out_cap);
        }
        if (!pe->has_pending_nonce || strcmp(pe->pending_nonce, nonce) != 0 ||
            strcmp(pe->pending_client, cid) != 0 || now_ms > pe->pending_nonce_exp_ms) {
            return write_err(pe, chan, req_id, op, now_ms, 1103, "Invalid or expired nonce", out_json, out_cap);
        }
        pe->has_pending_nonce = false;
        mark_nonce_used(pe, nonce);

        char msg[160], expected[65];
        snprintf(msg, sizeof(msg), "%s|%s|%s", nonce, cid, HALO_PROTO_VERSION);
        halo_hmac_sha256_hex(pe->shared_secret, msg, expected);
        if (!halo_consttime_streq(expected, proof)) {
            return write_err(pe, chan, req_id, op, now_ms, 1102, "HMAC verification failed", out_json, out_cap);
        }

        pe->authenticated = true;
        snprintf(pe->client_id, sizeof(pe->client_id), "%s", cid);
        snprintf(pe->session_id, sizeof(pe->session_id), "sess-%u-%08x",
                 (unsigned)pe->session_epoch, (unsigned)(pe->nonce_counter * 2654435761u));
        char pay[256];
        snprintf(pay, sizeof(pay),
                 "{\"authenticated\":true,\"session_id\":\"%s\",\"session_epoch\":%u,\"session_ttl_ms\":3600000}",
                 pe->session_id, (unsigned)pe->session_epoch);
        return write_ok(pe, chan, req_id, op, now_ms, pay, out_json, out_cap);
    }

    /* ---- 2. Authentication, Epoch & Idempotency Gates ---- */
    if (!pe->authenticated) {
        return write_err(pe, chan, req_id, op, now_ms, 1101, "Authentication required", out_json, out_cap);
    }
    uint64_t req_epoch = 0u;
    if (!json_get_uint64(os, oe, "session_epoch", &req_epoch) || (uint32_t)req_epoch != pe->session_epoch) {
        return write_err(pe, chan, req_id, op, now_ms, 1104, "Stale session_epoch", out_json, out_cap);
    }
    if (!check_and_record_req_id(pe, req_id)) {
        return write_err(pe, chan, req_id, op, now_ms, 1203, "Duplicate request_id", out_json, out_cap);
    }

    /* ---- 3. Authenticated Operations ---- */
    if (strcmp(op, "session.heartbeat") == 0) {
        char pay[192];
        snprintf(pay, sizeof(pay),
                 "{\"device_uptime_ms\":%llu,\"fsm_state\":\"%s\",\"session_epoch\":%u,\"next_heartbeat_ms\":5000}",
                 (unsigned long long)now_ms, halo_fsm_state_name(fsm->state), (unsigned)pe->session_epoch);
        return write_ok(pe, chan, req_id, op, now_ms, pay, out_json, out_cap);
    }

    if (strcmp(op, "session.disconnect") == 0) {
        bool was_media = pe->media_active;
        halo_proto_on_disconnect(pe, hal, fsm, pm, now_ms);
        char pay[128];
        snprintf(pay, sizeof(pay), "{\"disconnected\":true,\"media_session_revoked\":%s}",
                 was_media ? "true" : "false");
        return write_ok(pe, chan, req_id, op, now_ms, pay, out_json, out_cap);
    }

    if (strcmp(op, "device.status.get") == 0) {
        bool priv_ok = (hal && hal->camera.is_privacy_interlock_verified)
                           ? hal->camera.is_privacy_interlock_verified(hal->camera.ctx)
                           : false;
        uint64_t pair_rem = (pe->pairing_window_until_ms > now_ms) ? (pe->pairing_window_until_ms - now_ms) : 0u;
        char cells_json[1024];
        size_t pos = 0u;
        pos += (size_t)snprintf(cells_json + pos, sizeof(cells_json) - pos, "[");
        for (int i = 0; i < HALO_CELL_COUNT; ++i) {
            const halo_cell_sample_t *c = &bm->cells[i];
            pos += (size_t)snprintf(
                cells_json + pos, sizeof(cells_json) - pos,
                "%s{\"slot\":\"%s\",\"role\":\"%s\",\"present\":%s,\"voltage_mv\":%u,"
                "\"current_ma\":%d,\"soc_pct\":%u,\"temp_c_x10\":%d,\"chemistry_max_mv\":%u,"
                "\"charging\":%s,\"hw_prot_flags\":%u}",
                (i > 0) ? "," : "",
                halo_bat_slot_name((halo_cell_slot_t)i),
                (c->role == HALO_CELL_ROLE_BASE) ? "base" : "detachable",
                c->present ? "true" : "false",
                (unsigned)c->voltage_mv, (int)c->current_ma, (unsigned)c->soc_pct,
                (int)c->temp_c_x10, (unsigned)c->chemistry_max_mv,
                c->charging ? "true" : "false", (unsigned)c->hw_prot_flags
            );
        }
        snprintf(cells_json + pos, sizeof(cells_json) - pos, "]");

        char pay[2048];
        snprintf(
            pay, sizeof(pay),
            "{\"fsm_state\":\"%s\",\"uptime_ms\":%llu,\"power_mode\":\"%s\",\"power_budget_mw\":%u,"
            "\"privacy_consent\":%s,\"privacy_hw_interlock_verified\":%s,\"pairing_window_remaining_ms\":%llu,"
            "\"wifi_media_active\":%s,\"usbc_attached\":%s,\"opt_det_present\":%s,\"ext_id_accessory\":\"%s\","
            "\"active_faults\":[],\"battery_system\":{\"hw_protection_primary\":true,\"pack_profile\":\"%s\","
            "\"aggregate_soc_pct\":%u,\"vsys_mv\":%u,\"sw_cutoff_mv\":%u,\"active_discharge_priority\":\"%s\","
            "\"hotswap_in_progress\":%s,\"wet_cutoff_left\":%s,\"wet_cutoff_right\":%s,\"cells\":%s},"
            "\"thermal\":{\"governor_state\":\"%s\",\"skin_left_c_x10\":%d,\"skin_right_c_x10\":%d,"
            "\"max_cell_c_x10\":%d,\"skin_target_max_c_x10\":410}}",
            halo_fsm_state_name(fsm->state), (unsigned long long)now_ms,
            halo_pwr_mode_name(pm->current_mode), (unsigned)halo_pwr_mode_mw(pm->current_mode),
            (pe->privacy_consent_camera || pe->privacy_consent_mic) ? "true" : "false",
            priv_ok ? "true" : "false", (unsigned long long)pair_rem,
            pe->media_active ? "true" : "false", bm->usbc_power_present ? "true" : "false",
            pm->opt_det_present ? "true" : "false", halo_pwr_ext_acc_name(pm->ext_accessory),
            halo_bsp_pack_name(bm->pack_profile), (unsigned)bm->aggregate_soc_pct,
            (unsigned)bm->vsys_mv, (unsigned)bm->sw_cutoff_mv,
            halo_bat_priority_name(bm->priority), bm->hotswap_in_progress ? "true" : "false",
            bm->wet_cutoff_left ? "true" : "false", bm->wet_cutoff_right ? "true" : "false",
            cells_json, halo_pwr_thermal_name(pm->thermal_state),
            (int)pm->skin_left_c_x10, (int)pm->skin_right_c_x10, (int)pm->max_cell_c_x10
        );
        return write_ok(pe, chan, req_id, op, now_ms, pay, out_json, out_cap);
    }

    if (strcmp(op, "device.power_mode.set") == 0) {
        char mname[32] = {0};
        halo_power_mode_t target_mode;
        if (!json_get_string(ps, pe_end, "power_mode", mname, sizeof(mname)) ||
            !halo_pwr_parse_mode(mname, &target_mode)) {
            return write_err(pe, chan, req_id, op, now_ms, 1002, "Unknown power_mode", out_json, out_cap);
        }
        int perr = 0;
        if (halo_pwr_request_mode(pm, target_mode, bm, &perr) != HALO_OK) {
            return write_err(pe, chan, req_id, op, now_ms, perr ? perr : 1405,
                             "Power mode rejected by governor", out_json, out_cap);
        }
        char pay[160];
        snprintf(pay, sizeof(pay), "{\"power_mode\":\"%s\",\"power_budget_mw\":%u,\"derated\":%s}",
                 halo_pwr_mode_name(pm->current_mode), (unsigned)halo_pwr_mode_mw(pm->current_mode),
                 pm->derated ? "true" : "false");
        return write_ok(pe, chan, req_id, op, now_ms, pay, out_json, out_cap);
    }

    if (strcmp(op, "privacy.consent.set") == 0) {
        bool granted = false;
        if (!json_get_bool(ps, pe_end, "granted", &granted)) {
            return write_err(pe, chan, req_id, op, now_ms, 1002, "Missing boolean granted", out_json, out_cap);
        }
        bool revoked = false;
        if (granted) {
            bool has_cam = json_array_contains_str(ps, pe_end, "scope", "camera");
            bool has_mic = json_array_contains_str(ps, pe_end, "scope", "microphone");
            if (!has_cam && !has_mic) { has_cam = true; has_mic = true; }
            pe->privacy_consent_camera = has_cam;
            pe->privacy_consent_mic = has_mic;
        } else {
            halo_proto_revoke_consent_and_media(pe, hal, pm);
            revoked = true;
        }
        char pay[192];
        snprintf(pay, sizeof(pay),
                 "{\"privacy_consent\":%s,\"scope\":[%s%s%s],\"media_session_revoked\":%s}",
                 granted ? "true" : "false",
                 pe->privacy_consent_camera ? "\"camera\"" : "",
                 (pe->privacy_consent_camera && pe->privacy_consent_mic) ? "," : "",
                 pe->privacy_consent_mic ? "\"microphone\"" : "",
                 revoked ? "true" : "false");
        return write_ok(pe, chan, req_id, op, now_ms, pay, out_json, out_cap);
    }

    if (strcmp(op, "voice.request.start") == 0) {
        if (!pe->privacy_consent_mic) {
            return write_err(pe, chan, req_id, op, now_ms, 1301, "Microphone consent required", out_json, out_cap);
        }
        char codec[24] = "opus_16k", pref[24] = "ble_control";
        uint64_t bitrate = 16u;
        (void)json_get_string(ps, pe_end, "codec", codec, sizeof(codec));
        (void)json_get_string(ps, pe_end, "preferred_channel", pref, sizeof(pref));
        (void)json_get_uint64(ps, pe_end, "bitrate_kbps", &bitrate);
        if (strcmp(codec, "opus_16k") != 0 && strcmp(codec, "pcm_16k_s16le") != 0) {
            return write_err(pe, chan, req_id, op, now_ms, 1002, "Unsupported voice codec", out_json, out_cap);
        }
        if (strcmp(pref, "ble_control") == 0 &&
            (strcmp(codec, "pcm_16k_s16le") == 0 || bitrate > HALO_PROTO_BLE_MAX_AUDIO_KBPS)) {
            return write_err(pe, chan, req_id, op, now_ms, 1501,
                             "PCM or >16kbps audio exceeds ble_control; use wifi_media", out_json, out_cap);
        }
        if (strcmp(pref, "wifi_media") == 0 && !pe->media_active) {
            return write_err(pe, chan, req_id, op, now_ms, 1502, "Wi-Fi media session not open", out_json, out_cap);
        }
        halo_voice_stream_t *slot = NULL;
        for (size_t i = 0; i < HALO_PROTO_VOICE_MAX_STREAMS; ++i) {
            if (!pe->voice_streams[i].active) { slot = &pe->voice_streams[i]; break; }
        }
        if (!slot) {
            return write_err(pe, chan, req_id, op, now_ms, 1202, "Max concurrent voice streams reached", out_json, out_cap);
        }
        pe->next_stream_num++;
        memset(slot, 0, sizeof(*slot));
        slot->active = true;
        snprintf(slot->stream_id, sizeof(slot->stream_id), "vs-%u-%u",
                 (unsigned)pe->session_epoch, (unsigned)pe->next_stream_num);
        snprintf(slot->channel, sizeof(slot->channel), "%s", pref);
        snprintf(slot->codec, sizeof(slot->codec), "%s", codec);
        slot->bitrate_kbps = (uint16_t)bitrate;
        if (hal && hal->audio.start_mic) {
            halo_audio_codec_t ac = (strcmp(codec, "pcm_16k_s16le") == 0) ? HALO_AUDIO_CODEC_PCM_16K_S16LE : HALO_AUDIO_CODEC_OPUS_16K;
            (void)hal->audio.start_mic(hal->audio.ctx, ac, (uint16_t)bitrate);
        }
        (void)halo_fsm_transition(fsm, HALO_STATE_ACTIVE, now_ms);

        char pay[256];
        snprintf(pay, sizeof(pay),
                 "{\"stream_id\":\"%s\",\"assigned_channel\":\"%s\",\"codec\":\"%s\","
                 "\"bitrate_kbps\":%u,\"upload_url\":null,\"max_chunk_bytes\":%u}",
                 slot->stream_id, slot->channel, slot->codec, (unsigned)slot->bitrate_kbps,
                 (strcmp(pref, "ble_control") == 0) ? (unsigned)HALO_PROTO_BLE_MAX_CHUNK : (unsigned)HALO_PROTO_WIFI_MAX_CHUNK);
        return write_ok(pe, chan, req_id, op, now_ms, pay, out_json, out_cap);
    }

    if (strcmp(op, "voice.audio.chunk") == 0) {
        char sid[32] = {0}, b64[1024] = {0};
        uint64_t cseq = 0u;
        bool is_final = false;
        if (!json_get_string(ps, pe_end, "stream_id", sid, sizeof(sid))) {
            return write_err(pe, chan, req_id, op, now_ms, 1504, "Missing stream_id", out_json, out_cap);
        }
        halo_voice_stream_t *slot = NULL;
        for (size_t i = 0; i < HALO_PROTO_VOICE_MAX_STREAMS; ++i) {
            if (pe->voice_streams[i].active && strcmp(pe->voice_streams[i].stream_id, sid) == 0) {
                slot = &pe->voice_streams[i];
                break;
            }
        }
        if (!slot) {
            return write_err(pe, chan, req_id, op, now_ms, 1504, "Voice stream not found", out_json, out_cap);
        }
        if (!json_get_string(ps, pe_end, "data_b64", b64, sizeof(b64))) {
            return write_err(pe, chan, req_id, op, now_ms, 1002, "Missing data_b64", out_json, out_cap);
        }
        size_t decoded = base64_decoded_len(b64);
        if (decoded == (size_t)-1) {
            return write_err(pe, chan, req_id, op, now_ms, 1002, "Invalid base64 payload", out_json, out_cap);
        }
        size_t max_c = (strcmp(chan, "ble_control") == 0) ? HALO_PROTO_BLE_MAX_CHUNK : HALO_PROTO_WIFI_MAX_CHUNK;
        if (decoded > max_c) {
            return write_err(pe, chan, req_id, op, now_ms, 1006, "Audio chunk exceeds channel limit", out_json, out_cap);
        }
        (void)json_get_uint64(ps, pe_end, "chunk_seq", &cseq);
        (void)json_get_bool(ps, pe_end, "is_final", &is_final);
        slot->chunks++;
        slot->total_bytes += (uint32_t)decoded;
        char pay[192];
        snprintf(pay, sizeof(pay),
                 "{\"stream_id\":\"%s\",\"acked_seq\":%u,\"total_bytes\":%u,\"completed\":%s}",
                 slot->stream_id, (unsigned)cseq, (unsigned)slot->total_bytes, is_final ? "true" : "false");
        return write_ok(pe, chan, req_id, op, now_ms, pay, out_json, out_cap);
    }

    if (strcmp(op, "voice.request.stop") == 0 || strcmp(op, "voice.request.cancel") == 0) {
        char sid[32] = {0};
        if (!json_get_string(ps, pe_end, "stream_id", sid, sizeof(sid))) {
            return write_err(pe, chan, req_id, op, now_ms, 1504, "Missing stream_id", out_json, out_cap);
        }
        halo_voice_stream_t *slot = NULL;
        for (size_t i = 0; i < HALO_PROTO_VOICE_MAX_STREAMS; ++i) {
            if (pe->voice_streams[i].active && strcmp(pe->voice_streams[i].stream_id, sid) == 0) {
                slot = &pe->voice_streams[i];
                break;
            }
        }
        if (!slot) {
            return write_err(pe, chan, req_id, op, now_ms, 1504, "Voice stream not found", out_json, out_cap);
        }
        uint32_t chunks = slot->chunks, bytes = slot->total_bytes;
        slot->active = false;
        if (hal && hal->audio.stop_mic) (void)hal->audio.stop_mic(hal->audio.ctx);
        if (!pe->media_active && fsm->state == HALO_STATE_ACTIVE) {
            (void)halo_fsm_transition(fsm, HALO_STATE_STANDBY, now_ms);
        }
        char pay[192];
        if (strcmp(op, "voice.request.stop") == 0) {
            snprintf(pay, sizeof(pay), "{\"stream_id\":\"%s\",\"total_chunks\":%u,\"total_bytes\":%u,\"state\":\"stopped\"}",
                     sid, (unsigned)chunks, (unsigned)bytes);
        } else {
            snprintf(pay, sizeof(pay), "{\"stream_id\":\"%s\",\"state\":\"cancelled\"}", sid);
        }
        return write_ok(pe, chan, req_id, op, now_ms, pay, out_json, out_cap);
    }

    if (strcmp(op, "media.session.open") == 0) {
        uint64_t ttl_ms = 0u;
        if (!json_get_uint64(ps, pe_end, "ttl_ms", &ttl_ms) || ttl_ms < 1000u || ttl_ms > 120000u) {
            return write_err(pe, chan, req_id, op, now_ms, 1002, "ttl_ms must be 1000..120000", out_json, out_cap);
        }
        int serr = safety_gate_for_high_power(bm, pm);
        if (serr != 0) {
            return write_err(pe, chan, req_id, op, now_ms, serr, "Safety/power gate blocks Wi-Fi media", out_json, out_cap);
        }
        if (now_ms >= pe->pairing_window_until_ms) {
            return write_err(pe, chan, req_id, op, now_ms, 1303, "Physical >=3s pairing window required", out_json, out_cap);
        }
        if (!hal || !hal->wireless.wifi_start_media_ap ||
            hal->wireless.wifi_start_media_ap(hal->wireless.ctx, (uint32_t)ttl_ms, &pe->wifi_info) != HALO_OK) {
            return write_err(pe, chan, req_id, op, now_ms, 1505, "Wi-Fi SoftAP start failed", out_json, out_cap);
        }
        pe->pairing_window_until_ms = 0u;
        pe->media_active = true;
        pe->media_expires_at_ms = now_ms + ttl_ms;
        pe->last_media_request_id = req_id;
        pm->current_mode = HALO_PMODE_M1_A0_WIFI4;
        (void)halo_fsm_transition(fsm, HALO_STATE_ACTIVE, now_ms);

        char pay[512];
        snprintf(pay, sizeof(pay),
                 "{\"ready\":true,\"ssid\":\"%s\",\"passphrase\":\"%s\",\"base_url\":\"%s\","
                 "\"token\":\"%s\",\"expires_in_ms\":%llu,\"max_chunk_bytes\":%u}",
                 pe->wifi_info.ssid, pe->wifi_info.passphrase, pe->wifi_info.base_url,
                 pe->wifi_info.token, (unsigned long long)ttl_ms, (unsigned)HALO_PROTO_WIFI_MAX_CHUNK);
        return write_ok(pe, chan, req_id, op, now_ms, pay, out_json, out_cap);
    }

    if (strcmp(op, "media.session.query") == 0) {
        uint64_t rem = (pe->media_active && pe->media_expires_at_ms > now_ms) ? (pe->media_expires_at_ms - now_ms) : 0u;
        char pay[256];
        if (pe->media_active) {
            snprintf(pay, sizeof(pay),
                     "{\"ready\":true,\"base_url\":\"%s\",\"expires_in_ms\":%llu,\"last_media_request_id\":%u}",
                     pe->wifi_info.base_url, (unsigned long long)rem, (unsigned)pe->last_media_request_id);
        } else {
            snprintf(pay, sizeof(pay),
                     "{\"ready\":false,\"base_url\":null,\"expires_in_ms\":0,\"last_media_request_id\":%u}",
                     (unsigned)pe->last_media_request_id);
        }
        return write_ok(pe, chan, req_id, op, now_ms, pay, out_json, out_cap);
    }

    if (strcmp(op, "media.session.revoke") == 0) {
        uint32_t cleared = pe->has_frame ? 1u : 0u;
        revoke_media_internal(pe, hal, pm);
        if (fsm->state == HALO_STATE_ACTIVE) {
            (void)halo_fsm_transition(fsm, HALO_STATE_STANDBY, now_ms);
        }
        char pay[128];
        snprintf(pay, sizeof(pay), "{\"ready\":false,\"revoked\":true,\"frames_cleared\":%u}", (unsigned)cleared);
        return write_ok(pe, chan, req_id, op, now_ms, pay, out_json, out_cap);
    }

    if (strcmp(op, "media.capture.request") == 0) {
        int serr = safety_gate_for_high_power(bm, pm);
        if (serr != 0) {
            return write_err(pe, chan, req_id, op, now_ms, serr, "Safety gate blocks camera capture", out_json, out_cap);
        }
        if (!pe->privacy_consent_camera) {
            return write_err(pe, chan, req_id, op, now_ms, 1301, "Camera privacy consent required", out_json, out_cap);
        }
        bool priv_ok = (hal && hal->camera.is_privacy_interlock_verified)
                           ? hal->camera.is_privacy_interlock_verified(hal->camera.ctx)
                           : false;
        if (!priv_ok) {
            return write_err(pe, chan, req_id, op, now_ms, 1302, "Hardware privacy LED interlock unverified", out_json, out_cap);
        }
        if (!pe->media_active) {
            return write_err(pe, chan, req_id, op, now_ms, 1502, "Wi-Fi media session not open", out_json, out_cap);
        }
        uint64_t w = 640u, h = 480u, q = 80u;
        (void)json_get_uint64(ps, pe_end, "width", &w);
        (void)json_get_uint64(ps, pe_end, "height", &h);
        (void)json_get_uint64(ps, pe_end, "quality", &q);
        halo_camera_frame_meta_t meta;
        memset(&meta, 0, sizeof(meta));
        if (!hal || !hal->camera.capture_jpeg ||
            hal->camera.capture_jpeg(hal->camera.ctx, (uint16_t)w, (uint16_t)h, (uint8_t)q, &meta) != HALO_OK) {
            return write_err(pe, chan, req_id, op, now_ms, 1503, "Camera capture failed", out_json, out_cap);
        }
        pe->has_frame = true;
        pe->active_frame = meta;
        pe->frame_expires_at_ms = now_ms + 15000u;

        char pay[512];
        snprintf(pay, sizeof(pay),
                 "{\"accepted\":true,\"capture_request_id\":%u,\"frame_id\":%u,\"source\":\"%s\","
                 "\"mime\":\"image/jpeg\",\"byte_length\":%u,\"sha256\":\"%s\","
                 "\"transport\":\"wifi_media\",\"download_path\":\"/v1/media/frame/%u\",\"expires_in_ms\":15000}",
                 (unsigned)req_id, (unsigned)meta.frame_id,
                 meta.is_simulated_fixture ? "simulator_fixture" : "device",
                 (unsigned)meta.byte_length, meta.sha256_hex, (unsigned)meta.frame_id);
        return write_ok(pe, chan, req_id, op, now_ms, pay, out_json, out_cap);
    }

    if (strcmp(op, "ai.result.deliver") == 0) {
        char turn_id[64] = {0}, mod[32] = {0}, text[600] = {0}, fb[24] = "audio_tts", prio[16] = "normal";
        if (!json_get_string(ps, pe_end, "turn_id", turn_id, sizeof(turn_id)) || turn_id[0] == '\0' ||
            !json_get_string(ps, pe_end, "modality", mod, sizeof(mod))) {
            return write_err(pe, chan, req_id, op, now_ms, 1002, "Missing turn_id or modality", out_json, out_cap);
        }
        (void)json_get_string(ps, pe_end, "text_utf8", text, sizeof(text));
        (void)json_get_string(ps, pe_end, "a0_fallback", fb, sizeof(fb));
        (void)json_get_string(ps, pe_end, "priority", prio, sizeof(prio));
        if (strcmp(chan, "ble_control") == 0 && strlen(text) > 512u) {
            return write_err(pe, chan, req_id, op, now_ms, 1006, "text_utf8 exceeds 512B ble_control limit", out_json, out_cap);
        }
        bool fallback = false;
        const char *rendered = "audio_tts";
        if (strcmp(mod, "ar_overlay_reserved") == 0) {
            if (pm->opt_det_present) {
                rendered = "ar_overlay";
            } else {
                fallback = true;
                rendered = (strcmp(fb, "cue_tone") == 0) ? "cue_tone" :
                           ((strcmp(fb, "drop") == 0) ? "dropped_no_display" : "audio_tts");
            }
        } else if (strcmp(mod, "action_cue") == 0) {
            rendered = "cue_tone";
        }
        if (strcmp(prio, "interrupt") == 0) pe->ai_queue_depth = 0u;
        if (pe->ai_queue_depth >= 8u) {
            return write_err(pe, chan, req_id, op, now_ms, 1204, "AI playback queue full", out_json, out_cap);
        }
        pe->ai_queue_depth++;
        if (hal && hal->audio.play_tts_or_cue) {
            (void)hal->audio.play_tts_or_cue(hal->audio.ctx, text, strcmp(rendered, "cue_tone") == 0);
        }
        char pay[256];
        snprintf(pay, sizeof(pay),
                 "{\"turn_id\":\"%s\",\"accepted\":true,\"rendered_modality\":\"%s\","
                 "\"fallback_applied\":%s,\"queue_depth\":%u}",
                 turn_id, rendered, fallback ? "true" : "false", (unsigned)pe->ai_queue_depth);
        return write_ok(pe, chan, req_id, op, now_ms, pay, out_json, out_cap);
    }

    if (strcmp(op, "ai.result.cancel") == 0) {
        char turn_id[64] = {0};
        (void)json_get_string(ps, pe_end, "turn_id", turn_id, sizeof(turn_id));
        bool had = pe->ai_queue_depth > 0u;
        if (had) pe->ai_queue_depth--;
        char pay[128];
        snprintf(pay, sizeof(pay), "{\"turn_id\":\"%s\",\"cancelled\":%s}", turn_id, had ? "true" : "false");
        return write_ok(pe, chan, req_id, op, now_ms, pay, out_json, out_cap);
    }

    if (strcmp(op, "ota.prepare") == 0) {
        if (!halo_bat_is_safe_for_ota(bm)) {
            return write_err(pe, chan, req_id, op, now_ms, 1604, "OTA blocked: battery SOC < 30% without USB-C", out_json, out_cap);
        }
        uint64_t img_size = 0u;
        char img_sha[72] = {0};
        if (!json_get_uint64(ps, pe_end, "image_size_bytes", &img_size) || img_size == 0u ||
            !json_get_string(ps, pe_end, "image_sha256", img_sha, sizeof(img_sha)) || strlen(img_sha) != 64u) {
            return write_err(pe, chan, req_id, op, now_ms, 1002, "Invalid ota.prepare parameters", out_json, out_cap);
        }
        uint32_t max_slot = cfg ? cfg->max_ota_slot_bytes : 1572864u;
        if (img_size > max_slot) {
            return write_err(pe, chan, req_id, op, now_ms, 1602, "OTA image exceeds target Flash slot", out_json, out_cap);
        }
        char slot_name[16] = "ota_1";
        if (hal && hal->usbc.ota_begin) {
            if (hal->usbc.ota_begin(hal->usbc.ctx, (uint32_t)img_size, img_sha, slot_name, sizeof(slot_name)) != HALO_OK) {
                return write_err(pe, chan, req_id, op, now_ms, 1201, "HAL OTA begin failed", out_json, out_cap);
            }
        }
        pe->ota_active = true;
        pe->ota_expected_size = (uint32_t)img_size;
        pe->ota_received_bytes = 0u;
        snprintf(pe->ota_expected_sha256, sizeof(pe->ota_expected_sha256), "%s", img_sha);
        snprintf(pe->ota_target_slot, sizeof(pe->ota_target_slot), "%s", slot_name);
        snprintf(pe->ota_session_id, sizeof(pe->ota_session_id), "ota-%u-%u", (unsigned)pe->session_epoch, (unsigned)req_id);
        (void)halo_fsm_transition(fsm, HALO_STATE_OTA_MAINTENANCE, now_ms);

        char pay[256];
        snprintf(pay, sizeof(pay),
                 "{\"ota_session_id\":\"%s\",\"target_slot\":\"%s\",\"max_chunk_bytes\":16384,"
                 "\"upload_path\":\"/v1/maintenance/ota/chunk\"}",
                 pe->ota_session_id, pe->ota_target_slot);
        return write_ok(pe, chan, req_id, op, now_ms, pay, out_json, out_cap);
    }

    if (strcmp(op, "ota.commit") == 0) {
        if (!pe->ota_active) {
            return write_err(pe, chan, req_id, op, now_ms, 1601, "No active OTA session", out_json, out_cap);
        }
        char sid[32] = {0}, exp[72] = {0};
        (void)json_get_string(ps, pe_end, "ota_session_id", sid, sizeof(sid));
        (void)json_get_string(ps, pe_end, "expected_sha256", exp, sizeof(exp));
        if (strcmp(sid, pe->ota_session_id) != 0) {
            return write_err(pe, chan, req_id, op, now_ms, 1601, "Unknown ota_session_id", out_json, out_cap);
        }
        halo_status_t cst = HALO_ERR_AUTH;
        if (halo_consttime_streq(exp, pe->ota_expected_sha256) && hal && hal->usbc.ota_commit) {
            cst = hal->usbc.ota_commit(hal->usbc.ctx, exp);
        }
        pe->ota_active = false;
        (void)halo_fsm_transition(fsm, HALO_STATE_STANDBY, now_ms);
        if (cst != HALO_OK) {
            if (hal && hal->usbc.ota_abort) (void)hal->usbc.ota_abort(hal->usbc.ctx);
            return write_err(pe, chan, req_id, op, now_ms, 1603, "OTA SHA-256 mismatch; rollback preserved", out_json, out_cap);
        }
        return write_ok(pe, chan, req_id, op, now_ms,
                        "{\"verified\":true,\"pending_reboot\":true,\"rollback_armed\":true}", out_json, out_cap);
    }

    if (strcmp(op, "ota.rollback_confirm") == 0) {
        char slot_name[16] = "ota_0";
        if (hal && hal->usbc.ota_confirm_boot) {
            (void)hal->usbc.ota_confirm_boot(hal->usbc.ctx, slot_name, sizeof(slot_name));
        }
        char pay[128];
        snprintf(pay, sizeof(pay), "{\"confirmed\":true,\"active_slot\":\"%s\"}", slot_name);
        return write_ok(pe, chan, req_id, op, now_ms, pay, out_json, out_cap);
    }

    if (strcmp(op, "maintenance.diag.get") == 0) {
        char pay[256];
        snprintf(pay, sizeof(pay),
                 "{\"reset_reason\":\"POWER_ON\",\"event_queue_drops\":0,\"scheduler_overruns\":0,"
                 "\"recent_errors\":[],\"board_profile\":\"%s\",\"pins_frozen\":%s}",
                 cfg ? cfg->profile_name : "UNKNOWN", (cfg && cfg->pins_frozen) ? "true" : "false");
        return write_ok(pe, chan, req_id, op, now_ms, pay, out_json, out_cap);
    }

    return write_err(pe, chan, req_id, op, now_ms, 1004, "Unsupported operation", out_json, out_cap);
}
