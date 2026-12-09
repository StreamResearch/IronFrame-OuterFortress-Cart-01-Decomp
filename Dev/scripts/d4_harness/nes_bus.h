/*
 * @module: IronFrame.D4Harness.NesBus
 * @purpose: Clean-room C11 NES UNROM bus and hardware state contract for 100% compiled D4 C execution.
 */
#ifndef D4B_NES_BUS_H
#define D4B_NES_BUS_H

#include <stddef.h>
#include <stdint.h>

#define NES_WRAM_SIZE     2048u
#define NES_OAM_SIZE       256u
#define NES_CHR_SIZE      8192u
#define NES_NT_SIZE       2048u
#define NES_PAL_SIZE        32u
#define NES_PRG_BANK_SIZE 16384u
#define NES_PRG_BANKS        8u

#define NES_BTN_A      0x01u
#define NES_BTN_B      0x02u
#define NES_BTN_SELECT 0x04u
#define NES_BTN_START  0x08u
#define NES_BTN_UP     0x10u
#define NES_BTN_DOWN   0x20u
#define NES_BTN_LEFT   0x40u
#define NES_BTN_RIGHT  0x80u

typedef struct {
    uint8_t ctrl;
    uint8_t mask;
    uint8_t status;
    uint8_t oam_addr;
    uint8_t scroll_x;
    uint8_t scroll_y;
    uint8_t w_latch;
    uint16_t vram_addr;
    uint16_t tmp_addr;
    uint8_t fine_x;
    uint8_t read_buf;
} NesPpuState;

typedef struct {
    uint8_t regs[24];
    uint8_t frame_ctrl;
    uint8_t status_ctrl;
} NesApuState;

typedef struct {
    NesPpuState ppu;
    NesApuState apu;
    uint8_t oam[NES_OAM_SIZE];
    uint8_t chr_ram[NES_CHR_SIZE];
    uint8_t nt_ram[NES_NT_SIZE];
    uint8_t palette[NES_PAL_SIZE];
    uint8_t prg_banks[NES_PRG_BANKS][NES_PRG_BANK_SIZE];
    uint8_t prg_bank;
    uint8_t mirroring;
    uint8_t joy1_latch;
    uint8_t joy1_shift;
    uint8_t joy_strobe;
    uint8_t open_bus;
    uint8_t boot_vblanks;
    uint64_t frame_count;
    uint64_t compiled_calls;
    const uint8_t *joy_trace;
    size_t joy_trace_len;
    size_t joy_trace_pos;
} NesBus;

void nes_bus_bind(NesBus *bus);
NesBus *nes_bus_current(void);
int nes_bus_load_ines(NesBus *bus, const char *rom_path);
int nes_bus_load_extracted_dir(NesBus *bus, const char *dir_path);
void nes_bus_reset(NesBus *bus);
void nes_bus_set_input(NesBus *bus, uint8_t joy1_mask);
uint32_t d4b_crc32(const uint8_t *data, size_t len);
int d4b_run_lockstep_cli(const char *rom_path, const char *out_json_path, const char *joy_trace_path);

#endif
