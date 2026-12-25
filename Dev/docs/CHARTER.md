# Project Charter: IronFrame-OuterFortress-Cart-01-Decomp

- **Studio / Group:** `Research`
- **Project Lead:** `Stream`
- **Role & Cluster:** `research` · `Research Tracks` (`LAB`)
- **Versioning:** Rolling / Date-Stamped
- **Last Updated:** `2026-12-01`
- **Last Reviewed:** `2026-12-02`

---

## 1. Identity & Mission

Clean-room 6502 decompilation research, binary format specifications, and portable `.decomp` recipe work for `NES-ME-USA` (`iNES Mapper 2 / UNROM`).

### Core Value Pillars
- [x] **6502 Assembly Byte-Exact Reassembly & Symbol Catalog** — Clean-room two-pass 6502 assembler matching all 8 PRG banks (`131,088` bytes) alongside `499 / 499` indexed functions, `2,324 / 2,324` mapped globals, `22` structs, and `22` enums.
- [x] **Portable `.decomp` Bundle, Offline Tests & Clean-Room Tooling (`v0.1.0`)** — Self-contained BYO-ROM unpacker (`nes_unrom_unpack.py`), `reCart` (`0.1.x`) validated `IronFrame-OuterFortress-Cart-01.decomp`, modular `d4_harness/` C parity runner, offline `unittest` suite, and static documentation site.
- [x] **Cohesive Domain C Modules, Resolved Symbols & Multi-Tier Snapshots (`v0.2.0`)** — Replaced all `68` line-split fragments with `26` cohesive domain C modules (`10` fixed-bank core + `16` switchable-bank overlay modules), resolved all `299` raw symbol aliases and `44` raw cross-bank declarations (`0` remaining raw tokens), synthesized `8` bank/signature adapters, preserved raw/sliced/mapped local tier snapshots, and verified `18/18` offline `unittest` cases, `14/14` integrity checks, `10/10` host parity checks, `8/8` ROM banks (`CRC32=25BA3D04`), and the strict clean-room `v0.2.0` `.decomp` bundle.
- [x] **Clean Idiomatic C & Zero-Warning Parity (`v0.3.0`)** — AST-normalized all `26` C modules and `8` headers (`34` C/header files, `507` symbols, `0` decompiler tells), removed `.clangd` diagnostic suppressions, compiled `26/26` modules with `0` errors and `0` warnings under `-Wall -Wextra -Wno-unused-parameter`, verified `10/10` host subsystem parity assertions, `20/20` offline `unittest` cases, `15/15` `verify_track_d5.py` checks (`9/9` synthetic), `8/8` ROM banks (`CRC32=25BA3D04`), `36` files in `Corpus/readable/`, `5` zero-body rewrite shards, and the strict `47`-entry `v0.3.0` `.decomp` bundle.
- [x] **Execution Lockstep, Bank Decoders & Specification Spokes (`v0.4.0`)** — Verified `650`-frame / `5`-scene C11 `NesBus` execution lockstep (`mismatchedFrames: 0` against Mesen 2.1.1 with `$0100-$01FF` hardware stack masked, `reCart` `InterpreterOracle` differential witness, and `8/8` linked clean C11 checkpoints), delivered `4` clean-room Bank `1..4` and `BANK_06` decoders (`unresolvedFieldCount: 0`) alongside `4` `Dev/docs/specifications/*.md` chapters, and passed `25/25` offline `unittest` cases (`-W error`), `17/17` full (`11/11` synthetic) `verify_track_d5.py` checks, and the strict `55`-entry `v0.4.0` `.decomp` bundle.
- [ ] **Byte-Exact & Archival Gold Reference (`D5 / S5 — Archival Reference`)** — Certify fresh-clone clean-room BYO-ROM archival Gold verification (`CRC32=25BA3D04`), finalize technical manuals, and publish the non-prerelease Gold release.

---

## 2. Explicit Non-Goals & Hard Boundaries

1. **Strict Clean-Room & BYO-Media Boundary:** Never store, commit, or redistribute retail ROMs, disc images, BIOS dumps, proprietary SDK headers, or copyrighted assets; users supply legally owned media locally.
2. **Zero Scope Creep Inside Active Milestones:** Secondary ideas and post-milestone enhancements route to Upcoming Milestones or the Icebox in [ROADMAP.md](ROADMAP.md) rather than destabilizing active builds.
3. **Zero Silent Secret or PII Exposure:** Credentials, tokens, and workstation-private paths remain strictly outside version control and release packages.

---

## 3. Engineering & Design Heuristics

- Reuse proven studio SDKs (`Foundation`, `OddlotKit`, `reEngine`) and clean modular slices (`<= 250–400` code-only SLOC) before introducing net-new infrastructure.
- Keep documentation (`README.md`, `FEATURES.md`, `ROADMAP.md`, `CHANGELOG.md`, and `Dev/docs/`) synchronized in lockstep with shipped code on every dated update.

---

## Department Ownership & Delegation (Tier 3 Project Roster)

Inherits Tier 1 (`47_DEPARTMENTS_AND_OWNERSHIP.md`) and Studio Tier 2 (`Research/_ResearchBible/R08_DEPARTMENTS_AND_OWNERSHIP.md`). Strictly 1 Accountable Lead per active department; unused departments carry an explicit `N/A` reason.

| ID | Department | 1 Accountable Lead | Delegated Sub-Duties & Helpers |
| :--- | :--- | :--- | :--- |
| `DEP-01` | Executive Vision & Governance (EXEC) | Stream | Portfolio ops rollup & compliance prep (Miles) |
| `DEP-02` | Project Management & Scheduling (PM) | Stream | Milestone pacing & state parity (Miles) |
| `DEP-03` | Research, R&D & Prior Art (RND) | Miles | Genre/product direction & greenlight calls (Stream) |
| `DEP-04` | Product & Game Design (DESIGN) | Stream | Living DESIGN*.md stewardship & systems math (Miles) |
| `DEP-05` | World, Narrative & Copy (NARRATIVE) | N/A — Clean-room technical specification | No narrative layer |
| `DEP-06` | Visual Art & Brand (ART) | N/A — Non-visual research/documentation/CLI target | Handled at studio _Marketing/_Assets tier |
| `DEP-07` | Audio & AV Signal (AUDIO) | N/A — No dedicated audio pipeline | No runtime audio subsystem |
| `DEP-08` | UI/UX & Controls (UX) | N/A — Headless schema/documentation repository | CLI and Markdown surfaces only |
| `DEP-09` | Systems & Software Architecture (ARCH) | Miles | Architectural scope & boundary review (Stream) |
| `DEP-10` | Core Engineering & Builds (ENG) | Miles | Zero-warning 250/400/600 SLOC builds; milestone sign-off (Stream) |
| `DEP-11` | Data, Schemas & Persistence (DATA) | Miles | Schema collision /grill-me decisions (Stream) |
| `DEP-12` | Performance & Optimization (PERF) | Miles | Target hardware & performance budget sign-off (Stream) |
| `DEP-13` | Quality Assurance & Testing (QA) | Miles | Stage 2 Sandbox E2E & 2-tier logs; v1.0.0 playtest sign-off (Stream) |
| `DEP-14` | Security, Clean-Room & Bible Gates (SEC_GOV) | Miles | Public visibility flips & exception sign-off (Stream) |
| `DEP-15` | Release Engineering & Packaging (REL) | Miles | Release push approval on gated/public repos (Stream) |
| `DEP-16` | Documentation & Knowledge (DOCS) | Miles | Root Quartet, Manual Shelf & manual Notion syncs (Stream) |
| `DEP-17` | Website & Storefronts (WEB_STORE) | Miles | Storefront pricing & reveal approval (Stream) |
| `DEP-18` | Marketing, Positioning & PR (MKT) | Miles | Trailers, positioning & Reveal Gate sign-off (Stream) |
| `DEP-19` | Socials, Community & Merch (SOC_COMM) | Miles | Explicit publish/blast & merch SKU approval (Stream) |
| `DEP-20` | Pre-Launch Analysis & Readiness (PRE_LAUNCH) | N/A — Non-commercial research/documentation hub | Evaluated upon Stage 3 graduation |
| `DEP-21` | Post-Launch Analysis & Live Support (POST_LAUNCH) | N/A — Non-commercial research/documentation hub | Issue intake via repository reports |
| `DEP-22` | Legal, Finance & Business Ops (BIZ_LEGAL) | Miles | Bank/payout execution, filings & legal signatures (Stream) |
