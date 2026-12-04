/*
 * ZYD HALO Compiled C11 Firmware Core Simulator CLI (zyd_halo_fw_sim)
 * Reads one line per command from stdin, runs the compiled C11 firmware core
 * (HAL mock + BSP + 4-battery + thermal governor + FSM + C11 protocol engine),
 * and prints one canonical JSON response line to stdout.
 *
 * Supports:
 *   - Any standard protocol JSON request envelope (forwarded verbatim to C11 protocol_engine)
 *   - Simulator control lines prefixed with "@sim " for cross-verifying the shared
 *     interfaces/device_protocol/test_vectors/protocol_vectors.json directly against C11!
 */

#include "halo/bsp/bsp_board_config.h"
#include "halo/core/fw_app.h"
#include "halo/drivers/mock/hal_mock.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int parse_slot(const char *name) {
    if (strcmp(name, "right_base") == 0) return HALO_CELL_RIGHT_BASE;
    if (strcmp(name, "right_detachable") == 0) return HALO_CELL_RIGHT_DETACHABLE;
    if (strcmp(name, "left_base") == 0) return HALO_CELL_LEFT_BASE;
    if (strcmp(name, "left_detachable") == 0) return HALO_CELL_LEFT_DETACHABLE;
    return -1;
}

int main(void) {
    halo_board_config_t cfg;
    halo_mock_hw_t hw;
    halo_fw_app_t app;

    halo_bsp_get_host_mock_config(&cfg);
    halo_mock_hw_init(&hw);
    if (halo_fw_app_init(&app, &cfg, &hw.hal, "zyd-halo-a0-c11-sim-001",
                         "zyd-halo-a0-sim-dev-secret-do-not-use-in-prod") != HALO_OK) {
        fprintf(stderr, "fw_app_init failed\n");
        return 1;
    }

    char line[4096];
    char resp[4096];

    while (fgets(line, sizeof(line), stdin) != NULL) {
        size_t len = strlen(line);
        while (len > 0u && (line[len - 1u] == '\n' || line[len - 1u] == '\r')) {
            line[--len] = '\0';
        }
        if (len == 0u) continue;

        if (strncmp(line, "@sim ", 5) == 0) {
            const char *cmd = line + 5;
            if (strcmp(cmd, "reset") == 0) {
                halo_mock_hw_init(&hw);
                (void)halo_fw_app_init(&app, &cfg, &hw.hal, "zyd-halo-a0-c11-sim-001",
                                       "zyd-halo-a0-sim-dev-secret-do-not-use-in-prod");
            } else if (strcmp(cmd, "button hold_3s_pairing_window") == 0) {
                halo_fw_app_button_action(&app, HALO_EV_BUTTON_HOLD_3S_PAIRING);
            } else if (strcmp(cmd, "button hold_1s_revoke") == 0) {
                halo_fw_app_button_action(&app, HALO_EV_BUTTON_HOLD_1S_REVOKE);
            } else if (strcmp(cmd, "disconnect") == 0) {
                halo_fw_app_on_ble_disconnect(&app);
            } else if (strncmp(cmd, "battery ", 8) == 0) {
                char slot_name[32] = {0};
                int present = -1, vmv = -1, soc = -1, temp = -9999, flags = -1;
                if (sscanf(cmd + 8, "%31s %d %d %d %d %d", slot_name, &present, &vmv, &soc, &temp, &flags) >= 2) {
                    int s = parse_slot(slot_name);
                    if (s >= 0) {
                        halo_cell_sample_t *c = &hw.cells[s];
                        if (present >= 0) c->present = (present != 0);
                        if (vmv >= 0) c->voltage_mv = (uint16_t)vmv;
                        if (soc >= 0) c->soc_pct = (uint8_t)soc;
                        if (temp > -9000) c->temp_c_x10 = (int16_t)temp;
                        if (flags >= 0) c->hw_prot_flags = (uint16_t)flags;
                        halo_mock_hw_advance_ms(&hw, 100u);
                        halo_fw_app_step(&app);
                    }
                }
            } else if (strncmp(cmd, "thermal ", 8) == 0) {
                int sl = 355, sr = 358;
                if (sscanf(cmd + 8, "%d %d", &sl, &sr) == 2) {
                    halo_mock_inject_skin_temp(&hw, (int16_t)sl, (int16_t)sr);
                    halo_mock_hw_advance_ms(&hw, 100u);
                    halo_fw_app_step(&app);
                }
            } else if (strncmp(cmd, "fault ", 6) == 0) {
                char key[48] = {0};
                int val = 0;
                if (sscanf(cmd + 6, "%47s %d", key, &val) == 2) {
                    if (strcmp(key, "wet_left") == 0) hw.wet_left = (val != 0);
                    else if (strcmp(key, "wet_right") == 0) hw.wet_right = (val != 0);
                    else if (strcmp(key, "camera_fail") == 0) hw.camera_fail = (val != 0);
                    else if (strcmp(key, "wifi_fail") == 0) hw.wifi_fail = (val != 0);
                    else if (strcmp(key, "privacy_hw_verified_mock_fixture") == 0) hw.privacy_hw_verified_mock_fixture = (val != 0);
                    halo_mock_hw_advance_ms(&hw, 100u);
                    halo_fw_app_step(&app);
                }
            }
            printf("{\"sim_ok\":true,\"fsm_state\":\"%s\",\"session_epoch\":%u}\n",
                   halo_fsm_state_name(app.fsm.state), (unsigned)app.proto.session_epoch);
            fflush(stdout);
            continue;
        }

        halo_mock_hw_advance_ms(&hw, 10u);
        size_t n = halo_fw_app_handle_protocol(&app, line, len, resp, sizeof(resp));
        if (n > 0u) {
            printf("%s\n", resp);
        } else {
            printf("{\"status\":\"error\",\"error\":{\"code\":1001,\"name\":\"ERR_MALFORMED_FRAME\"}}\n");
        }
        fflush(stdout);
    }
    return 0;
}
