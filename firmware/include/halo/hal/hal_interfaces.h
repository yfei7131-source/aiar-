#ifndef ZYD_HALO_HAL_INTERFACES_H
#define ZYD_HALO_HAL_INTERFACES_H

#include "halo/hal/hal_types.h"

#ifdef __cplusplus
extern "C" {
#endif

/* ---- 1. Monotonic Time HAL ---- */
typedef struct {
    void *ctx;
    uint64_t (*now_ms)(void *ctx);
    void (*sleep_ms)(void *ctx, uint32_t ms);
} halo_hal_time_t;

/* ---- 2. Logical GPIO HAL (No hardcoded physical pins) ---- */
typedef struct {
    void *ctx;
    halo_status_t (*read)(void *ctx, halo_gpio_signal_t sig, bool *level_out);
    halo_status_t (*write)(void *ctx, halo_gpio_signal_t sig, bool level);
} halo_hal_gpio_t;

/* ---- 3. Configurable I2C Bus HAL ---- */
typedef struct {
    void *ctx;
    halo_status_t (*write_reg)(void *ctx, uint8_t bus_id, uint8_t addr_7bit,
                               uint8_t reg, const uint8_t *data, size_t len);
    halo_status_t (*read_reg)(void *ctx, uint8_t bus_id, uint8_t addr_7bit,
                              uint8_t reg, uint8_t *data_out, size_t len);
} halo_hal_i2c_t;

/* ---- 4. Thermal & Accessory ADC HAL ---- */
typedef struct {
    void *ctx;
    halo_status_t (*read_mv)(void *ctx, halo_adc_channel_t ch, uint16_t *mv_out);
    halo_status_t (*read_temp_c_x10)(void *ctx, halo_adc_channel_t ch, int16_t *temp_c_x10_out);
} halo_hal_adc_t;

/* ---- 5. 4-Battery Hardware-Protected Power Sensing HAL ----
 * Safety invariant (D04): BQ29700/29703 protection, analog limiters,
 * reverse-blocking ideal diodes, and TLV7031+TPS22919 wet-state cutoff
 * operate autonomously in hardware. Firmware NEVER acts as sole protection.
 *
 * FW-02 Observability Rule: meas_state + valid_mask + hw_prot_observable +
 * charger_state explicitly separate measured vs estimated vs unavailable channels.
 */
typedef struct {
    halo_cell_slot_t slot;
    halo_cell_role_t role;
    bool present;
    uint16_t voltage_mv;
    int16_t current_ma;
    uint8_t soc_pct;
    int16_t temp_c_x10;
    uint16_t chemistry_max_mv;
    bool charging;
    uint16_t hw_prot_flags;
    halo_meas_state_t meas_state;
    uint8_t valid_mask;
    bool hw_prot_observable;
    halo_charger_state_t charger_state;
} halo_cell_sample_t;

typedef struct {
    void *ctx;
    halo_status_t (*sample_cell)(void *ctx, halo_cell_slot_t slot, halo_cell_sample_t *out);
    halo_status_t (*set_charge_enable)(void *ctx, halo_cell_slot_t slot, bool enable);
    halo_status_t (*read_wet_cutoff)(void *ctx, bool *left_wet_out, bool *right_wet_out);
    halo_status_t (*read_accessory)(void *ctx, bool *opt_det_out, halo_ext_accessory_t *ext_acc_out);
    halo_status_t (*set_opt_rail_enable)(void *ctx, bool enable);
} halo_hal_power_hw_t;

/* ---- 6. Audio HAL (2x I2S MEMS Mic + 2x MAX98357A Class-D Amp) ---- */
typedef enum {
    HALO_AUDIO_CODEC_OPUS_16K = 0,
    HALO_AUDIO_CODEC_PCM_16K_S16LE = 1
} halo_audio_codec_t;

typedef struct {
    void *ctx;
    halo_status_t (*start_mic)(void *ctx, halo_audio_codec_t codec, uint16_t bitrate_kbps);
    halo_status_t (*stop_mic)(void *ctx);
    halo_status_t (*play_tts_or_cue)(void *ctx, const char *text_or_cue, bool is_cue_tone);
    halo_status_t (*stop_playback)(void *ctx);
} halo_hal_audio_t;

/* ---- 7. Camera HAL (DVP CIS + Mandatory Hardware Privacy LED Interlock) ---- */
typedef struct {
    uint32_t frame_id;
    uint32_t byte_length;
    char sha256_hex[65];
    bool is_simulated_fixture;
} halo_camera_frame_meta_t;

typedef struct {
    void *ctx;
    /* MUST return true ONLY when hardware privacy LED interlock is physically verified. */
    bool (*is_privacy_interlock_verified)(void *ctx);
    halo_status_t (*capture_jpeg)(void *ctx, uint16_t width, uint16_t height, uint8_t quality,
                                  halo_camera_frame_meta_t *meta_out);
    halo_status_t (*release_frame)(void *ctx, uint32_t frame_id);
} halo_hal_camera_t;

/* ---- 8. Wireless HAL (Distinct BLE 5.0 Control + Wi-Fi 4 Media Channels) ---- */
typedef struct {
    char ssid[33];
    char passphrase[65];
    char base_url[64];
    char token[65];
    uint32_t ttl_ms;
} halo_wifi_session_info_t;

typedef struct {
    void *ctx;
    bool (*ble_is_connected)(void *ctx);
    bool (*ble_is_encrypted)(void *ctx);
    halo_status_t (*ble_send_frame)(void *ctx, const uint8_t *data, size_t len);
    halo_status_t (*wifi_start_media_ap)(void *ctx, uint32_t ttl_ms, halo_wifi_session_info_t *info_out);
    halo_status_t (*wifi_stop_media_ap)(void *ctx);
    bool (*wifi_is_active)(void *ctx);
} halo_hal_wireless_t;

/* ---- 9. Unified PCB3 USB-C Maintenance & Dual-Bank OTA HAL ---- */
typedef struct {
    bool attached;
    bool pd_or_5v_present;
    uint16_t max_current_ma;
    bool cdc_maintenance_open;
    bool physical_transport_verified; /* MUST stay false until real EVT USB-C verification */
} halo_usbc_status_t;

typedef struct {
    void *ctx;
    halo_status_t (*get_status)(void *ctx, halo_usbc_status_t *out);
    halo_status_t (*ota_begin)(void *ctx, uint32_t total_size, const char *expected_sha256,
                               char *slot_out, size_t slot_out_cap);
    halo_status_t (*ota_write_chunk)(void *ctx, const uint8_t *data, size_t len);
    halo_status_t (*ota_commit)(void *ctx, const char *expected_sha256);
    halo_status_t (*ota_abort)(void *ctx);
    halo_status_t (*ota_confirm_boot)(void *ctx, char *active_slot_out, size_t cap);
} halo_hal_usbc_t;

/* ---- 10. Two-Tier Emergency Persistence HAL (IC01-R1-F M02 / FW02-R1E-GAP-02) ----
 * Strictly separates:
 *  - RTC retention (fast <1 us, zero Flash current; survives SW/WDT/BOD reset, LOST on complete power loss!)
 *  - Non-volatile dual-slot A/B Flash/NVS (survives complete power loss; written ONLY when VSYS >= 3050 mV or VBUS present!) */
typedef struct {
    void *ctx;
    halo_reset_reason_t (*get_reset_reason)(void *ctx);
    halo_status_t (*read_rtc)(void *ctx, halo_persist_emerg_record_t *out);
    halo_status_t (*write_rtc)(void *ctx, const halo_persist_emerg_record_t *rec);
    halo_status_t (*read_nv_slot)(void *ctx, uint8_t slot_idx, halo_persist_emerg_record_t *out);
    halo_status_t (*write_nv_slot)(void *ctx, uint8_t slot_idx, const halo_persist_emerg_record_t *rec);
} halo_hal_persist_t;

/* ---- Aggregate HAL Bundle ---- */
typedef struct {
    halo_hal_time_t time;
    halo_hal_gpio_t gpio;
    halo_hal_i2c_t i2c;
    halo_hal_adc_t adc;
    halo_hal_power_hw_t power_hw;
    halo_hal_audio_t audio;
    halo_hal_camera_t camera;
    halo_hal_wireless_t wireless;
    halo_hal_usbc_t usbc;
    halo_hal_persist_t persist;
} halo_hal_t;

#ifdef __cplusplus
}
#endif

#endif /* ZYD_HALO_HAL_INTERFACES_H */
