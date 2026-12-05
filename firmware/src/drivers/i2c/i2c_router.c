#include "halo/hal/hal_i2c_router.h"
#include <string.h>

/* TCA9543A channel enable bitmasks (single control byte write to 7-bit mux address). */
#define HALO_TCA9543A_CH0_MASK (0x01u)
#define HALO_TCA9543A_CH1_MASK (0x02u)

static bool has_single_bus_0x55_conflict(const halo_board_config_t *cfg) {
    if (!cfg) return false;
    if (cfg->i2c_addr_bq27427_right == HALO_I2C_ADDR_UNCONFIRMED ||
        cfg->i2c_addr_bq27427_left == HALO_I2C_ADDR_UNCONFIRMED) {
        return false;
    }
    if (cfg->i2c_addr_bq27427_right != cfg->i2c_addr_bq27427_left) {
        return false;
    }
    if (cfg->i2c_topology == HALO_I2C_TOPO_MUX_TCA9543A &&
        cfg->i2c_mux_addr != HALO_I2C_ADDR_UNCONFIRMED) {
        return false;
    }
    if (cfg->i2c_topology == HALO_I2C_TOPO_DUAL_BUS &&
        cfg->i2c_bus_pcb1 != cfg->i2c_bus_pcb2) {
        return false;
    }
    /* Same address (e.g. dual BQ27427 fixed 0x55) on same bus without mux isolation! */
    return true;
}

halo_status_t halo_i2c_router_init(halo_i2c_router_t *r,
                                   const halo_board_config_t *cfg,
                                   const halo_hal_i2c_t *bus) {
    if (!r || !cfg || !bus) return HALO_ERR_INVALID_ARG;
    memset(r, 0, sizeof(*r));
    r->cfg = cfg;
    r->bus = bus;
    r->conflict_0x55_detected = has_single_bus_0x55_conflict(cfg);
    r->bmi270_level_fault = !cfg->bmi270_vddio_matched;

    if (r->conflict_0x55_detected) {
        return HALO_ERR_I2C_ADDR_CONFLICT;
    }
    if (cfg->i2c_topology == HALO_I2C_TOPO_UNCONFIRMED) {
        return HALO_ERR_HW_UNFROZEN;
    }
    if (cfg->i2c_topology == HALO_I2C_TOPO_MUX_TCA9543A &&
        cfg->i2c_mux_addr == HALO_I2C_ADDR_UNCONFIRMED) {
        return HALO_ERR_HW_UNFROZEN;
    }
    return HALO_OK;
}

halo_status_t halo_i2c_router_resolve(const halo_i2c_router_t *r,
                                      halo_i2c_device_t dev,
                                      uint8_t *bus_id_out,
                                      uint8_t *addr_7bit_out,
                                      uint8_t *mux_mask_out) {
    if (!r || !r->cfg || !bus_id_out || !addr_7bit_out || !mux_mask_out) {
        return HALO_ERR_INVALID_ARG;
    }
    const halo_board_config_t *cfg = r->cfg;
    if (r->conflict_0x55_detected &&
        (dev == HALO_I2C_DEV_BQ27427_RIGHT || dev == HALO_I2C_DEV_BQ27427_LEFT)) {
        return HALO_ERR_I2C_ADDR_CONFLICT;
    }
    if (cfg->i2c_topology == HALO_I2C_TOPO_UNCONFIRMED) {
        return HALO_ERR_HW_UNFROZEN;
    }

    uint8_t addr = HALO_I2C_ADDR_UNCONFIRMED;
    bool is_left_pcb2 = false;
    switch (dev) {
        case HALO_I2C_DEV_BQ27427_RIGHT:
            addr = cfg->i2c_addr_bq27427_right;
            is_left_pcb2 = false;
            break;
        case HALO_I2C_DEV_BQ27427_LEFT:
            addr = cfg->i2c_addr_bq27427_left;
            is_left_pcb2 = true;
            break;
        case HALO_I2C_DEV_TCA6408A:
            addr = cfg->i2c_addr_tca6408a;
            is_left_pcb2 = false;
            break;
        case HALO_I2C_DEV_BMI270:
            if (!cfg->bmi270_vddio_matched) {
                return HALO_ERR_LEVEL_MISMATCH;
            }
            addr = cfg->i2c_addr_bmi270;
            is_left_pcb2 = false;
            break;
        case HALO_I2C_DEV_TUSB320L:
            if (!cfg->usbc_tusb320l_i2c_routed) {
                return HALO_ERR_HW_UNFROZEN;
            }
            addr = cfg->i2c_addr_tusb320l;
            is_left_pcb2 = true;
            break;
        default:
            return HALO_ERR_INVALID_ARG;
    }

    if (addr == HALO_I2C_ADDR_UNCONFIRMED) {
        return HALO_ERR_HW_UNFROZEN;
    }

    if (cfg->i2c_topology == HALO_I2C_TOPO_DUAL_BUS) {
        *bus_id_out = is_left_pcb2 ? cfg->i2c_bus_pcb2 : cfg->i2c_bus_pcb1;
        *mux_mask_out = 0u;
    } else if (cfg->i2c_topology == HALO_I2C_TOPO_MUX_TCA9543A) {
        if (cfg->i2c_mux_addr == HALO_I2C_ADDR_UNCONFIRMED) {
            return HALO_ERR_HW_UNFROZEN;
        }
        *bus_id_out = cfg->i2c_bus_pcb1;
        *mux_mask_out = is_left_pcb2 ? HALO_TCA9543A_CH1_MASK : HALO_TCA9543A_CH0_MASK;
    } else {
        return HALO_ERR_UNSUPPORTED;
    }

    *addr_7bit_out = addr;
    return HALO_OK;
}

static halo_status_t ensure_mux_channel(halo_i2c_router_t *r, uint8_t bus_id, uint8_t mux_mask) {
    if (mux_mask == 0u || r->active_mux_mask == mux_mask) {
        return HALO_OK;
    }
    if (!r->bus || !r->bus->write_reg) {
        return HALO_ERR_NOT_READY;
    }
    /* TCA9543A uses a 1-byte control register write (reg byte carries channel mask). */
    halo_status_t st = r->bus->write_reg(r->bus->ctx, bus_id, r->cfg->i2c_mux_addr, mux_mask, NULL, 0u);
    if (st != HALO_OK) {
        r->err_count++;
        return st;
    }
    r->active_mux_mask = mux_mask;
    r->mux_switch_count++;
    return HALO_OK;
}

halo_status_t halo_i2c_router_write_reg(halo_i2c_router_t *r,
                                        halo_i2c_device_t dev,
                                        uint8_t reg,
                                        const uint8_t *data,
                                        size_t len) {
    if (!r || !r->bus || !r->bus->write_reg) return HALO_ERR_INVALID_ARG;
    uint8_t bus_id = 0u, addr = 0u, mux_mask = 0u;
    halo_status_t st = halo_i2c_router_resolve(r, dev, &bus_id, &addr, &mux_mask);
    if (st != HALO_OK) {
        r->err_count++;
        return st;
    }
    st = ensure_mux_channel(r, bus_id, mux_mask);
    if (st != HALO_OK) return st;

    st = r->bus->write_reg(r->bus->ctx, bus_id, addr, reg, data, len);
    if (st != HALO_OK) {
        r->err_count++;
        return st;
    }
    r->tx_count++;
    return HALO_OK;
}

halo_status_t halo_i2c_router_read_reg(halo_i2c_router_t *r,
                                       halo_i2c_device_t dev,
                                       uint8_t reg,
                                       uint8_t *data_out,
                                       size_t len) {
    if (!r || !r->bus || !r->bus->read_reg) return HALO_ERR_INVALID_ARG;
    uint8_t bus_id = 0u, addr = 0u, mux_mask = 0u;
    halo_status_t st = halo_i2c_router_resolve(r, dev, &bus_id, &addr, &mux_mask);
    if (st != HALO_OK) {
        r->err_count++;
        return st;
    }
    st = ensure_mux_channel(r, bus_id, mux_mask);
    if (st != HALO_OK) return st;

    st = r->bus->read_reg(r->bus->ctx, bus_id, addr, reg, data_out, len);
    if (st != HALO_OK) {
        r->err_count++;
        return st;
    }
    r->tx_count++;
    return HALO_OK;
}

const char *halo_i2c_dev_name(halo_i2c_device_t dev) {
    switch (dev) {
        case HALO_I2C_DEV_BQ27427_RIGHT: return "BQ27427_RIGHT";
        case HALO_I2C_DEV_BQ27427_LEFT: return "BQ27427_LEFT";
        case HALO_I2C_DEV_TCA6408A: return "TCA6408A";
        case HALO_I2C_DEV_BMI270: return "BMI270";
        case HALO_I2C_DEV_TUSB320L: return "TUSB320L";
        default: return "UNKNOWN";
    }
}
