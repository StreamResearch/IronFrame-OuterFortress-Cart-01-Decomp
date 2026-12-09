# @module: IronFrame.Dev.scripts.build_and_verify_d5
# @purpose: Clean-room 6502 .asm generator, 8-bank assembler driver, and byte-exact PRG/NES verifier
# @depends-on: argparse, hashlib, json, re, sys, tempfile, pathlib, typing, asm6502_d5, nes_cli_common, nes_unrom_unpack
# @exports: build_and_verify, main

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

_SCRIPTS_DIR = Path(__file__).resolve().parent
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from asm6502_d5 import OPCODES, assemble_file  # noqa: E402
from d5_asm_formatter import generate_clean_d5_asm, load_d5_symbol_tables  # noqa: E402
from nes_cli_common import (  # noqa: E402
    GAME_ID, crc32_hex, iter_integrity_entries, missing_media_payload, resolve_paths, sha256_bytes, utc_now_iso, write_json_log,
)
from nes_unrom_unpack import INES2_HEADER, build_synthetic_unrom_rom, load_required_rom_spec, unpack_unrom_bytes  # noqa: E402

BANK_SIZE = 16384
EXPECTED_ROM_MD5 = "0e514c68eb8d82342a71a74c6d52499b"
EXPECTED_ROM_SHA1 = "9f7448fddaedc1801e2970e50722ac3cfacd19b8"


_WORD_HEX_FALLBACK_RE = re.compile(r"^\s*\.word\b.*\$[0-9A-Fa-f]{4}", re.M)
_BYTE_LINE_RE = re.compile(r"^\s*\.byte\b", re.I)
_INSN_LINE_RE = re.compile(r"^\s+[A-Za-z]{2,5}\b")


def _diff_count(a: bytes, b: bytes) -> int:
    return abs(len(a) - len(b)) + sum(1 for x, y in zip(a, b) if x != y)


def _asm_stats(asm_text: str) -> tuple[int, float]:
    fallbacks = len(_WORD_HEX_FALLBACK_RE.findall(asm_text))
    b_cnt = sum(1 for ln in asm_text.splitlines() if _BYTE_LINE_RE.match(ln))
    i_cnt = sum(1 for ln in asm_text.splitlines() if _INSN_LINE_RE.match(ln))
    ratio = round((b_cnt / (b_cnt + i_cnt)) if (b_cnt + i_cnt) else 0.0, 4)
    return fallbacks, ratio


def _assemble_and_verify(
    ext_src: Path, schemas_dir: Path, work_out: Path, exp_prg_shas: dict[str, str], exp_rom: dict[str, Any], use_regions: bool = True,
) -> dict[str, Any]:
    bank_layout = json.loads((ext_src / "nes_bank_layout.json").read_text(encoding="utf-8"))
    sym_tables = load_d5_symbol_tables(schemas_dir)
    asm_dir, build_dir = work_out / "asm_d5", work_out / "build" / "d5"
    build_ext = build_dir / "extracted"
    build_ext.mkdir(parents=True, exist_ok=True)

    specs = [(f"BANK_{b:02d}.prg", f"BANK_{b:02d}.s", f"BANK_{b:02d}.asm", 0x8000, 0xC000, None) for b in range(7)]
    specs.append(("PRG_FIXED_07.prg", "PRG_FIXED_07.s", "PRG_FIXED_07.asm", 0xC000, 0xFFFA, bank_layout["vectors"]))
    banks_16k: dict[str, bytes] = {}
    fallback_words, byte_ratios = 0, {}
    for prog, s_name, asm_name, lo, hi, vecs in specs:
        asm_path = asm_dir / asm_name
        generate_clean_d5_asm(ext_src / s_name, asm_path, prog, lo, hi, sym_tables, vecs, use_regions=use_regions)
        fb, br = _asm_stats(asm_path.read_text(encoding="utf-8"))
        fallback_words += fb
        byte_ratios[asm_name] = br
        raw, origin, _ = assemble_file(asm_path)
        if len(raw) != BANK_SIZE or origin != lo:
            raise RuntimeError(f"{asm_name} assembled to {len(raw)} bytes @ ${origin:04X}, expected {BANK_SIZE}")
        banks_16k[prog] = raw

    fixed = banks_16k["PRG_FIXED_07.prg"]
    prg_outputs = {f"BANK_{b:02d}.prg": banks_16k[f"BANK_{b:02d}.prg"] + fixed for b in range(7)}
    prg_outputs["PRG_FIXED_07.prg"] = banks_16k["BANK_00.prg"] + fixed

    binaries, matched_bins, total_diff = [], 0, 0
    for prog in sorted(prg_outputs):
        built = prg_outputs[prog]
        (build_ext / prog).write_bytes(built)
        rel = f"extracted/{prog}"
        sha = sha256_bytes(built)
        diff = _diff_count(built, (ext_src / prog).read_bytes())
        total_diff += diff
        if diff == 0 and sha == exp_prg_shas.get(rel, ""):
            matched_bins += 1
        binaries.append({
            "relativePath": rel, "fileSizeBytes": len(built), "sha256Hex": sha,
            "bankSizeBytes": BANK_SIZE, "bankSha256Hex": sha256_bytes(banks_16k[prog]), "mismatchedBytes": diff,
        })

    rom_bytes = INES2_HEADER + b"".join(banks_16k[f"BANK_{b:02d}.prg"] for b in range(7)) + fixed
    (build_dir / "IronFrame_D5.nes").write_bytes(rom_bytes)
    crc, md5, sha1, sha256 = crc32_hex(rom_bytes), hashlib.md5(rom_bytes).hexdigest().lower(), hashlib.sha1(rom_bytes).hexdigest().lower(), sha256_bytes(rom_bytes)
    rom_ok = (
        len(rom_bytes) == exp_rom["size"] and crc == exp_rom["crc32"]
        and md5 == exp_rom["md5"] and sha1 == exp_rom["sha1"] and sha256 == exp_rom["sha256"]
    )
    ok = matched_bins == 8 and total_diff == 0 and rom_ok and ((fallback_words == 0 and all(r <= 0.25 for r in byte_ratios.values())) if use_regions else True)
    return {
        "schemaVersion": 2, "gameId": GAME_ID, "generatedAtUtc": utc_now_iso(), "isPassed": ok, "isVerified": ok,
        "buildProvenance": {
            "assembler": "asm6502_d5.py", "isa": "6502", "sourceTier": "D5_ByteExact",
            "command": "python3 -B Dev/scripts/build_and_verify_d5.py --write-report",
        },
        "dataFallbackWords": fallback_words, "perBankByteRatios": byte_ratios,
        "matchedBinaryCount": matched_bins, "mismatchedBytes": total_diff, "fileSizeBytes": len(rom_bytes),
        "crc32Hex": crc, "md5Hex": md5, "sha1Hex": sha1, "sha256Hex": sha256, "binaries": binaries,
    }


def build_and_verify(data_dir: Path | None = None, out_dir: Path | None = None, offline_synthetic: bool = False, write_report: bool = False) -> tuple[dict[str, Any], int]:
    """Run clean-room 6502 D5 assembly and byte-exact verification in normal or synthetic mode."""
    paths = resolve_paths(data_dir=data_dir)
    if offline_synthetic:
        with tempfile.TemporaryDirectory(prefix="nes_d5_synth_") as tmp:
            troot = Path(tmp)
            work_out = Path(out_dir).resolve() if out_dir else (troot / "work")
            synth_rom = build_synthetic_unrom_rom(troot / "synthetic.nes")
            ext_src = troot / "extracted"
            unpack_unrom_bytes(synth_rom, "synthetic.nes", ext_src, write_files=True)
            exp_prgs = {f"extracted/{p.name}": sha256_bytes(p.read_bytes()) for p in ext_src.glob("*.prg")}
            exp_rom = {
                "size": len(synth_rom), "crc32": crc32_hex(synth_rom), "sha256": sha256_bytes(synth_rom),
                "md5": hashlib.md5(synth_rom).hexdigest().lower(), "sha1": hashlib.sha1(synth_rom).hexdigest().lower(),
            }
            rep = _assemble_and_verify(ext_src, paths.schemas_dir, work_out, exp_prgs, exp_rom, use_regions=False)
            if write_report and out_dir is not None:
                (work_out / "d5_byte_match.json").write_text(json.dumps(rep, indent=2) + "\n", encoding="utf-8")
            return rep, (0 if rep["isPassed"] else 1)

    ext_src = paths.standalone_dir / "extracted"
    if not ext_src.is_dir() or not (ext_src / "nes_bank_layout.json").is_file():
        return missing_media_payload(paths.standalone_dir, ["standalone/extracted/nes_bank_layout.json"], "Standalone extracted UNROM banks missing."), 2

    integ = json.loads((paths.schemas_dir / "standalone_integrity.json").read_text(encoding="utf-8"))
    exp_prgs = {rel: sha for rel, _sz, sha, _crc in iter_integrity_entries(integ) if rel.endswith(".prg")}
    rom_sz, rom_sha, rom_crc = load_required_rom_spec(paths.schemas_dir)
    exp_rom = {"size": rom_sz, "crc32": rom_crc, "md5": EXPECTED_ROM_MD5, "sha1": EXPECTED_ROM_SHA1, "sha256": rom_sha}
    work_out = Path(out_dir).resolve() if out_dir else paths.work_dir
    rep = _assemble_and_verify(ext_src, paths.schemas_dir, work_out, exp_prgs, exp_rom)
    if out_dir is None or write_report:
        (paths.schemas_dir / "d5_byte_match.json").write_text(json.dumps(rep, indent=2) + "\n", encoding="utf-8")
    if out_dir is not None:
        (work_out / "d5_byte_match.json").write_text(json.dumps(rep, indent=2) + "\n", encoding="utf-8")
    return rep, (0 if rep["isPassed"] else 1)


def main() -> int:
    ap = argparse.ArgumentParser(description="Clean-room 6502 D5 build and byte-exact verification.")
    ap.add_argument("--data-dir", type=Path, default=None)
    ap.add_argument("--out-dir", type=Path, default=None)
    ap.add_argument("--log-dir", type=Path, default=None)
    ap.add_argument("--offline-synthetic", action="store_true")
    ap.add_argument("--write-report", action="store_true")
    args = ap.parse_args()
    rep, code = build_and_verify(args.data_dir, args.out_dir, args.offline_synthetic, args.write_report)
    write_json_log(args.log_dir, "build_and_verify_d5", rep)
    print(json.dumps(rep, indent=2))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
