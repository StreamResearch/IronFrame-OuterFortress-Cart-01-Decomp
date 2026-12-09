# @module: IronFrame.Dev.scripts.build_and_verify_d4
# @purpose: Stage D4 Zig freestanding archive builder and full 26/26 compiled-C host verifier
# @depends-on: argparse, json, os, pathlib, re, subprocess, sys, tempfile, craftsmanship_d4_helpers, nes_cli_common
# @exports: PASS1_FLAGS, generate_globals_defs, generate_host_stubs, run_pass1_archive, run_pass2_host, main

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from craftsmanship_d4_helpers import STRICT_D4_FLAGS, count_d4_craftsmanship_tells  # noqa: E402
from nes_cli_common import (  # noqa: E402
    GAME_ID, detect_host_zig_target, missing_media_payload, resolve_paths,
    resolve_zig_executable, run_native_executable, utc_now_iso, write_json_log,
)

FUNC_DECL_RE = re.compile(r"^\s*([A-Za-z_][\w\s\*]*?)\s+([A-Za-z_]\w*)\s*\(([^;]*)\)\s*;")
EXTERN_DECL_RE = re.compile(r"^\s*extern\s+(.+?);\s*(?:/\*.*?\*/\s*)?$")
UNBOUNDED_ARR_RE = re.compile(r"\[\s*\]\s*$")
PASS1_FLAGS = STRICT_D4_FLAGS

_SYNTH_TYPES_H = "#pragma once\n#include <stdint.h>\n#include <stdbool.h>\ntypedef uint8_t u8;\ntypedef int8_t s8;\ntypedef uint16_t u16;\ntypedef int16_t s16;\n"
_SYNTH_MACROS = (
    ("g_game_mode", "0x10"), ("g_game_submode", "0x11"), ("g_frame_counter", "0x12"), ("g_title_exit_flag", "0x1b"),
    ("g_pending_room_id", "0x1f"), ("g_screen_transition_flag", "0x20"), ("g_pause_flag", "0x25"), ("g_current_prg_bank", "0x27"),
    ("g_state_timer_lo", "0x2a"), ("g_state_timer_hi", "0x2b"), ("g_room_id", "0x30"), ("g_player_x", "0x35"),
    ("g_player_y", "0x36"), ("g_countdown_timer_state", "0x67"), ("g_player_max_health", "0x6d"), ("g_countdown_timer_active", "0x71"),
    ("g_zp_ptr0_lo", "0x80"), ("g_zp_ptr1_lo", "0x88"), ("g_zp_ptr1_hi", "0x89"), ("g_audio_pause_latch", "0xea"),
    ("g_audio_pause_saved_mode", "0xeb"), ("g_snd_pause_saved_ctrl", "0x384"), ("g_snd_dmc_dac_ramp", "0x388"),
    ("g_snd_saved_track_id", "0x38a"), ("g_snd_ch_env_backup", "0x390"), ("g_snd_ch_duty_backup", "0x396"),
    ("g_snd_ch_freq_lo_backup", "0x39c"), ("g_snd_ch_freq_hi_backup", "0x3a2"), ("g_snd_pause_ch_flags_backup", "0x3ae"),
    ("g_snd_ch_seq_lo_backup", "0x3cc"), ("g_snd_ch_seq_hi_backup", "0x3d8"), ("g_snd_pause_state", "0x3ff"), ("g_hud_vram_queue_hi", "0x741"),
)
_SYNTH_GLOBALS = "".join([
    "extern u8 g_nes_wram[2048];\n"
    "u8 mg_rom_read_banked8(u16 cpu_addr); u16 mg_rom_read_banked16(u16 cpu_addr);\n"
    "u8 mg_rom_read_fixed8(u16 cpu_addr); u16 mg_rom_read_fixed16(u16 cpu_addr);\n"
    "u8 mg_rom_read_bank_u8(u8 bank, u16 cpu_addr); void mg_unrom_select_bank(u8 bank); u8 mg_unrom_active_bank(void);\n"
    "u8 mg_ppu_read_status(void); u8 mg_ppu_read_data(void); void mg_ppu_write_ctrl(u8 val);\n"
    "void mg_ppu_write_mask(u8 val); void mg_ppu_write_oam_addr(u8 val); void mg_ppu_write_oam_data(u8 val);\n"
    "void mg_ppu_write_scroll(u8 val); void mg_ppu_write_addr(u8 val); void mg_ppu_write_data(u8 val);\n"
    "void mg_ppu_oam_dma(u8 page); void mg_apu_write(u16 addr, u8 val); u8 mg_apu_read_status(void);\n"
    "void mg_fds_write_ctrl(u8 val); void mg_joy_write_strobe(u8 val); u8 mg_joy_read1(void);\n"
    "u8 mg_joy_read2(void); void mg_cpu_idle_loop(void);\n",
    "#define g_player_sprite_x_slots (&g_nes_wram[0x0320u])\n",
    "#define g_snd_pause_backup (&g_nes_wram[0x03f8u])\n",
    "#define g_vram_transfer_queue (&g_nes_wram[0x0740u])\n",
    *(f"#define {n} (g_nes_wram[{a}u])\n" for n, a in _SYNTH_MACROS),
])
_SYNTH_FUNCS = "\n".join((
    "void vec_reset(void);", "void vec_nmi_handler(void);", "void unrom_select_bank_0(void);",
    "void unrom_select_bank_6(void);", "void unrom_restore_active_bank(void);", "void binary_to_bcd_zp80(void);",
    "void mg_b034_hud_init_vram_queue_header(void);", "void mg_b034_update_bridge_platforms_and_fall_check(void);",
    "void mg_b034_set_timer_state_67(u8 v);", "void mg_b034_tick_countdown_timer_and_hud(void);",
    "u8 mg_fxa_tick_state_timer(void);", "void mg_fxa_enter_game_mode(u8 m);",
    "void mg_fxa_advance_game_mode(void);", "void mg_b56_audio_sync_pause_mute(void);", "void mg_b56_audio_ramp_dmc_dac(void);",
)) + "\n"


def _zig_env(work_dir: Path) -> dict[str, str]:
    cache_dir = work_dir / "zig-cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    return {**os.environ, "ZIG_LOCAL_CACHE_DIR": str(cache_dir), "ZIG_GLOBAL_CACHE_DIR": str(cache_dir)}


def _run_zig(zig: Path, env: dict[str, str], args: list[str]) -> tuple[int, int, int, str]:
    res = subprocess.run([str(zig), *args], capture_output=True, text=True, env=env)
    errs = sum(1 for ln in res.stderr.splitlines() if ": error:" in ln or ln.startswith("error:"))
    wrns = sum(1 for ln in res.stderr.splitlines() if ": warning:" in ln or ln.startswith("warning:"))
    return res.returncode, errs + (1 if res.returncode != 0 and errs == 0 else 0), wrns, res.stderr


def _probe_target(zig: Path, env: dict[str, str], work_dir: Path) -> str:
    probe_c = work_dir / "build" / "le16" / "_target_probe.c"
    probe_o = work_dir / "build" / "le16" / "_target_probe.o"
    probe_c.parent.mkdir(parents=True, exist_ok=True)
    probe_c.write_text("int mg_d4_probe(int x) { return x + 1; }\n", encoding="utf-8")
    try:
        for target in ("msp430-freestanding-none", "x86-freestanding-none"):
            if _run_zig(zig, env, ["cc", "-target", target, *PASS1_FLAGS, "-c", str(probe_c), "-o", str(probe_o)])[0] == 0:
                return target
    finally:
        probe_c.unlink(missing_ok=True)
        probe_o.unlink(missing_ok=True)
    return "x86-freestanding-none"


def generate_globals_defs(globals_h: Path, dst_c: Path) -> int:
    """Emit zero-initialized definitions for every extern data declaration in metalgear_globals.h."""
    lines = ['#include "metalgear_globals.h"\n']
    for raw in globals_h.read_text(encoding="utf-8").splitlines():
        if m := EXTERN_DECL_RE.match(raw):
            decl = m.group(1).strip()
            if "(" not in decl:
                lines.append(f"{UNBOUNDED_ARR_RE.sub('[256]', decl)} = {{0}};")
    dst_c.parent.mkdir(parents=True, exist_ok=True)
    dst_c.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return len(lines) - 1


def generate_host_stubs(functions_h: Path, compat_h: Path, defined_syms: set[str], dst_c: Path) -> int:
    """Emit synthetic fallback definitions for offline unit tests (unused in full 26-TU live links)."""
    lines = ['#include "metalgear_functions.h"\n']
    if compat_h.is_file() and "halt_baddata" in compat_h.read_text(encoding="utf-8", errors="replace"):
        lines.append("void halt_baddata(void) {}\n")
    count = 0
    for raw in functions_h.read_text(encoding="utf-8").splitlines():
        m = FUNC_DECL_RE.match(raw)
        if not m or m.group(2).strip() in defined_syms:
            continue
        ret_t, name, params = m.group(1).strip(), m.group(2).strip(), m.group(3).strip()
        defined_syms.add(name)
        args = [re.sub(r"\[.*\]", "", p.strip().split()[-1].lstrip("*")) or f"a{i}" for i, p in enumerate(params.split(","))] if params and params != "void" else []
        silencers = " ".join(f"(void){a};" for a in args)
        ret_stmt = "" if ret_t == "void" else f" return ({ret_t})0;"
        lines.append(f"{ret_t} {name}({params}) {{ {silencers}{ret_stmt} }}")
        count += 1
    dst_c.parent.mkdir(parents=True, exist_ok=True)
    dst_c.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return count


def run_pass1_archive(zig: Path, env: dict[str, str], c_files: list[Path], readable_dir: Path, work_dir: Path) -> tuple[str, int, int, int, list[str]]:
    """Compile all 26 readable/*.c translation units and archive libmetal_gear_d4.a."""
    target = _probe_target(zig, env, work_dir)
    obj_dir = work_dir / "build" / "le16" / "obj"
    obj_dir.mkdir(parents=True, exist_ok=True)
    flags = ["-target", target, *PASS1_FLAGS, "-I", str(readable_dir / "include")]
    objs, compiled_c, errors, warnings, diags = [], 0, 0, 0, []
    for tu in c_files:
        tag = tu.relative_to(readable_dir).as_posix().replace("/", "__")
        obj = obj_dir / f"{tag}.o"
        rc, e, w, err = _run_zig(zig, env, ["cc", *flags, "-c", str(tu), "-o", str(obj)])
        errors, warnings = errors + e, warnings + w
        if err.strip() and len(diags) < 25:
            diags.extend(err.strip().splitlines()[:6])
        if rc == 0:
            objs.append(obj)
            compiled_c += 1
    arch = work_dir / "build" / "le16" / "libmetal_gear_d4.a"
    arch.unlink(missing_ok=True)
    if objs and errors == 0:
        rc_a, _, _, err_a = _run_zig(zig, env, ["ar", "rcs", str(arch), *(str(o) for o in objs)])
        if rc_a != 0:
            errors += 1
            diags.append(err_a.strip())
    return target, compiled_c, errors, warnings, diags


def run_pass2_host(zig: Path, env: dict[str, str], host_target: str, c_files: list[Path], readable_dir: Path, extracted_dir: Path, work_dir: Path) -> tuple[bool, int, int, list[dict[str, Any]], int, int, list[str]]:
    """Link all 26 readable/*.c TUs directly against d4_harness/*.c with zero stubs."""
    host_dir = work_dir / "build" / "host"
    host_dir.mkdir(parents=True, exist_ok=True)
    inc_dir, harness_dir = readable_dir / "include", SCRIPT_DIR / "d4_harness"
    harness_c = sorted(harness_dir.glob("*.c"))
    runner = host_dir / ("d4_parity_runner.exe" if "windows" in host_target else "d4_parity_runner")
    all_srcs = [*c_files, *harness_c]
    rc, errs, wrns, err = _run_zig(zig, env, [
        "cc", "-target", host_target, *STRICT_D4_FLAGS, "-I", str(inc_dir), "-I", str(harness_dir),
        *(str(p) for p in all_srcs), "-o", str(runner),
    ])
    if rc != 0:
        return False, 0, 0, [{"name": "host_link", "isPassed": False, "detail": err[:800]}], errs, wrns, err.splitlines()[:15]
    run = run_native_executable(runner, [str(extracted_dir)], env=env)
    if run.returncode != 0 and not run.stdout.strip():
        return False, 0, 0, [{"name": "host_exec", "isPassed": False, "detail": f"rc={run.returncode} {run.stderr[:400]}"}], errs + 1, wrns, []
    payload = json.loads(run.stdout)
    tests = payload.get("tests", [])
    p_cnt, t_cnt = int(payload.get("assertionsPassedCount", 0)), int(payload.get("assertionsTotalCount", len(tests)))
    return bool(payload.get("isPassed", False)) and p_cnt == t_cnt and t_cnt >= 10 and errs == 0, p_cnt, t_cnt, tests, errs, wrns, []


def _build_d4_report(
    target: str, host_target: str, zig_ver: str, compiler_flags: list[str], total_c: int, compiled_c: int, arch_path: str,
    errs: int, wrns: int, tells: int, is_passed: bool, p_cnt: int, t_cnt: int, tests: list[dict[str, Any]],
) -> dict[str, Any]:
    strict_flags = {"-Wall", "-Wextra", "-Wno-unused-parameter"}.issubset(compiler_flags) and "-Wno-everything" not in compiler_flags
    return {
        "schemaVersion": 2, "gameId": GAME_ID, "generatedAtUtc": utc_now_iso(), "tierMode": "tier_r",
        "target": target, "hostParityTarget": host_target, "compiler": f"zig cc {zig_ver}", "compilerFlags": compiler_flags,
        "totalReadableFiles": total_c, "compiledFileCount": compiled_c, "archivePath": arch_path,
        "compilerErrorCount": errs, "compilerWarningCount": wrns, "craftsmanshipTellCount": tells,
        "isZeroWarningsVerified": errs == 0 and wrns == 0 and compiled_c > 0 and strict_flags,
        "isZeroDecompilerTellsVerified": tells == 0,
        "isPassed": is_passed, "assertionsPassedCount": p_cnt, "assertionsTotalCount": t_cnt, "tests": tests,
    }


def _run_offline_synthetic(zig: Path, zig_ver: str, host_target: str, out_dir: Path | None, log_dir: Path | None) -> int:
    harness_dir = SCRIPT_DIR / "d4_harness"
    synth_flags = ["-std=gnu11", "-fsigned-char", "-Wall", "-Wextra", "-Wno-unused-parameter", "-Werror"]
    harness_c = sorted(harness_dir.glob("*.c"))
    with tempfile.TemporaryDirectory(prefix="d4_synth_") as tmp:
        work = out_dir.resolve() if out_dir else Path(tmp)
        env, inc = _zig_env(work), work / "synth_inc"
        target = _probe_target(zig, env, work)
        inc.mkdir(parents=True, exist_ok=True)
        (inc / "metalgear_types.h").write_text(_SYNTH_TYPES_H, encoding="utf-8")
        (inc / "metalgear_globals.h").write_text('#pragma once\n#include "metalgear_types.h"\n' + _SYNTH_GLOBALS, encoding="utf-8")
        (inc / "metalgear_functions.h").write_text('#pragma once\n#include "metalgear_types.h"\n' + _SYNTH_FUNCS, encoding="utf-8")
        stubs_c = work / "synth_stubs.c"
        generate_host_stubs(inc / "metalgear_functions.h", inc / "none.h", set(), stubs_c)
        errs, wrns, checks, tus = 0, 0, [], [*harness_c, stubs_c]
        for src in tus:
            rc, e, w, err = _run_zig(zig, env, ["cc", "-target", host_target, *synth_flags, "-I", str(inc), "-I", str(harness_dir), "-c", str(src), "-o", str(work / f"{src.stem}.o")])
            errs, wrns = errs + e, wrns + w
            checks.append({"name": f"compile_{src.name}", "isPassed": rc == 0 and w == 0, "detail": err.strip()[:240] or "ok"})
        exe = work / ("d4_synth_runner.exe" if "windows" in host_target else "d4_synth_runner")
        rc_l, e_l, w_l, err_l = _run_zig(zig, env, ["cc", "-target", host_target, *(str(work / f"{s.stem}.o") for s in tus), "-o", str(exe)])
        errs, wrns = errs + e_l, wrns + w_l
        checks.append({"name": "link_synthetic_harness", "isPassed": rc_l == 0 and w_l == 0, "detail": err_l.strip()[:240] or "ok"})
    p_cnt = sum(1 for c in checks if c["isPassed"])
    report = _build_d4_report(target, host_target, zig_ver, synth_flags, 0, len(harness_c), "", errs, wrns, 0, errs == 0 and wrns == 0 and p_cnt == len(checks), p_cnt, len(checks), checks)
    report["mode"] = "offline-synthetic"
    if out_dir is not None:
        out_dir.resolve().mkdir(parents=True, exist_ok=True)
        (out_dir.resolve() / "d4_build_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    write_json_log(log_dir, "build_and_verify_d4", report)
    print(json.dumps(report, indent=2))
    return 0 if report["isPassed"] else 1


def main() -> int:
    ap = argparse.ArgumentParser(description="Build & verify IronFrame Cart 01 D4/S4 artifacts.")
    ap.add_argument("--data-dir", type=Path, default=None); ap.add_argument("--out-dir", type=Path, default=None)
    ap.add_argument("--log-dir", type=Path, default=None); ap.add_argument("--zig-exe", type=str, default=None)
    ap.add_argument("--host-target", type=str, default=None); ap.add_argument("--skip-host-parity", action="store_true")
    ap.add_argument("--offline-synthetic", action="store_true"); ap.add_argument("--update-manifest", action="store_true")
    args = ap.parse_args()
    paths = resolve_paths(data_dir=args.data_dir)
    extracted_dir = paths.standalone_dir / "extracted"
    if not args.offline_synthetic:
        missing = [lbl for p, lbl in ((paths.readable_dir / "include" / "metalgear_globals.h", "readable/include/metalgear_globals.h"), (extracted_dir / "PRG_FIXED_07.prg", "standalone/extracted/PRG_FIXED_07.prg")) if not p.is_file()]
        if missing:
            payload = missing_media_payload(paths.corpus_root, missing, "Required readable C tree or extracted PRGs missing.")
            write_json_log(args.log_dir, "build_and_verify_d4", payload)
            print(json.dumps(payload, indent=2))
            return 2
    zig = resolve_zig_executable(args.zig_exe)
    zig_ver, host_target = subprocess.check_output([str(zig), "version"], text=True).strip(), detect_host_zig_target(args.host_target)
    if args.offline_synthetic:
        return _run_offline_synthetic(zig, zig_ver, host_target, args.out_dir, args.log_dir)
    work_dir, report_dir = (args.out_dir.resolve() if args.out_dir else paths.work_dir), (args.out_dir.resolve() if args.out_dir else paths.schemas_dir)
    env, c_files = _zig_env(work_dir), sorted(paths.readable_dir.rglob("*.c"))
    tell_count, _tell_detail = count_d4_craftsmanship_tells(paths.readable_dir)
    target, compiled_c, p1_errs, p1_wrns, p1_diags = run_pass1_archive(zig, env, c_files, paths.readable_dir, work_dir)
    if args.skip_host_parity or p1_errs > 0:
        parity_ok, t_pass, t_tot, tests, p2_errs, p2_wrns, p2_diags = False, 0, 0, [{"name": "skipped", "isPassed": False, "detail": "Pass 1 errors or skipped"}], 0, 0, []
    else:
        parity_ok, t_pass, t_tot, tests, p2_errs, p2_wrns, p2_diags = run_pass2_host(zig, env, host_target, c_files, paths.readable_dir, extracted_dir, work_dir)
    tot_errs, tot_wrns = p1_errs + p2_errs, p1_wrns + p2_wrns
    s4_ok = tot_errs == 0 and tot_wrns == 0 and tell_count == 0 and parity_ok and compiled_c == len(c_files) and len(c_files) > 0
    d4_report = _build_d4_report(target, host_target, zig_ver, STRICT_D4_FLAGS, len(c_files), compiled_c, "work/build/le16/libmetal_gear_d4.a", tot_errs, tot_wrns, tell_count, s4_ok, t_pass, t_tot, tests)
    s4_report = {"schemaVersion": 2, "gameId": GAME_ID, "generatedAtUtc": d4_report["generatedAtUtc"], "isPassed": s4_ok, "compilerErrorCount": tot_errs, "compilerWarningCount": tot_wrns, "assertionsPassedCount": t_pass, "assertionsTotalCount": t_tot, "checks": tests}
    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / "d4_build_report.json").write_text(json.dumps(d4_report, indent=2) + "\n", encoding="utf-8")
    (report_dir / "s4_verify_report.json").write_text(json.dumps(s4_report, indent=2) + "\n", encoding="utf-8")
    if args.update_manifest and args.out_dir is None and s4_ok and paths.manifest_path.is_file():
        m = json.loads(paths.manifest_path.read_text(encoding="utf-8"))
        m.setdefault("builds", {})["d4Report"], m["updatedAtUtc"] = "schemas/d4_build_report.json", utc_now_iso()
        paths.manifest_path.write_text(json.dumps(m, indent=2) + "\n", encoding="utf-8")
    write_json_log(args.log_dir, "build_and_verify_d4", d4_report)
    print(json.dumps(d4_report, indent=2))
    for ln in (p1_diags + p2_diags)[:20]:
        print("DIAG:", ln, file=sys.stderr)
    return 0 if s4_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
