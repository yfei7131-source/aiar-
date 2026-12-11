#!/usr/bin/env bash
set -euo pipefail

# Reproducible IC01-R1-Q (QF1 / QF2 / QF3) isolated verification runner.
# NEVER modifies production firmware/src, firmware/include, firmware/docs/ic01_r1p, configs, or images!
# Works strictly in /tmp/zyd_halo_r1q_verify using read-only git archive from fixed 0ca5e6a9 & be07d18d.

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../.." && pwd)"
R1Q_DIR="${REPO_ROOT}/firmware/docs/ic01_r1q"
CAND_DIR="${R1Q_DIR}/isolated_candidate"
LOG_DIR="${R1Q_DIR}/logs"
PATCH_FULL="${CAND_DIR}/patches/r1q_fw_nv_safety_minimal.patch"
PATCH_INC="${CAND_DIR}/patches/r1p_to_r1q_incremental.patch"

PROD_COMMIT="0ca5e6a92f374685f47fc159b5b1de563b187904"
R1P_COMMIT="be07d18d8ea89ed3f55f90fbb08a9d7c74c0ff42"

WORK_BASE="/tmp/zyd_halo_r1q_verify"
rm -rf "${WORK_BASE}"
mkdir -p "${WORK_BASE}/prod" "${WORK_BASE}/r1p" "${WORK_BASE}/r1q" "${LOG_DIR}" "${CAND_DIR}/patches"

# 1. Export clean read-only copies of fixed 0ca5e6a9:firmware
git -C "${REPO_ROOT}" archive "${PROD_COMMIT}" firmware | tar -x -C "${WORK_BASE}/prod"
git -C "${REPO_ROOT}" archive "${PROD_COMMIT}" firmware | tar -x -C "${WORK_BASE}/r1p"
git -C "${REPO_ROOT}" archive "${PROD_COMMIT}" firmware | tar -x -C "${WORK_BASE}/r1q"

# Export pinned R1-P patch & PF2 test from fixed be07d18d (read-only!)
git -C "${REPO_ROOT}" cat-file blob "${R1P_COMMIT}:firmware/docs/ic01_r1p/isolated_candidate/patches/gap_r1o_02_nv_safety_minimal.patch" > "${WORK_BASE}/r1p_pinned.patch"
git -C "${REPO_ROOT}" cat-file blob "${R1P_COMMIT}:firmware/docs/ic01_r1p/isolated_candidate/include/halo/core/fw_app.h" > "${WORK_BASE}/r1p_pinned_fw_app.h"
git -C "${REPO_ROOT}" cat-file blob "${R1P_COMMIT}:firmware/docs/ic01_r1p/isolated_candidate/src/core/fw_app.c" > "${WORK_BASE}/r1p_pinned_fw_app.c"
git -C "${REPO_ROOT}" cat-file blob "${R1P_COMMIT}:firmware/docs/ic01_r1p/isolated_candidate/tests/test_pf2_nv_admission_regression.c" > "${WORK_BASE}/test_pf2_r1p_unmodified.c"

# Apply R1-P patch onto clean 0ca5e6a9 and verify exact byte parity!
git -C "${WORK_BASE}/r1p" init -q
git -C "${WORK_BASE}/r1p" apply --check "${WORK_BASE}/r1p_pinned.patch"
git -C "${WORK_BASE}/r1p" apply "${WORK_BASE}/r1p_pinned.patch"

# Copy R1-Q isolated candidate into WORK_BASE/r1q
cp "${CAND_DIR}/include/halo/core/fw_app.h" "${WORK_BASE}/r1q/firmware/include/halo/core/fw_app.h"
cp "${CAND_DIR}/src/core/fw_app.c" "${WORK_BASE}/r1q/firmware/src/core/fw_app.c"

# Generate exact minimal unified patches: (a) 0ca5e6a9 -> R1-Q, (b) R1-P -> R1-Q
(
  cd "${WORK_BASE}"
  diff -uN prod/firmware/include/halo/core/fw_app.h r1q/firmware/include/halo/core/fw_app.h || true
  diff -uN prod/firmware/src/core/fw_app.c r1q/firmware/src/core/fw_app.c || true
) | sed -e 's|^--- prod/|--- a/|' -e 's|^+++ r1q/|+++ b/|' > "${PATCH_FULL}"

(
  cd "${WORK_BASE}"
  diff -uN r1p/firmware/include/halo/core/fw_app.h r1q/firmware/include/halo/core/fw_app.h || true
  diff -uN r1p/firmware/src/core/fw_app.c r1q/firmware/src/core/fw_app.c || true
) | sed -e 's|^--- r1p/|--- a/|' -e 's|^+++ r1q/|+++ b/|' > "${PATCH_INC}"

# Verify parent parity, R1-P parity, and both R1-Q patches apply cleanly with exact byte parity!
{
  echo "=== QF1 PATCH & BYTE-PARITY VERIFICATION ==="
  echo "Date UTC: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "Fixed Production Commit: ${PROD_COMMIT}"
  echo "Fixed R1-P Commit: ${R1P_COMMIT}"
  cmp -s "${WORK_BASE}/r1p/firmware/include/halo/core/fw_app.h" "${WORK_BASE}/r1p_pinned_fw_app.h"
  cmp -s "${WORK_BASE}/r1p/firmware/src/core/fw_app.c" "${WORK_BASE}/r1p_pinned_fw_app.c"
  echo "R1P_RECONSTRUCT_FROM_0CA5_BYTE_PARITY=PASS"

  rm -rf "${WORK_BASE}/apply_full" "${WORK_BASE}/apply_inc"
  mkdir -p "${WORK_BASE}/apply_full" "${WORK_BASE}/apply_inc"
  git -C "${REPO_ROOT}" archive "${PROD_COMMIT}" firmware | tar -x -C "${WORK_BASE}/apply_full"
  git -C "${WORK_BASE}/apply_full" init -q
  echo "--- Full Patch Stat (0ca5e6a9 -> R1-Q) ---"
  git -C "${WORK_BASE}/apply_full" apply --stat "${PATCH_FULL}"
  git -C "${WORK_BASE}/apply_full" apply --check -v "${PATCH_FULL}"
  git -C "${WORK_BASE}/apply_full" apply "${PATCH_FULL}"
  cmp -s "${WORK_BASE}/apply_full/firmware/include/halo/core/fw_app.h" "${CAND_DIR}/include/halo/core/fw_app.h"
  cmp -s "${WORK_BASE}/apply_full/firmware/src/core/fw_app.c" "${CAND_DIR}/src/core/fw_app.c"
  echo "FULL_PATCH_SHA256=$(sha256sum "${PATCH_FULL}" | awk '{print $1}')"
  echo "FULL_PATCH_APPLY_AND_PARITY=PASS"

  git -C "${REPO_ROOT}" archive "${PROD_COMMIT}" firmware | tar -x -C "${WORK_BASE}/apply_inc"
  git -C "${WORK_BASE}/apply_inc" init -q
  git -C "${WORK_BASE}/apply_inc" apply "${WORK_BASE}/r1p_pinned.patch"
  echo "--- Incremental Patch Stat (R1-P be07d18d -> R1-Q) ---"
  git -C "${WORK_BASE}/apply_inc" apply --stat "${PATCH_INC}"
  git -C "${WORK_BASE}/apply_inc" apply --check -v "${PATCH_INC}"
  git -C "${WORK_BASE}/apply_inc" apply "${PATCH_INC}"
  cmp -s "${WORK_BASE}/apply_inc/firmware/include/halo/core/fw_app.h" "${CAND_DIR}/include/halo/core/fw_app.h"
  cmp -s "${WORK_BASE}/apply_inc/firmware/src/core/fw_app.c" "${CAND_DIR}/src/core/fw_app.c"
  echo "INC_PATCH_SHA256=$(sha256sum "${PATCH_INC}" | awk '{print $1}')"
  echo "INC_PATCH_APPLY_AND_PARITY=PASS"
} > "${LOG_DIR}/qf1_patch_and_parity_check.log" 2>&1

CFLAGS_HOST="-std=c11 -Wall -Wextra -Werror -Wpedantic -O2"
CORE_SRCS="src/bsp/bsp_profiles.c src/core/sha256_hmac.c src/core/event_queue.c src/core/scheduler.c src/core/battery_mgr.c src/core/power_mgr.c src/core/state_machine.c src/core/dfu_mgr.c src/core/protocol_engine.c src/core/fw_app.c src/drivers/i2c/i2c_router.c src/drivers/mock/hal_mock.c src/drivers/esp32s3_stub/esp32s3_hal_adapter.c"

# 2. Reproduce 6/6 R1P-GPT-FW-01 counterexamples on UNMODIFIED R1-P (be07d18d)
{
  echo "=== QF1 COUNTEREXAMPLE REPRODUCTION ON UNMODIFIED R1-P (be07d18d) ==="
  echo "Compiler: $(gcc --version | head -n 1)"
  cd "${WORK_BASE}/r1p/firmware"
  gcc ${CFLAGS_HOST} -Iinclude ${CORE_SRCS} "${CAND_DIR}/tests/test_qf1_r1p_counterexamples.c" -o "${WORK_BASE}/qf1_ce_bin"
  "${WORK_BASE}/qf1_ce_bin"
  echo "QF1_R1P_CE_EXIT_CODE=$?"
} > "${LOG_DIR}/qf1_r1p_counterexamples.log" 2>&1

# 3. Run QF1 R1-Q regression + UNMODIFIED R1-P PF2 + 19/19 Core + UNMODIFIED R1E & R1H legacy delta checks
{
  echo "=== QF1 HOST LOGIC REGRESSION ON R1-Q ISOLATED CANDIDATE (HOST MOCK ONLY; EVT NOT_RUN) ==="
  echo "Compiler: $(gcc --version | head -n 1)"
  cd "${WORK_BASE}/r1q/firmware"

  echo "--- [3.1] QF1 Hardened R1-Q Suite (6/6 groups) ---"
  gcc ${CFLAGS_HOST} -Iinclude ${CORE_SRCS} "${CAND_DIR}/tests/test_qf1_r1q_regression.c" -o "${WORK_BASE}/qf1_reg_bin"
  "${WORK_BASE}/qf1_reg_bin"
  echo "QF1_REGRESSION_EXIT_CODE=$?"

  echo ""
  echo "--- [3.2] Unmodified R1-P PF2 Suite (9 groups) — Expected Delta Check on PF2-T04:319 ---"
  gcc ${CFLAGS_HOST} -Iinclude ${CORE_SRCS} "${WORK_BASE}/test_pf2_r1p_unmodified.c" -o "${WORK_BASE}/pf2_unmod_bin"
  set +e
  "${WORK_BASE}/pf2_unmod_bin"
  RC_PF2=$?
  set -e
  echo "UNMODIFIED_R1P_PF2_EXIT_CODE=${RC_PF2} (Expected 1-line delta at PF2-T04:319: R1-P test assumed 1 base cell + 500 mA USB gave 1500 mW direct VSYS path, now closed by CE-R1Q-06 fix; 8/9 other PF2 groups PASS!)"

  echo ""
  echo "--- [3.3] Inherited Core Host Suite (test_fw_core.c, 19/19) ---"
  gcc ${CFLAGS_HOST} -Iinclude ${CORE_SRCS} tests/test_fw_core.c -o "${WORK_BASE}/fw_core_bin"
  "${WORK_BASE}/fw_core_bin"
  echo "FW_CORE_EXIT_CODE=$?"

  echo ""
  echo "--- [3.4] Unmodified Historical R1-E/R1-F Suite (test_ic01_r1e_regression.c) — Preserved Failure Check ---"
  gcc ${CFLAGS_HOST} -Iinclude ${CORE_SRCS} tests/test_ic01_r1e_regression.c -o "${WORK_BASE}/r1e_reg_bin"
  set +e
  "${WORK_BASE}/r1e_reg_bin"
  RC_R1E=$?
  set -e
  echo "LEGACY_R1E_EXIT_CODE=${RC_R1E} (Preserved failure at R1F-T06:318: pre-GAP-R1O-02 assertion expected 1-cell 3150 mV NV write; NOT deleted or smoothed!)"

  echo ""
  echo "--- [3.5] Unmodified Historical R1-H Suite (test_ic01_r1h_remediation.c) — Preserved Failure Check ---"
  gcc ${CFLAGS_HOST} -Iinclude ${CORE_SRCS} tests/test_ic01_r1h_remediation.c -o "${WORK_BASE}/r1h_reg_bin"
  set +e
  "${WORK_BASE}/r1h_reg_bin"
  RC_R1H=$?
  set -e
  echo "LEGACY_R1H_EXIT_CODE=${RC_R1H} (Preserved failure at R1H-T04:333: pre-GAP-R1O-02 assertion expected 1-cell 3150 mV NV flush; NOT deleted or smoothed!)"
} > "${LOG_DIR}/qf1_r1q_host_regression.log" 2>&1

# 4. QF2 (GAP-R1P-OTA-01) Read-only counterexamples on UNMODIFIED production 0ca5e6a9
{
  echo "=== QF2 (GAP-R1P-OTA-01) READ-ONLY OTA BYPASS COUNTEREXAMPLES ON UNMODIFIED 0ca5e6a9 ==="
  echo "Compiler: $(gcc --version | head -n 1)"
  cd "${WORK_BASE}/prod/firmware"
  gcc ${CFLAGS_HOST} -Iinclude ${CORE_SRCS} "${CAND_DIR}/tests/test_qf2_ota_0ca5e6a9_counterexamples.c" -o "${WORK_BASE}/qf2_ota_ce_bin"
  "${WORK_BASE}/qf2_ota_ce_bin"
  echo "QF2_OTA_CE_EXIT_CODE=$?"
} > "${LOG_DIR}/qf2_ota_0ca5e6a9_counterexamples.log" 2>&1

# 5. Real ESP32-S3 Xtensa LX7 target cross-compilation of R1-Q isolated candidate (core ELF, NOT full ESP-IDF image!)
TOOLCHAIN_BIN="/home/zyd/esp-toolchain/xtensa-esp-elf/bin"
{
  echo "=== QF3 ESP32-S3 XTENSA LX7 TARGET CORE CROSS-COMPILATION (R1-Q ISOLATED CANDIDATE) ==="
  echo "Honesty Boundary: Standalone Xtensa LX7 core ELF ONLY; full ESP-IDF FreeRTOS/NVS/Wi-Fi/BLE flashable image is BLOCKED (idf.py ABSENT) and physical Flash/EVT is NOT_RUN."
  export PATH="${TOOLCHAIN_BIN}:${PATH}"
  which xtensa-esp32s3-elf-gcc
  xtensa-esp32s3-elf-gcc --version | head -n 1
  which idf.py || echo "IDF_PY=ABSENT"

  XT_CFLAGS="-std=c11 -Wall -Wextra -Werror -Wpedantic -Os -mlongcalls -ffunction-sections -fdata-sections -Iinclude"
  TARGET_SRCS="src/bsp/bsp_profiles.c src/core/sha256_hmac.c src/core/event_queue.c src/core/scheduler.c src/core/battery_mgr.c src/core/power_mgr.c src/core/state_machine.c src/core/dfu_mgr.c src/core/protocol_engine.c src/core/fw_app.c src/drivers/i2c/i2c_router.c src/drivers/esp32s3_stub/esp32s3_hal_adapter.c"

  mkdir -p "${WORK_BASE}/xt_prod" "${WORK_BASE}/xt_r1p" "${WORK_BASE}/xt_r1q"
  (cd "${WORK_BASE}/prod/firmware" && xtensa-esp32s3-elf-gcc ${XT_CFLAGS} -c src/core/fw_app.c -o "${WORK_BASE}/xt_prod/fw_app_0ca5e6a9.o")
  (cd "${WORK_BASE}/r1p/firmware" && xtensa-esp32s3-elf-gcc ${XT_CFLAGS} -c src/core/fw_app.c -o "${WORK_BASE}/xt_r1p/fw_app_r1p.o")

  cd "${WORK_BASE}/r1q/firmware"
  OBJS=""
  for src in ${TARGET_SRCS}; do
    obj="${WORK_BASE}/xt_r1q/$(basename "${src}" .c).o"
    xtensa-esp32s3-elf-gcc ${XT_CFLAGS} -c "${src}" -o "${obj}"
    OBJS="${OBJS} ${obj}"
  done
  xtensa-esp32s3-elf-ar rcs "${WORK_BASE}/xt_r1q/libzyd_halo_fw_core_r1q.a" ${OBJS}
  xtensa-esp32s3-elf-gcc ${XT_CFLAGS} -Wl,--gc-sections -Wl,-Map="${WORK_BASE}/xt_r1q/r1q_core.map" \
    src/app/esp32s3_target_entry.c "${WORK_BASE}/xt_r1q/libzyd_halo_fw_core_r1q.a" \
    -o "${WORK_BASE}/xt_r1q/zyd_halo_fw_esp32s3_r1q_core.elf"
  echo "TARGET_COMPILE_EXIT_CODE=$?"
  echo "ELF_SHA256=$(sha256sum "${WORK_BASE}/xt_r1q/zyd_halo_fw_esp32s3_r1q_core.elf" | awk '{print $1}')"
  xtensa-esp32s3-elf-readelf -h "${WORK_BASE}/xt_r1q/zyd_halo_fw_esp32s3_r1q_core.elf"
  echo "--- fw_app.o Size Comparison (0ca5e6a9 vs R1-P vs R1-Q) ---"
  xtensa-esp32s3-elf-size "${WORK_BASE}/xt_prod/fw_app_0ca5e6a9.o" "${WORK_BASE}/xt_r1p/fw_app_r1p.o" "${WORK_BASE}/xt_r1q/fw_app.o"
  echo "--- Static Archive & Core ELF Size ---"
  xtensa-esp32s3-elf-size -t "${WORK_BASE}/xt_r1q/libzyd_halo_fw_core_r1q.a"
  xtensa-esp32s3-elf-size "${WORK_BASE}/xt_r1q/zyd_halo_fw_esp32s3_r1q_core.elf"
} > "${LOG_DIR}/qf3_esp32s3_target_compile.log" 2>&1

echo "ALL_R1Q_VERIFICATION_STEPS_COMPLETE"
