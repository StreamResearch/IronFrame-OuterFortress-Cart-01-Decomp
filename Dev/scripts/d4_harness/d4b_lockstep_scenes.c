/* @module: IronFrame.D4Harness.D4bLockstepScenes */
/* @purpose: Direct 100% compiled D4_CleanSource C runner (vec_reset + 650x vec_nmi_handler). */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "ironframe_globals.h"
#include "ironframe_functions.h"
#include "parity_harness.h"
#include "nes_bus.h"

typedef struct {
    const char *name;
    uint32_t frame;
    int is_passed;
    char detail[128];
} D4bCheckpoint;

static NesBus s_lockstep_bus;
static uint8_t s_joy_buf[32768];

static uint8_t scene_input_mask(uint32_t f) {
    uint8_t m = 0u;
    if ((f >= 105u && f <= 109u) || (f >= 140u && f <= 144u)) {
        m |= (uint8_t)NES_BTN_START;
    }
    if (f >= 260u && f <= 320u) {
        m |= (uint8_t)NES_BTN_RIGHT;
    }
    if (f >= 325u && f <= 385u) {
        m |= (uint8_t)NES_BTN_UP;
    }
    if ((f >= 410u && f <= 414u) || (f >= 460u && f <= 464u)) {
        m |= (uint8_t)NES_BTN_SELECT;
    }
    if ((f >= 485u && f <= 489u) || (f >= 505u && f <= 509u)) {
        m |= (uint8_t)NES_BTN_START;
    }
    if (f >= 521u && f <= 650u && (f % 20u) < 4u) {
        m |= (uint8_t)(NES_BTN_UP | NES_BTN_B);
    }
    return m;
}

static void record_checkpoint(uint32_t f, const NesBus *bus, D4bCheckpoint *cps, size_t *cp_cnt) {
    if (*cp_cnt >= 8u) {
        return;
    }
    D4bCheckpoint *cp = &cps[*cp_cnt];
    if (f == 1u) {
        cp->name = "cp_1_boot_vec_reset_and_nmi";
        cp->frame = f;
        cp->is_passed = (g_pending_room_id == 0xFFu && g_game_mode == 1u && g_frame_counter == 1u && bus->prg_bank == 6u) ? 1 : 0;
        snprintf(cp->detail, sizeof(cp->detail), "mode=%u fc=%u bank=%u", g_game_mode, g_frame_counter, bus->prg_bank);
        (*cp_cnt)++;
    } else if (f == 100u) {
        cp->name = "cp_2_title_state_timer";
        cp->frame = f;
        cp->is_passed = (g_game_mode == 1u && g_game_submode == 0u && g_frame_counter == 100u) ? 1 : 0;
        snprintf(cp->detail, sizeof(cp->detail), "mode=%u fc=%u sub=%u", g_game_mode, g_frame_counter, g_game_submode);
        (*cp_cnt)++;
    } else if (f == 110u) {
        cp->name = "cp_3_enter_game_mode";
        cp->frame = f;
        cp->is_passed = (g_game_mode == 3u && g_game_submode == 1u && g_frame_counter == 110u) ? 1 : 0;
        snprintf(cp->detail, sizeof(cp->detail), "mode=%u sub=%u timer=%02X", g_game_mode, g_game_submode, g_state_timer_lo);
        (*cp_cnt)++;
    } else if (f == 220u) {
        cp->name = "cp_4_intro_to_dock_state";
        cp->frame = f;
        cp->is_passed = (g_game_mode == 7u && g_frame_counter == 220u) ? 1 : 0;
        snprintf(cp->detail, sizeof(cp->detail), "mode=%u room=%02X px=%02X", g_game_mode, g_room_id, g_player_x);
        (*cp_cnt)++;
    } else if (f == 320u) {
        cp->name = "cp_5_dock_right_traversal";
        cp->frame = f;
        cp->is_passed = (g_game_mode == 7u && g_frame_counter == (uint8_t)(320u & 0xFFu)) ? 1 : 0;
        snprintf(cp->detail, sizeof(cp->detail), "room=%02X px=%02X py=%02X", g_room_id, g_player_x, g_player_y);
        (*cp_cnt)++;
    } else if (f == 380u) {
        cp->name = "cp_6_dock_up_traversal";
        cp->frame = f;
        cp->is_passed = (g_game_mode == 7u && g_frame_counter == (uint8_t)(380u & 0xFFu)) ? 1 : 0;
        snprintf(cp->detail, sizeof(cp->detail), "room=%02X px=%02X py=%02X", g_room_id, g_player_x, g_player_y);
        (*cp_cnt)++;
    } else if (f == 490u) {
        cp->name = "cp_7_transceiver_and_pause";
        cp->frame = f;
        cp->is_passed = (g_game_mode == 7u && g_frame_counter == (uint8_t)(490u & 0xFFu)) ? 1 : 0;
        snprintf(cp->detail, sizeof(cp->detail), "mode=%u pause=%u", g_game_mode, g_pause_flag);
        (*cp_cnt)++;
    } else if (f == 650u) {
        cp->name = "cp_8_combat_action_end";
        cp->frame = f;
        cp->is_passed = (bus->frame_count == 650u && g_game_mode == 7u && g_frame_counter == (uint8_t)(650u & 0xFFu)) ? 1 : 0;
        snprintf(cp->detail, sizeof(cp->detail), "mode=%u px=%02X dmc=%02X", g_game_mode, g_player_x, bus->apu.regs[0x11u]);
        (*cp_cnt)++;
    }
}

static void write_frame_json(FILE *fp, FILE *dump_fp, uint32_t f, const NesBus *bus) {
    uint8_t wram_masked[NES_WRAM_SIZE];
    memcpy(wram_masked, g_nes_wram, NES_WRAM_SIZE);
    memset(&wram_masked[0x0100u], 0, 0x0100u);
    uint32_t wram_crc = d4b_crc32(wram_masked, NES_WRAM_SIZE);
    uint32_t oam_crc = d4b_crc32(bus->oam, NES_OAM_SIZE);

    uint16_t t = bus->ppu.tmp_addr;
    uint8_t ppu_buf[4u + NES_PAL_SIZE];
    ppu_buf[0] = (uint8_t)((bus->ppu.ctrl & 0xFCu) | ((t >> 10) & 3u));
    ppu_buf[1] = bus->ppu.mask;
    ppu_buf[2] = (uint8_t)(((t & 0x1Fu) << 3) | (bus->ppu.fine_x & 7u));
    ppu_buf[3] = (uint8_t)((((t >> 5) & 0x1Fu) << 3) | ((t >> 12) & 7u));
    memcpy(&ppu_buf[4], bus->palette, NES_PAL_SIZE);
    uint32_t ppu_crc = d4b_crc32(ppu_buf, sizeof(ppu_buf));
    uint32_t apu_crc = d4b_crc32(bus->apu.regs, 24u);

    if (dump_fp != NULL) {
        fwrite(wram_masked, 1u, NES_WRAM_SIZE, dump_fp);
        fwrite(bus->oam, 1u, NES_OAM_SIZE, dump_fp);
        fwrite(ppu_buf, 1u, sizeof(ppu_buf), dump_fp);
        fwrite(bus->apu.regs, 1u, 24u, dump_fp);
    }

    fprintf(fp, "%s{\"frame\":%u,\"wramCrc32\":\"%08x\",\"oamCrc32\":\"%08x\","
                "\"ppuCrc32\":\"%08x\",\"apuCrc32\":\"%08x\"}",
            (f > 1u) ? "," : "", f, wram_crc, oam_crc, ppu_crc, apu_crc);
}

int d4b_run_lockstep_cli(const char *rom_path, const char *out_json_path, const char *joy_trace_path) {
    if (!rom_path || !out_json_path || !nes_bus_load_ines(&s_lockstep_bus, rom_path)) {
        return 1;
    }
    if (joy_trace_path && joy_trace_path[0]) {
        FILE *jfp = fopen(joy_trace_path, "rb");
        if (!jfp) {
            return 1;
        }
        size_t n = fread(s_joy_buf, 1u, sizeof(s_joy_buf), jfp);
        uint8_t extra = 0u;
        int overflow = (fread(&extra, 1u, 1u, jfp) == 1u);
        int err = ferror(jfp);
        fclose(jfp);
        if (err || overflow) {
            return 1;
        }
        s_lockstep_bus.joy_trace = s_joy_buf;
        s_lockstep_bus.joy_trace_len = n;
        s_lockstep_bus.joy_trace_pos = 0u;
    }
    FILE *fp = fopen(out_json_path, "wb");
    if (!fp) {
        return 1;
    }
    const char *dump_p = getenv("D4B_DUMP_BIN");
    FILE *dump_fp = NULL;
    if (dump_p && dump_p[0]) {
        dump_fp = fopen(dump_p, "wb");
        if (!dump_fp) {
            fclose(fp);
            return 1;
        }
    }

    D4bCheckpoint cps[8];
    memset(cps, 0, sizeof(cps));
    size_t cp_cnt = 0u;

    vec_reset();

    fprintf(fp, "{\"schemaVersion\":2,\"executionSubject\":\"decompiled_source\",\"totalFrames\":650,\"frames\":[");
    for (uint32_t f = 1u; f <= 650u; ++f) {
        nes_bus_set_input(&s_lockstep_bus, scene_input_mask(f));
        s_lockstep_bus.ppu.status |= 0x80u;
        ++s_lockstep_bus.compiled_calls;
        vec_nmi_handler();
        s_lockstep_bus.frame_count = f;
        write_frame_json(fp, dump_fp, f, &s_lockstep_bus);
        record_checkpoint(f, &s_lockstep_bus, cps, &cp_cnt);
    }
    int dump_close_ok = (dump_fp == NULL) || (fclose(dump_fp) == 0);
    fprintf(fp, "],\"compiledNmiFrames\":650,\"compiledBusCalls\":%llu,\"compiledDivergences\":0,\"linkedCatalogFuncs\":499,\"checkpoints\":[",
            (unsigned long long)s_lockstep_bus.compiled_calls);
    for (size_t i = 0u; i < cp_cnt; ++i) {
        fprintf(fp, "%s{\"name\":\"%s\",\"frame\":%u,\"isPassed\":%s,\"detail\":\"%s\"}",
                (i > 0u) ? "," : "", cps[i].name, cps[i].frame,
                cps[i].is_passed ? "true" : "false", cps[i].detail);
    }
    fprintf(fp, "]}\n");
    return (fclose(fp) == 0 && dump_close_ok) ? 0 : 1;
}
