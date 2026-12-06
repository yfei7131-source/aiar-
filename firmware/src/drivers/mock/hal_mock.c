#include "halo/drivers/mock/hal_mock.h"
#include "halo/core/battery_mgr.h"
#include "halo/core/sha256_hmac.h"
#include <stdio.h>
#include <string.h>

static uint64_t mock_now_ms(void *ctx) {
    return ((halo_mock_hw_t *)ctx)->now_ms;
}

static void mock_sleep_ms(void *ctx, uint32_t ms) {
    ((halo_mock_hw_t *)ctx)->now_ms += ms;
}

static halo_status_t mock_gpio_read(void *ctx, halo_gpio_signal_t sig, bool *level_out) {
    halo_mock_hw_t *m = (halo_mock_hw_t *)ctx;
    if (!level_out || sig >= HALO_SIG_COUNT) return HALO_ERR_INVALID_ARG;
    *level_out = m->gpio_levels[sig];
    return HALO_OK;
}

static halo_status_t mock_gpio_write(void *ctx, halo_gpio_signal_t sig, bool level) {
    halo_mock_hw_t *m = (halo_mock_hw_t *)ctx;
    if (sig >= HALO_SIG_COUNT) return HALO_ERR_INVALID_ARG;
    m->gpio_levels[sig] = level;
    return HALO_OK;
}

static halo_status_t mock_i2c_write(void *ctx, uint8_t bus_id, uint8_t addr, uint8_t reg, const uint8_t *data, size_t len) {
    halo_mock_hw_t *m = (halo_mock_hw_t *)ctx;
    if (m->i2c_fail_next) { m->i2c_fail_next = false; return HALO_ERR_IO; }
    if (m->bq27427_emul_enabled && addr == 0x55u && bus_id < 2u) {
        if (m->bq27427_fail_bus[bus_id]) return HALO_ERR_IO;
        if (reg == 0x00u && data && len >= 2u) {
            uint16_t subcmd = (uint16_t)((uint16_t)data[0] | ((uint16_t)data[1] << 8));
            m->bq27427_last_cntl_subcmd[bus_id] = subcmd;
            if (subcmd == 0x0042u) { /* Realistic TI BQ27427 SLUUCD5B async SOFT_RESET */
                m->bq27427_soft_reset_count[bus_id]++;
                if (!m->bq27427_sealed[bus_id]) {
                    /* Clears OCVTAKEN immediately; completes asynchronously after settle_delay_ms! */
                    m->bq27427_flags[bus_id] &= (uint16_t)(~(1u << 7));
                    m->bq27427_reset_pending[bus_id] = true;
                    m->bq27427_reset_start_ms[bus_id] = m->now_ms;
                }
            }
        }
    }
    m->i2c_last_bus_id = bus_id;
    m->i2c_last_addr = addr;
    m->i2c_last_reg = reg;
    if (addr == 0x70u) {
        m->i2c_mux_state = reg;
    }
    m->i2c_tx_count++;
    return HALO_OK;
}

static halo_status_t mock_i2c_read(void *ctx, uint8_t bus_id, uint8_t addr, uint8_t reg, uint8_t *data_out, size_t len) {
    halo_mock_hw_t *m = (halo_mock_hw_t *)ctx;
    if (m->i2c_fail_next) { m->i2c_fail_next = false; return HALO_ERR_IO; }
    if (m->bq27427_emul_enabled && addr == 0x55u && bus_id < 2u && m->bq27427_fail_bus[bus_id]) {
        return HALO_ERR_IO;
    }
    m->i2c_last_bus_id = bus_id;
    m->i2c_last_addr = addr;
    m->i2c_last_reg = reg;
    m->i2c_tx_count++;
    if (data_out && len > 0u) {
        memset(data_out, 0, len);
        if (addr == 0x68u || addr == 0x69u) {
            if (reg == 0x00u) data_out[0] = m->i2c_bmi270_chip_id;
            else if (reg == 0x21u) data_out[0] = m->i2c_bmi270_internal_status;
        } else if (m->bq27427_emul_enabled && addr == 0x55u && bus_id < 2u && len >= 2u) {
            if (m->bq27427_reset_pending[bus_id] && !m->bq27427_sealed[bus_id] &&
                m->now_ms >= m->bq27427_reset_start_ms[bus_id] &&
                (m->now_ms - m->bq27427_reset_start_ms[bus_id]) >= m->bq27427_settle_delay_ms[bus_id]) {
                m->bq27427_reset_pending[bus_id] = false;
                m->bq27427_completed_resets[bus_id]++;
                m->bq27427_flags[bus_id] &= (uint16_t)(~((1u << 4) | (1u << 5))); /* Clear CFGUPMODE/ITPOR */
                m->bq27427_flags[bus_id] |= (uint16_t)(1u << 7);                  /* Set fresh OCVTAKEN */
                if (m->bq27427_use_post_reset_soc[bus_id]) {
                    m->bq27427_soc_pct[bus_id] = m->bq27427_post_reset_soc_pct[bus_id];
                } else {
                    m->bq27427_soc_pct[bus_id] = halo_bat_adc_ocv_mv_to_soc(m->bq27427_volt_mv[bus_id]);
                }
                /* Propagate re-simulated bank BQ27427 SOC to the bank's live cell telemetry (physically faithful!) */
                if (bus_id == 0u) {
                    m->cells[HALO_CELL_RIGHT_BASE].soc_pct = m->bq27427_soc_pct[0];
                    m->cells[HALO_CELL_RIGHT_DETACHABLE].soc_pct = m->bq27427_soc_pct[0];
                } else {
                    m->cells[HALO_CELL_LEFT_BASE].soc_pct = m->bq27427_soc_pct[1];
                    m->cells[HALO_CELL_LEFT_DETACHABLE].soc_pct = m->bq27427_soc_pct[1];
                }
            }
            uint16_t v = 0u;
            if (reg == 0x00u && m->bq27427_last_cntl_subcmd[bus_id] == 0x0000u) {
                v = m->bq27427_ctrl_status[bus_id] | (m->bq27427_sealed[bus_id] ? (uint16_t)(1u << 13) : 0u);
            } else if (reg == 0x02u) v = m->bq27427_temp_0p1k[bus_id];
            else if (reg == 0x04u) v = m->bq27427_volt_mv[bus_id];
            else if (reg == 0x06u) v = m->bq27427_flags[bus_id];
            else if (reg == 0x10u) v = (uint16_t)m->bq27427_curr_ma[bus_id];
            else if (reg == 0x1Cu) v = m->bq27427_soc_pct[bus_id];
            data_out[0] = (uint8_t)(v & 0xFFu);
            data_out[1] = (uint8_t)((v >> 8) & 0xFFu);
        }
    }
    return HALO_OK;
}

static halo_status_t mock_adc_read_mv(void *ctx, halo_adc_channel_t ch, uint16_t *mv_out) {
    halo_mock_hw_t *m = (halo_mock_hw_t *)ctx;
    if (!mv_out || ch >= HALO_ADC_CH_COUNT) return HALO_ERR_INVALID_ARG;
    *mv_out = m->adc_mv[ch];
    return HALO_OK;
}

static halo_status_t mock_adc_read_temp(void *ctx, halo_adc_channel_t ch, int16_t *temp_out) {
    halo_mock_hw_t *m = (halo_mock_hw_t *)ctx;
    if (!temp_out || ch >= HALO_ADC_CH_COUNT) return HALO_ERR_INVALID_ARG;
    *temp_out = m->ntc_c_x10[ch];
    return HALO_OK;
}

static halo_status_t mock_sample_cell(void *ctx, halo_cell_slot_t slot, halo_cell_sample_t *out) {
    halo_mock_hw_t *m = (halo_mock_hw_t *)ctx;
    if (!out || slot >= HALO_CELL_COUNT) return HALO_ERR_INVALID_ARG;
    *out = m->cells[slot];
    return HALO_OK;
}

static halo_status_t mock_set_charge_enable(void *ctx, halo_cell_slot_t slot, bool enable) {
    halo_mock_hw_t *m = (halo_mock_hw_t *)ctx;
    if (slot >= HALO_CELL_COUNT) return HALO_ERR_INVALID_ARG;
    m->cell_charge_enabled[slot] = enable;
    m->cells[slot].charging = enable;
    return HALO_OK;
}

static halo_status_t mock_read_wet(void *ctx, bool *left_out, bool *right_out) {
    halo_mock_hw_t *m = (halo_mock_hw_t *)ctx;
    if (left_out) *left_out = m->wet_left;
    if (right_out) *right_out = m->wet_right;
    return HALO_OK;
}

static halo_status_t mock_read_accessory(void *ctx, bool *opt_out, halo_ext_accessory_t *ext_out) {
    halo_mock_hw_t *m = (halo_mock_hw_t *)ctx;
    if (opt_out) *opt_out = m->opt_det_present;
    if (ext_out) *ext_out = m->ext_acc;
    return HALO_OK;
}

static halo_status_t mock_set_opt_rail(void *ctx, bool enable) {
    ((halo_mock_hw_t *)ctx)->opt_rail_enabled = enable;
    return HALO_OK;
}

static halo_status_t mock_audio_start(void *ctx, halo_audio_codec_t codec, uint16_t bitrate) {
    (void)codec; (void)bitrate;
    ((halo_mock_hw_t *)ctx)->mic_active = true;
    return HALO_OK;
}

static halo_status_t mock_audio_stop(void *ctx) {
    ((halo_mock_hw_t *)ctx)->mic_active = false;
    return HALO_OK;
}

static halo_status_t mock_audio_play(void *ctx, const char *text, bool is_cue) {
    (void)text; (void)is_cue;
    ((halo_mock_hw_t *)ctx)->audio_play_count++;
    return HALO_OK;
}

static halo_status_t mock_audio_stop_play(void *ctx) {
    (void)ctx;
    return HALO_OK;
}

static bool mock_cam_privacy_ok(void *ctx) {
    return ((halo_mock_hw_t *)ctx)->privacy_hw_verified_mock_fixture;
}

static halo_status_t mock_cam_capture(void *ctx, uint16_t w, uint16_t h, uint8_t q, halo_camera_frame_meta_t *meta) {
    halo_mock_hw_t *m = (halo_mock_hw_t *)ctx;
    (void)w; (void)h; (void)q;
    if (!m->privacy_hw_verified_mock_fixture) return HALO_ERR_PRIVACY_LOCKOUT;
    if (m->camera_fail) return HALO_ERR_IO;
    m->next_frame_id++;
    meta->frame_id = m->next_frame_id;
    meta->byte_length = 24576u;
    meta->is_simulated_fixture = true;
    char seed[64];
    snprintf(seed, sizeof(seed), "mock-jpeg-frame-%u", (unsigned)meta->frame_id);
    halo_sha256_hex((const uint8_t *)seed, strlen(seed), meta->sha256_hex);
    return HALO_OK;
}

static halo_status_t mock_cam_release(void *ctx, uint32_t frame_id) {
    (void)frame_id;
    ((halo_mock_hw_t *)ctx)->released_frames++;
    return HALO_OK;
}

static bool mock_ble_connected(void *ctx) { return ((halo_mock_hw_t *)ctx)->ble_connected; }
static bool mock_ble_encrypted(void *ctx) { return ((halo_mock_hw_t *)ctx)->ble_encrypted; }
static halo_status_t mock_ble_send(void *ctx, const uint8_t *data, size_t len) {
    (void)data; (void)len;
    ((halo_mock_hw_t *)ctx)->ble_tx_count++;
    return HALO_OK;
}

static halo_status_t mock_wifi_start(void *ctx, uint32_t ttl_ms, halo_wifi_session_info_t *info) {
    halo_mock_hw_t *m = (halo_mock_hw_t *)ctx;
    if (m->wifi_fail) return HALO_ERR_IO;
    m->wifi_active = true;
    snprintf(info->ssid, sizeof(info->ssid), "ZYD-HALO-SIMAP");
    snprintf(info->passphrase, sizeof(info->passphrase), "0123456789abcdef0123456789abcdef");
    snprintf(info->base_url, sizeof(info->base_url), "http://127.0.0.1:18762");
    char seed[64];
    snprintf(seed, sizeof(seed), "wifi-tok-%llu", (unsigned long long)m->now_ms);
    halo_sha256_hex((const uint8_t *)seed, strlen(seed), info->token);
    info->ttl_ms = ttl_ms;
    return HALO_OK;
}

static halo_status_t mock_wifi_stop(void *ctx) {
    ((halo_mock_hw_t *)ctx)->wifi_active = false;
    return HALO_OK;
}

static bool mock_wifi_active(void *ctx) { return ((halo_mock_hw_t *)ctx)->wifi_active; }

static halo_status_t mock_usbc_status(void *ctx, halo_usbc_status_t *out) {
    *out = ((halo_mock_hw_t *)ctx)->usbc;
    out->physical_transport_verified = false; /* Always false on mock */
    return HALO_OK;
}

static halo_status_t mock_ota_begin(void *ctx, uint32_t total_size, const char *expected_sha256,
                                    char *slot_out, size_t cap) {
    halo_mock_hw_t *m = (halo_mock_hw_t *)ctx;
    (void)total_size;
    m->ota_active = true;
    m->ota_written_bytes = 0u;
    snprintf(m->ota_target_slot, sizeof(m->ota_target_slot), "%s",
             strcmp(m->ota_active_slot, "ota_0") == 0 ? "ota_1" : "ota_0");
    snprintf(m->ota_expected_sha256, sizeof(m->ota_expected_sha256), "%s", expected_sha256);
    snprintf(slot_out, cap, "%s", m->ota_target_slot);
    return HALO_OK;
}

static halo_status_t mock_ota_write(void *ctx, const uint8_t *data, size_t len) {
    halo_mock_hw_t *m = (halo_mock_hw_t *)ctx;
    (void)data;
    if (!m->ota_active) return HALO_ERR_NOT_READY;
    m->ota_written_bytes += (uint32_t)len;
    return HALO_OK;
}

static halo_status_t mock_ota_commit(void *ctx, const char *expected_sha256) {
    halo_mock_hw_t *m = (halo_mock_hw_t *)ctx;
    if (!m->ota_active || m->ota_written_bytes == 0u) return HALO_ERR_AUTH;
    if (!halo_consttime_streq(m->ota_expected_sha256, expected_sha256)) return HALO_ERR_AUTH;
    snprintf(m->ota_active_slot, sizeof(m->ota_active_slot), "%s", m->ota_target_slot);
    m->ota_active = false;
    return HALO_OK;
}

static halo_status_t mock_ota_abort(void *ctx) {
    ((halo_mock_hw_t *)ctx)->ota_active = false;
    return HALO_OK;
}

static halo_status_t mock_ota_confirm(void *ctx, char *slot_out, size_t cap) {
    snprintf(slot_out, cap, "%s", ((halo_mock_hw_t *)ctx)->ota_active_slot);
    return HALO_OK;
}

static halo_reset_reason_t mock_persist_reset_reason(void *ctx) {
    return ((halo_mock_hw_t *)ctx)->mock_reset_reason;
}

static halo_status_t mock_persist_read_rtc(void *ctx, halo_persist_emerg_record_t *out) {
    halo_mock_hw_t *m = (halo_mock_hw_t *)ctx;
    if (!out) return HALO_ERR_INVALID_ARG;
    if (!m->mock_rtc_present) return HALO_ERR_NOT_READY;
    *out = m->mock_rtc_rec;
    return HALO_OK;
}

static halo_status_t mock_persist_write_rtc(void *ctx, const halo_persist_emerg_record_t *rec) {
    halo_mock_hw_t *m = (halo_mock_hw_t *)ctx;
    if (!rec) return HALO_ERR_INVALID_ARG;
    if (m->mock_rtc_write_fail) return HALO_ERR_IO;
    m->mock_rtc_rec = *rec;
    m->mock_rtc_present = true;
    m->mock_rtc_write_count++;
    return HALO_OK;
}

static halo_status_t mock_persist_read_nv(void *ctx, uint8_t slot_idx, halo_persist_emerg_record_t *out) {
    halo_mock_hw_t *m = (halo_mock_hw_t *)ctx;
    if (!out || slot_idx >= 2u) return HALO_ERR_INVALID_ARG;
    if (!m->mock_nv_present[slot_idx]) return HALO_ERR_NOT_READY;
    *out = m->mock_nv_slot[slot_idx];
    return HALO_OK;
}

static halo_status_t mock_persist_write_nv(void *ctx, uint8_t slot_idx, const halo_persist_emerg_record_t *rec) {
    halo_mock_hw_t *m = (halo_mock_hw_t *)ctx;
    if (!rec || slot_idx >= 2u) return HALO_ERR_INVALID_ARG;
    if (m->mock_nv_write_fail) return HALO_ERR_IO;
    m->mock_nv_slot[slot_idx] = *rec;
    m->mock_nv_present[slot_idx] = true;
    m->mock_nv_write_count++;
    return HALO_OK;
}

void halo_mock_hw_init(halo_mock_hw_t *m) {
    if (!m) return;
    memset(m, 0, sizeof(*m));
    m->now_ms = 1000u;
    m->ble_connected = true;
    m->ble_encrypted = true;
    m->ext_acc = HALO_EXT_ACC_DAILY_MINI;
    m->privacy_hw_verified_mock_fixture = false; /* Honest unfrozen HW default */
    m->usbc.physical_transport_verified = false;
    m->i2c_bmi270_chip_id = 0x24u;
    m->i2c_bmi270_internal_status = 0x01u;
    /* Realistic TI BQ27427 SLUUCD5B async SOFT_RESET default settle time (1000 ms, never 0 us!) */
    m->bq27427_settle_delay_ms[0] = 1000u;
    m->bq27427_settle_delay_ms[1] = 1000u;
    m->bq27427_ctrl_status[0] = (uint16_t)(1u << 7); /* INITCOMP=1, SS=0 (UNSEALED) */
    m->bq27427_ctrl_status[1] = (uint16_t)(1u << 7);
    snprintf(m->ota_active_slot, sizeof(m->ota_active_slot), "ota_0");

    m->ntc_c_x10[HALO_ADC_NTC_SKIN_L] = 355;
    m->ntc_c_x10[HALO_ADC_NTC_SKIN_R] = 358;

    const halo_cell_sample_t defaults[HALO_CELL_COUNT] = {
        { HALO_CELL_RIGHT_BASE,       HALO_CELL_ROLE_BASE,       true, 3920u, -15, 80u, 320, 4200u, false, 0u, HALO_MEAS_MEASURED, HALO_CELL_VALID_ALL, true, HALO_CHG_IDLE },
        { HALO_CELL_RIGHT_DETACHABLE, HALO_CELL_ROLE_DETACHABLE, true, 4120u, -45, 85u, 325, 4350u, false, 0u, HALO_MEAS_MEASURED, HALO_CELL_VALID_ALL, true, HALO_CHG_IDLE },
        { HALO_CELL_LEFT_BASE,        HALO_CELL_ROLE_BASE,       true, 3910u, -15, 79u, 318, 4200u, false, 0u, HALO_MEAS_MEASURED, HALO_CELL_VALID_ALL, true, HALO_CHG_IDLE },
        { HALO_CELL_LEFT_DETACHABLE,  HALO_CELL_ROLE_DETACHABLE, true, 4110u, -45, 84u, 322, 4350u, false, 0u, HALO_MEAS_MEASURED, HALO_CELL_VALID_ALL, true, HALO_CHG_IDLE }
    };
    memcpy(m->cells, defaults, sizeof(defaults));

    m->hal.time.ctx = m;
    m->hal.time.now_ms = mock_now_ms;
    m->hal.time.sleep_ms = mock_sleep_ms;

    m->hal.gpio.ctx = m;
    m->hal.gpio.read = mock_gpio_read;
    m->hal.gpio.write = mock_gpio_write;

    m->hal.i2c.ctx = m;
    m->hal.i2c.write_reg = mock_i2c_write;
    m->hal.i2c.read_reg = mock_i2c_read;

    m->hal.adc.ctx = m;
    m->hal.adc.read_mv = mock_adc_read_mv;
    m->hal.adc.read_temp_c_x10 = mock_adc_read_temp;

    m->hal.power_hw.ctx = m;
    m->hal.power_hw.sample_cell = mock_sample_cell;
    m->hal.power_hw.set_charge_enable = mock_set_charge_enable;
    m->hal.power_hw.read_wet_cutoff = mock_read_wet;
    m->hal.power_hw.read_accessory = mock_read_accessory;
    m->hal.power_hw.set_opt_rail_enable = mock_set_opt_rail;

    m->hal.audio.ctx = m;
    m->hal.audio.start_mic = mock_audio_start;
    m->hal.audio.stop_mic = mock_audio_stop;
    m->hal.audio.play_tts_or_cue = mock_audio_play;
    m->hal.audio.stop_playback = mock_audio_stop_play;

    m->hal.camera.ctx = m;
    m->hal.camera.is_privacy_interlock_verified = mock_cam_privacy_ok;
    m->hal.camera.capture_jpeg = mock_cam_capture;
    m->hal.camera.release_frame = mock_cam_release;

    m->hal.wireless.ctx = m;
    m->hal.wireless.ble_is_connected = mock_ble_connected;
    m->hal.wireless.ble_is_encrypted = mock_ble_encrypted;
    m->hal.wireless.ble_send_frame = mock_ble_send;
    m->hal.wireless.wifi_start_media_ap = mock_wifi_start;
    m->hal.wireless.wifi_stop_media_ap = mock_wifi_stop;
    m->hal.wireless.wifi_is_active = mock_wifi_active;

    m->hal.usbc.ctx = m;
    m->hal.usbc.get_status = mock_usbc_status;
    m->hal.usbc.ota_begin = mock_ota_begin;
    m->hal.usbc.ota_write_chunk = mock_ota_write;
    m->hal.usbc.ota_commit = mock_ota_commit;
    m->hal.usbc.ota_abort = mock_ota_abort;
    m->hal.usbc.ota_confirm_boot = mock_ota_confirm;

    m->hal.persist.ctx = m;
    m->hal.persist.get_reset_reason = mock_persist_reset_reason;
    m->hal.persist.read_rtc = mock_persist_read_rtc;
    m->hal.persist.write_rtc = mock_persist_write_rtc;
    m->hal.persist.read_nv_slot = mock_persist_read_nv;
    m->hal.persist.write_nv_slot = mock_persist_write_nv;
}

/* Simulates MCU reset boundary:
 * - SW / WDT / BROWNOUT resets retain RTC RAM + NV Flash;
 * - POWER_LOSS (VDD=0V) WIPES RTC RAM completely, preserving ONLY NV Flash! */
void halo_mock_hw_simulate_reset(halo_mock_hw_t *m, halo_reset_reason_t reason) {
    if (!m) return;
    m->mock_reset_reason = reason;
    m->wifi_active = false;
    m->opt_rail_enabled = false;
    m->mic_active = false;
    if (reason == HALO_RESET_POWER_LOSS) {
        m->mock_rtc_present = false;
        memset(&m->mock_rtc_rec, 0, sizeof(m->mock_rtc_rec));
    }
    m->now_ms += 250u;
}

void halo_mock_hw_advance_ms(halo_mock_hw_t *m, uint32_t delta_ms) {
    if (m) m->now_ms += delta_ms;
}

void halo_mock_inject_cell(halo_mock_hw_t *m, halo_cell_slot_t slot, bool present,
                           uint16_t voltage_mv, uint8_t soc_pct, int16_t temp_c_x10,
                           uint16_t hw_prot_flags) {
    if (!m || slot >= HALO_CELL_COUNT) return;
    m->cells[slot].present = present;
    m->cells[slot].voltage_mv = voltage_mv;
    m->cells[slot].soc_pct = soc_pct;
    m->cells[slot].temp_c_x10 = temp_c_x10;
    m->cells[slot].hw_prot_flags = hw_prot_flags;
}

void halo_mock_inject_cell_observability(halo_mock_hw_t *m, halo_cell_slot_t slot,
                                         halo_meas_state_t meas_state, uint8_t valid_mask,
                                         bool hw_prot_observable, halo_charger_state_t chg_state) {
    if (!m || slot >= HALO_CELL_COUNT) return;
    m->cells[slot].meas_state = meas_state;
    m->cells[slot].valid_mask = valid_mask;
    m->cells[slot].hw_prot_observable = hw_prot_observable;
    m->cells[slot].charger_state = chg_state;
}

void halo_mock_inject_skin_temp(halo_mock_hw_t *m, int16_t left_c_x10, int16_t right_c_x10) {
    if (!m) return;
    m->ntc_c_x10[HALO_ADC_NTC_SKIN_L] = left_c_x10;
    m->ntc_c_x10[HALO_ADC_NTC_SKIN_R] = right_c_x10;
}

void halo_mock_inject_wet_cutoff(halo_mock_hw_t *m, bool wet_left, bool wet_right) {
    if (!m) return;
    m->wet_left = wet_left;
    m->wet_right = wet_right;
}

void halo_mock_inject_accessory(halo_mock_hw_t *m, bool opt_det, halo_ext_accessory_t ext_acc) {
    if (!m) return;
    m->opt_det_present = opt_det;
    m->ext_acc = ext_acc;
}

void halo_mock_inject_usbc(halo_mock_hw_t *m, bool attached, uint16_t max_ma) {
    if (!m) return;
    m->usbc.attached = attached;
    m->usbc.pd_or_5v_present = attached;
    m->usbc.max_current_ma = attached ? max_ma : 0u;
    m->usbc.cdc_maintenance_open = attached;
    m->usbc.physical_transport_verified = false;
}
