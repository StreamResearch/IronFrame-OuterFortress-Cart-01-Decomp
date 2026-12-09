# Roadmap

Current baseline: **v0.4.1 (`D5 / S5 / R0` Certified Under Hardened Direct Inspection)** | Active target: **v1.0.0** | See [CHANGELOG.md](../../CHANGELOG.md) for release notes.

## Vision

- **v1.0.0 (Byte-Exact & Archival Gold Reference):** Full clean-room BYO-ROM round-trip matching the verified `131,088`-byte `NES-ME-USA` image (`CRC32=25BA3D04`), zero unresolved format fields, certified archival Gold assembly/C/specification verification, live static documentation site, and `reCart`-ready `.decomp` bundle.

```mermaid
flowchart LR
    V010["v0.1.0: Scaffolding & .decomp"] --> V020["v0.2.0: Mapped Cohesive C"]
    V020 --> V030["v0.3.0: Clean Idiomatic C"]
    V030 --> V040["v0.4.0: Lockstep Traces & Decoders"]
    V040 --> V100["v1.0.0: Byte-Exact & Archival Gold"]
```

## Active Milestone: v1.0.0 — Final Release Packaging (`D5 / S5` Earned; Held at `v0.4.1` Pending Sign-Off)

- [x] **Authentic `D4_CleanSource` Craftsmanship (`T8-D4`):** Eliminated all `cpu_* = 0` register shims (`g_cpu_regs`), raw `uintptr_t` derefs (`nes_mem_read/write_*`), and generic non-MMIO globals (`0.0%` generic aliases) with zero warnings and fixed SEC/ADC borrow semantics in `mg_fxa_sub_u8_from_zp_u16`.
- [x] **Compiled Source `D4b` Lockstep (`T9-D4b`):** Executed `650`-frame / `5`-scene Mesen 2.1.1 + `reCart.Core.dll` lockstep purely on compiled `D4_CleanSource` (`"executionSubject": "decompiled_source"`, `499/499` unique functions, `103,408` invocations, `0` divergences, `mismatchedFrames: 0`).
- [x] **Clean `D5_ByteExact` & `S5` Certification (`T11`):** Resolved all raw numeric jumps (`0`) and `.byte` jump tables (`.word`), eliminated generic `loc_*` labels (`0`), lowered `.byte` density to `0.9%` overall (`1.9%` worst bank `BANK_03.asm`), recorded `buildProvenance`, matched `8/8` PRG banks (`131,088` bytes, `CRC32=25ba3d04`), and certified `Dev/schemas/s5_gold_report.json` (`7/7` checks).
- [ ] **Gold Manual Shelf, Root Quartet & Non-Prerelease Release:** Synchronize SemVer to `v1.0.0`, publish the non-prerelease GitHub Release, deploy updated GitHub Pages, and post release notes (pending Stream's `v1.0.0` sign-off).

## Upcoming Milestones

- *(None before `v1.0.0`; post-Gold comparative research and downstream targets are tracked in the Icebox.)*

## Completed Milestones

- [x] **v0.4.1 Clean-Root Pages Alignment, Link Hygiene & `reCart` Auto-Discovery (`2026-12-01`):** Aligned `.github/workflows/pages.yml` (`Dev/docs/{FEATURES,ROADMAP}.md`, `.github/{CONTRIBUTING,SECURITY}.md` -> site-root `CONTRIBUTING.html`/`SECURITY.html`) with clean-root docs, healed broken repository-relative links across `Dev/AGENTS.md` and manuals, added dynamic `reCart` build discovery (`Builds/Latest/app`, `Builds/v*/app`, `_SharedLibs/reCart`) and clean-root `FEATURES.md` staging in `package_release.py`, and expanded offline `unittest` coverage to `27/27` (`-W error`). ([Notes](../../CHANGELOG.md#041---2026-12-01))
- [x] **v0.4.0 Execution Lockstep & Format Decoders (`2026-11-23`):** Verified `650`-frame / `5`-scene C11 `NesBus` execution lockstep (`mismatchedFrames: 0` against Mesen 2.1.1 with `$0100-$01FF` hardware stack masked, read-only `reCart` `InterpreterOracle` differential witness, and `8/8` linked clean C11 checkpoints in `Dev/schemas/d4b_lockstep_report.json`), delivered `4` clean-room Bank `1..4` and `BANK_06` table decoders (`decode_all_bank_tables.py` + `decode_{rooms_and_metatiles,guards_and_weapons,codec_and_audio}.py`, `unresolvedFieldCount: 0`) alongside `4` `Dev/docs/specifications/*.md` chapters (`Dev/schemas/spec_coverage.json`), passed `25/25` offline `unittest` cases (`-W error`) and `17/17` `verify_track_d5.py` checks (`11/11` synthetic), and exported the strict `55`-entry `v0.4.0` `.decomp` bundle (Execution Lockstep). ([Notes](../../CHANGELOG.md#040---2026-11-23))
  - [x] **Multi-Scene `NesBus` Runtime & RAM-Oracle Lockstep:** Built clean-room C11 `NesBus` (`Dev/scripts/d4_harness/`) + `d4b_oracle_bridges.py` + `run_d4b_lockstep.py` (`mismatchedFrames: 0` over `650` frames / `5` scenes, `$0100-$01FF` stack masked).
  - [x] **Bank `1..4` & `BANK_06` Decoders + Spec Spokes:** Authored `4` `<= 250`-SLOC clean-room decoders + `3` new `Dev/docs/specifications/*.md` chapters (`4/4` spokes, `unresolvedFieldCount: 0`).
- [x] **v0.3.0 Clean Idiomatic C & Subsystem Parity (`2026-11-22`):** Normalized all `26` C modules and `8` headers (`34` C/header files, `507` symbols = `499` catalog functions + `8` adapters, `0` decompiler tells) via `craftsmanship_d4_{helpers,ast_cleaner,normalizer}.py`, unrolled `69` comma-operator `if` conditions, fixed header/override tells (`2,344` header externs), stripped `.clangd` diagnostic suppressions, compiled `26/26` modules with `0` errors and `0` warnings under `-Wall -Wextra -Wno-unused-parameter` (`10/10` host subsystem parity assertions, `8/8` ROM banks `1:1` `CRC32=25BA3D04`), preserved local decompilation snapshot tiers (`36` files synced into `Corpus/readable/`), shipped `5` zero-body `Dev/schemas/d4_rewrites/*.json` shards, passed `20/20` offline `unittest` cases (`-W error`) and `15/15` `verify_track_d5.py` checks (`9/9` synthetic), and exported the strict `47`-entry `v0.3.0` `.decomp` bundle (Clean Idiomatic C11 / Subsystem Parity). ([Notes](../../CHANGELOG.md#030---2026-11-22))
- [x] **v0.2.0 Mapped Cohesive C Modules & Multi-Tier Snapshots (`2026-11-20`):** Coalesced all `499 / 499` functions from `68` line-split fragments into `26` cohesive domain C modules (`10` core + `16` overlay modules), resolved all `299` raw symbol aliases and `44` raw cross-bank calls (`0` remaining raw tokens, `8` synthesized adapters), preserved raw/sliced/mapped local snapshot tiers, compiled `26/26` C11 modules (`0` errors/warnings, `10/10` mapped host parity), matched `8/8` ROM banks `1:1` (`CRC32=25BA3D04`), passed `18/18` offline `unittest` cases and `14/14` `verify_track_d5.py` checks, and shipped the validated `v0.2.0` `.decomp` bundle. ([Notes](../../CHANGELOG.md#020---2026-11-20))
- [x] **v0.1.0 Clean-Room Tooling & Baseline (`2026-11-20`):** Verified `1:1` 6502 assembly reassembly across `8 / 8` PRG banks (`131,088` bytes, `CRC32=25BA3D04`), indexed `499 / 499` functions and `2,324 / 2,324` globals across `22` structs and `22` enums, delivered BYO-ROM unpacking and `reCart` (`0.1.x`) validated `IronFrame-OuterFortress-Cart-01.decomp`, passed `14/14` offline `unittest` cases and `12/12` `verify_track_d5.py` checks, and shipped the `v0.1.0` pre-release and human-first GitHub Pages site. *(Archived under git tag `v0.1.0`)*

## Icebox

- **Regional Revisions & Original Computer Contrast:** Comparative offset, text, and layout notes contrasting Japanese cartridge variants and original home-computer hardware layouts.
- **Downstream Recompilation Reference:** Passive read-only schema and `.decomp` consumption by `IronFrame-OuterFortress-Cart-01-Recomp` targeting `reCart` (tracked independently downstream).
