#!/usr/bin/env bash
set -euo pipefail

# Reproducible IC01-R1-P (PF1/PF2) isolated verification runner.
# NEVER modifies production firmware/src, firmware/include, configs, or images!
# Works strictly in /tmp/zyd_halo_r1p_verify using read-only git archive from fixed 0ca5e6a9.

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../.." && pwd)"
R1P_DIR="${REPO_ROOT}/firmware/docs/ic01_r1p"
CAND_DIR="${R1P_DIR}/isolated_candidate"
LOG_DIR="${R1P_DIR}/logs"
PATCH_FILE="${CAND_DIR}/patches/gap_r1o_02_nv_safety_minimal.patch"
FIXED_COMMIT="0ca5e6a92f374685f47fc159b5b1de563b187904"

WORK_BASE="/tmp/zyd_halo_r1p_verify"
rm -rf "${WORK_BASE}"
mkdir -p "${WORK_BASE}/orig" "${WORK_BASE}/patched" "${LOG_DIR}"

# 1. Export clean read-only copies of fixed 0ca5e6a9:firmware
git -C "${REPO_ROOT}" archive "${FIXED_COMMIT}" firmware | tar -x -C "${WORK_BASE}/orig"
git -C "${REPO_ROOT}" archive "${FIXED_COMMIT}" firmware | tar -x -C "${WORK_BASE}/patched"

# 2. Generate exact minimal unified patch against 0ca5e6a9 and verify clean git apply!
mkdir -p "${CAND_DIR}/patches"
cp "${CAND_DIR}/include/halo/core/fw_app.h" "${WORK_BASE}/patched/firmware/include/halo/core/fw_app.h"
cp "${CAND_DIR}/src/core/fw_app.c" "${WORK_BASE}/patched/firmware/src/core/fw_app.c"

(
  cd "${WORK_BASE}"
  diff -uN orig/firmware/include/halo/core/fw_app.h patched/firmware/include/halo/core/fw_app.h || true
  diff -uN orig/firmware/src/core/fw_app.c patched/firmware/src/core/fw_app.c || true
) | sed -e 's|^--- orig/|--- a/|' -e 's|^+++ patched/|+++ b/|' > "${PATCH_FILE}"

{
  echo "=== PF1/PF2 MINIMAL PATCH VERIFICATION ==="
  echo "Date UTC: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "Base commit: ${FIXED_COMMIT}"
  echo "Patch file: firmware/docs/ic01_r1p/isolated_candidate/patches/gap_r1o_02_nv_safety_minimal.patch"
  echo "Patch SHA256: $(sha256sum "${PATCH_FILE}" | awk '{print $1}')"
  rm -rf "${WORK_BASE}/apply_test"
  mkdir -p "${WORK_BASE}/apply_test"
  git -C "${REPO_ROOT}" archive "${FIXED_COMMIT}" firmware | tar -x -C "${WORK_BASE}/apply_test"
  git -C "${WORK_BASE}/apply_test" init -q
  git -C "${WORK_BASE}/apply_test" apply --stat "${PATCH_FILE}"
  git -C "${WORK_BASE}/apply_test" apply --check -v "${PATCH_FILE}"
  git -C "${WORK_BASE}/apply_test" apply "${PATCH_FILE}"
  cmp -s "${WORK_BASE}/apply_test/firmware/include/halo/core/fw_app.h" "${CAND_DIR}/include/halo/core/fw_app.h"
  cmp -s "${WORK_BASE}/apply_test/firmware/src/core/fw_app.c" "${CAND_DIR}/src/core/fw_app.c"
  echo "PATCH_APPLY_AND_BYTE_PARITY=PASS (exit_code=0)"
} > "${LOG_DIR}/pf2_patch_apply_check.log" 2>&1

CFLAGS_HOST="-std=c11 -Wall -Wextra -Werror -Wpedantic -O2"
CORE_SRCS="src/bsp/bsp_profiles.c src/core/sha256_hmac.c src/core/event_queue.c src/core/scheduler.c src/core/battery_mgr.c src/core/power_mgr.c src/core/state_machine.c src/core/dfu_mgr.c src/core/protocol_engine.c src/core/fw_app.c src/drivers/i2c/i2c_router.c src/drivers/mock/hal_mock.c src/drivers/esp32s3_stub/esp32s3_hal_adapter.c"

# 3. Compile & run PF1 counterexample reproduction on UNMODIFIED 0ca5e6a9
{
  echo "=== PF1 COUNTEREXAMPLE REPRODUCTION ON UNMODIFIED 0ca5e6a9 ==="
  echo "Compiler: $(gcc --version | head -n 1)"
  echo "Command: gcc ${CFLAGS_HOST} -Iinclude <CORE_SRCS> test_pf1_0ca5e6a9_counterexamples.c -o pf1_ce_bin"
  cd "${WORK_BASE}/orig/firmware"
  gcc ${CFLAGS_HOST} -Iinclude ${CORE_SRCS} "${CAND_DIR}/tests/test_pf1_0ca5e6a9_counterexamples.c" -o "${WORK_BASE}/pf1_ce_bin"
  "${WORK_BASE}/pf1_ce_bin"
  echo "PF1_CE_EXIT_CODE=$?"
} > "${LOG_DIR}/pf1_0ca5e6a9_counterexamples.log" 2>&1

# 4. Compile & run PF2 host regression + core + legacy R1E/R1H delta audit on PATCHED isolated candidate
{
  echo "=== PF2 HOST LOGIC REGRESSION ON ISOLATED CANDIDATE (HOST MOCK ONLY; EVT NOT_RUN) ==="
  echo "Compiler: $(gcc --version | head -n 1)"
  cd "${WORK_BASE}/patched/firmware"

  echo "--- [4.1] PF2 Unified NV Safety Admission Suite (9/9) ---"
  gcc ${CFLAGS_HOST} -Iinclude ${CORE_SRCS} "${CAND_DIR}/tests/test_pf2_nv_admission_regression.c" -o "${WORK_BASE}/pf2_reg_bin"
  "${WORK_BASE}/pf2_reg_bin"
  echo "PF2_REGRESSION_EXIT_CODE=$?"

  echo ""
  echo "--- [4.2] Inherited Core Host Suite (test_fw_core.c) ---"
  gcc ${CFLAGS_HOST} -Iinclude ${CORE_SRCS} tests/test_fw_core.c -o "${WORK_BASE}/fw_core_bin"
  "${WORK_BASE}/fw_core_bin"
  echo "FW_CORE_EXIT_CODE=$?"

  echo ""
  echo "--- [4.3] Inherited R1-E/R1-F Suite (test_ic01_r1e_regression.c) — Delta Check ---"
  gcc ${CFLAGS_HOST} -Iinclude ${CORE_SRCS} tests/test_ic01_r1e_regression.c -o "${WORK_BASE}/r1e_reg_bin"
  set +e
  "${WORK_BASE}/r1e_reg_bin"
  RC_R1E=$?
  set -e
  echo "LEGACY_R1E_EXIT_CODE=${RC_R1E} (Expected behavioral delta at R1F-T06 line 318: legacy test asserted 1-cell 3150 mV writes NV, which GAP-R1O-02 intentionally defers to 0 NV writes!)"

  echo ""
  echo "--- [4.4] Inherited R1-H Suite (test_ic01_r1h_remediation.c) — Delta Check ---"
  gcc ${CFLAGS_HOST} -Iinclude ${CORE_SRCS} tests/test_ic01_r1h_remediation.c -o "${WORK_BASE}/r1h_reg_bin"
  set +e
  "${WORK_BASE}/r1h_reg_bin"
  RC_R1H=$?
  set -e
  echo "LEGACY_R1H_EXIT_CODE=${RC_R1H} (Expected behavioral delta at R1H-T04 line 333: legacy test asserted 1-cell 3150 mV flushes NV, which GAP-R1O-02 intentionally defers to 0 NV writes!)"
} > "${LOG_DIR}/pf2_host_regression.log" 2>&1

# 5. Real ESP32-S3 Xtensa LX7 target cross-compilation of isolated candidate (core ELF, NOT full ESP-IDF image!)
TOOLCHAIN_BIN="/home/zyd/esp-toolchain/xtensa-esp-elf/bin"
{
  echo "=== PF2 ESP32-S3 XTENSA LX7 TARGET CORE CROSS-COMPILATION (ISOLATED CANDIDATE) ==="
  echo "Honesty Boundary: Standalone Xtensa LX7 ELF core compilation ONLY; full ESP-IDF FreeRTOS/NVS/Wi-Fi/BLE flashable image is BLOCKED (idf.py ABSENT) and physical EVT board is NOT_RUN."
  export PATH="${TOOLCHAIN_BIN}:${PATH}"
  which xtensa-esp32s3-elf-gcc
  xtensa-esp32s3-elf-gcc --version | head -n 1
  which idf.py || echo "IDF_PY=ABSENT"

  XT_CFLAGS="-std=c11 -Wall -Wextra -Werror -Wpedantic -Os -mlongcalls -ffunction-sections -fdata-sections -Iinclude"
  TARGET_SRCS="src/bsp/bsp_profiles.c src/core/sha256_hmac.c src/core/event_queue.c src/core/scheduler.c src/core/battery_mgr.c src/core/power_mgr.c src/core/state_machine.c src/core/dfu_mgr.c src/core/protocol_engine.c src/core/fw_app.c src/drivers/i2c/i2c_router.c src/drivers/esp32s3_stub/esp32s3_hal_adapter.c"

  # Measure baseline 0ca5e6a9 fw_app.o size for exact delta comparison
  mkdir -p "${WORK_BASE}/xt_orig" "${WORK_BASE}/xt_build"
  cd "${WORK_BASE}/orig/firmware"
  xtensa-esp32s3-elf-gcc ${XT_CFLAGS} -c src/core/fw_app.c -o "${WORK_BASE}/xt_orig/fw_app_0ca5e6a9.o"

  cd "${WORK_BASE}/patched/firmware"
  OBJS=""
  for src in ${TARGET_SRCS}; do
    obj="${WORK_BASE}/xt_build/$(basename "${src}" .c).o"
    xtensa-esp32s3-elf-gcc ${XT_CFLAGS} -c "${src}" -o "${obj}"
    OBJS="${OBJS} ${obj}"
  done
  xtensa-esp32s3-elf-ar rcs "${WORK_BASE}/xt_build/libzyd_halo_fw_core_r1p.a" ${OBJS}
  xtensa-esp32s3-elf-gcc ${XT_CFLAGS} -Wl,--gc-sections -Wl,-Map="${WORK_BASE}/xt_build/r1p_core.map" \
    src/app/esp32s3_target_entry.c "${WORK_BASE}/xt_build/libzyd_halo_fw_core_r1p.a" \
    -o "${WORK_BASE}/xt_build/zyd_halo_fw_esp32s3_r1p_core.elf"
  echo "TARGET_COMPILE_EXIT_CODE=$?"
  echo "ELF_SHA256=$(sha256sum "${WORK_BASE}/xt_build/zyd_halo_fw_esp32s3_r1p_core.elf" | awk '{print $1}')"
  xtensa-esp32s3-elf-readelf -h "${WORK_BASE}/xt_build/zyd_halo_fw_esp32s3_r1p_core.elf"
  echo "--- fw_app.o Size Delta (0ca5e6a9 baseline vs R1-P isolated candidate) ---"
  xtensa-esp32s3-elf-size "${WORK_BASE}/xt_orig/fw_app_0ca5e6a9.o" "${WORK_BASE}/xt_build/fw_app.o"
  echo "--- Static Archive & Core ELF Size ---"
  xtensa-esp32s3-elf-size -t "${WORK_BASE}/xt_build/libzyd_halo_fw_core_r1p.a"
  xtensa-esp32s3-elf-size "${WORK_BASE}/xt_build/zyd_halo_fw_esp32s3_r1p_core.elf"
} > "${LOG_DIR}/pf2_esp32s3_target_compile.log" 2>&1

echo "ALL_R1P_VERIFICATION_STEPS_COMPLETE"
