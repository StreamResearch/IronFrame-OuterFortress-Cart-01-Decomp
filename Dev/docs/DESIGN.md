# Research & Investigation Design: IronFrame-OuterFortress-Cart-01-Decomp

- **Design Profile:** `RESEARCH_LAB` (`LAB`)
- **Versioning:** Rolling / Date-Stamped (`Last Updated: 2026-12-01`, `Implemented`)
- **Active Target Horizon:** `D5 / S5 — Archival Reference`
- **Charter & Roadmap Anchors:** [CHARTER.md](CHARTER.md) · [ROADMAP.md](ROADMAP.md) · [ARCHITECTURE.md](ARCHITECTURE.md)

---

## 1. Product Vision & Core Capabilities

Clean-room 6502 decompilation research, binary format specifications, and portable `.decomp` recipe work for `NES-ME-USA` (`iNES Mapper 2 / UNROM`).

### Shipped & Scoped Capability Pillars
- [x] **6502 Assembly Byte-Exact Reassembly & Symbol Catalog** — Clean-room two-pass 6502 assembler matching all 8 PRG banks (`131,088` bytes) alongside `499 / 499` indexed functions, `2,324 / 2,324` mapped globals, `22` structs, and `22` enums.
- [x] **Portable `.decomp` Bundle, Offline Tests & Clean-Room Tooling (`v0.1.0`)** — Self-contained BYO-ROM unpacker (`nes_unrom_unpack.py`), `reCart` (`0.1.x`) validated `IronFrame-OuterFortress-Cart-01.decomp`, modular `d4_harness/` C parity runner, offline `unittest` suite, and static documentation site.
- [x] **Cohesive Domain C Modules, Resolved Symbols & Multi-Tier Snapshots (`v0.2.0`)** — Replaced all `68` line-split fragments with `26` cohesive domain C modules (`10` fixed-bank core + `16` switchable-bank overlay modules), resolved all `299` raw symbol aliases and `44` raw cross-bank declarations (`0` remaining raw tokens), synthesized `8` bank/signature adapters, preserved raw/sliced/mapped local tier snapshots, and verified `18/18` offline `unittest` cases, `14/14` integrity checks, `10/10` host parity checks, `8/8` ROM banks (`CRC32=25BA3D04`), and the strict clean-room `v0.2.0` `.decomp` bundle.
- [x] **Clean Idiomatic C & Zero-Warning Parity (`v0.3.0`)** — AST-normalized all `26` C modules and `8` headers (`34` C/header files, `507` symbols, `0` decompiler tells), removed `.clangd` diagnostic suppressions, compiled `26/26` modules with `0` errors and `0` warnings under `-Wall -Wextra -Wno-unused-parameter`, verified `10/10` host subsystem parity assertions, `20/20` offline `unittest` cases, `15/15` `verify_track_d5.py` checks (`9/9` synthetic), `8/8` ROM banks (`CRC32=25BA3D04`), `36` files in `Corpus/readable/`, `5` zero-body rewrite shards, and the strict `47`-entry `v0.3.0` `.decomp` bundle.
- [x] **Execution Lockstep, Bank Decoders & Specification Spokes (`v0.4.0`)** — Verified `650`-frame / `5`-scene C11 `NesBus` execution lockstep (`mismatchedFrames: 0` against Mesen 2.1.1 with `$0100-$01FF` hardware stack masked, `reCart` `InterpreterOracle` differential witness, and `8/8` linked clean C11 checkpoints), delivered `4` clean-room Bank `1..4` and `BANK_06` decoders (`unresolvedFieldCount: 0`) alongside `4` `Dev/docs/specifications/*.md` chapters, and passed `25/25` offline `unittest` cases (`-W error`), `17/17` full (`11/11` synthetic) `verify_track_d5.py` checks, and the strict `55`-entry `v0.4.0` `.decomp` bundle.
- [x] **Byte-Exact & Archival Gold Certification (`D5 / S5`):** — Certified fresh BYO-ROM round-trip (`CRC32=25BA3D04`, `0` mismatched bytes) and `7/7` `S5` Gold checks (`Dev/schemas/s5_gold_report.json`), materialized `Corpus/tiers/D5_ByteExact/`, and passed `30/30` offline `unittest` (`-W error`), `18/18` `verify_track_d5.py` checks (`12/12` synthetic), and `R&D` `D5`+`S5` verification (`0` errors), pending Stream's archival sign-off.

---

## 2. Clean-Room Methodology, Corpus Isolation & Parity Bar

- **Gitignored Local Corpus (`Corpus/`):** Immutable `Corpus/standalone/` retail extracts (`IsReadOnly = true`, anchored by SHA-256 in [Dev/schemas/](../schemas/)) and generated `Corpus/readable/` worktrees stay 100% local and untracked.
- **Tracked Clean-Room Engineering (`Dev/`):** Only clean-room header schemas, symbol/global maps, deterministic verification scripts, and empirical hardware/subsystem specifications are committed.
- **Parity Progression:** Advances methodically across structured decompilation (`D0–D5`) and hardware/system study (`S0–S5`) gates without overclaiming byte-exact or execution parity ahead of verified traces.

---

## 3. Data, Configuration & Failure-Mode Contracts

- **Configuration Precedence:** Explicit CLI flags (`--data-dir`, `--config`, `--log-dir`, `--port`) override environment variables, which override local workspace defaults—ensuring automated tests never touch live production state.
- **Graceful Degradation:** Missing optional inputs, offline endpoints, or corrupted local cache files surface clear recovery guidance rather than silent data loss or unhandled crashes.

---

## 4. Design Change Log

- **`2026-12-08` (`D5 / S5` Archival Gold Certification):** Added `certify_s5_gold.py`, `validate_s5_gold_report()`, and `D5_ByteExact` tier materialization; promoted `Dev/research.manifest.json` (`D5 / S5`) and `decomp_recipe.json` (`targetDecompTier: "D5"`); expanded offline tests to `30/30` (`-W error`) and `verify_track_d5.py` to `18/18` (`12/12` synthetic); and certified `Dev/schemas/s5_gold_report.json` (`7/7` checks).
- **`2026-12-01` (`v0.4.0` -> `v0.4.1`):** Fixed GitHub Pages clean-root paths and broken repository-relative documentation links, aligned `package_release.py` and `d4b_oracle_bridges.py` `reCart` auto-discovery, and synced `27/27` offline test coverage.
- **`2026-11-30` (`v0.4.0` -> `v0.4.0`):** Synthesized baseline living design specification from shipped architecture, feature registry, and roadmap horizons.
