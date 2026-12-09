# @module: IronFrame.Dev.scripts.certify_s5_gold
# @purpose: Clean-room S5 Archival Reference Gold & fresh-clone BYO-ROM round-trip certifier
# @depends-on: argparse, hashlib, json, re, sys, tempfile, pathlib, typing, asm6502_d5, build_and_verify_d5, d4b_validation_helpers, decode_all_bank_tables, decode_codec_and_audio, decode_guards_and_weapons, decode_rooms_and_metatiles, export_decomp_bundle, nes_cli_common, nes_unrom_unpack
# @exports: certify_s5_gold, main

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import tempfile
from typing import Any

_SCRIPTS_DIR = Path(__file__).resolve().parent
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from asm6502_d5 import assemble_file  # noqa: E402
import build_and_verify_d5 as bvd5  # noqa: E402
from d4b_validation_helpers import validate_d4b_lockstep_report, validate_spec_spokes_and_coverage  # noqa: E402
from decode_all_bank_tables import ALL_BANK_NAMES, make_blank_banks, slice_prg_window  # noqa: E402
from decode_codec_and_audio import decode_codec_and_audio, populate_synthetic_codec  # noqa: E402
from decode_guards_and_weapons import decode_guards_and_weapons, populate_synthetic_guards  # noqa: E402
from decode_rooms_and_metatiles import decode_rooms_and_metatiles, populate_synthetic_rooms  # noqa: E402
from export_decomp_bundle import export_decomp_bundle  # noqa: E402
from nes_cli_common import (  # noqa: E402
    GAME_ID, TrackPaths, crc32_hex, iter_integrity_entries, missing_media_payload,
    resolve_paths, sha256_bytes, sha256_file, utc_now_iso, write_json_log,
)
from nes_unrom_unpack import (  # noqa: E402
    INES2_HEADER, build_synthetic_unrom_rom, load_required_rom_spec, unpack_unrom_bytes,
)

_RAW_COL_RE = re.compile(r"^\$[0-9A-Fa-f]{4}:\s+[0-9A-Fa-f]{2}\b", re.M)
_BANK_SLOTS = tuple(f"BANK_{b:02d}.prg" for b in range(7))
_ASM_NAMES = tuple(n.replace(".prg", ".asm") for n in ALL_BANK_NAMES)


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def _rec(checks: list[dict[str, Any]], name: str, ok: bool, detail: str) -> None:
    checks.append({"name": name, "isPassed": bool(ok), "detail": detail})


def _resolve_live_rom(paths: TrackPaths, rom_arg: Path | None, exp_sz: int, exp_sha: str, exp_crc: str) -> tuple[bytes | None, str]:
    if rom_arg is not None:
        rp = Path(rom_arg).resolve()
        if not rp.is_file():
            return None, str(rp)
        raw = rp.read_bytes()
        if len(raw) != exp_sz or sha256_bytes(raw) != exp_sha or crc32_hex(raw) != exp_crc:
            raise ValueError(f"Provided ROM failed SHA-256/CRC32 lock: {rp.name}")
        return raw, rp.name
    cand_dirs = [
        paths.project_root / "data" / "rom", paths.corpus_root / "data" / "rom",
        paths.corpus_root / "rom", paths.corpus_root / "standalone",
    ]
    cands = [p for d in cand_dirs if d.is_dir() for p in sorted(d.glob("*.nes"))]
    d5_nes = paths.work_dir / "build" / "d5" / "IronFrame_D5.nes"
    if d5_nes.is_file():
        cands.append(d5_nes)
    for p in cands:
        raw = p.read_bytes()
        if len(raw) == exp_sz and sha256_bytes(raw) == exp_sha and crc32_hex(raw) == exp_crc:
            return raw, p.name
    ext_dir = paths.standalone_dir / "extracted"
    if ext_dir.is_dir() and all((ext_dir / b).is_file() for b in ALL_BANK_NAMES):
        chunks = [(ext_dir / b).read_bytes()[:bvd5.BANK_SIZE] for b in _BANK_SLOTS]
        fixed = (ext_dir / "PRG_FIXED_07.prg").read_bytes()[bvd5.BANK_SIZE:2 * bvd5.BANK_SIZE]
        raw = INES2_HEADER + b"".join(chunks) + fixed
        if len(raw) == exp_sz and sha256_bytes(raw) == exp_sha and crc32_hex(raw) == exp_crc:
            return raw, "standalone/extracted/*.prg"
    return None, "data/rom/NES-ME-USA.nes"


def _check_asm_tier_reassembly(asm_dir: Path, exp_sz: int, exp_sha: str, exp_crc: str) -> tuple[bool, int, str]:
    if not asm_dir.is_dir():
        return False, exp_sz, f"missing {asm_dir.name}"
    raw_leaks = [n for n in _ASM_NAMES if not (asm_dir / n).is_file() or _RAW_COL_RE.search((asm_dir / n).read_text(encoding="utf-8"))]
    if raw_leaks:
        return False, exp_sz, f"missing_or_raw={raw_leaks[:3]}"
    parts: list[bytes] = []
    for name in _ASM_NAMES:
        raw, origin, _ = assemble_file(asm_dir / name)
        exp_org = 0xC000 if "FIXED" in name else 0x8000
        if len(raw) != bvd5.BANK_SIZE or origin != exp_org:
            return False, exp_sz, f"{name}:size={len(raw)} org=${origin:04X}"
        parts.append(raw)
    rom_b = INES2_HEADER + b"".join(parts)
    ok = len(rom_b) == exp_sz and sha256_bytes(rom_b) == exp_sha and crc32_hex(rom_b) == exp_crc
    diff = 0 if ok else max(1, abs(len(rom_b) - exp_sz))
    return ok, diff, f"asm=8/8 bytes={len(rom_b)} crc={crc32_hex(rom_b)}"


def _check_d4_s4_reports(schemas_dir: Path) -> tuple[bool, str]:
    d4, s4 = _load_json(schemas_dir / "d4_build_report.json"), _load_json(schemas_dir / "s4_verify_report.json")
    d4_ok = (
        d4.get("schemaVersion") == 2 and d4.get("isPassed") is True
        and d4.get("isZeroWarningsVerified") is True and d4.get("isZeroDecompilerTellsVerified") is True
        and d4.get("craftsmanshipTellCount") == 0 and d4.get("compilerErrorCount") == 0 and d4.get("compilerWarningCount") == 0
        and int(d4.get("compiledFileCount", 0)) >= 26 and int(d4.get("assertionsPassedCount", 0)) >= 10
    )
    s4_ok = (
        s4.get("schemaVersion") == 2 and s4.get("isPassed") is True
        and s4.get("compilerErrorCount") == 0 and s4.get("compilerWarningCount") == 0
        and int(s4.get("assertionsPassedCount", 0)) >= 10
    )
    return d4_ok and s4_ok, f"d4={d4_ok}(mods={d4.get('compiledFileCount')},tells={d4.get('craftsmanshipTellCount')}), s4={s4_ok}"


def _run_decoders_on_ext(ext_dir: Path, dev_dir: Path) -> tuple[bool, int, str]:
    banks = {n: slice_prg_window((ext_dir / n).read_bytes(), "FIXED" in n) for n in ALL_BANK_NAMES}
    rooms, guards, codec = decode_rooms_and_metatiles(banks), decode_guards_and_weapons(banks), decode_codec_and_audio(banks)
    unres = rooms["summary"]["unresolvedFieldCount"] + guards["summary"]["unresolvedFieldCount"] + codec["summary"]["unresolvedFieldCount"]
    dec_ok = rooms["summary"]["isPassed"] and guards["summary"]["isPassed"] and codec["summary"]["isPassed"] and unres == 0
    sp_ok, sp_det = validate_spec_spokes_and_coverage(dev_dir, require_all_spokes=True)
    return dec_ok and sp_ok, unres, f"dec={dec_ok}(unres={unres}), {sp_det}"


def _verify_fresh_unpack(
    troot: Path, tmp_ext: Path, st_ext: Path, entries: list[tuple[str, int | None, str, str]],
    exp_sz: int, exp_sha: str, exp_crc: str,
) -> tuple[bool, str]:
    bad: list[str] = []
    for rel, sz, sha, crc in entries:
        fp = troot / rel
        if not fp.is_file():
            bad.append(rel)
            continue
        if rel.endswith(".prg"):
            if (sz is not None and fp.stat().st_size != sz) or (sha and sha256_file(fp) != sha) or (crc and crc32_hex(fp.read_bytes()) != crc):
                bad.append(rel)
        elif rel.endswith(".s"):
            ref = st_ext / fp.name
            if fp.stat().st_size == 0 or (ref.is_file() and fp.read_bytes().replace(b"\r\n", b"\n") != ref.read_bytes().replace(b"\r\n", b"\n")):
                bad.append(rel)
    lay = _load_json(tmp_ext / "nes_bank_layout.json")
    lay_ok = lay.get("rom_bytes") == exp_sz and lay.get("mapper") == 2 and lay.get("prg_banks") == 8 and str(lay.get("crc32", "")).lower() == exp_crc and str(lay.get("sha256", "")).lower() == exp_sha
    st_lay = _load_json(st_ext / "nes_bank_layout.json")
    if st_lay:
        lay_ok = lay_ok and all(lay.get(k) == st_lay.get(k) for k in ("mapper", "prg_banks", "chr_banks", "programs"))
    if not lay_ok:
        bad.append("extracted/nes_bank_layout.json")
    return len(entries) == 17 and not bad, f"prg=8/8, disasm=8/8, layout={lay_ok}, bad={bad[:3]}"


def _run_live(paths: TrackPaths, rom_arg: Path | None) -> tuple[dict[str, Any], int]:
    exp_sz, exp_sha, exp_crc = load_required_rom_spec(paths.schemas_dir)
    rom_bytes, src_lbl = _resolve_live_rom(paths, rom_arg, exp_sz, exp_sha, exp_crc)
    if rom_bytes is None:
        return missing_media_payload(paths.corpus_root, [src_lbl, "standalone/extracted"], "Verified BYO ROM or standalone extracted PRGs missing."), 2
    integ = _load_json(paths.schemas_dir / "standalone_integrity.json")
    entries = iter_integrity_entries(integ)
    exp_prgs = {rel: sha for rel, _sz, sha, _crc in entries if rel.endswith(".prg")}
    exp_rom = {"size": exp_sz, "crc32": exp_crc, "md5": bvd5.EXPECTED_ROM_MD5, "sha1": bvd5.EXPECTED_ROM_SHA1, "sha256": exp_sha}
    checks: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="ironframe_s5_gold_") as tmp:
        troot = Path(tmp)
        tmp_ext = troot / "extracted"
        unpack_unrom_bytes(rom_bytes, "NES-ME-USA.nes", tmp_ext, write_files=True)
        unp_ok, unp_det = _verify_fresh_unpack(troot, tmp_ext, paths.standalone_dir / "extracted", entries, exp_sz, exp_sha, exp_crc)
        _rec(checks, "byo_rom_fresh_unpack", unp_ok, f"src={src_lbl}, {unp_det}")
        d5_rep = bvd5._assemble_and_verify(tmp_ext, paths.schemas_dir, troot / "d5_work", exp_prgs, exp_rom)
        d5_ok = bool(d5_rep["isPassed"]) and d5_rep["matchedBinaryCount"] == 8 and d5_rep["mismatchedBytes"] == 0
        _rec(checks, "d5_clean_roundtrip_reassembly", d5_ok, f"bins={d5_rep['matchedBinaryCount']}/8, diff={d5_rep['mismatchedBytes']}, crc={d5_rep['crc32Hex']}")
        t_ok, _t_diff, t_det = _check_asm_tier_reassembly(paths.corpus_root / "tiers" / "D5_ByteExact", exp_sz, exp_sha, exp_crc)
        _rec(checks, "d5_byte_exact_tier_snapshot", t_ok, t_det)
        d4_ok, d4_det = _check_d4_s4_reports(paths.schemas_dir)
        _rec(checks, "d4_clean_source_and_s4_parity", d4_ok, d4_det)
        lb_ok, lb_det = validate_d4b_lockstep_report(paths.schemas_dir, require_exists=True)
        _rec(checks, "d4b_execution_lockstep_parity", lb_ok, lb_det)
        dec_ok, unres, dec_det = _run_decoders_on_ext(tmp_ext, paths.dev_dir)
        _rec(checks, "bank_decoders_and_spec_spokes", dec_ok, dec_det)
        b_rep = export_decomp_bundle(out_path=troot / "gold.decomp", repo_root=paths.project_root, verify_cleanroom=True, strict=True)
        _rec(checks, "decomp_bundle_cleanroom_strict", bool(b_rep["isPassed"]) and not b_rep["violations"], f"entries={b_rep['entryCount']}, sha={b_rep['sha256Hex'][:16]}")
    passed_n = sum(1 for c in checks if c["isPassed"])
    report = {
        "schemaVersion": 2, "gameId": GAME_ID, "generatedAtUtc": utc_now_iso(), "isPassed": passed_n == len(checks),
        "mismatchedBytes": int(d5_rep["mismatchedBytes"]), "unresolvedFieldCount": int(unres),
        "matchedBinaryCount": int(d5_rep["matchedBinaryCount"]), "fileSizeBytes": int(d5_rep["fileSizeBytes"]),
        "crc32Hex": str(d5_rep["crc32Hex"]), "sha256Hex": str(d5_rep["sha256Hex"]),
        "assertionsPassedCount": passed_n, "assertionsTotalCount": len(checks), "checks": checks,
        "notes": "Certified clean-room D5 byte-exact BYO-ROM round-trip and S5 archival reference Gold.",
    }
    return report, (0 if report["isPassed"] else 1)


def _run_synthetic(paths: TrackPaths) -> tuple[dict[str, Any], int]:
    checks: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="ironframe_s5_syn_") as tmp:
        troot = Path(tmp)
        s_rom = build_synthetic_unrom_rom(troot / "synth.nes")
        s_sz, s_crc, s_sha = len(s_rom), crc32_hex(s_rom), sha256_bytes(s_rom)
        tmp_ext = troot / "extracted"
        unp = unpack_unrom_bytes(s_rom, "synth.nes", tmp_ext, write_files=True)
        _rec(checks, "byo_rom_fresh_unpack", len(unp["written_files"]) == 17, f"written={len(unp['written_files'])}/17")
        exp_prgs = {f"extracted/{p.name}": sha256_file(p) for p in tmp_ext.glob("*.prg")}
        exp_rom = {"size": s_sz, "crc32": s_crc, "md5": hashlib.md5(s_rom).hexdigest().lower(), "sha1": hashlib.sha1(s_rom).hexdigest().lower(), "sha256": s_sha}
        d5_work = troot / "d5_work"
        d5_rep = bvd5._assemble_and_verify(tmp_ext, paths.schemas_dir, d5_work, exp_prgs, exp_rom, use_regions=False)
        _rec(checks, "d5_clean_roundtrip_reassembly", bool(d5_rep["isPassed"]) and d5_rep["mismatchedBytes"] == 0, f"bins={d5_rep['matchedBinaryCount']}/8, diff={d5_rep['mismatchedBytes']}")
        t_ok, _t_diff, t_det = _check_asm_tier_reassembly(d5_work / "asm_d5", s_sz, s_sha, s_crc)
        _rec(checks, "d5_byte_exact_tier_snapshot", t_ok, t_det)
        banks_m = make_blank_banks()
        populate_synthetic_rooms(banks_m); populate_synthetic_guards(banks_m); populate_synthetic_codec(banks_m)
        banks = {k: bytes(v) for k, v in banks_m.items()}
        rooms, guards, codec = decode_rooms_and_metatiles(banks), decode_guards_and_weapons(banks), decode_codec_and_audio(banks)
        unres = rooms["summary"]["unresolvedFieldCount"] + guards["summary"]["unresolvedFieldCount"] + codec["summary"]["unresolvedFieldCount"]
        sp_ok, sp_det = validate_spec_spokes_and_coverage(paths.dev_dir, require_all_spokes=True)
        _rec(checks, "bank_decoders_and_spec_spokes", rooms["summary"]["isPassed"] and guards["summary"]["isPassed"] and codec["summary"]["isPassed"] and unres == 0 and sp_ok, f"unres={unres}, {sp_det}")
        b_rep = export_decomp_bundle(out_path=troot / "syn.decomp", repo_root=paths.project_root, verify_cleanroom=True, strict=True)
        _rec(checks, "decomp_bundle_cleanroom_strict", bool(b_rep["isPassed"]) and not b_rep["violations"], f"entries={b_rep['entryCount']}")
    passed_n = sum(1 for c in checks if c["isPassed"])
    report = {
        "schemaVersion": 2, "gameId": GAME_ID, "mode": "offline-synthetic", "generatedAtUtc": utc_now_iso(),
        "isPassed": passed_n == len(checks), "mismatchedBytes": int(d5_rep["mismatchedBytes"]),
        "unresolvedFieldCount": int(unres), "matchedBinaryCount": int(d5_rep["matchedBinaryCount"]),
        "fileSizeBytes": s_sz, "crc32Hex": s_crc, "sha256Hex": s_sha,
        "assertionsPassedCount": passed_n, "assertionsTotalCount": len(checks), "checks": checks,
        "notes": "Offline synthetic S5 Gold round-trip certification.",
    }
    return report, (0 if report["isPassed"] else 1)


def certify_s5_gold(
    rom_path: Path | None = None, data_dir: Path | None = None, out_dir: Path | None = None,
    log_dir: Path | None = None, offline_synthetic: bool = False, write_report: bool = False,
) -> tuple[dict[str, Any], int]:
    """Run S5 archival Gold certification in live or offline-synthetic mode."""
    paths = resolve_paths(data_dir=data_dir)
    rep, code = _run_synthetic(paths) if offline_synthetic else _run_live(paths, rom_path)
    if code == 0 and not offline_synthetic and write_report:
        (paths.schemas_dir / "s5_gold_report.json").write_text(json.dumps(rep, indent=2) + "\n", encoding="utf-8")
    if out_dir is not None and code != 2:
        out_p = Path(out_dir).resolve()
        out_p.mkdir(parents=True, exist_ok=True)
        (out_p / "s5_gold_report.json").write_text(json.dumps(rep, indent=2) + "\n", encoding="utf-8")
    write_json_log(log_dir, "certify_s5_gold", rep)
    return rep, code


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Certify S5 Archival Reference Gold and fresh BYO-ROM D5 round-trip.")
    ap.add_argument("--rom", type=Path, default=None); ap.add_argument("--data-dir", type=Path, default=None)
    ap.add_argument("--out-dir", type=Path, default=None); ap.add_argument("--log-dir", type=Path, default=None)
    ap.add_argument("--offline-synthetic", action="store_true"); ap.add_argument("--write-report", action="store_true")
    args = ap.parse_args(argv)
    rep, code = certify_s5_gold(args.rom, args.data_dir, args.out_dir, args.log_dir, args.offline_synthetic, args.write_report)
    print(json.dumps(rep, indent=2))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
