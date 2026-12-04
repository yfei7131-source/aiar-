#ifndef ZYD_HALO_PROTOCOL_ENGINE_H
#define ZYD_HALO_PROTOCOL_ENGINE_H

#include "halo/bsp/bsp_board_config.h"
#include "halo/core/battery_mgr.h"
#include "halo/core/dfu_mgr.h"
#include "halo/core/power_mgr.h"
#include "halo/core/state_machine.h"
#include "halo/hal/hal_interfaces.h"

#ifdef __cplusplus
extern "C" {
#endif

#define HALO_PROTO_VERSION            "1.1.0"
#define HALO_PROTO_MIN_VERSION        "1.0.0"
#define HALO_PROTO_BLE_MAX_ENVELOPE   2048u
#define HALO_PROTO_MAINT_MAX_ENVELOPE 24576u
#define HALO_PROTO_BLE_MAX_AUDIO_KBPS 16u
#define HALO_PROTO_BLE_MAX_CHUNK      512u
#define HALO_PROTO_WIFI_MAX_CHUNK     16384u
#define HALO_PROTO_DEDUP_CAP          32u
#define HALO_PROTO_USED_NONCE_CAP     16u
#define HALO_PROTO_VOICE_MAX_STREAMS  4u
#define HALO_AUDIO_DEFAULT_CREDITS    16u

typedef struct {
    bool active;
    char stream_id[32];
    char channel[24];
    char codec[24];
    uint16_t bitrate_kbps;
    uint32_t chunks;
    uint32_t total_bytes;
    bool has_first_seq;
    uint32_t expected_next_seq;
    uint64_t last_frame_ts_ms;
    uint32_t credits_granted;
    uint32_t credits_remaining;
} halo_voice_stream_t;

typedef struct {
    char device_id[48];
    char firmware_version[32];
    char shared_secret[96];
    char negotiated_version[16];

    uint32_t session_epoch;
    uint32_t seq_out;
    bool authenticated;
    char session_id[48];
    char client_id[65];

    /* Challenge-response single-use nonce tracking */
    bool has_pending_nonce;
    char pending_nonce[33];
    char pending_client[65];
    uint64_t pending_nonce_exp_ms;
    char used_nonces[HALO_PROTO_USED_NONCE_CAP][33];
    size_t used_nonce_head;
    size_t used_nonce_count;
    uint32_t nonce_counter;

    /* Request ID deduplication ring per epoch */
    uint32_t recent_req_ids[HALO_PROTO_DEDUP_CAP];
    size_t recent_req_head;
    size_t recent_req_count;

    /* Privacy & pairing window state */
    bool privacy_consent_camera;
    bool privacy_consent_mic;
    uint64_t pairing_window_until_ms;

    /* Wi-Fi media session state */
    bool media_active;
    uint64_t media_expires_at_ms;
    uint32_t last_media_request_id;
    halo_wifi_session_info_t wifi_info;
    bool has_frame;
    halo_camera_frame_meta_t active_frame;
    uint64_t frame_expires_at_ms;

    /* Voice & AI queues + audio flow control */
    halo_voice_stream_t voice_streams[HALO_PROTO_VOICE_MAX_STREAMS];
    uint32_t next_stream_num;
    uint8_t ai_queue_depth;
    uint8_t audio_rx_buffer_pct;
    bool audio_force_pause;

    /* Safe dual-bank DFU manager (v1.1.0) */
    halo_dfu_mgr_t dfu;
} halo_proto_engine_t;

void halo_proto_init(halo_proto_engine_t *pe, const halo_board_config_t *cfg,
                     const char *device_id, const char *shared_secret);
void halo_proto_on_disconnect(halo_proto_engine_t *pe, const halo_hal_t *hal,
                              halo_fsm_t *fsm, halo_power_mgr_t *pm, uint64_t now_ms);
void halo_proto_open_pairing_window(halo_proto_engine_t *pe, uint64_t now_ms, uint32_t duration_ms);
void halo_proto_revoke_consent_and_media(halo_proto_engine_t *pe, const halo_hal_t *hal,
                                         halo_power_mgr_t *pm);
void halo_proto_set_audio_backpressure(halo_proto_engine_t *pe, uint8_t rx_buffer_pct, bool force_pause);
void halo_proto_tick(halo_proto_engine_t *pe, const halo_hal_t *hal, halo_power_mgr_t *pm, uint64_t now_ms);

/* Processes one NDJSON protocol request and writes canonical JSON response to out_json. */
size_t halo_proto_handle_json(halo_proto_engine_t *pe,
                              const halo_board_config_t *cfg,
                              const halo_hal_t *hal,
                              halo_fsm_t *fsm,
                              halo_battery_mgr_t *bm,
                              halo_power_mgr_t *pm,
                              const char *in_json,
                              size_t in_len,
                              char *out_json,
                              size_t out_cap);

#ifdef __cplusplus
}
#endif

#endif /* ZYD_HALO_PROTOCOL_ENGINE_H */
