# @module: IronFrame.Dev.scripts.craftsmanship_d4_audit
# @purpose: Audit hand-crafted or normalized D4 C modules for zero tells and build honest Standard 18 v2 rewrite records
# @depends-on: pathlib, re, typing, craftsmanship_d4_helpers
# @exports: audit_c_text, collect_d4_file_records

from __future__ import annotations

import json
from pathlib import Path
import re
import shutil
from typing import Any

from craftsmanship_d4_helpers import count_d4_craftsmanship_tells, extract_d4_func_blocks, find_d4_craftsmanship_tells, mask_non_code

_ANTI_RE = re.compile(
    r"\bg_cpu_regs\b|\bNesCpuRegs\b|\b(?:SUB84|CONCAT[1-4]{2})\s*\(|\btrap\s*\(\s*(?:0x[0-9A-Fa-f]+|\d+)\s*\)"
    r"|#\s*define\s+SCARRY[124]\([^)]*\)\s*(?:\(\s*0\s*\)|0)\b|\bregister0x[0-9A-Fa-f]+\b|\bUNRECOVERED_JUMPTABLE\b"
)
_SIG_LINE_RE = re.compile(r"^[ \t]*([A-Za-z_][\w\s\*]*\b[A-Za-z_]\w*\s*\([^;{]*\))\s*\{", re.M)
_TOP_DEF_RE = re.compile(r"(?m)^([A-Za-z_][\w\s\*]*?\b([A-Za-z_]\w*)\s*\([^;{]*\))\s*\{")


def _load_catalog_addrs() -> dict[str, int]:
    cat_p = Path(__file__).resolve().parents[1] / "schemas" / "functions_catalog.json"
    if not cat_p.is_file():
        return {}
    data = json.loads(cat_p.read_text(encoding="utf-8"))
    rows = data if isinstance(data, list) else data.get("functions", [])
    out: dict[str, int] = {}
    for row in rows:
        if (nm := row.get("name")) and (addr := row.get("address")):
            out[str(nm)] = int(str(addr), 16)
    return out


def _extract_raw_d4_blocks(text: str, catalog_addrs: dict[str, int]) -> list[tuple[int, str, str]]:
    matches = [m for m in _TOP_DEF_RE.finditer(text) if not m.group(1).lstrip().startswith("static ")]
    blocks: list[tuple[int, str, str]] = []
    for i, m in enumerate(matches):
        name = m.group(2)
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        blocks.append((catalog_addrs.get(name, 0), name, text[m.start():end].strip()))
    return blocks


def audit_c_text(c_text: str) -> tuple[bool, dict[str, int]]:
    """Return (is_clean, tell_counts) for a D4 C source or header file."""
    tells = find_d4_craftsmanship_tells(c_text)
    anti = len(_ANTI_RE.findall(c_text))
    if anti:
        tells["anti_patterns"] = anti
    return (sum(tells.values()) == 0), tells


def _extract_sig(blk: str, fallback_name: str) -> str:
    m = _SIG_LINE_RE.search(blk)
    return " ".join(m.group(1).split()) if m else f"void {fallback_name}(void)"


def _extract_summary(blk: str) -> str:
    head = blk.split("{", 1)[0]
    if "/*" not in head:
        return "Clean-room subsystem function."
    head = head.split("*/", 1)[0]
    for ln in head.splitlines():
        s = ln.strip().lstrip("/*").strip()
        if s and not s.startswith("@"):
            return s[:140]
    return "Clean-room subsystem function."


def collect_d4_file_records(d4_dir: Path) -> list[dict[str, Any]]:
    """Scan all D4_CleanSource C modules and return audited Standard 18 file records."""
    catalog_addrs = _load_catalog_addrs()
    records: list[dict[str, Any]] = []
    for cf in sorted(d4_dir.rglob("*.c")):
        rel = cf.relative_to(d4_dir).as_posix()
        txt = cf.read_text(encoding="utf-8", errors="replace")
        clean_file, _ = audit_c_text(txt)
        sym_records: list[dict[str, Any]] = []
        blocks = extract_d4_func_blocks(txt) or _extract_raw_d4_blocks(txt, catalog_addrs)
        for addr, name, blk in blocks:
            _, fn_tells = audit_c_text("/* @module: Audit */\n" + blk)
            fn_tells.pop("missing_comments", None)
            clean_fn = clean_file and not fn_tells
            sym_records.append({
                "addressHex": f"0x{addr:08x}",
                "symbol": name,
                "signature": _extract_sig(blk, name),
                "localRenames": {},
                "transformsApplied": ["hand_crafted_6502_lift"],
                "docstringSummary": _extract_summary(blk),
                "isZeroTellsVerified": clean_fn,
            })
        c_sloc = sum(1 for ln in mask_non_code(txt).splitlines() if ln.strip() and not ln.lstrip().startswith("#"))
        records.append({
            "relativePath": rel,
            "lineCount": len(txt.splitlines()),
            "codeSloc": c_sloc,
            "symbolCount": len(sym_records),
            "isZeroTellsVerified": clean_file and all(s["isZeroTellsVerified"] for s in sym_records),
            "symbols": sym_records,
        })
    return records


def sync_preserved_d4(
    d4_dir: Path, readable_dir: Path, rewrites_dir: Path, write_shards: bool,
    write_rewrites_fn: Any, rmtree_fn: Any, rewrite_paths_fn: Any,
) -> dict[str, Any]:
    """Audit preserved hand-crafted D4_CleanSource, emit shards, and sync 1:1 to Corpus/readable/."""
    rewrite_paths_fn(d4_dir)
    recs = collect_d4_file_records(d4_dir)
    shards = write_rewrites_fn(rewrites_dir, recs) if write_shards else {}
    tells, detail = count_d4_craftsmanship_tells(d4_dir)
    if tells != 0:
        raise ValueError(f"D4 validation failed: tells={tells} detail={detail}")
    rmtree_fn(readable_dir)
    shutil.copytree(d4_dir, readable_dir, ignore=shutil.ignore_patterns(".cache", "__pycache__"))
    rewrite_paths_fn(readable_dir)
    return {
        "path": str(d4_dir), "cFileCount": len(recs), "symbolCount": sum(r["symbolCount"] for r in recs),
        "tellCount": tells, "shards": shards, "preserved": True, "readableSynced": True,
    }
