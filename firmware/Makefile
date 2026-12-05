CC ?= gcc
AR ?= ar
CFLAGS ?= -std=c11 -Wall -Wextra -Werror -Wpedantic -O2 -Iinclude

BUILD_DIR := build

CORE_SRCS := \
	src/bsp/bsp_profiles.c \
	src/core/sha256_hmac.c \
	src/core/event_queue.c \
	src/core/scheduler.c \
	src/core/battery_mgr.c \
	src/core/power_mgr.c \
	src/core/state_machine.c \
	src/core/dfu_mgr.c \
	src/core/protocol_engine.c \
	src/core/fw_app.c \
	src/drivers/i2c/i2c_router.c \
	src/drivers/mock/hal_mock.c \
	src/drivers/esp32s3_stub/esp32s3_hal_adapter.c

CORE_OBJS := $(patsubst %.c,$(BUILD_DIR)/%.o,$(CORE_SRCS))

.PHONY: all test clean esp32s3-target

all: $(BUILD_DIR)/libzyd_halo_fw_core.a $(BUILD_DIR)/zyd_halo_host_tests $(BUILD_DIR)/zyd_halo_fw_sim

$(BUILD_DIR)/%.o: %.c
	@mkdir -p $(dir $@)
	$(CC) $(CFLAGS) -c $< -o $@

$(BUILD_DIR)/libzyd_halo_fw_core.a: $(CORE_OBJS)
	$(AR) rcs $@ $^

$(BUILD_DIR)/zyd_halo_host_tests: tests/test_fw_core.c $(BUILD_DIR)/libzyd_halo_fw_core.a
	$(CC) $(CFLAGS) $< $(BUILD_DIR)/libzyd_halo_fw_core.a -o $@

$(BUILD_DIR)/zyd_halo_fw_sim: src/app/main_sim_cli.c $(BUILD_DIR)/libzyd_halo_fw_core.a
	$(CC) $(CFLAGS) $< $(BUILD_DIR)/libzyd_halo_fw_core.a -o $@

test: all
	./$(BUILD_DIR)/zyd_halo_host_tests

# Real ESP32-S3 Xtensa LX7 target cross-compilation (core + BSP + 4-cell safety + ESP32-S3 adapter)
ESP32S3_CC ?= xtensa-esp32s3-elf-gcc
ESP32S3_AR ?= xtensa-esp32s3-elf-ar
ESP32S3_SIZE ?= xtensa-esp32s3-elf-size
ESP32S3_READELF ?= xtensa-esp32s3-elf-readelf
ESP32S3_BUILD_DIR := build_esp32s3
ESP32S3_CFLAGS := -std=c11 -Wall -Wextra -Werror -Wpedantic -Os -mlongcalls -ffunction-sections -fdata-sections -Iinclude
ESP32S3_CORE_SRCS := $(filter-out src/drivers/mock/hal_mock.c,$(CORE_SRCS))
ESP32S3_CORE_OBJS := $(patsubst %.c,$(ESP32S3_BUILD_DIR)/%.o,$(ESP32S3_CORE_SRCS))

$(ESP32S3_BUILD_DIR)/%.o: %.c
	@mkdir -p $(dir $@)
	$(ESP32S3_CC) $(ESP32S3_CFLAGS) -c $< -o $@

$(ESP32S3_BUILD_DIR)/libzyd_halo_fw_core_esp32s3.a: $(ESP32S3_CORE_OBJS)
	$(ESP32S3_AR) rcs $@ $^

$(ESP32S3_BUILD_DIR)/zyd_halo_fw_esp32s3_core.elf: src/app/esp32s3_target_entry.c $(ESP32S3_BUILD_DIR)/libzyd_halo_fw_core_esp32s3.a
	$(ESP32S3_CC) $(ESP32S3_CFLAGS) -Wl,--gc-sections -Wl,-Map=$(ESP32S3_BUILD_DIR)/zyd_halo_fw_esp32s3_core.map $< $(ESP32S3_BUILD_DIR)/libzyd_halo_fw_core_esp32s3.a -o $@

esp32s3-target: $(ESP32S3_BUILD_DIR)/libzyd_halo_fw_core_esp32s3.a $(ESP32S3_BUILD_DIR)/zyd_halo_fw_esp32s3_core.elf
	$(ESP32S3_READELF) -h $(ESP32S3_BUILD_DIR)/zyd_halo_fw_esp32s3_core.elf
	$(ESP32S3_SIZE) -t $(ESP32S3_BUILD_DIR)/libzyd_halo_fw_core_esp32s3.a
	$(ESP32S3_SIZE) -A $(ESP32S3_BUILD_DIR)/zyd_halo_fw_esp32s3_core.elf
	$(ESP32S3_SIZE) $(ESP32S3_BUILD_DIR)/zyd_halo_fw_esp32s3_core.elf

clean:
	rm -rf $(BUILD_DIR) $(ESP32S3_BUILD_DIR)
