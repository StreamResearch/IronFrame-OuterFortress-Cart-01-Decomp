# Context: IronFrame-OuterFortress-Cart-01-Decomp

- **Human-Authored Trial (2026-12-19–26):** Finalized code/art/models/public text are Stream-authored; Miles makes concepts/drafts & runs requested automation ([Std 20](file:///D:/Projects/Personal/_DevBible/20_AGENT_GOVERNANCE.md)).
- **Tier R (`nes`):** `D5/S5/R0` (`D4b` Compiled-C Lockstep: `5` scenes `650f`, `499/499` funcs, `103,408` calls, `0` diff; `4` decoders, `4` spec spokes; `26` C modules, rolling-dated, `reCart 0.1.x`). Zero `Builds`/`Releases`; `Corpus` & `Dev/data/` gitignored (`-xr!Corpus\*`, `standalone/` RO).
- **Control:** [research.manifest.json](research.manifest.json) | [decomp_recipe.json](schemas/decomp_recipe.json) | [IronFrame-OuterFortress-Cart-01-Decomp.code-workspace](IronFrame-OuterFortress-Cart-01-Decomp.code-workspace) | Downstream: `IronFrame-OuterFortress-Cart-01-Recomp` (`read-only`)

## 1. Quartet, Security & State
- [README.md](../README.md) | [FEATURES.md](docs/FEATURES.md) | [ROADMAP.md](docs/ROADMAP.md) | [CHANGELOG.md](../CHANGELOG.md) | [SECURITY.md](../.github/SECURITY.md) | [CONTRIBUTING.md](../.github/CONTRIBUTING.md) | [active.state](../active.state)

## 2. Manuals (`Dev/docs/`)
- **Charter & Design:** [CHARTER.md](docs/CHARTER.md) | [DESIGN.md](docs/DESIGN.md)
- [ARCHITECTURE.md](docs/ARCHITECTURE.md) | [SPECIFICATIONS.md](docs/SPECIFICATIONS.md) | [FINDINGS.md](docs/FINDINGS.md) | [OPERATIONS.md](docs/OPERATIONS.md)
- **Spokes, Plans & Reports:** [specifications/](docs/specifications/) | [stages/](docs/stages/) | Local-only gitignored: `Dev/docs/plans/`, `Dev/docs/reports/`

## 3. Governance & Notion
- **Notion:** `<NOTION_PROJECT_PAGE_ID>` (`<NOTION_TASK_LIST_COLLECTION>` — local IDs in gitignored `Dev/data/notion_hub.local.json`)
- **Commit `/post` Hook:** Once public, every release posts `/post` via `active.state` -> `discordPost` (`DISCORD_WEBHOOK_FOUNDATION`).
- **Collection Hub:** [`Research/Decomps/AGENTS.md`](../../AGENTS.md) *(shared family parity & clean-room rules)*
