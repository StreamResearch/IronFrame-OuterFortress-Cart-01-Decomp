# @module: IronFrame.Dev.scripts.craftsmanship_d4_mem_lower
# @purpose: Lower unlifted in_* CPU register shims and raw *(T *) memory derefs into g_cpu_regs and nes_mem_* bus calls
# @depends-on: re, typing, craftsmanship_d4_helpers
# @exports: NES_MEM_COMPAT_DECLS, lower_in_reg_state, lower_mem_derefs

from __future__ import annotations

import re

from craftsmanship_d4_helpers import mask_non_code, match_fwd

NES_MEM_COMPAT_DECLS = """#ifndef NES_CPU_REGS_DEFINED
#define NES_CPU_REGS_DEFINED
typedef struct {
    u8 a; u8 x; u8 y; u8 carry; u8 zero; u8 neg; u8 overflow; u8 brk; u8 decimal; u8 irq_mask;
} NesCpuRegs;
#endif
extern NesCpuRegs g_cpu_regs;
extern u8 nes_mem_read_u8(u16 addr);
extern s8 nes_mem_read_s8(u16 addr);
extern u16 nes_mem_read_u16(u16 addr);
extern void nes_mem_write_u8(u16 addr, u8 val);
extern void nes_mem_write_s8(u16 addr, s8 val);
extern void nes_mem_write_u16(u16 addr, u16 val);
"""

_IN_REG_MAP: dict[str, str] = {
    "in_A": "g_cpu_regs.a",
    "in_X": "g_cpu_regs.x",
    "in_Y": "g_cpu_regs.y",
    "in_C": "g_cpu_regs.carry",
    "in_Z": "g_cpu_regs.zero",
    "in_N": "g_cpu_regs.neg",
    "in_V": "g_cpu_regs.overflow",
    "in_B": "g_cpu_regs.brk",
    "in_D": "g_cpu_regs.decimal",
    "in_I": "g_cpu_regs.irq_mask",
}
_IN_DECL_RE = re.compile(
    r"^[ \t]*(?:undefined1?|byte|sbyte|uchar|bool|u8|s8|char)\s+"
    r"(in_(?:A|X|Y|C|Z|N|V|B|D|I))\s*(?:=\s*[^;]+)?;[ \t]*$",
    re.M,
)
_IN_TOK_RE = re.compile(r"\b(" + "|".join(_IN_REG_MAP) + r")\b")
_CAST_INNER_RE = re.compile(
    r"^(?:const\s+|volatile\s+)?(?:u8|s8|u16|s16|u32|s32|int|uint|char|short|ushort|bool|uintptr_t)$"
)
_DEREF_CAST_RE = re.compile(
    r"(?<![A-Za-z0-9_])(?:\*\s*\(\s*(?:const\s+|volatile\s+)?"
    r"(u8|s8|u16|s16|bool|char|byte|sbyte|uchar|ushort|word|undefined1|undefined2|undefined\s*\*|undefined)"
    r"\s*(\*+)\s*\)|\bM8\s*(?=\())"
)
_M8_DIRECTIVE_RE = re.compile(r"^[ \t]*#(?:define\s+M8\([^\n]*|undef\s+M8\b[^\n]*);?[ \t]*$", re.M)
_GLOBAL_ADDR_RHS_RE = re.compile(r"(=[ \t]*)&(g_[A-Za-z0-9_]+)\b(?!\s*\[)")
_SEC_SUB_RE = re.compile(r"\(([A-Za-z_]\w*)\s*\^\s*0xff\)\s*\+\s*([A-Za-z_]\w*)\s*\+\s*(?:'\\x01'|1\b)")
_SEC_BORROW_RE = re.compile(
    r"!\s*\(\s*\(\s*u8\s*\)\s*\(\s*\(\s*\(\s*u16\s*\)\s*\(\s*u8\s*\)\s*\(\s*([A-Za-z_]\w*)\s*\^\s*0xff\s*\)"
    r"\s*\+\s*\(\s*u8\s*\)\s*\(\s*([A-Za-z_]\w*)\s*\)\s*\)\s*>>\s*8\s*\)\s*\)"
)


def _fix_sec_adc_borrow(code: str) -> str:
    sec_pairs = set(_SEC_SUB_RE.findall(code))
    if not sec_pairs:
        return code
    return _SEC_BORROW_RE.sub(
        lambda m: f"((u8)({m.group(2)}) < (u8)({m.group(1)}))" if (m.group(1), m.group(2)) in sec_pairs else m.group(0),
        code,
    )


def _helper_type(raw_type: str | None, stars: str = "*") -> str:
    if not raw_type:
        return "u8"
    if len(stars.strip()) >= 2:
        return "u16"
    t = re.sub(r"\s+", " ", raw_type.strip()).lower()
    if t in ("s8", "sbyte", "char"):
        return "s8"
    if t in ("u16", "ushort", "word", "undefined2", "undefined *", "s16"):
        return "u16"
    return "u8"


def lower_in_reg_state(code: str) -> tuple[str, list[str]]:
    """Strip fake local in_* register declarations and bind to persistent g_cpu_regs fields."""
    seen = sorted(set(_IN_TOK_RE.findall(mask_non_code(code))))
    if not seen:
        return code, []
    code = _IN_DECL_RE.sub("", code)
    masked = mask_non_code(code)
    out, pos = [], 0
    for m in _IN_TOK_RE.finditer(masked):
        if m.start() >= pos:
            out.append(code[pos:m.start()] + _IN_REG_MAP[m.group(1)])
            pos = m.end()
    out.append(code[pos:])
    return "".join(out), seen


def _extract_deref_operand(code: str, after_cast: int) -> tuple[str, int] | None:
    i, n = after_cast, len(code)
    while i < n and code[i].isspace():
        i += 1
    if i >= n:
        return None
    start = i
    pos = i
    while pos < n and code[pos] == "(":
        end = match_fwd(code, pos, "(", ")")
        if end < 0:
            return None
        inner = re.sub(r"\s+", " ", code[pos + 1:end].strip())
        nxt = end + 1
        while nxt < n and code[nxt].isspace():
            nxt += 1
        if _CAST_INNER_RE.match(inner) and nxt < n and (code[nxt] == "(" or code[nxt].isalpha() or code[nxt] == "_"):
            pos = nxt
            continue
        return code[start:end + 1].strip(), end + 1
    m = re.match(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*|\[[^\]]+\])*", code[pos:])
    if not m:
        return None
    return code[start:pos + m.end()].strip(), pos + m.end()


def _find_stmt_semi(code: str, masked: str, start: int) -> int:
    depth, n, i = 0, len(code), start
    while i < n:
        ch = masked[i]
        if ch in "([":
            depth += 1
        elif ch in ")]":
            if depth == 0:
                return -1
            depth -= 1
        elif ch in "{}" and depth == 0:
            return -1
        elif ch in ";)" and depth == 0:
            return i
        i += 1
    return -1


def lower_mem_derefs(code: str, g_addrs: dict[str, int]) -> str:
    """Lower all raw *(T *)(expr) and M8(expr) accesses into clean nes_mem_read/write_* calls."""
    code = _M8_DIRECTIVE_RE.sub("", code)
    masked = mask_non_code(code)
    out, pos = [], 0
    for m in _GLOBAL_ADDR_RHS_RE.finditer(masked):
        nm = m.group(2)
        if m.start() >= pos and nm in g_addrs:
            out.append(code[pos:m.start()] + f"{m.group(1)}(u16)0x{g_addrs[nm]:04x}u")
            pos = m.end()
    code = "".join(out) + code[pos:]

    for _ in range(256):
        masked = mask_non_code(code)
        matches = list(_DEREF_CAST_RE.finditer(masked))
        if not matches:
            break
        replaced = False
        for m in matches:
            op = _extract_deref_operand(code, m.end())
            if op is None:
                continue
            addr_expr, end_pos = op
            if _DEREF_CAST_RE.search(addr_expr):
                continue
            sfx = _helper_type(m.group(1), m.group(2) or "*")
            j = end_pos
            while j < len(code) and code[j].isspace():
                j += 1
            if j < len(code) and code[j] == "=" and code[j:j + 2] != "==":
                semi = _find_stmt_semi(code, masked, j + 1)
                if semi < 0:
                    continue
                rhs = code[j + 1:semi].strip()
                if _DEREF_CAST_RE.search(mask_non_code(rhs)):
                    continue
                call = f"nes_mem_write_{sfx}((u16)({addr_expr}), ({sfx})({rhs}))"
                code = code[:m.start()] + call + code[semi:]
            else:
                call = f"nes_mem_read_{sfx}((u16)({addr_expr}))"
                code = code[:m.start()] + call + code[end_pos:]
            replaced = True
            break
        if not replaced:
            break
    return _fix_sec_adc_borrow(code)
