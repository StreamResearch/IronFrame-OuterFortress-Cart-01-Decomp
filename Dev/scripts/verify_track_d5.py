# @module: IronFrame.Dev.scripts.verify_track_d5
# @purpose: Unified Tier R Stage D0-D5 / S0-S5 integrity, schemas, SLOC, and hygiene verifier
# @depends-on: argparse, hashlib, json, pathlib, re, subprocess, sys, asm6502_d5, coalesce_d4_modules, craftsmanship_d4_helpers, d4b_validation_helpers, nes_cli_common
# @exports: main

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from asm6502_d5 import OPCODES, assemble_text  # noqa: E402
from coalesce_d4_modules import scan_raw_symbols  # noqa: E402
from craftsmanship_d4_helpers import count_d4_craftsmanship_tells, is_clangd_clean, validate_d4_rewrites_dir  # noqa: E402
from d4b_validation_helpers import has_legacy_v1, validate_d4b_lockstep_report, validate_s5_gold_report, validate_spec_spokes_and_coverage  # noqa: E402
from nes_cli_common import (  # noqa: E402
    GAME_ID, crc32_hex, iter_integrity_entries, load_rd_tier_verifier, missing_media_payload,
    resolve_optional_rd_tools, resolve_paths, run_native_executable, sha256_file, utc_now_iso, write_json_log,
)

_EXPECTED_ROM_BYTES = 131088
_EXPECTED_ROM_CRC32 = "25ba3d04"
_EXPECTED_ROM_SHA1 = "9f7448fddaedc1801e2970e50722ac3cfacd19b8"
_EXPECTED_ROM_SHA256 = "79095355436222161cb3841ff9b5c7a572e77af11461935e433bd6e8dfd0f164"
_RAW_COL_RE = re.compile(r"^\$[0-9A-Fa-f]{4}:\s+[0-9A-Fa-f]{2}\b", re.M)
_FRAG_RE = re.compile(r"_\d{2}\.c$")
_BANKS_8 = [f"BANK_{b:02d}.prg" for b in range(7)] + ["PRG_FIXED_07.prg"]
_BANNED_NAME_RE = re.compile(r"^(FUN_|fn_[0-9a-fA-F]+|func_[0-9a-fA-F]+|sub_[0-9a-fA-F]+|unk_|todo_|helper_[0-9]+$)")
_PARAM_PH_RE = re.compile(r"^param_[0-9]+$")
_SELFTEST_ASM = (
    'ZP_VAL = $10\nABS_VAL = $1234\n    .org $8000\nstart:\n    BRK\n    CLC\n    ASL\n    ASL A\n'
    '    LDA #$42\n    LDA ZP_VAL\n    LDA ZP_VAL,X\n    LDX ZP_VAL,Y\n    STX $20,Y\n'
    '    LDA ($30,X)\n    LDA ($30),Y\n    LDA a:$0013\n    LDA ABS_VAL\n    LDA ABS_VAL,X\n'
    '    LDA ABS_VAL,Y\n    JMP (ABS_VAL)\n    BVC start\n    SED\n    .byte "OK", $00\n'
    '    .word start, end_lbl\nend_lbl:\n'
)
_SELFTEST_HEX = "00180A0AA942A510B510B6109620A130B130AD1300AD3412BD3412B934126C341250DDF84F4B0000802B80"


def _rec(checks: list[dict[str, Any]], name: str, ok: bool, detail: str) -> None:
    checks.append({"name": name, "isPassed": bool(ok), "detail": detail})


def _load_json(path: Path) -> dict[str, Any] | list[Any]:
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def _check_manifest(paths: Any, checks: list[dict[str, Any]]) -> dict[str, Any]:
    m = _load_json(paths.manifest_path)
    if not isinstance(m, dict):
        _rec(checks, "manifest_honest_state", False, "Missing or invalid Dev/research.manifest.json")
        return {}
    gates, tier_cur, study_cur = m.get("gates") or {}, m.get("currentDecompTier"), m.get("currentStudyTier")
    d_req = ("D0", "D1", "D2", "D3", "D4", "D5") if tier_cur == "D5" else (("D0", "D1", "D2", "D3", "D4") if tier_cur == "D4" else (("D0", "D1", "D2", "D3") if tier_cur == "D3" else ("D0", "D1", "D2")))
    d_ok = all((gates.get(t) or {}).get("passed") is True for t in d_req)
    base_pres = ["D1_Raw", "D2_Structured", "D3_Mapped"]
    exp_pres = [*base_pres, "D4_CleanSource", "D5_ByteExact"] if tier_cur == "D5" else ([*base_pres, "D4_CleanSource"] if tier_cur == "D4" else base_pres)
    pres_ok = (m.get("preservedTiers") == exp_pres) if tier_cur in ("D3", "D4", "D5") else True
    par_ok = (m.get("d4ParityTier") == "D4b") if tier_cur == "D5" else ((m.get("d4ParityTier") in ("D4a", "D4b")) if tier_cur == "D4" else True)
    s_req = ("S0", "S1", "S2", "S3", "S4", "S5") if study_cur == "S5" else ("S0", "S1", "S2", "S3", "S4")
    s_ok = all((gates.get(t) or {}).get("passed") is True for t in s_req)
    met = m.get("metrics") or {}
    ws_ok = (paths.dev_dir / str(m.get("workspaceFile") or "")).is_file()
    ok = (
        m.get("schemaVersion") == 2 and m.get("gameId") == GAME_ID
        and tier_cur in ("D2", "D3", "D4", "D5") and m.get("goalDecompTier") == "D5"
        and study_cur in ("S4", "S5") and m.get("goalStudyTier") == "S5"
        and met.get("failedFunctions") == 0 and met.get("functionsTotal") == 499 and met.get("functionsNamed") == 499
        and isinstance(met.get("globalsTotal"), int) and met["globalsTotal"] >= 400 and met.get("globalsMapped") == met["globalsTotal"] and d_ok and pres_ok and par_ok and s_ok and ws_ok
    )
    _rec(checks, "manifest_honest_state", ok, f"D={tier_cur}/{m.get('goalDecompTier')}, S={study_cur}/{m.get('goalStudyTier')}, fn={met.get('functionsNamed')}, g={met.get('globalsMapped')}, ws={ws_ok}")
    return m


def _check_schemas(paths: Any, checks: list[dict[str, Any]], tier_cur: str = "D3", d4_parity: str = "none", study_tier: str = "S4") -> list[tuple[str, int | None, str, str]]:
    sc = paths.schemas_dir
    integ = _load_json(sc / "standalone_integrity.json")
    entries = iter_integrity_entries(integ) if isinstance(integ, dict) else []
    req_blob = json.dumps(integ.get("requiredRomChecksums", "")).lower() if isinstance(integ, dict) else ""
    integ_ok = (
        isinstance(integ, dict) and integ.get("schemaVersion") == 2 and integ.get("gameId") == GAME_ID
        and isinstance(integ.get("entries"), list) and len(entries) == 17
        and _EXPECTED_ROM_SHA256 in req_blob and _EXPECTED_ROM_CRC32 in req_blob
    )
    _rec(checks, "standalone_integrity_v2", integ_ok, f"entries={len(entries)}/17, schema={integ.get('schemaVersion') if isinstance(integ, dict) else None}")

    cg, gi, cl = _load_json(sc / "call_graph.json"), _load_json(sc / "globals_index.json"), _load_json(sc / "clusters.json")
    gmap, sp = _load_json(sc / "globals_map.json"), _load_json(sc / "spec_coverage.json")
    cat = _load_json(sc / "functions_catalog.json")
    g_names = [str(r.get("name", "")) for r in gmap] if isinstance(gmap, list) else []
    bad_g = [n for n in g_names if not n or _BANNED_NAME_RE.match(n) or n.startswith(("DAT_", "UNK_"))]
    f_list = cat if isinstance(cat, list) else (cat.get("functions") or [] if isinstance(cat, dict) else [])
    f_names = [str(e.get("name", "")) for e in f_list if isinstance(e, dict)]
    bad_f = [n for n in f_names if _BANNED_NAME_RE.match(n)]
    bad_p = [p.get("name") for e in f_list if isinstance(e, dict) for p in (e.get("params") or []) if _PARAM_PH_RE.match(str(p.get("name", "")))]
    types_ok = (sc / "metalgear_types.h").is_file() and len(list((sc / "types").glob("*.h"))) >= 4
    s13_ok = (
        isinstance(cg, dict) and len(cg.get("functions") or {}) == 499 and not cg.get("strings")
        and isinstance(gi, dict) and len(gi.get("globals") or {}) >= 400 and isinstance(cl, dict) and bool(cl.get("function_to_domain"))
        and len(gmap) == len(gi.get("globals") or {}) and len(set(g_names)) == len(gmap) and not bad_g and types_ok
        and isinstance(sp, dict) and sp.get("schemaVersion") == 2 and sp.get("unresolvedFieldCount") == 0 and sp.get("mappedGlobalCount") == len(gmap)
        and len(f_list) == 499 and len(set(f_names)) == 499 and not bad_f and not bad_p
    )
    _rec(checks, "stage1_to_3_schemas", s13_ok, f"funcs={len(set(f_names))}/499, globals={len(set(g_names))}/{len(gmap)}, specUnres={sp.get('unresolvedFieldCount') if isinstance(sp, dict) else None}")

    d3m, d3o = _load_json(sc / "d3_module_map.json"), _load_json(sc / "d3_symbol_overrides.json")
    mods = d3m.get("modules") or [] if isinstance(d3m, dict) else []
    m_fns = [fn for mod in mods if isinstance(mod, dict) for fn in (mod.get("functions") or [])]
    d3_ok = (
        isinstance(d3m, dict) and d3m.get("schemaVersion") == 2 and d3m.get("gameId") == GAME_ID
        and d3m.get("moduleCount") == 26 and d3m.get("functionCount") == 499
        and len(mods) == 26 and len(m_fns) == 499 and len(set(m_fns)) == 499
        and isinstance(d3o, dict) and d3o.get("schemaVersion") == 2 and d3o.get("gameId") == GAME_ID
        and all(bool(d3o.get(k)) for k in ("syntheticGlobals", "functionCallOverrides", "trampolineDeclarations", "subEntryDeclarations"))
    )
    _rec(checks, "d3_mapping_schemas_v2", d3_ok, f"mods={len(mods)}/26, fns={len(set(m_fns))}/499, d3o={d3o.get('schemaVersion') if isinstance(d3o, dict) else None}")

    d4, s4, d5 = _load_json(sc / "d4_build_report.json"), _load_json(sc / "s4_verify_report.json"), _load_json(sc / "d5_byte_match.json")
    is_d4, is_d5 = tier_cur in ("D4", "D5"), tier_cur == "D5"
    v2_clean = isinstance(s4, dict) and s4.get("schemaVersion") == 2 and s4.get("gameId") == GAME_ID and not has_legacy_v1(s4)
    d4_rep_ok = (
        isinstance(d4, dict) and d4.get("schemaVersion") == 2 and d4.get("gameId") == GAME_ID and not has_legacy_v1(d4)
        and d4.get("isZeroWarningsVerified") is True and d4.get("isZeroDecompilerTellsVerified") is True and d4.get("craftsmanshipTellCount") == 0
        and d4.get("isPassed") is True and d4.get("compilerErrorCount") == 0 and d4.get("compilerWarningCount") == 0
        and int(d4.get("assertionsPassedCount", 0)) >= 10 and int(d4.get("compiledFileCount", 0)) >= 26
        and d4.get("compiledFileCount") == d4.get("totalReadableFiles")
    )
    d5_rep_ok = (
        isinstance(d5, dict) and d5.get("schemaVersion") == 2 and d5.get("gameId") == GAME_ID and not has_legacy_v1(d5)
        and isinstance(d5.get("buildProvenance"), dict) and bool((d5.get("buildProvenance") or {}).get("assembler"))
        and d5.get("isPassed") is True and d5.get("matchedBinaryCount") == 8 and d5.get("mismatchedBytes") == 0
        and str(d5.get("crc32Hex", "")).lower() == _EXPECTED_ROM_CRC32
    )
    s4_ok = v2_clean and s4.get("isPassed") is True and s4.get("compilerErrorCount") == 0 and s4.get("compilerWarningCount") == 0 and int(s4.get("assertionsPassedCount", 0)) >= 10
    rep_ok = s4_ok and (not is_d4 or d4_rep_ok) and (not is_d5 or d5_rep_ok)
    _rec(checks, "d4_s4_d5_reports_v2", rep_ok, f"tier={tier_cur}, s4Ok={s4_ok}, d4Ok={d4_rep_ok}, d5Ok={d5_rep_ok}")
    rew_ok, rew_det = validate_d4_rewrites_dir(sc / "d4_rewrites")
    _rec(checks, "d4_craftsmanship_rewrites", rew_ok, str(rew_det))
    is_d4b = d4_parity == "D4b"
    lock_ok, lock_det = validate_d4b_lockstep_report(sc, require_exists=is_d4b)
    _rec(checks, "d4b_lockstep_report_v2", lock_ok, lock_det)
    sp_ok, sp_det = validate_spec_spokes_and_coverage(paths.dev_dir, require_all_spokes=is_d4b)
    _rec(checks, "spec_spokes_and_coverage", sp_ok, sp_det)
    s5_ok, s5_det = validate_s5_gold_report(sc, require_exists=(study_tier == "S5"))
    _rec(checks, "s5_gold_report_v2", s5_ok, s5_det)
    return entries


def _check_sloc_and_git(paths: Any, checks: list[dict[str, Any]]) -> None:
    over: list[str] = []
    for fp in sorted(paths.scripts_dir.rglob("*.py")):
        if "tests" in fp.parts or "__pycache__" in fp.parts:
            continue
        lines = fp.read_text(encoding="utf-8", errors="replace").splitlines()
        sloc = sum(1 for ln in lines if ln.strip() and not ln.lstrip().startswith("#"))
        cap = 265 if fp.name == "asm6502_d5.py" else 250
        if sloc > cap or (fp.name == "asm6502_d5.py" and len(lines) > 300):
            over.append(f"{fp.name}:{sloc}>{cap}")
    for fp in sorted((paths.scripts_dir / "d4_harness").glob("*")):
        if fp.is_file() and fp.suffix.lower() in (".c", ".h"):
            cnt = len(fp.read_text(encoding="utf-8", errors="replace").splitlines())
            if cnt > 250:
                over.append(f"{fp.name}:{cnt}>250")
    _rec(checks, "sloc_and_harness_limits", not over, f"overCap={over}")

    banned_dirs, banned_exts, leaks = ("Corpus/", "standalone/", "work/", "readable/"), (".nes", ".fds", ".prg", ".s", ".7z", ".zip", ".exe", ".dll", ".o", ".a"), []
    for cmd in (["git", "-C", str(paths.project_root), "status", "--short"], ["git", "-C", str(paths.project_root), "ls-files"]):
        gp = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=15)
        for raw in gp.stdout.splitlines():
            p = (raw[3:].strip() if cmd[-1] == "--short" else raw.strip()).strip('"').replace("\\", "/")
            if any(seg in p for seg in banned_dirs) or p.lower().endswith(banned_exts):
                leaks.append(p)
    _rec(checks, "git_cleanroom_hygiene", not leaks, f"leaks={sorted(set(leaks))[:5]}")


def _check_corpus_artifacts(paths: Any, entries: list[tuple[str, int | None, str, str]], tools_dir: Path | None, checks: list[dict[str, Any]], man: dict[str, Any] | None = None) -> None:
    bad_ent = [
        rel for rel, sz, sha, crc in entries
        if not (fp := paths.standalone_dir / rel).is_file() or (sz is not None and fp.stat().st_size != sz)
        or (sha and sha256_file(fp) != sha) or (crc and crc32_hex(fp.read_bytes()) != crc)
    ]
    _rec(checks, "corpus_standalone_files", len(entries) == 17 and not bad_ent, f"entries={len(entries)}, bad={bad_ent[:3]}")
    c_files = sorted(paths.readable_dir.rglob("*.c"))
    frags, raw_c = [p.name for p in c_files if _FRAG_RE.search(p.name)], scan_raw_symbols(paths.readable_dir)
    failed_m = sum(1 for p in c_files if "DECOMPILE FAILED" in p.read_text(encoding="utf-8", errors="replace"))
    compat = paths.readable_dir / "include" / "ghidra_compat.h"
    rec_inc = compat.is_file() and bool(re.search(r'^\s*#include\s+"[^"]*_types\.h"', compat.read_text(encoding="utf-8"), re.M))
    tells, _ = count_d4_craftsmanship_tells(paths.readable_dir)
    cl_ok = is_clangd_clean(paths.readable_dir)
    tier_cur = man.get("currentDecompTier") if isinstance(man, dict) else str(man or "D3")
    is_d4, is_d5 = tier_cur in ("D4", "D5"), tier_cur == "D5"
    _rec(checks, "corpus_readable_c_tree", len(c_files) == 26 and not frags and not raw_c and failed_m == 0 and cl_ok and compat.is_file() and not rec_inc and (not is_d4 or tells == 0), f"cFiles={len(c_files)}/26, tells={tells} (d4Enforced={is_d4}), clangdClean={cl_ok}, raw={len(raw_c)}")
    tiers_dir, d3_dir, d4_dir, d5_dir = paths.corpus_root / "tiers", paths.corpus_root / "tiers" / "D3_Mapped", paths.corpus_root / "tiers" / "D4_CleanSource", paths.corpus_root / "tiers" / "D5_ByteExact"
    d1_ok = all((tiers_dir / "D1_Raw" / b / "functions.json").is_file() for b in _BANKS_8)
    d2_cnt = sum(1 for _ in (tiers_dir / "D2_Structured").rglob("*.c")) if (tiers_dir / "D2_Structured").is_dir() else 0
    d3_c = list(d3_dir.rglob("*.c")) if d3_dir.is_dir() else []
    d3_raw = scan_raw_symbols(d3_dir) if d3_dir.is_dir() else ["missing"]
    d4_ok = True if not is_d4 else ((d4_dir / "src/core").is_dir() and count_d4_craftsmanship_tells(d4_dir)[0] == 0)
    d5_tier_ok = True if not is_d5 else (all((p := d5_dir / b.replace(".prg", ".asm")).is_file() and not _RAW_COL_RE.search(p.read_text(encoding="utf-8")) for b in _BANKS_8) and (d5_dir / "d5_byte_match.json").is_file())
    _rec(checks, "corpus_tiers_d1_to_d5", d1_ok and d2_cnt == 68 and len(d3_c) == 26 and not d3_raw and d4_ok and d5_tier_ok, f"d1={d1_ok}, d2={d2_cnt}/68, d3={len(d3_c)}/26, d4={d4_ok}, d5={d5_tier_ok}")

    arch = paths.work_dir / "build" / "le16" / "libmetal_gear_d4.a"
    runner = paths.work_dir / "build" / "host" / ("d4_parity_runner.exe" if sys.platform == "win32" else "d4_parity_runner")
    if runner.is_file() and arch.is_file() and arch.stat().st_size > 0:
        proc = run_native_executable(runner, [str(paths.standalone_dir / "extracted")], timeout=20)
        live = json.loads(proc.stdout) if proc.returncode == 0 and proc.stdout.strip() else {}
        _rec(checks, "d4_live_parity_runner", proc.returncode == 0 and live.get("isPassed") is True and int(live.get("assertionsPassedCount", 0)) >= 10, f"rc={proc.returncode}, passed={live.get('assertionsPassedCount')}/{live.get('assertionsTotalCount')}")
    else:
        _rec(checks, "d4_live_parity_runner", not is_d4, f"Missing {runner.name} (pre-D4 baseline)" if not is_d4 else f"Missing {runner} or {arch}")

    asm_dir = paths.work_dir / "asm_d5"
    asm_names = [f"BANK_{b:02d}.asm" for b in range(7)] + ["PRG_FIXED_07.asm"]
    raw_leaks = [n for n in asm_names if not (asm_dir / n).is_file() or _RAW_COL_RE.search((asm_dir / n).read_text(encoding="utf-8"))]
    rom_dir = paths.work_dir / "build" / "d5"
    rom_p = rom_dir / "IronFrame_D5.nes"
    rom_b = rom_p.read_bytes() if rom_p.is_file() else b""
    rom_ok = len(rom_b) == _EXPECTED_ROM_BYTES and crc32_hex(rom_b) == _EXPECTED_ROM_CRC32 and hashlib.sha1(rom_b).hexdigest().lower() == _EXPECTED_ROM_SHA1
    exp_sha = {rel: sha for rel, _sz, sha, _crc in entries}
    prg_ok = all((p := paths.work_dir / "build" / "d5" / rel).is_file() and sha256_file(p) == exp_sha.get(rel, "") for rel in [f"extracted/BANK_{b:02d}.prg" for b in range(7)] + ["extracted/PRG_FIXED_07.prg"])
    _rec(checks, "d5_asm_and_rom_match", (not is_d5) or (not raw_leaks and rom_ok and prg_ok), f"d5Enforced={is_d5}, asmIssues={raw_leaks}, romOk={rom_ok}, prgOk={prg_ok}")

    rd_tools = resolve_optional_rd_tools(tools_dir, paths.project_root)
    if rd_tools is not None and (paths.project_root / "Corpus").is_dir():
        verify_track = load_rd_tier_verifier(rd_tools)
        d4_parity = str(man.get("d4ParityTier") or "none") if isinstance(man, dict) else "none"
        study_cur = str(man.get("currentStudyTier") or "S4") if isinstance(man, dict) else "S4"
        d_tgt = "D5" if tier_cur == "D5" else ("D4b" if d4_parity == "D4b" else ("D4a" if tier_cur == "D4" else str(tier_cur or "D3")))
        errs = list(verify_track(paths.project_root, target_tier=d_tgt, run_clangd_check=False).get("errors") or [])
        errs.extend(verify_track(paths.project_root, target_tier=study_cur, run_clangd_check=False).get("errors") or [])
        _rec(checks, "rd_optional_tier_verifier", not errs, f"errors={errs}")
    else:
        _rec(checks, "rd_optional_tier_verifier", True, "optional R&D tools or repo Corpus absent; skipped")


def main() -> int:
    ap = argparse.ArgumentParser(description="Verify Tier R IronFrame Cart 01 schemas, SLOC, hygiene, and D4/D5 artifacts.")
    ap.add_argument("--data-dir", type=Path, default=None)
    ap.add_argument("--log-dir", type=Path, default=None)
    ap.add_argument("--tools-dir", type=Path, default=None)
    ap.add_argument("--offline-synthetic", action="store_true")
    args = ap.parse_args()

    paths = resolve_paths(data_dir=args.data_dir)
    if not args.offline_synthetic and (not (paths.standalone_dir / "extracted").is_dir() or not paths.readable_dir.is_dir()):
        payload = missing_media_payload(paths.corpus_root, ["standalone/extracted", "readable"], "Corpus media missing; pass --data-dir or --offline-synthetic.")
        write_json_log(args.log_dir, "verify_track_d5", payload)
        print(json.dumps(payload, indent=2))
        return 2

    checks: list[dict[str, Any]] = []
    raw_st, orig_st, syms_st = assemble_text(_SELFTEST_ASM)
    st_ok = len(OPCODES) == 56 and sum(len(m) for m in OPCODES.values()) == 151 and orig_st == 0x8000 and raw_st.hex().upper() == _SELFTEST_HEX and syms_st.get("end_lbl") == 0x802B
    _rec(checks, "d5_asm6502_selftest", st_ok, f"mnem={len(OPCODES)}/56, bytes={len(raw_st)}, end=${syms_st.get('end_lbl', 0):04X}")
    man = _check_manifest(paths, checks)
    entries = _check_schemas(paths, checks, str(man.get("currentDecompTier") or "D3"), str(man.get("d4ParityTier") or "none"), str(man.get("currentStudyTier") or "S4"))
    _check_sloc_and_git(paths, checks)
    if not args.offline_synthetic:
        _check_corpus_artifacts(paths, entries, args.tools_dir, checks, man)

    passed_n = sum(1 for c in checks if c["isPassed"])
    summary = {
        "schemaVersion": 2, "gameId": GAME_ID, "mode": "offline-synthetic" if args.offline_synthetic else "full",
        "isPassed": passed_n == len(checks), "checksPassedCount": passed_n, "checksTotalCount": len(checks),
        "checks": checks, "generatedAtUtc": utc_now_iso(),
    }
    write_json_log(args.log_dir, "verify_track_d5", summary)
    print(json.dumps(summary, indent=2))
    return 0 if summary["isPassed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
