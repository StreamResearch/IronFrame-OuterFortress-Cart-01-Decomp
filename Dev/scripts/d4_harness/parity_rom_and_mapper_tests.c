/* @module: IronFrame.D4Harness.ParityRomAndMapperTests */
/* @purpose: Host parity tests 01..05 verifying vectors, jump tables, UNROM banking, BCD/HUD, and bridge LUT. */
#include <stdio.h>
#include <string.h>

#include "metalgear_globals.h"
#include "metalgear_functions.h"
#include "nes_bus.h"
#include "parity_harness.h"

static NesBus s_test_bus;

static int test_01_vectors_and_unrom(const char *dir, TestResult *r) {
    uint8_t prg7[PRG_BANK_SIZE];
    uint8_t bank[PRG_BANK_SIZE];
    r->name = "vectors_and_unrom_lut";
    if (!d4_load_prg(dir, "PRG_FIXED_07.prg", prg7, sizeof(prg7))) {
        snprintf(r->detail, sizeof(r->detail), "missing PRG_FIXED_07.prg");
        return 0;
    }
    uint16_t nmi = d4_rd16(prg7, 0x7FFAu);
    uint16_t rst = d4_rd16(prg7, 0x7FFCu);
    uint16_t irq = d4_rd16(prg7, 0x7FFEu);
    int ok = (nmi == 0xC06Cu) && (rst == 0xC001u) && (irq == 0xC0B7u);
    for (uint8_t i = 0; i < 7u; ++i) {
        if (prg7[0x7FD0u + i] != i) {
            ok = 0;
        }
        char fname[32];
        snprintf(fname, sizeof(fname), "BANK_0%u.prg", (unsigned)i);
        if (!d4_load_prg(dir, fname, bank, sizeof(bank)) || bank[0] != i) {
            ok = 0;
        }
    }
    snprintf(r->detail, sizeof(r->detail), "NMI=%04X RST=%04X IRQ=%04X UNROM_LUT=0..6", nmi, rst, irq);
    return ok;
}

static int test_02_inline_jump_table(const char *dir, TestResult *r) {
    uint8_t prg7[PRG_BANK_SIZE];
    r->name = "inline_jump_table_dispatch";
    if (!d4_load_prg(dir, "PRG_FIXED_07.prg", prg7, sizeof(prg7))) {
        snprintf(r->detail, sizeof(r->detail), "missing PRG_FIXED_07.prg");
        return 0;
    }
    int sites = 0;
    for (size_t i = 0x4000u; i + 10u < PRG_BANK_SIZE; ++i) {
        if (prg7[i] == 0x20u && prg7[i + 1u] == 0xB7u && prg7[i + 2u] == 0xC6u) {
            ++sites;
        }
    }
    int has_jmp_ind = (prg7[0x46B7u] == 0x0Au) && (prg7[0x46D2u] == 0x6Cu) &&
                      (prg7[0x46D3u] == 0x80u) && (prg7[0x46D4u] == 0x00u);
    uint16_t v0 = d4_rd16(prg7, 0x4114u);
    uint16_t v1 = d4_rd16(prg7, 0x4116u);
    int ok = (sites >= 16) && has_jmp_ind && (v0 == 0xC131u) && (v1 == 0xC163u);
    snprintf(r->detail, sizeof(r->detail), "sites=%d jmp_ind=%d first_vec=[%04X,%04X]", sites, has_jmp_ind, v0, v1);
    return ok;
}

static int test_03_unrom_bank_switch(const char *dir, TestResult *r) {
    r->name = "unrom_bank_switch_restore";
    if (!nes_bus_load_extracted_dir(&s_test_bus, dir)) {
        snprintf(r->detail, sizeof(r->detail), "missing extracted PRG bank set");
        return 0;
    }
    unrom_select_bank_0();
    int s0 = (g_current_prg_bank == 0u) && (s_test_bus.prg_bank == 0u);
    unrom_select_bank_6();
    int s6 = (g_current_prg_bank == 0u) && (s_test_bus.prg_bank == 6u) && (mg_rom_read_banked8(0x8000u) == 6u);
    g_current_prg_bank = 3u;
    unrom_restore_active_bank();
    int s3 = (s_test_bus.prg_bank == 3u) && (mg_rom_read_banked8(0x8000u) == 3u);
    snprintf(r->detail, sizeof(r->detail), "bank0=%d bank6=%d restore3=%d", s0, s6, s3);
    return s0 && s6 && s3;
}

static int test_04_bcd_digit_conversion(const char *dir, TestResult *r) {
    (void)dir;
    r->name = "binary_to_bcd_hud_digit";
    static const uint8_t samples[6] = {0u, 9u, 10u, 99u, 100u, 255u};
    int bcd_ok = 1;
    for (size_t k = 0; k < sizeof(samples); ++k) {
        g_zp_ptr0_lo = samples[k];
        binary_to_bcd_zp80();
        uint8_t val = (uint8_t)((g_zp_ptr1_hi * 100u) + ((g_zp_ptr1_lo >> 4) * 10u) + (g_zp_ptr1_lo & 0x0Fu));
        if (val != samples[k]) {
            bcd_ok = 0;
        }
    }
    g_vram_transfer_queue[0] = 0u;
    g_hud_vram_queue_hi = 0u;
    mg_b034_hud_init_vram_queue_header();
    int hdr_ok = (g_vram_transfer_queue[0] == 1u) && (g_hud_vram_queue_hi == 0x23u);
    snprintf(r->detail, sizeof(r->detail), "ca2c_c=%d hud_hdr=(%u,0x%02X)", bcd_ok, g_vram_transfer_queue[0], g_hud_vram_queue_hi);
    return bcd_ok && hdr_ok;
}

static int test_05_rolling_bridge_lut(const char *dir, TestResult *r) {
    uint8_t bank0[PRG_BANK_SIZE];
    r->name = "rolling_bridge_pitfall_mask";
    if (!d4_load_prg(dir, "BANK_00.prg", bank0, sizeof(bank0))) {
        snprintf(r->detail, sizeof(r->detail), "missing BANK_00.prg");
        return 0;
    }
    static const uint8_t curve[6] = {0x1Fu, 0x07u, 0x03u, 0x03u, 0x07u, 0x1Fu};
    int rom_ok = (memcmp(&bank0[0x3995u], curve, sizeof(curve)) == 0);
    int sym_ok = (curve[0] == curve[5]) && (curve[1] == curve[4]) && (curve[2] == curve[3]);
    g_player_sprite_x_slots[0] = 0x10u;
    g_player_x = 0x10u;
    g_player_max_health = 0x50u;
    mg_b034_update_bridge_platforms_and_fall_check();
    int fall_ok = (g_player_max_health == 0u) && (g_room_id == 0x05u) && (g_screen_transition_flag == 1u);
    snprintf(r->detail, sizeof(r->detail), "b995_curve=%d symmetric=%d fall=%d", rom_ok, sym_ok, fall_ok);
    return rom_ok && sym_ok && fall_ok;
}

int d4_run_rom_and_mapper_tests(const char *dir, TestResult *results) {
    int passed = 0;
    passed += (results[0].isPassed = test_01_vectors_and_unrom(dir, &results[0]));
    passed += (results[1].isPassed = test_02_inline_jump_table(dir, &results[1]));
    passed += (results[2].isPassed = test_03_unrom_bank_switch(dir, &results[2]));
    passed += (results[3].isPassed = test_04_bcd_digit_conversion(dir, &results[3]));
    passed += (results[4].isPassed = test_05_rolling_bridge_lut(dir, &results[4]));
    return passed;
}
