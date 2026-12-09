# @module: IronFrame.Dev.scripts.d5_asm_tables
# @purpose: Load D5 symbol/region metadata, trace clean 6502 rows, and extract .word tables and .incbin assets
# @depends-on: json, pathlib, re, typing, nes_6502_cfg
# @exports: load_d5_symbol_tables, parse_s_rows, detect_inline_jump_tables, build_clean_bank_plan

from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any

from nes_6502_cfg import OPCODES, _MD2_FMT, read_u16, trace_cfg

_S_LINE_RE = re.compile(r"^\$([0-9A-Fa-f]{4}):\s+((?:[0-9A-Fa-f]{2}\s+)+)(.+)$")
_CALL_JUMP_OPS = frozenset({"JSR", "JMP"})
_BANNED_STUB_ADDRS = frozenset({0x2020, 0x4420, 0x8043})


def _hex_addr(val: Any) -> int | None:
    return int(val.strip(), 16) if isinstance(val, str) and val.strip() else None


def load_d5_symbol_tables(schemas_dir: Path) -> dict[str, Any]:
    """Load catalog functions, mapped globals, overrides, and clean-room D5 bank region metadata."""
    funcs_by_prog: dict[str, dict[int, str]] = {}
    if (fcat_path := schemas_dir / "functions_catalog.json").is_file():
        cat_raw = json.loads(fcat_path.read_text(encoding="utf-8"))
        for row in cat_raw if isinstance(cat_raw, list) else (cat_raw.get("functions") or []):
            if (prog := str(row.get("program", ""))) and (name := str(row.get("name", ""))) and (addr := _hex_addr(row.get("address"))) is not None:
                funcs_by_prog.setdefault(prog, {})[addr] = name

    globals_by_scope: dict[str, dict[int, str]] = {}
    if (gmap_path := schemas_dir / "globals_map.json").is_file():
        g_raw = json.loads(gmap_path.read_text(encoding="utf-8"))
        for row in g_raw if isinstance(g_raw, list) else (g_raw.get("globals") or []):
            if (name := str(row.get("name", ""))) and (addr := _hex_addr(row.get("address"))) is not None:
                globals_by_scope.setdefault(str(row.get("program_scope", "resident")), {})[addr] = name

    fixed_extra: dict[int, str] = {}
    call_overrides: dict[int, str] = {}
    if (d3o_path := schemas_dir / "d3_symbol_overrides.json").is_file():
        d3o = json.loads(d3o_path.read_text(encoding="utf-8"))
        for sec in ("subEntryDeclarations", "trampolineDeclarations"):
            for row in d3o.get(sec) or []:
                addr = _hex_addr(row.get("addressHex"))
                name = str(row.get("name", ""))
                if addr is not None and addr >= 0xC000 and addr not in _BANNED_STUB_ADDRS and name:
                    fixed_extra.setdefault(addr, name)
        for key, name in (d3o.get("functionCallOverrides") or {}).items():
            if (m := re.fullmatch(r"func_0x([0-9A-Fa-f]+)", str(key))) and (addr := int(m.group(1), 16)) >= 0x8000 and addr not in _BANNED_STUB_ADDRS and str(name):
                call_overrides.setdefault(addr, str(name))

    regions: dict[str, Any] = {}
    extra_labels: dict[str, dict[int, str]] = {}
    if (reg_path := schemas_dir / "d5_bank_regions.json").is_file():
        regions = json.loads(reg_path.read_text(encoding="utf-8")).get("programs") or {}
        for pname, rcfg in regions.items():
            lbls = {int(k, 16): str(v) for k, v in (rcfg.get("extraLabels") or {}).items()}
            if lbls:
                extra_labels[pname] = lbls

    return {
        "funcs_by_prog": funcs_by_prog, "globals_by_scope": globals_by_scope,
        "fixed_extra": fixed_extra, "call_overrides": call_overrides,
        "regions": regions, "extra_labels": extra_labels,
    }


def parse_s_rows(s_path: Path) -> list[tuple[int, list[int], str, str]]:
    """Parse (addr, bytes, mnemonic_or_directive, operand) filtering fake < $8000 code targets to .byte."""
    rows: list[tuple[int, list[int], str, str]] = []
    for raw in s_path.read_text(encoding="utf-8").splitlines():
        m = _S_LINE_RE.match(raw)
        if not m:
            continue
        addr = int(m.group(1), 16)
        raw_bytes = [int(x, 16) for x in m.group(2).strip().split()]
        stmt = m.group(3).split(";", 1)[0].strip()
        parts = stmt.split(None, 1)
        op, arg = parts[0], (parts[1].strip() if len(parts) > 1 else "")
        if op.upper() in _CALL_JUMP_OPS and (am := re.fullmatch(r"\$([0-9A-Fa-f]{1,4})", arg)) and int(am.group(1), 16) < 0x8000:
            for off, b in enumerate(raw_bytes):
                rows.append((addr + off, [b], ".byte", f"${b:02X}"))
            continue
        rows.append((addr, raw_bytes, op, arg))
    return rows


def detect_inline_jump_tables(
    rows: list[tuple[int, list[int], str, str]], starts: set[int], protected_addrs: set[int], win_lo: int, win_hi: int,
) -> dict[int, tuple[int, list[int]]]:
    """Identify inline pointer tables following JSR $C6B7 inside [win_lo, win_hi) when region tables are absent."""
    tables: dict[int, tuple[int, list[int]]] = {}
    i, n = 0, len(rows)
    while i < n:
        _addr, _b, op, arg = rows[i]
        if op.upper() == "JSR" and arg.upper() == "$C6B7":
            j, flat, end_idx, ptrs, saw_byte = i + 1, [], i + 1, [], False
            while j < n and len(flat) < 48:
                ra, rb, rop, _rarg = rows[j]
                if (j > i + 1 and ra in protected_addrs) or (saw_byte and rop != ".byte"):
                    break
                if rop == ".byte":
                    saw_byte = True
                flat.extend(rb)
                if len(flat) % 2 == 0:
                    w = flat[-2] | (flat[-1] << 8)
                    if win_lo <= w < win_hi and w in starts and w > rows[i][0] - 0x400:
                        ptrs.append(w)
                        end_idx = j + 1
                    else:
                        break
                j += 1
            if ptrs and sum(len(rows[k][1]) for k in range(i + 1, end_idx)) == len(ptrs) * 2:
                tables[i + 1] = (end_idx, ptrs)
                i = end_idx
                continue
        i += 1
    return tables


def _format_insn(mem: bytes, addr: int, win_lo: int) -> tuple[list[int], str, str]:
    off = addr - win_lo
    mn, md, ln, _ = OPCODES[mem[off]]
    raw = list(mem[off:off + ln])
    op_s = ""
    if ln == 2 and md in _MD2_FMT:
        op_s = _MD2_FMT[md](mem[off + 1], addr)
    elif ln == 3:
        w = mem[off + 1] | (mem[off + 2] << 8)
        sfx = ",X" if md == "abx" else (",Y" if md == "aby" else "")
        op_s = f"(${w:04X})" if md == "ind" else f"${w:04X}{sfx}"
    return raw, mn, op_s


def build_clean_bank_plan(
    s_path: Path, asm_dir: Path, prog_name: str, win_lo: int, win_hi: int, reg_cfg: dict[str, Any] | None,
) -> dict[str, Any]:
    """Build clean instruction/data rows, explicit .word tables, and extracted .incbin assets."""
    s_rows = parse_s_rows(s_path)
    raw_bytes = bytes(b for _a, bs, _op, _arg in s_rows for b in bs)
    if not reg_cfg or len(raw_bytes) != (win_hi - win_lo):
        starts = {addr for addr, _b, _op, _arg in s_rows}
        return {"rows": s_rows, "starts": starts, "word_tables": {}, "incbins": {}, "excluded": set()}

    mem = (b"\xFF" * (win_lo - 0x8000)) + raw_bytes + (b"\xFF" * (0x10000 - win_hi))
    seeds = [int(s, 16) for s in (reg_cfg.get("seeds") or [])]
    excluded = {int(s, 16) for s in (reg_cfg.get("excludedSeeds") or [])}
    wt_by_addr: dict[int, tuple[int, list[tuple[int, int | None]]]] = {}
    wt_bytes: set[int] = set()
    for wt in reg_cfg.get("wordTables") or []:
        st, cnt = int(wt["startHex"], 16), int(wt["count"])
        ebanks = wt.get("entryBanks")
        entries: list[tuple[int, int | None]] = []
        for k in range(cnt):
            w = read_u16(mem, st + 2 * k)
            b_hint = int(ebanks[k]) if isinstance(ebanks, list) and k < len(ebanks) else None
            entries.append((w, b_hint))
            if wt.get("kind") == "jump_table" and win_lo <= w < win_hi:
                seeds.append(w)
        wt_by_addr[st] = (st + 2 * cnt, entries)
        wt_bytes.update(range(st, st + 2 * cnt))

    incbin_by_addr: dict[int, tuple[int, str, str]] = {}
    incbin_bytes: set[int] = set()
    for asset in reg_cfg.get("incbinAssets") or []:
        lo_a, hi_a = int(asset["startHex"], 16), int(asset["endHex"], 16)
        rel_f, lbl = str(asset["file"]), str(asset.get("label") or f"bin_{lo_a:04x}")
        dest = asm_dir / rel_f
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(raw_bytes[lo_a - win_lo:hi_a - win_lo])
        incbin_by_addr[lo_a] = (hi_a, rel_f, lbl)
        incbin_bytes.update(range(lo_a, hi_a))

    data_bytes = set(wt_bytes) | incbin_bytes
    for rng in reg_cfg.get("dataRanges") or []:
        data_bytes.update(range(int(rng[0], 16), int(rng[1], 16)))

    insns, _code_b, _tr = trace_cfg(mem, sorted(set(seeds)), win_lo, win_hi)
    insns -= data_bytes

    rows: list[tuple[int, list[int], str, str]] = []
    wt_row_map: dict[int, list[tuple[int, int | None]]] = {}
    inc_row_map: dict[int, tuple[str, str]] = {}
    addr = win_lo
    while addr < win_hi:
        if addr in wt_by_addr:
            end_w, entries = wt_by_addr[addr]
            wt_row_map[len(rows)] = entries
            rows.append((addr, list(raw_bytes[addr - win_lo:end_w - win_lo]), ".word", ""))
            addr = end_w
        elif addr in incbin_by_addr:
            end_i, rel_f, lbl = incbin_by_addr[addr]
            inc_row_map[len(rows)] = (rel_f, lbl)
            rows.append((addr, list(raw_bytes[addr - win_lo:end_i - win_lo]), ".incbin", rel_f))
            addr = end_i
        elif addr in insns and (info := OPCODES.get(raw_bytes[addr - win_lo])) and addr + info[2] <= win_hi:
            ln = info[2]
            if not any((addr + d) in wt_bytes or (addr + d) in incbin_bytes for d in range(ln)):
                bs, mn, op_s = _format_insn(raw_bytes, addr, win_lo)
                rows.append((addr, bs, mn, op_s))
                addr += ln
                continue
            b = raw_bytes[addr - win_lo]
            rows.append((addr, [b], ".byte", f"${b:02X}"))
            addr += 1
        else:
            b = raw_bytes[addr - win_lo]
            rows.append((addr, [b], ".byte", f"${b:02X}"))
            addr += 1
    return {
        "rows": rows, "starts": {r[0] for r in rows}, "word_tables": wt_row_map,
        "incbins": inc_row_map, "excluded": excluded,
    }
