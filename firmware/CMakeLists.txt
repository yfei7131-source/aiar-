cmake_minimum_required(VERSION 3.16)
project(zyd_halo_a0_firmware C)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_C_EXTENSIONS OFF)

add_library(zyd_halo_fw_core STATIC
    src/bsp/bsp_profiles.c
    src/core/sha256_hmac.c
    src/core/event_queue.c
    src/core/scheduler.c
    src/core/battery_mgr.c
    src/core/power_mgr.c
    src/core/state_machine.c
    src/core/dfu_mgr.c
    src/core/protocol_engine.c
    src/core/fw_app.c
    src/drivers/i2c/i2c_router.c
    src/drivers/mock/hal_mock.c
    src/drivers/esp32s3_stub/esp32s3_hal_adapter.c
)

target_include_directories(zyd_halo_fw_core PUBLIC
    ${CMAKE_CURRENT_SOURCE_DIR}/include
)

if(MSVC)
    target_compile_options(zyd_halo_fw_core PRIVATE /W4 /WX)
else()
    target_compile_options(zyd_halo_fw_core PRIVATE -Wall -Wextra -Werror -Wpedantic)
endif()

add_executable(zyd_halo_host_tests tests/test_fw_core.c)
target_link_libraries(zyd_halo_host_tests PRIVATE zyd_halo_fw_core)

add_executable(zyd_halo_fw_sim src/app/main_sim_cli.c)
target_link_libraries(zyd_halo_fw_sim PRIVATE zyd_halo_fw_core)

enable_testing()
add_test(NAME host_fw_core_and_fault_injection COMMAND zyd_halo_host_tests)
