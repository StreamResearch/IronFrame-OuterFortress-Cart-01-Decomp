#ifndef MG_SCHEMAS_MG_WORLD_H
#define MG_SCHEMAS_MG_WORLD_H

#include <stdbool.h>
#include <stdint.h>

/*
 * NES-ME-USA (UNROM Mapper 2) -- World/Room, Transceiver & 32-Slot Entity/Actor Pool
 *
 * Target ABI: MOS 6502 (pointer_bytes = 2, 16-bit little-endian addresses).
 * Grounded in PRG_FIXED_07.s ($D2E2 entity renderer, $0300-$037F SoA pool, $30 room).
 */

/* Building / zone identifiers */
typedef enum MgBuildingId {
    MG_BLDG_OUTER_FORTRESS_EXT = 0x00, /* Fortress Exterior */
    MG_BLDG_BUILDING_1         = 0x01,
    MG_BLDG_BUILDING_2         = 0x02,
    MG_BLDG_BUILDING_3         = 0x03,
    MG_BLDG_UNDERGROUND        = 0x04
} MgBuildingId;

/* Alert state */
typedef enum MgAlertState {
    MG_ALERT_NONE      = 0x00,
    MG_ALERT_SUSPICION = 0x01, /* Single exclamation / patrol check */
    MG_ALERT_COMBAT    = 0x02  /* Double exclamation / reinforcements */
} MgAlertState;

/* Transceiver / Codec contact frequencies */
typedef enum MgCodecContact {
    MG_CODEC_COMMANDER   = 0x00, /* Commander contact (120.85) */
    MG_CODEC_CONTACT_A   = 0x01, /* Field contact A (120.79) */
    MG_CODEC_CONTACT_B   = 0x02, /* Field contact B (120.91) */
    MG_CODEC_CONTACT_C   = 0x03, /* Field contact C (120.48) */
    MG_CODEC_SPECIALIST  = 0x04  /* Technical specialist contact */
} MgCodecContact;

/* Special room / encounter dispatch values in ZP $3A */
typedef enum MgSpecialRoomMode {
    MG_ROOM_STANDARD   = 0x00,
    MG_ROOM_BOSS_OR_TX = 0x0B /* Checked at $D801 -> BANK_03/04 dispatch */
} MgSpecialRoomMode;

/* Entity pool type-byte high bit ($0300,X) */
typedef enum MgEntityStateBit {
    MG_ENT_ACTIVE_BIT = 0x80 /* Bit 7 selects $CCBB vs $CBBB sprite table */
} MgEntityStateBit;

/*
 * Structure-of-Arrays (SoA) Entity/Actor Pool ($0300-$037F, 32 slots = 0x20).
 * Verified in sub_d2e2 (CPX #$20):
 *   - $0300,X: entity type/state (slots 0..7 reserved; 8..31 enemies/objects)
 *   - $0320,X: screen X coordinate
 *   - $0340,X: screen Y coordinate
 *   - $0360,X: sprite/attribute/facing flags
 */
typedef struct MgEntitySoaPool {
    uint8_t type_state[32]; /* +0x00: $0300-$031F entity kind + active bit 7 */
    uint8_t pos_x[32];      /* +0x20: $0320-$033F screen X positions */
    uint8_t pos_y[32];      /* +0x40: $0340-$035F screen Y positions */
    uint8_t flags_attr[32]; /* +0x60: $0360-$037F OAM attrs / sub-state */
} MgEntitySoaPool; /* 0x80 (128 bytes) */

/* Logical unpacked view of a single entity slot */
typedef struct MgEntitySlotView {
    uint8_t slot_index; /* +0x00: Index 0..31 into MgEntitySoaPool */
    uint8_t type_state; /* +0x01: $0300,X type ID and active flags */
    uint8_t pos_x;      /* +0x02: $0320,X screen X coordinate */
    uint8_t pos_y;      /* +0x03: $0340,X screen Y coordinate */
    uint8_t flags_attr; /* +0x04: $0360,X facing / OAM attributes */
    bool    active;     /* +0x05: True if slot is currently occupied */
} MgEntitySlotView; /* 0x06 (6 bytes) */

/* Active screen/room, building & transceiver state (ZP $30-$60 & $07D7-$07DF) */
typedef struct MgWorldState {
    uint8_t room_id;          /* +0x00: ZP $30 current room/screen index */
    uint8_t prev_room_id;     /* +0x01: Previous room before transition */
    uint8_t building_id;      /* +0x02: MgBuildingId current zone */
    uint8_t special_mode;     /* +0x03: ZP $3A MgSpecialRoomMode (0x0B = special) */
    uint8_t alert_state;      /* +0x04: MgAlertState current alarm level */
    uint8_t alert_timer;      /* +0x05: ZP $EF / alarm countdown */
    uint8_t spawn_table_idx;  /* +0x06: Room spawn configuration index */
    uint8_t scroll_dir;       /* +0x07: Screen transition scroll direction */
    uint8_t codec_freq_lo;    /* +0x08: $07D7 transceiver frequency/HUD byte */
    uint8_t codec_freq_hi;    /* +0x09: $07D8 transceiver frequency/HUD byte */
    uint8_t codec_call_state; /* +0x0A: $07D9 active incoming call state */
    uint8_t room_flags_7de;   /* +0x0B: $07DE room state / door lock flags */
    uint8_t room_flags_7df;   /* +0x0C: $07DF room clear / event flags */
    uint8_t boss_hp;          /* +0x0D: Active boss health when engaged */
    uint16_t room_ptr;        /* +0x0E: ZP $80/$81 16-bit room data pointer */
} MgWorldState; /* 0x10 (16 bytes) */

/* Cleared per-room zero-page scratch block ($3F-$6C cleared by sub_d7a5) */
typedef struct MgRoomScratchBlock {
    uint8_t bytes[46]; /* +0x00: ZP $3F-$6C (0x2E bytes cleared on room init) */
} MgRoomScratchBlock; /* 0x2E (46 bytes) */

/* Entity pool, metasprite header flags, and OAM sprite-cycling constants */
#define MG_ENTITY_POOL_SLOTS            0x20u /* Total entity slots ($0300-$031F) */
#define MG_META_MODE_GRID               0xC0u /* Header bits 6+7 set: N x N tile grid */
#define MG_META_FLAG_TILE_ORDER         0x80u /* Column tile index increment direction */
#define MG_META_FLAG_EXPLICIT_XY        0x40u /* Per-sprite X/Y/tile stream layout */
#define MG_META_COUNT_MASK              0x3Fu /* Low 6 bits: sprite count or grid size */
#define MG_META_COLS_PER_ROW            0x02u /* Two 8px columns per standard strip row */
#define MG_OAM_SHUFFLE_ALT_MODE         0x04u /* g_room_init_mode using alternate shuffle step */
#define MG_OAM_SHUFFLE_STEP_ALT         0x4Cu /* Alternate OAM rotation stride (+19 slots) */
#define MG_OAM_SHUFFLE_STEP_STD         0xC0u /* Standard OAM rotation stride (+48 slots) */

/* Menu block upload, entity pool size, dialog stream & orbit trig constants */
#define MG_ADDR_MENU_ALT_ROOM_IDS_TBL   0xC619u /* Room IDs using player state menu override */
#define MG_MENU_ALT_ROOM_COUNT          5u      /* Count of room IDs in alt-menu table */
#define MG_MENU_TEXT_BLOCK_BYTES        0x80u   /* Menu text block transfer byte length */
#define MG_STATUS_ATTR_ROW_BYTES        0x30u   /* Status bar attribute row transfer bytes */
#define MG_ENTITY_SOA_POOL_BYTES        0x80u   /* Full $0300-$037F SoA entity pool size */
#define MG_ZP_ACTOR_TABLE_BYTES         0x42u   /* Zero-page actor scratch range ($0098-$00D9) */

#define MG_ROOM_INIT_MODE_DIALOG_A      0x05u   /* Room mode reading dialog text from Bank 1 */
#define MG_ROOM_INIT_MODE_INTRO_TEXT    0x0Cu   /* Intro text mode suppressing chirp >= tile 9 */
#define MG_INTRO_MUTE_TILE_THRESHOLD    9u      /* Actor scratch threshold muting intro chirp */

#define MG_DIALOG_ID_HI_BIT             0x80u   /* Selects upper ($BEFA) vs lower ($BDFA) table */
#define MG_ADDR_DIALOG_PTR_LO_TBL       0xBDFAu /* Lower 128 dialog pointer table (Bank 0) */
#define MG_ADDR_DIALOG_PTR_HI_TBL       0xBEFAu /* Upper 128 dialog pointer table (Bank 0) */
#define MG_DIALOG_MODE_IDLE             0u      /* Dialog reader uninitialized / inactive */
#define MG_DIALOG_MODE_STREAMING        1u      /* Dialog reader streaming active lines */
#define MG_DIALOG_MODE_END_WAIT         2u      /* Dialog end opcode ($FF) latched */
#define MG_DIALOG_MODE_PAGE_WAIT        3u      /* Dialog page-break opcode ($FD) latched */
#define MG_DIALOG_CTRL_END              0xFFu   /* Control byte: terminate dialog stream */
#define MG_DIALOG_CTRL_NEWLINE          0xFEu   /* Control byte: load next line PPU address */
#define MG_DIALOG_CTRL_PAGE_BREAK       0xFDu   /* Control byte: pause for page advance */
#define MG_VRAM_PKT_END_SENTINEL        0xFFu   /* NMI VRAM packet terminator byte */

#define MG_ADDR_TRIG_SIN_TBL_PTR        0xC8ACu /* Fixed-ROM pointer to 64-entry sine LUT */
#define MG_ADDR_TRIG_COS_TBL_PTR        0xC8EEu /* Fixed-ROM pointer to 64-entry cosine LUT */
#define MG_TRIG_QUADRANT_STEPS          0x40u   /* Angle steps per 90-degree quadrant (64/256) */

/* PPU RLE preset, VRAM queue, and chunked CHR-RAM stream constants */
#define MG_ROOM_CHR_STREAM_BASE_A       0x0Cu   /* Base CHR tile stream ID for bank bit 0 == 0 */
#define MG_ROOM_CHR_STREAM_BASE_B       0x0Fu   /* Base CHR tile stream ID for bank bit 0 == 1 */
#define MG_PPU_RLE_END_SENTINEL         0xFFu   /* End-of-packet sentinel in preset RLE stream */
#define MG_PPU_RLE_SET_ADDR_OP          0x7Fu   /* Reload 16-bit PPU destination address */
#define MG_PPU_RLE_LITERAL_FLAG         0x80u   /* High bit set: literal copy; clear: fill run */
#define MG_PPU_RLE_LEN_MASK             0x7Fu   /* 7-bit run/literal length mask */
#define MG_VRAM_QUEUE_OP_END            0xFFu   /* Terminate tile stream without flushing tail */
#define MG_VRAM_QUEUE_OP_FLUSH_END      0xFEu   /* Append $FF/$00 terminator and finish */
#define MG_VRAM_QUEUE_OP_NEXT_PKT       0xFDu   /* Close current packet and open next header */
#define MG_VRAM_QUEUE_PKT_HDR_FLAG      0x01u   /* Leading packet header byte in VRAM queue */
#define MG_VRAM_QUEUE_BLANK_STREAM_BIT  0x80u   /* Stream ID high bit: zero payload after header */
#define MG_VRAM_QUEUE_HDR_PASS_BYTES    2u      /* Leading address bytes preserved when blanking */
#define MG_CHR_STREAM_IDLE              0xFFu   /* Chunked CHR/nametable uploader idle sentinel */
#define MG_CHR_STREAM_CHUNK_BYTES       96u     /* Max bytes streamed per chunked VBlank slice ($60) */
#define MG_CHR_STREAM_HDR_BYTES         4u      /* 4-byte stream header (ppu_hi/lo, len_hi/lo) */
#define MG_ADDR_INLINE_PPU_FILL_PKT     0xD57Du /* Inline PPU fill packet address in fixed ROM */

/* Room bank/tileset bitmasks and preset PPU layout offsets */
#define MG_ROOM_BANK_SELECT_BIT0        0x01u   /* Bit 0 of room bank table: selects CHR base A vs B */
#define MG_ROOM_BANK_MASK               0x03u   /* 2-bit PRG bank selector field in room bank table */
#define MG_ROOM_CHR_SLOT_MASK           0x03u   /* 2-bit CHR slot selector (bits 6-7 of meta index) */
#define MG_ROOM_TILESET_IDX_MASK        0x1Fu   /* 5-bit tileset table index (bits 0-4 of meta index) */
#define MG_VRAM_STREAM_HUD_INIT         0x15    /* Gameplay HUD initial tile stream ID */
#define MG_PPU_LAYOUT_RESET_OFF         0u      /* Preset PPU layout offset: screen reset */
#define MG_PPU_LAYOUT_HUD_OFF           2u      /* Preset PPU layout offset: gameplay HUD */
#define MG_PPU_LAYOUT_DEFAULT_OFF       4u      /* Preset PPU layout offset: default screen layout */

#endif /* MG_SCHEMAS_MG_WORLD_H */
