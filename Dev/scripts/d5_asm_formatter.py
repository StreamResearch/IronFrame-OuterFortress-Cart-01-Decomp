# @module: IronFrame.Dev.scripts.d5_asm_formatter
# @purpose: Clean-room 6502 D5 .asm formatter emitting symbolic labels, .word jump tables, and .incbin assets
# @depends-on: pathlib, re, typing, asm6502_d5, d5_asm_tables
# @exports: load_d5_symbol_tables, generate_clean_d5_asm

from __future__ import annotations

from pathlib import Path
import re
from typing import Any

from asm6502_d5 import OPCODES
from d5_asm_tables import build_clean_bank_plan, detect_inline_jump_tables, load_d5_symbol_tables

_ADDR_OP_RE = re.compile(r"(?<!#)\$([0-9A-Fa-f]{2,4})\b")
_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_BRANCH_OPS = frozenset({"BCC", "BCS", "BEQ", "BMI", "BNE", "BPL", "BVC", "BVS"})
_BANK_CALL_HINTS = {f"unrom_select_bank_{b}": b for b in range(7)}
_BANK_CALL_HINTS.update({"trampoline_bank4_resolve_room_transition": 4})


def _valid_sym(name: str, used: set[str]) -> bool:
    return bool(_IDENT_RE.fullmatch(name) and name.upper() not in OPCODES and name.upper() not in {"A", "X", "Y"} and name not in used)


def _collect_labels_and_tables(
    rows: list[tuple[int, list[int], str, str]], starts: set[int], word_tables: dict[int, list[tuple[int, int | None]]],
    incbins: dict[int, tuple[str, str]], excluded: set[int], prog_name: str, win_lo: int, win_hi: int,
    sym_tables: dict[str, Any], vectors: dict[str, str] | None,
) -> dict[str, Any]:
    funcs_by_prog = sym_tables["funcs_by_prog"]
    globals_by_scope = sym_tables["globals_by_scope"]
    fixed_extra = sym_tables["fixed_extra"] if prog_name == "PRG_FIXED_07.prg" else {}
    prog_funcs = funcs_by_prog.get(prog_name, {})
    fixed_globs = globals_by_scope.get("PRG_FIXED_07.prg", {})
    res_globs = globals_by_scope.get("resident", {})
    prog_globs = globals_by_scope.get(prog_name, {})
    fixed_funcs = {**fixed_globs, **sym_tables["fixed_extra"], **funcs_by_prog.get("PRG_FIXED_07.prg", {})}

    used_names: set[str] = set()
    labels: dict[int, str] = {}
    enclosing_fn: dict[int, str] = {}
    extra_lbls: dict[int, str] = sym_tables.get("extra_labels", {}).get(prog_name, {})
    cur_fn = prog_name.replace(".prg", "").lower()
    for idx, (addr, _b, op, _arg) in enumerate(rows):
        if addr in excluded:
            enclosing_fn[addr] = cur_fn
            continue
        inc_lbl = incbins[idx][1] if idx in incbins else None
        is_code = op not in (".byte", ".word", ".incbin")
        glob_cand = None if is_code else (prog_globs.get(addr) or (res_globs.get(addr) if addr >= 0xC000 else None))
        cand = prog_funcs.get(addr) or fixed_extra.get(addr) or extra_lbls.get(addr) or glob_cand or inc_lbl
        if cand and _valid_sym(cand, used_names):
            labels[addr] = cand
            used_names.add(cand)
            if cand in prog_funcs.values() or addr in fixed_extra or addr in extra_lbls:
                cur_fn = cand
        enclosing_fn[addr] = cur_fn

    ref_addrs: set[int] = set()
    for _addr, _b, op, arg in rows:
        if op not in (".byte", ".word", ".incbin") and arg:
            for m in _ADDR_OP_RE.finditer(arg):
                tgt = int(m.group(1), 16)
                ref_addrs.add(tgt - 1 if (op.upper() in _BRANCH_OPS and tgt not in starts and (tgt - 1) in starts) else tgt)

    if not word_tables:
        raw_jt = detect_inline_jump_tables(rows, starts, set(labels) | ref_addrs, win_lo, win_hi)
        word_tables = {k: [(w, None) for w in ptrs] for k, (_end, ptrs) in raw_jt.items()}
        jtable_spans = {k: end for k, (end, _ptrs) in raw_jt.items()}
    else:
        jtable_spans = {k: k + 1 for k in word_tables}

    def ensure_label(target: int) -> None:
        if target not in labels and win_lo <= target < win_hi and target in starts:
            owner = enclosing_fn.get(target, prog_name.replace(".prg", "").lower())
            nm = f"{owner}_L{target:04x}"
            while nm in used_names:
                nm += "_"
            labels[target] = nm
            used_names.add(nm)

    for _addr, _b, op, arg in rows:
        if op not in (".byte", ".word", ".incbin") and arg:
            for m in _ADDR_OP_RE.finditer(arg):
                tgt = int(m.group(1), 16)
                if win_lo <= tgt < win_hi:
                    if tgt in starts:
                        ensure_label(tgt)
                    elif (tgt - 1) in starts and op.upper() in _BRANCH_OPS:
                        ensure_label(tgt - 1)
    for entries in word_tables.values():
        for w, b_hint in entries:
            if b_hint is None or (prog_name == "PRG_FIXED_07.prg" and b_hint == 7):
                ensure_label(w)
    vec_addrs = [int(str(vectors[k]), 16) for k in ("nmi", "reset", "irq")] if vectors else []
    for v in vec_addrs:
        ensure_label(v)

    ext_consts: dict[int, str] = {}
    fx_only = {**sym_tables["fixed_extra"], **funcs_by_prog.get("PRG_FIXED_07.prg", {}), **sym_tables.get("extra_labels", {}).get("PRG_FIXED_07.prg", {})}
    scopes = (prog_globs, fx_only, res_globs, fixed_globs) if prog_name != "PRG_FIXED_07.prg" else (prog_globs, res_globs)
    for scope_map in scopes:
        for addr, cand in sorted(scope_map.items()):
            if addr not in labels and not (win_lo <= addr < win_hi and addr in starts) and addr not in ext_consts and _valid_sym(cand, used_names):
                ext_consts[addr] = cand
                used_names.add(cand)

    return {
        "labels": labels, "used_names": used_names, "ext_consts": ext_consts,
        "word_tables": word_tables, "jtable_spans": jtable_spans, "vec_addrs": vec_addrs,
        "fixed_funcs": fixed_funcs, "funcs_by_prog": funcs_by_prog,
    }


def generate_clean_d5_asm(
    s_path: Path, asm_path: Path, prog_name: str, win_lo: int, win_hi: int,
    sym_tables: dict[str, Any], vectors: dict[str, str] | None = None, use_regions: bool = True,
) -> None:
    """Emit clean, symbolic, byte-exact 6502 assembly with .word jump tables and .incbin assets."""
    reg_cfg = (sym_tables.get("regions") or {}).get(prog_name) if use_regions else None
    plan = build_clean_bank_plan(s_path, asm_path.parent, prog_name, win_lo, win_hi, reg_cfg)
    rows, starts = plan["rows"], plan["starts"]
    ctx = _collect_labels_and_tables(
        rows, starts, plan["word_tables"], plan["incbins"], plan["excluded"],
        prog_name, win_lo, win_hi, sym_tables, vectors,
    )
    labels, ext_consts = ctx["labels"], ctx["ext_consts"]
    word_tables, jtable_spans = ctx["word_tables"], ctx["jtable_spans"]
    fixed_funcs, funcs_by_prog = ctx["fixed_funcs"], ctx["funcs_by_prog"]
    bank_funcs = {b: {**sym_tables.get("extra_labels", {}).get(f"BANK_{b:02d}.prg", {}), **funcs_by_prog.get(f"BANK_{b:02d}.prg", {})} for b in range(7)}
    all_bank_cands: dict[int, list[tuple[int, str]]] = {}
    for b, fmap in bank_funcs.items():
        for a, nm in fmap.items():
            all_bank_cands.setdefault(a, []).append((b, nm))

    used_consts: dict[str, int] = {}
    active_bank = 6 if prog_name == "PRG_FIXED_07.prg" else None
    call_overrides = sym_tables["call_overrides"]

    def pick_cross_bank(val: int, b_hint: int | None = None) -> str | None:
        if b_hint is not None and b_hint in bank_funcs and val in bank_funcs[b_hint]:
            return bank_funcs[b_hint][val]
        if active_bank is not None and val in bank_funcs[active_bank]:
            return bank_funcs[active_bank][val]
        if val in call_overrides:
            return call_overrides[val]
        cands = all_bank_cands.get(val) or []
        return cands[0][1] if cands else fixed_funcs.get(val)

    def word_sym(w: int, b_hint: int | None) -> str:
        if w in labels:
            return labels[w]
        if b_hint is not None and b_hint in bank_funcs:
            if sym := pick_cross_bank(w, b_hint):
                used_consts[sym] = w
                return sym
        if w in ext_consts:
            sym = ext_consts[w]
            used_consts[sym] = w
            return sym
        return f"${w:04X}"

    def rewrite_arg(op: str, arg: str) -> str:
        nonlocal active_bank
        if op in (".byte", ".word", ".incbin") or not arg:
            return arg

        def repl(m: re.Match[str]) -> str:
            nonlocal active_bank
            tok = m.group(1)
            val = int(tok, 16)
            if win_lo <= val < win_hi:
                if val in fixed_funcs and fixed_funcs[val] in _BANK_CALL_HINTS:
                    active_bank = _BANK_CALL_HINTS[fixed_funcs[val]]
                if val in labels:
                    return labels[val]
                if (val - 1) in labels and op.upper() in _BRANCH_OPS:
                    return f"{labels[val - 1]} + 1"
                if val in ext_consts:
                    sym = ext_consts[val]
                    used_consts[sym] = val
                    return sym
                return m.group(0)
            if prog_name == "PRG_FIXED_07.prg" and 0x8000 <= val < 0xC000:
                if sym := pick_cross_bank(val):
                    used_consts[sym] = val
                    return sym
                return m.group(0)
            if val in ext_consts:
                sym = ext_consts[val]
                used_consts[sym] = val
                return f"a:{sym}" if (len(tok) == 4 and val < 0x100) else sym
            return m.group(0)

        return _ADDR_OP_RE.sub(repl, arg)

    body_lines: list[str] = []
    byte_run: list[str] = []

    def flush_bytes() -> None:
        if byte_run:
            body_lines.append(f"    .byte {', '.join(byte_run)}")
            byte_run.clear()

    i, n = 0, len(rows)
    while i < n:
        addr, _b, op, arg = rows[i]
        if i in word_tables:
            flush_bytes()
            if addr in labels:
                body_lines.append(f"{labels[addr]}:")
            body_lines.append(f"    .word {', '.join(word_sym(w, bh) for w, bh in word_tables[i])}")
            i = jtable_spans[i]
            continue
        if addr in labels:
            flush_bytes()
            body_lines.append(f"{labels[addr]}:")
        if op == ".incbin":
            flush_bytes()
            body_lines.append(f'    .incbin "{arg}"')
        elif op == ".byte":
            byte_run.append(arg)
            if len(byte_run) >= 32:
                flush_bytes()
        else:
            flush_bytes()
            body_lines.append(f"    {op.upper()} {rewrite_arg(op, arg)}".rstrip())
        i += 1
    flush_bytes()
    if ctx["vec_addrs"]:
        body_lines.extend(["", "    .org $FFFA", f"    .word {', '.join(labels.get(v, f'${v:04X}') for v in ctx['vec_addrs'])}"])
    header = [f"; Clean-room 6502 assembly for {prog_name} [${win_lo:04X}, ${win_hi:04X})", ""]
    header.extend(f"{sym} = {'$' + f'{val:02X}' if val < 0x100 else '$' + f'{val:04X}'}" for sym, val in sorted(used_consts.items(), key=lambda kv: (kv[1], kv[0])))
    if used_consts:
        header.append("")
    header.append(f"    .org ${win_lo:04X}")
    asm_path.parent.mkdir(parents=True, exist_ok=True)
    asm_path.write_text("\n".join(header + body_lines) + "\n", encoding="utf-8")
