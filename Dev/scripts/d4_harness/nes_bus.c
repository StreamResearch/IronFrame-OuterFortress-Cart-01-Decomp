/* @module: IronFrame.D4Harness.NesBus */
/* @purpose: Clean-room UNROM Mapper 2 loader, WRAM backing array, ROM accessors, and IEEE 802.3 CRC32. */
#include <stdio.h>
#include <string.h>

#include "ironframe_globals.h"
#include "nes_bus.h"

u8 g_nes_wram[2048] = {0};
static NesBus *s_bus = NULL;

static const uint8_t k_poweron_palette[NES_PAL_SIZE] = {
    0x09u, 0x01u, 0x00u, 0x01u, 0x00u, 0x02u, 0x02u, 0x0Du,
    0x08u, 0x10u, 0x08u, 0x24u, 0x00u, 0x00u, 0x04u, 0x2Cu,
    0x09u, 0x01u, 0x34u, 0x03u, 0x00u, 0x04u, 0x00u, 0x14u,
    0x08u, 0x3Au, 0x00u, 0x02u, 0x00u, 0x20u, 0x2Cu, 0x08u
};

void nes_bus_bind(NesBus *bus) {
    s_bus = bus;
}

NesBus *nes_bus_current(void) {
    return s_bus;
}

void nes_bus_reset(NesBus *bus) {
    if (!bus) {
        return;
    }
    memset(&bus->ppu, 0, sizeof(bus->ppu));
    memset(&bus->apu, 0, sizeof(bus->apu));
    memset(g_nes_wram, 0, sizeof(g_nes_wram));
    memset(bus->oam, 0, sizeof(bus->oam));
    memset(bus->chr_ram, 0, sizeof(bus->chr_ram));
    memset(bus->nt_ram, 0, sizeof(bus->nt_ram));
    memcpy(bus->palette, k_poweron_palette, sizeof(bus->palette));
    bus->prg_bank = 0u;
    bus->joy1_latch = 0u;
    bus->joy1_shift = 0u;
    bus->joy_strobe = 0u;
    bus->open_bus = 0u;
    bus->boot_vblanks = 2u;
    bus->frame_count = 0u;
    bus->compiled_calls = 0u;
    bus->joy_trace = NULL;
    bus->joy_trace_len = 0u;
    bus->joy_trace_pos = 0u;
    nes_bus_bind(bus);
}

int nes_bus_load_ines(NesBus *bus, const char *rom_path) {
    if (!bus || !rom_path) {
        return 0;
    }
    FILE *fp = fopen(rom_path, "rb");
    if (!fp) {
        return 0;
    }
    uint8_t hdr[16];
    if (fread(hdr, 1u, sizeof(hdr), fp) != sizeof(hdr) ||
        hdr[0] != 'N' || hdr[1] != 'E' || hdr[2] != 'S' || hdr[3] != 0x1Au) {
        fclose(fp);
        return 0;
    }
    size_t prg_cnt = hdr[4];
    if ((hdr[7] & 0x0Cu) == 0x08u) {
        prg_cnt |= (size_t)(hdr[9] & 0x0Fu) << 8;
    }
    if (prg_cnt == 0u || prg_cnt > NES_PRG_BANKS) {
        fclose(fp);
        return 0;
    }
    if ((hdr[6] & 0x04u) != 0u && fseek(fp, 512L, SEEK_CUR) != 0) {
        fclose(fp);
        return 0;
    }
    memset(bus->prg_banks, 0, sizeof(bus->prg_banks));
    for (size_t i = 0u; i < prg_cnt; ++i) {
        if (fread(bus->prg_banks[i], 1u, NES_PRG_BANK_SIZE, fp) != NES_PRG_BANK_SIZE) {
            fclose(fp);
            return 0;
        }
    }
    fclose(fp);
    if (prg_cnt < NES_PRG_BANKS) {
        for (size_t i = prg_cnt; i < NES_PRG_BANKS - 1u; ++i) {
            memcpy(bus->prg_banks[i], bus->prg_banks[i % prg_cnt], NES_PRG_BANK_SIZE);
        }
        memcpy(bus->prg_banks[NES_PRG_BANKS - 1u], bus->prg_banks[prg_cnt - 1u], NES_PRG_BANK_SIZE);
    }
    bus->mirroring = (uint8_t)(hdr[6] & 0x01u);
    nes_bus_reset(bus);
    return 1;
}

int nes_bus_load_extracted_dir(NesBus *bus, const char *dir_path) {
    if (!bus || !dir_path) {
        return 0;
    }
    memset(bus->prg_banks, 0, sizeof(bus->prg_banks));
    uint8_t buf[32768];
    for (size_t i = 0u; i < 7u; ++i) {
        char path[512];
        snprintf(path, sizeof(path), "%s/BANK_0%u.prg", dir_path, (unsigned)i);
        FILE *fp = fopen(path, "rb");
        if (!fp) {
            return 0;
        }
        size_t got = fread(buf, 1u, sizeof(buf), fp);
        fclose(fp);
        if (got == 16384u) {
            memcpy(bus->prg_banks[i], buf, 16384u);
        } else if (got == 32768u) {
            memcpy(bus->prg_banks[i], buf, 16384u);
        } else {
            return 0;
        }
    }
    char p7[512];
    snprintf(p7, sizeof(p7), "%s/PRG_FIXED_07.prg", dir_path);
    FILE *fp7 = fopen(p7, "rb");
    if (!fp7) {
        return 0;
    }
    size_t got7 = fread(buf, 1u, sizeof(buf), fp7);
    fclose(fp7);
    if (got7 == 16384u) {
        memcpy(bus->prg_banks[7u], buf, 16384u);
    } else if (got7 == 32768u) {
        memcpy(bus->prg_banks[7u], &buf[16384u], 16384u);
    } else {
        return 0;
    }
    bus->mirroring = 0u;
    nes_bus_reset(bus);
    return 1;
}

u8 mg_rom_read_banked8(u16 cpu_addr) {
    if (!s_bus) {
        return 0u;
    }
    ++s_bus->compiled_calls;
    if (cpu_addr >= 0xC000u) {
        return s_bus->prg_banks[7u][cpu_addr & 0x3FFFu];
    }
    if (cpu_addr >= 0x8000u) {
        return s_bus->prg_banks[s_bus->prg_bank & 7u][cpu_addr & 0x3FFFu];
    }
    return 0u;
}

u16 mg_rom_read_banked16(u16 cpu_addr) {
    u16 lo = (u16)mg_rom_read_banked8(cpu_addr);
    u16 hi = (u16)mg_rom_read_banked8((u16)(cpu_addr + 1u));
    return (u16)(lo | (hi << 8));
}

u8 mg_rom_read_fixed8(u16 cpu_addr) {
    if (!s_bus) {
        return 0u;
    }
    if (cpu_addr >= 0xC000u) {
        return s_bus->prg_banks[7u][cpu_addr & 0x3FFFu];
    }
    return mg_rom_read_banked8(cpu_addr);
}

u16 mg_rom_read_fixed16(u16 cpu_addr) {
    u16 lo = (u16)mg_rom_read_fixed8(cpu_addr);
    u16 hi = (u16)mg_rom_read_fixed8((u16)(cpu_addr + 1u));
    return (u16)(lo | (hi << 8));
}

u8 mg_rom_read_bank_u8(u8 bank, u16 cpu_addr) {
    if (!s_bus) {
        return 0u;
    }
    ++s_bus->compiled_calls;
    if (cpu_addr >= 0xC000u) {
        return s_bus->prg_banks[7u][cpu_addr & 0x3FFFu];
    }
    return s_bus->prg_banks[bank & 7u][cpu_addr & 0x3FFFu];
}

void mg_unrom_select_bank(u8 bank) {
    if (s_bus) {
        ++s_bus->compiled_calls;
        s_bus->prg_bank = (uint8_t)(bank & 7u);
    }
}

u8 mg_unrom_active_bank(void) {
    return s_bus ? s_bus->prg_bank : 0u;
}

void mg_cpu_idle_loop(void) {
}

uint32_t d4b_crc32(const uint8_t *data, size_t len) {
    uint32_t crc = 0xFFFFFFFFu;
    for (size_t i = 0u; i < len; ++i) {
        crc ^= data[i];
        for (int b = 0; b < 8; ++b) {
            crc = (crc & 1u) ? ((crc >> 1) ^ 0xEDB88320u) : (crc >> 1);
        }
    }
    return crc ^ 0xFFFFFFFFu;
}
