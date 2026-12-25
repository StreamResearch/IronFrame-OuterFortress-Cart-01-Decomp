<div align="center">

<img src="Dev/assets/IronFrame-OuterFortress-Cart-01-Decomp.svg" alt="IronFrame OuterFortress (Cart) 01 Decomp Logo" width="96" />

# IronFrame OuterFortress (Cart) 01 Decomp

Clean-room 6502 decompilation research, binary format specifications, and portable `.decomp` recipe work for `NES-ME-USA` (`iNES Mapper 2 / UNROM`).

![Versioning](https://img.shields.io/badge/versioning-rolling%20%2F%20date--stamped-blue?style=flat) [![CI](https://github.com/StreamResearch/IronFrame-OuterFortress-Cart-01-Decomp/actions/workflows/ci.yml/badge.svg)](https://github.com/StreamResearch/IronFrame-OuterFortress-Cart-01-Decomp/actions/workflows/ci.yml) [![Docs](https://img.shields.io/badge/docs-GitHub%20Pages-0969DA?style=flat)](https://streamresearch.github.io/IronFrame-OuterFortress-Cart-01-Decomp/) ![License](https://img.shields.io/badge/license-MIT-green?style=flat) ![Python](https://img.shields.io/badge/python-3.12%2B-3776AB?style=flat) ![Architecture](https://img.shields.io/badge/arch-6502%20(RP2A03)-lightgrey?style=flat)

**Archival Reference Gold (`D5 / S5` Certified Under Hardened Direct Inspection · Versioning: Rolling / Date-Stamped · Last Updated: `2026-12-01` · Active Focus: `D5 / S5 — Archival Reference`):** Active clean-room research repository verified at true **`D5_ByteExact` / `S5` Archival Reference Gold** — zero `cpu_* = 0` shims, zero raw `uintptr_t` dereferences, `100%` semantic non-MMIO globals (`516 / 516` in `globals_map.json`, `2,324` 6502 address-space catalog labels), `clangd`-clean `D4_CleanSource` (`26` cohesive modules, `514` indexed symbols across `499` catalog functions + helpers, `0` tells, `0` warnings), 100% compiled `D4_CleanSource` `D4b` execution lockstep (`"executionSubject": "decompiled_source"`, `103,408` live compiled calls across `499 / 499` unique functions with `0` divergences and `0 / 650` `$C0B1` NMI-boundary frame mismatches vs Mesen 2.1.1 and `reCart.Core.dll` `InterpreterOracle`), clean symbolic `D5_ByteExact` 6502 assembly (`0` raw numeric `JSR`/`JMP`, `0` `loc_*` labels, `.word` jump tables, `0.9%` `.byte` lines overall and worst bank `1.9%` in `BANK_03.asm`, `8/8` PRG banks, `131,088` bytes, `CRC32=25BA3D04`), `4` `S4/S5` Bank `1..4`/`BANK_06` decoders (`unresolvedFieldCount: 0`), and a strict `.decomp` bundle (`62` entries) targeting `reCart` (`0.1.x`). Tracked via rolling date-stamped updates (`YYYY-MM-DD` + Git commit SHA) pending Stream's archival sign-off.

**Current Verified Tiers:** `D5 / S5 / R0` · **6502 Assembler `1:1` Match:** `8 / 8` PRG banks (`131,088` bytes, `CRC32=25BA3D04`) · **Clean Idiomatic C11 (`D4_CleanSource`):** `26 / 26` modules (`514` symbols, `0` tells, `clangd`-clean) · **Compiled `D4b` Lockstep:** `650` frames / `5` scenes (`executionSubject=decompiled_source`, `499/499` funcs, `103,408` calls, `mismatched=0`) · **`S5` Gold Certification:** `7 / 7` checks (`unresolvedFieldCount: 0`)

</div>

- [x] **6502 Assembly Byte-Exact Reassembly & Symbol Catalog** — Clean-room two-pass 6502 assembler (`d5_asm_formatter.py` + `asm6502_d5.py`) matching all 8 PRG banks (`131,088` bytes, `CRC32=25BA3D04`) with `0` raw numeric `JSR`/`JMP`, `0` `loc_*` labels, symbolic `.word` jump tables, alongside `499 / 499` indexed functions, `2,324 / 2,324` mapped semantic globals, `22` structs, and `22` enums.
- [x] **Portable `.decomp` Bundle, Offline Tests & Clean-Room Tooling (`v0.1.0`)** — Self-contained BYO-ROM unpacker (`nes_unrom_unpack.py`), `reCart` (`0.1.x`) validated `IronFrame-OuterFortress-Cart-01.decomp`, modular `d4_harness/` C parity runner, offline `unittest` suite, and static documentation site.
- [x] **Cohesive Domain C Modules, Resolved Symbols & Multi-Tier Snapshots (`v0.2.0`)** — Replaced all `68` line-split fragments with `26` cohesive domain C modules (`10` fixed-bank core + `16` switchable-bank overlay modules), resolved all `299` raw symbol aliases and `44` raw cross-bank declarations (`0` remaining raw tokens), synthesized `8` bank/signature adapters, preserved `D1_Raw..D5_ByteExact` snapshot tiers, and verified offline `unittest`, `verify_track_d5`, `10/10` host parity checks, `8/8` ROM banks (`CRC32=25BA3D04`), and strict `.decomp` validation.
- [x] **Clean Idiomatic C & Zero-Warning Parity (`D4`)** — Zero `cpu_* = 0` shims (`g_cpu_regs`), zero raw `uintptr_t` dereferences (`nes_mem_read/write_*`), `0.0%` generic non-MMIO globals, fixed SEC/ADC borrow semantics in `sub_u8_from_zp_u16`, `26/26` freestanding + host C11 builds (`0` warnings under `-Wall -Wextra -Wno-unused-parameter`), and zero-body `.decomp` shards.
- [x] **Compiled Source Execution Lockstep (`D4b`)** — Executes `650`-frame / `5`-scene Mesen 2.1.1 + `reCart.Core.dll` `InterpreterOracle` lockstep purely on compiled `D4_CleanSource` (`vec_reset()` + `vec_nmi_handler()`, `"executionSubject": "decompiled_source"`, `103,408` invocations across `499 / 499` unique functions, `0` divergences, `mismatchedFrames: 0`), alongside `4` Bank `1..4` and `BANK_06` table decoders + `4` spec spokes (`unresolvedFieldCount: 0`).
- [x] **Byte-Exact & Archival Gold Certification (`D5 / S5`)** — Clean symbolic `D5_ByteExact/*.asm` reassembly with `buildProvenance` and certified `Dev/schemas/s5_gold_report.json` (`7/7` checks via `certify_s5_gold.py`).

---

## About

This repository documents the binary layout, hardware interfaces, and bank-switched program structure of North American `NES-ME-USA` using strictly clean-room reverse engineering. It pairs typed C headers, JSON module maps, symbol overrides, zero-body rewrite shards, and call-graph catalogs, a clean-room two-pass MOS 6502 assembler, a BYO-ROM UNROM unpacker, deterministic cohesive C coalescing and zero-tell C11 normalization pipelines, a C11 `NesBus` execution-lockstep harness, clean-room ROM table decoders, and technical reference manuals without distributing copyrighted ROM images, game assets, or compiled binaries.

At the `D5_ByteExact` & `S5` Archival Reference Gold milestone (Last Updated: `2026-12-01`), the repository verifies fresh BYO-ROM unpack and `1:1` 6502 reassembly (`8/8` PRG banks, `131,088` bytes, `0` mismatched bytes, `CRC32=25ba3d04`) alongside `Corpus/tiers/D5_ByteExact/` (`0.9%` `.byte` lines overall, worst bank `1.9%` in `BANK_03.asm`) and `Dev/schemas/s5_gold_report.json` (`7/7` checks via `certify_s5_gold.py`), verifies `650` frames across `5` deterministic gameplay scenes in clean-room C11 `NesBus` directly executing `D4_CleanSource` (`vec_reset()` + `vec_nmi_handler()`, `103,408` calls across `499/499` functions) against Mesen 2.1.1 (`$C0B1` NMI-complete boundary, `mismatchedFrames: 0` with `$0100-$01FF` hardware stack masked), cross-checks a read-only `reCart` `InterpreterOracle` differential witness (`650` frames, `649` transitions, boot WRAM CRC32 `f1e8ba9e`) and `8/8` live linked clean C11 subsystem checkpoints, delivers `4` clean-room Bank `1..4` and `BANK_06` table decoders (`unresolvedFieldCount: 0`) alongside `4` `Dev/docs/specifications/*.md` chapters, passes `30/30` offline `unittest` cases (`-W error`), `18/18` full (`12/12` synthetic) integrity checks, and `R&D` `D5`+`S5` verification (`0` errors), and exports a strict clean-room `62`-entry `.decomp` recipe (`IronFrame-OuterFortress-Cart-01.decomp`) targeting `reCart` (`0.1.x`), alongside the [Documentation Site](https://streamresearch.github.io/IronFrame-OuterFortress-Cart-01-Decomp/) published from `Dev/docs/`, `.github/`, and root documentation.

## Key Features

- **Archival Gold Certifier (`certify_s5_gold.py`) & `D5_ByteExact` Snapshot:** Verifies fresh BYO-ROM unpack (`8/8` PRG banks, `8/8` disassemblies, `nes_bank_layout.json`), `1:1` 6502 round-trip reassembly (`131,088` bytes, `CRC32=25BA3D04`, `0` mismatched bytes), `Corpus/tiers/D5_ByteExact/` (`8` symbolic `.asm` banks + `d5_byte_match.json`), `D4a`/`S4`/`D4b` parity, decoders/spokes (`unresolvedFieldCount: 0`), and strict `.decomp` export into digest-only `Dev/schemas/s5_gold_report.json` (`7/7` checks).
- **C11 `NesBus` Runtime & Execution Lockstep:** `Dev/scripts/d4_harness/` (`nes_bus.h/c`, `nes_ppu_apu.c`, `d4b_lockstep_scenes.c`) pairs with `d4b_oracle_bridges.py` and `run_d4b_lockstep.py` to execute compiled `D4_CleanSource` (`vec_reset()` + `vec_nmi_handler()`, zero CPU interpreter) for `650` frames across `5` gameplay scenes (`$C0B1` boundary, `$0100-$01FF` hardware stack masked, `mismatchedFrames: 0` against Mesen 2.1.1), cross-check read-only `reCart.Core.dll` `InterpreterOracle` and `8/8` clean C11 linked checkpoints (`103,408` calls across `499/499` functions), and emit digest-only `Dev/schemas/d4b_lockstep_report.json` (`0` raw RAM dumps).
- **Clean-Room Bank `1..4` & `BANK_06` Table Decoders:** `decode_rooms_and_metatiles.py`, `decode_guards_and_weapons.py`, `decode_codec_and_audio.py`, and orchestrator `decode_all_bank_tables.py` decode rooms (`256` / `165` unique), metatiles/adjacency (`6` tilesets, `256` vectors), CHR headers (`51`), patrols (`123`), dialog offsets (`160` metadata-only, `0` retail strings), room spawns (`217`), weapon tables (`7`), password layouts (`4`), codec calls (`255` tables / `116` entries), and `BANK_06` audio tables (`5` envelopes, `12` note periods, `132` descriptors, `dmc[0]`) strictly into gitignored `--out-dir` (`Corpus/work/decoded_tables/`) with `unresolvedFieldCount: 0` (`Dev/schemas/spec_coverage.json`).
- **Clean Idiomatic C11 Normalizer & Rewrite Shards:** `craftsmanship_d4_helpers.py`, `craftsmanship_d4_ast_cleaner.py`, and `craftsmanship_d4_normalizer.py` eliminate all decompiler idioms across `34` C/header files (`36` files in `Corpus/readable/` incl. `.clangd` and `compile_commands.json`) and `514` indexed symbols (`0` tells), unroll `69` comma-operator `if` conditions, emit fixed-width `s8..u64` headers and zero-suppression `.clangd`/`compile_commands.json` (`-Wall -Wextra -Wno-unused-parameter`), and export `5` zero-body JSON shards under `Dev/schemas/d4_rewrites/`.
- **Cohesive Domain C Coalescer & Multi-Tier Snapshots:** `coalesce_d4_modules.py` and `materialize_decomp_tiers.py` merge `68` legacy line-split C slices into `26` bank-aware domain C modules (`10` core + `16` overlay modules), resolve all `299` raw global aliases and `44` raw cross-bank calls with `8` synthesized bank/signature adapters, preserve `D1_Raw`..`D5_ByteExact` snapshot tiers, and sync `36` C11 files into `Corpus/readable/`.
- **Clean-Room 6502 Assembler & BYO-ROM Unpacker:** `asm6502_d5.py` supports all `56` official MOS 6502 mnemonics and `151` opcodes (`13` addressing modes plus `a:` absolute override), paired with `nes_unrom_unpack.py` and `nes_6502_cfg.py` for SHA-256-verified `.nes` bank extraction (`8/8` banks, `CRC32=25BA3D04`) and synthetic offline verification.
- **Portable `.decomp` Bundle & Release Packager:** `export_decomp_bundle.py` and `package_release.py` produce deterministic, clean-room `IronFrame-OuterFortress-Cart-01.decomp` packages (`62` entries including `d4_build_report.json`, `d4b_lockstep_report.json`, `s5_gold_report.json`, `certify_s5_gold.py`, decoder scripts, and `5` `d4_rewrites/*.json` shards) and staged release archives validated against `reCart` (`0.1.x`) clean-room rules.
- **Modular Host Parity, Schema Validators & Offline Tests:** `Dev/scripts/d4_harness/` compiles `8` `.c`/`.h` files cleanly without pointer-cast suppressions (`10/10` host subsystem assertions plus `--lockstep`), paired with `d4b_validation_helpers.py`, `30` offline `unittest` tests (`-W error`) under `Dev/scripts/tests/`, and `18/18` unified integrity checks (`verify_track_d5.py`, `12/12` offline synthetic).
- **Complete Memory, Module & Symbol Catalog:** Indexes all `499` catalog functions across `26` modules (`514` symbols in `d4_rewrites`, `8` bank domains), `516` semantic globals in `globals_map.json` (`2,324` 6502 address-space catalog labels + `22` synthetic/bank-scoped overrides), `39` entry anchors, `22` C structs, and `22` enums (`0` unresolved fields).
- **Technical Manual Shelf & Specification Spokes:** Four linked manuals plus four `Dev/docs/specifications/*.md` chapters covering bank architecture, room/metatile/guard/weapon/password/codec/audio binary specifications, reverse-engineering and lockstep findings, and clean-room operations.

## Getting Started

### Prerequisites

- **Python 3.12+** on your `PATH`
- *Optional:* `zig` (`0.17+`) and `clangd` if you want to compile freestanding / host C parity modules locally
- *Optional:* Mesen `2.1.1` (`--testRunner`) and `.NET 8` SDK (for read-only `reCart.Core.dll` differential witness) if running live multi-scene lockstep locally
- *Optional:* `7z` (`7-Zip`) when creating `.7z` release bundles with `package_release.py`

### Quick Try (No ROM Required)

Clone the repository and run the offline unit test suite or smoke-test the 6502 assembler without any cartridge media:

```powershell
git clone https://github.com/StreamResearch/IronFrame-OuterFortress-Cart-01-Decomp.git
cd IronFrame-OuterFortress-Cart-01-Decomp

# Run all 30 offline unit tests (validates unpacker, assembler, coalescer, AST normalizer, tier builder, lockstep/decoder/S5 gates, doc links, and .decomp bundle)
python -B -W error -m unittest discover -s Dev/scripts/tests -v

# Smoke-test the clean-room two-pass 6502 assembler directly
python -B -c "import sys; sys.path.insert(0, 'Dev/scripts'); import asm6502_d5; raw, org, _ = asm6502_d5.assemble_text('.org 0xC000\nLDA #0x01\nSTA 0x00\nRTS\n'); print(f'Opcodes={sum(len(v) for v in asm6502_d5.OPCODES.values())} Bytes={raw.hex()} Origin=${org:04X}')"
```

<details>
<summary>Developer verification, `--offline-synthetic` CLI flags, `.decomp` packaging, and local BYO-ROM commands</summary>

```powershell
# Offline synthetic modes (zero ROM required; optional --out-dir, --rewrites-dir, and --log-dir overrides)
python -B Dev/scripts/nes_unrom_unpack.py --offline-synthetic --out-dir Corpus/work/synth_unpacked
python -B Dev/scripts/coalesce_d4_modules.py --offline-synthetic
python -B Dev/scripts/craftsmanship_d4_normalizer.py --offline-synthetic
python -B Dev/scripts/materialize_decomp_tiers.py --offline-synthetic
python -B Dev/scripts/build_and_verify_d5.py --offline-synthetic
python -B Dev/scripts/build_and_verify_d4.py --offline-synthetic
python -B Dev/scripts/run_d4b_lockstep.py --offline-synthetic
python -B Dev/scripts/decode_all_bank_tables.py --offline-synthetic
python -B Dev/scripts/gen_d4_globals_and_lifts.py --verify-only
python -B Dev/scripts/certify_s5_gold.py --offline-synthetic
python -B Dev/scripts/verify_track_d5.py --offline-synthetic

# Build and strictly validate the clean-room .decomp bundle and release stage
python -B Dev/scripts/export_decomp_bundle.py --verify-cleanroom --strict
python -B Dev/scripts/package_release.py --out-dir ./release_stage --no-7z

# Full local verification with your own legally obtained NES-ME-USA ROM in Corpus/
python -B Dev/scripts/nes_unrom_unpack.py --rom path/to/NES-ME-USA.nes --out-dir Corpus/work/unpacked
python -B Dev/scripts/materialize_decomp_tiers.py
python -B Dev/scripts/build_and_verify_d5.py
python -B Dev/scripts/build_and_verify_d4.py
python -B Dev/scripts/run_d4b_lockstep.py --oracle both
python -B Dev/scripts/decode_all_bank_tables.py --write-spec-coverage
python -B Dev/scripts/certify_s5_gold.py --write-report
python -B Dev/scripts/verify_track_d5.py
```

All verification CLIs support `--data-dir`, `--out-dir`, `--log-dir`, and `--offline-synthetic`, returning exit code `2` with structured `MISSING_CORPUS_MEDIA` JSON when local ROM extracts are absent. See `Dev/schemas/decomp_local.example.json` and [Operations](Dev/docs/OPERATIONS.md) for all overrides (`--zig-exe`, `--mesen-exe`, `--recart-dir`, `--tools-dir`, `--host-target`, `--tier`, `--rewrites-dir`).

</details>

## Project Structure

- `Dev/` — Python assemblers, UNROM unpacker, cohesive module coalescer, AST C11 normalizer, multi-tier snapshot builder, Bank `1..4` and `BANK_06` table decoders, oracle lockstep runner, `.decomp` exporter, offline `unittest` suite, modular `d4_harness/` C `NesBus` and parity runner, typed C headers, JSON schemas (including `d4_rewrites/*.json` and `d4b_lockstep_report.json`), clean-room SVG/PNG/ICO emblems, and technical manuals + specification spokes
- `IronFrame-OuterFortress-Cart-01.decomp` — Deterministic clean-room `.decomp` recipe bundle (`62` entries) targeting `reCart` (`0.1.x`)
- `Corpus/` — Local working directory for your own verified ROM extracts, preserved local decompilation snapshot tiers, `36`-file `readable/` C11 tree, and gitignored `work/decoded_tables/` output (gitignored; never committed)
- `Archive/` — Compressed local clean-room source snapshots

## Documentation

- [Documentation Site](https://streamresearch.github.io/IronFrame-OuterFortress-Cart-01-Decomp/) — Published GitHub Pages manuals and reference views
- [Features](Dev/docs/FEATURES.md) — Current capabilities and module status
- [Roadmap](Dev/docs/ROADMAP.md) — Active goals and upcoming milestones (`D5 / S5 — Archival Reference`)
- [Changelog](CHANGELOG.md) — Rolling date-stamped change history
- [Contributing](.github/CONTRIBUTING.md) — Clean-room contribution guidelines and PR checklist
- [Security Policy](.github/SECURITY.md) — Vulnerability reporting and asset isolation rules
- [Architecture](Dev/docs/ARCHITECTURE.md) — `iNES Mapper 2 / UNROM` bank topology, `26` cohesive modules, `NesBus` runtime, and decoder layout
- [Specifications](Dev/docs/SPECIFICATIONS.md) — C11 types, 6502 memory map, Bank `1..4` & `BANK_06` format spokes, and verification schemas
- [Findings](Dev/docs/FINDINGS.md) — Bus-conflict LUT analysis, audio sequencer recovery, timing lockstep, and 6502 assembly match
- [Operations](Dev/docs/OPERATIONS.md) — Local workspace layout, CLI overrides, tier materialization, lockstep execution, table decoding, and `.decomp` packaging

## License & Legal

Distributed under the **MIT License** ([LICENSE](LICENSE)) for all clean-room Python tooling, JSON schemas, C headers, and documentation in this repository. See [SECURITY.md](.github/SECURITY.md) for clean-room boundaries and private vulnerability reporting.

**No Copyrighted Assets:** This repository contains zero retail ROM images, extracted game graphics, audio data, or proprietary binaries. Any local verification against cartridge media requires a legally obtained North American `NES-ME-USA` image supplied by the user inside the gitignored `Corpus/` directory.

This independent clean-room research project is not affiliated with, endorsed by, or connected to the original cartridge hardware manufacturer, publisher, or rights holders.
