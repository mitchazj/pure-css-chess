"""Stage 1: search-stack board overlay and mover-down perspective normalization."""
from ..config import vflip
from ..state import reg_prop


def emit_props() -> list[str]:
    props = [
        reg_prop("--m0f", -1), reg_prop("--m0t", -1), reg_prop("--m0p", 0),
        reg_prop("--m0rkf", -1), reg_prop("--m0rkt", -1), reg_prop("--m0epc", -1),
        reg_prop("--m1f", -1), reg_prop("--m1t", -1), reg_prop("--m1p", 0),
        reg_prop("--m1rkf", -1), reg_prop("--m1rkt", -1),
        reg_prop("--m2f", -1), reg_prop("--m2t", -1), reg_prop("--m2p", 0),
        reg_prop("--m3f", -1), reg_prop("--m3t", -1), reg_prop("--m3p", 0),
        reg_prop("--flip-view", 0),
        reg_prop("--sys-active", 1),
    ]
    for sq in range(64):
        props.append(reg_prop(f"--b{sq}", 0))
    return props


def emit_fns() -> list[str]:
    fns = [
        """@function --cswap(--p <integer>) returns <integer> {
  result: if(style(--p: 0): 0; style(--p <= 6): calc(var(--p) + 6); else: calc(var(--p) - 6));
}""",
        """@function --vflip(--sq <integer>) returns <integer> {
  result: calc((7 - round(down, var(--sq) / 8)) * 8 + mod(var(--sq), 8));
}""",
    ]
    for sq in range(64):
        m1_extra = f"style(--m1rkt: {sq}): 4; style(--m1rkf: {sq}): 0; " if sq in (56, 59, 61, 63) else ""
        m0_extra = ""
        if sq in (0, 3, 5, 7):
            m0_extra += f"style(--m0rkt: {sq}): 10; style(--m0rkf: {sq}): 0; "
        if 32 <= sq <= 39:
            m0_extra += f"style(--m0epc: {sq}): 0; "
        fns.append(
            f"@function --frb{sq}() returns <integer> {{ result: if("
            f"style(--m3t: {sq}): var(--m3p); style(--m3f: {sq}): 0; "
            f"style(--m2t: {sq}): var(--m2p); style(--m2f: {sq}): 0; "
            f"style(--m1t: {sq}): var(--m1p); style(--m1f: {sq}): 0; {m1_extra}"
            f"style(--m0t: {sq}): var(--m0p); style(--m0f: {sq}): 0; {m0_extra}"
            f"else: var(--cur-s{sq})); }}"
        )
    return fns


def emit_engine_decls() -> list[str]:
    decls = [
        "--m0f: if(style(--cur-ai-st: 2) and style(--cur-sd >= 1): round(down, var(--cur-m0) / 64); else: -1);",
        "--m0t: if(style(--cur-ai-st: 2) and style(--cur-sd >= 1): mod(var(--cur-m0), 64); else: -1);",
        "--m0p: var(--cur-mp0);",
        "--m0rkf: if(style(--m0p: 9) and style(--m0f: 4) and style(--m0t: 6): 7; style(--m0p: 9) and style(--m0f: 4) and style(--m0t: 2): 0; else: -1);",
        "--m0rkt: if(style(--m0p: 9) and style(--m0f: 4) and style(--m0t: 6): 5; style(--m0p: 9) and style(--m0f: 4) and style(--m0t: 2): 3; else: -1);",
        "--m0epc: if(style(--cur-ai-st: 2) and style(--cur-sd >= 1) and style(--m0p: 7) and style(--m0t: var(--cur-ep)) and style(--cur-ep >= 40) and style(--cur-ep <= 47): calc(var(--cur-ep) - 8); else: -1);",

        "--m1f: if(style(--cur-ai-st: 2) and style(--cur-sd >= 2): --vflip(round(down, var(--cur-m1) / 64)); else: -1);",
        "--m1t: if(style(--cur-ai-st: 2) and style(--cur-sd >= 2): --vflip(mod(var(--cur-m1), 64)); else: -1);",
        # Inline swap avoids re-entering --cswap() cycle during --b resolution.
        "--m1p: if(style(--cur-mp1: 0): 0; style(--cur-mp1 <= 6): calc(var(--cur-mp1) + 6); else: calc(var(--cur-mp1) - 6));",
        "--m1rkf: if(style(--m1p: 3) and style(--m1f: 60) and style(--m1t: 62): 63; style(--m1p: 3) and style(--m1f: 60) and style(--m1t: 58): 56; else: -1);",
        "--m1rkt: if(style(--m1p: 3) and style(--m1f: 60) and style(--m1t: 62): 61; style(--m1p: 3) and style(--m1f: 60) and style(--m1t: 58): 59; else: -1);",

        "--m2f: if(style(--cur-ai-st: 2) and style(--cur-sd >= 3): round(down, var(--cur-m2) / 64); else: -1);",
        "--m2t: if(style(--cur-ai-st: 2) and style(--cur-sd >= 3): mod(var(--cur-m2), 64); else: -1);",
        "--m2p: var(--cur-mp2);",

        "--m3f: if(style(--cur-ai-st: 2) and style(--cur-sd >= 4): --vflip(round(down, var(--cur-m3) / 64)); else: -1);",
        "--m3t: if(style(--cur-ai-st: 2) and style(--cur-sd >= 4): --vflip(mod(var(--cur-m3), 64)); else: -1);",
        "--m3p: if(style(--cur-mp3: 0): 0; style(--cur-mp3 <= 6): calc(var(--cur-mp3) + 6); else: calc(var(--cur-mp3) - 6));",

        "--flip-view: if(style(--cur-turn: 0): 1; style(--cur-ai-st: 2) and (style(--cur-sd: 1) or style(--cur-sd: 3)): 1; else: 0);",
        "--sys-active: if(style(--cur-ai-st > 0) or style(--click-new: 1) or (style(--cur-sel < 0) and style(--cur-hchk: 0)): 1; else: 0);",
    ]

    # Normalized board squares; overridden to 0 on stub frames.
    for sq in range(64):
        fsq = vflip(sq)
        decls.append(
            f"--b{sq}: if(style(--sys-active: 0): 0; "
            f"style(--cur-ai-st: 2): if(style(--flip-view: 0): --frb{sq}(); else: --cswap(--frb{fsq}())); "
            f"style(--flip-view: 0): var(--cur-s{sq}); "
            f"else: --cswap(var(--cur-s{fsq})));"
        )

    return decls
