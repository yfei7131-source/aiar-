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

.PHONY: all test clean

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

clean:
	rm -rf $(BUILD_DIR)
