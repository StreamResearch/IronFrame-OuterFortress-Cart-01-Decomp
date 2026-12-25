/* @module: IronFrame.D4Harness.NesPpuApu */
/* @purpose: RP2C02 PPU register/VRAM emulation, RP2A03 APU/joypad callbacks for compiled D4 C. */
#include <string.h>

#include "ironframe_globals.h"
#include "nes_bus.h"

static uint16_t nt_map(const NesBus *bus, uint16_t addr) {
    uint16_t off = addr & 0x0FFFu;
    return (bus->mirroring != 0u) ? (off & 0x07FFu)
        : (uint16_t)(((off & 0x0800u) >> 1) | (off & 0x03FFu));
}

static uint16_t pal_map(uint16_t addr) {
    uint16_t off = addr & 0x1Fu;
    return ((off & 0x13u) == 0x10u) ? (uint16_t)(off & ~0x10u) : off;
}

static uint8_t ppu_vram_rd(const NesBus *bus, uint16_t addr) {
    uint16_t va = addr & 0x3FFFu;
    if (va < 0x2000u) {
        return bus->chr_ram[va];
    }
    if (va < 0x3F00u) {
        return bus->nt_ram[nt_map(bus, va)];
    }
    return bus->palette[pal_map(va)];
}

static void ppu_vram_wr(NesBus *bus, uint16_t addr, uint8_t val) {
    uint16_t va = addr & 0x3FFFu;
    if (va < 0x2000u) {
        bus->chr_ram[va] = val;
        return;
    }
    if (va < 0x3F00u) {
        bus->nt_ram[nt_map(bus, va)] = val;
        return;
    }
    uint8_t c = (uint8_t)(val & 0x3Fu);
    uint16_t p = pal_map(va);
    bus->palette[p] = c;
    if ((p & 0x03u) == 0u) {
        bus->palette[p ^ 0x10u] = c;
    }
}

void nes_bus_set_input(NesBus *bus, uint8_t joy1_mask) {
    if (!bus) {
        return;
    }
    bus->joy1_latch = joy1_mask;
    if ((bus->joy_strobe & 1u) != 0u) {
        bus->joy1_shift = joy1_mask;
    }
}

u8 mg_ppu_read_status(void) {
    NesBus *bus = nes_bus_current();
    if (!bus) {
        return 0x80u;
    }
    ++bus->compiled_calls;
    if (bus->boot_vblanks > 0u) {
        --bus->boot_vblanks;
        bus->ppu.w_latch = 0u;
        return 0x80u;
    }
    uint8_t res = (uint8_t)((bus->ppu.status & 0xE0u) | (bus->open_bus & 0x1Fu));
    bus->ppu.status &= 0x7Fu;
    bus->ppu.w_latch = 0u;
    return res;
}

u8 mg_ppu_read_data(void) {
    NesBus *bus = nes_bus_current();
    if (!bus) {
        return 0u;
    }
    uint16_t va = bus->ppu.vram_addr & 0x3FFFu;
    uint8_t res;
    if (va >= 0x3F00u) {
        uint8_t pal = bus->palette[pal_map(va)];
        if ((bus->ppu.mask & 0x01u) != 0u) {
            pal &= 0x30u;
        }
        res = (uint8_t)((pal & 0x3Fu) | (bus->open_bus & 0xC0u));
        bus->ppu.read_buf = bus->nt_ram[nt_map(bus, (uint16_t)(va & 0x2FFFu))];
    } else {
        res = bus->ppu.read_buf;
        bus->ppu.read_buf = ppu_vram_rd(bus, va);
    }
    bus->ppu.vram_addr = (uint16_t)((bus->ppu.vram_addr + ((bus->ppu.ctrl & 0x04u) ? 32u : 1u)) & 0x7FFFu);
    return res;
}

void mg_ppu_write_ctrl(u8 val) {
    NesBus *bus = nes_bus_current();
    if (!bus) {
        return;
    }
    ++bus->compiled_calls;
    bus->ppu.ctrl = val;
    bus->ppu.tmp_addr = (uint16_t)((bus->ppu.tmp_addr & ~0x0C00u) | (((uint16_t)val & 3u) << 10));
}

void mg_ppu_write_mask(u8 val) {
    NesBus *bus = nes_bus_current();
    if (bus) {
        bus->ppu.mask = val;
    }
}

void mg_ppu_write_oam_addr(u8 val) {
    NesBus *bus = nes_bus_current();
    if (bus) {
        bus->ppu.oam_addr = val;
    }
}

void mg_ppu_write_oam_data(u8 val) {
    NesBus *bus = nes_bus_current();
    if (bus) {
        bus->oam[bus->ppu.oam_addr++] = val;
    }
}

void mg_ppu_write_scroll(u8 val) {
    NesBus *bus = nes_bus_current();
    if (!bus) {
        return;
    }
    if (!bus->ppu.w_latch) {
        bus->ppu.scroll_x = val;
        bus->ppu.fine_x = (uint8_t)(val & 7u);
        bus->ppu.tmp_addr = (uint16_t)((bus->ppu.tmp_addr & ~0x001Fu) | (val >> 3));
    } else {
        bus->ppu.scroll_y = val;
        bus->ppu.tmp_addr = (uint16_t)((bus->ppu.tmp_addr & ~0x73E0u) |
            (((uint16_t)val & 7u) << 12) | (((uint16_t)val & 0xF8u) << 2));
    }
    bus->ppu.w_latch ^= 1u;
}

void mg_ppu_write_addr(u8 val) {
    NesBus *bus = nes_bus_current();
    if (!bus) {
        return;
    }
    if (!bus->ppu.w_latch) {
        bus->ppu.tmp_addr = (uint16_t)((bus->ppu.tmp_addr & 0x00FFu) | (((uint16_t)val & 0x3Fu) << 8));
    } else {
        bus->ppu.tmp_addr = (uint16_t)((bus->ppu.tmp_addr & 0xFF00u) | val);
        bus->ppu.vram_addr = bus->ppu.tmp_addr;
    }
    bus->ppu.w_latch ^= 1u;
}

void mg_ppu_write_data(u8 val) {
    NesBus *bus = nes_bus_current();
    if (!bus) {
        return;
    }
    ++bus->compiled_calls;
    ppu_vram_wr(bus, bus->ppu.vram_addr, val);
    bus->ppu.vram_addr = (uint16_t)((bus->ppu.vram_addr + ((bus->ppu.ctrl & 0x04u) ? 32u : 1u)) & 0x7FFFu);
}

void mg_ppu_oam_dma(u8 page) {
    NesBus *bus = nes_bus_current();
    if (!bus) {
        return;
    }
    ++bus->compiled_calls;
    uint16_t base = (uint16_t)(((uint16_t)page << 8) & 0x07FFu);
    for (uint16_t i = 0u; i < 256u; ++i) {
        bus->oam[(uint8_t)(bus->ppu.oam_addr + (uint8_t)i)] = g_nes_wram[base + i];
    }
}

void mg_apu_write(u16 addr, u8 val) {
    NesBus *bus = nes_bus_current();
    if (!bus || addr < 0x4000u || addr > 0x4017u) {
        return;
    }
    ++bus->compiled_calls;
    if (addr != 0x4014u && addr != 0x4016u) {
        bus->apu.regs[addr - 0x4000u] = val;
    }
    if (addr == 0x4015u) {
        bus->apu.status_ctrl = val;
    } else if (addr == 0x4017u) {
        bus->apu.frame_ctrl = val;
    }
}

u8 mg_apu_read_status(void) {
    NesBus *bus = nes_bus_current();
    return bus ? (u8)(bus->apu.status_ctrl & 0x1Fu) : 0u;
}

void mg_fds_write_ctrl(u8 val) {
    (void)val;
}

void mg_joy_write_strobe(u8 val) {
    NesBus *bus = nes_bus_current();
    if (!bus) {
        return;
    }
    ++bus->compiled_calls;
    bus->joy_strobe = (uint8_t)(val & 1u);
    if ((bus->joy_strobe & 1u) != 0u) {
        bus->joy1_shift = bus->joy1_latch;
    }
}

u8 mg_joy_read1(void) {
    NesBus *bus = nes_bus_current();
    if (!bus) {
        return 0x40u;
    }
    if (bus->joy_trace && bus->joy_trace_pos < bus->joy_trace_len) {
        return bus->joy_trace[bus->joy_trace_pos++];
    }
    uint8_t res = (uint8_t)((bus->joy1_shift & 1u) | 0x40u);
    if ((bus->joy_strobe & 1u) == 0u) {
        bus->joy1_shift = (uint8_t)((bus->joy1_shift >> 1) | 0x80u);
    }
    return res;
}

u8 mg_joy_read2(void) {
    NesBus *bus = nes_bus_current();
    if (bus && bus->joy_trace && bus->joy_trace_pos < bus->joy_trace_len) {
        return bus->joy_trace[bus->joy_trace_pos++];
    }
    return 0x40u;
}
