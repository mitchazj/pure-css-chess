"""Stage 6: human move validation and legal-move dots."""
from ..config import DIRS, vflip
from ..state import reg_prop


def emit_props() -> list[str]:
    props = [
        reg_prop("--h-active", 0),
        reg_prop("--click-new", 0),
        reg_prop("--eval-sel", -1),
        reg_prop("--sel-n", -1),
        reg_prop("--sel-r", -1),
        reg_prop("--sel-c", -1),
        reg_prop("--sel-pc", 0),
        reg_prop("--sel-pin", 0),
        reg_prop("--sel-p1", 0),
        reg_prop("--sel-d3", 0),
        reg_prop("--sel-d4", 0),
        # Non-negative slider stop coordinates (0..8) avoid negative style() bug.
        reg_prop("--sel-rn-min", 8),
        reg_prop("--sel-rs-max", 0),
        reg_prop("--sel-cw-min", 8),
        reg_prop("--sel-ce-max", 0),
        reg_prop("--sel-rnw-min", 8),
        reg_prop("--sel-rse-max", 0),
        reg_prop("--sel-rne-min", 8),
        reg_prop("--sel-rsw-max", 0),
        reg_prop("--ep-n", -1),
        reg_prop("--ep-cap-n", -1),
        reg_prop("--ep-hpin", 0),
        reg_prop("--h-can-ck", 0),
        reg_prop("--h-can-cq", 0),
        reg_prop("--inp-n", -1),
        reg_prop("--inp-pc", 0),
        reg_prop("--inp-own", 0),
        reg_prop("--inp-legal", 0),
        reg_prop("--do-hmove", 0),
        reg_prop("--h-has-move", 1),
    ]
    for sq in range(64):
        props.append(reg_prop(f"--vis-lm{sq}", 0, inherits=True))
    return props


def _slider_hit_cond(nsq: int) -> str:
    nr, nc = nsq >> 3, nsq & 7
    d3, d4 = nr - nc, nr + nc
    parts = []
    if nr < 7:
        parts.append(f"(style(--sel-c: {nc}) and style(--sel-r > {nr}) and style(--sel-rn-min <= {nr}))")
    if nr > 0:
        parts.append(f"(style(--sel-c: {nc}) and style(--sel-r < {nr}) and style(--sel-rs-max >= {nr}))")
    if nc < 7:
        parts.append(f"(style(--sel-r: {nr}) and style(--sel-c > {nc}) and style(--sel-cw-min <= {nc}))")
    if nc > 0:
        parts.append(f"(style(--sel-r: {nr}) and style(--sel-c < {nc}) and style(--sel-ce-max >= {nc}))")
    if nr < 7 and nc < 7:
        parts.append(f"(style(--sel-d3: {d3}) and style(--sel-r > {nr}) and style(--sel-rnw-min <= {nr}))")
    if nr > 0 and nc > 0:
        parts.append(f"(style(--sel-d3: {d3}) and style(--sel-r < {nr}) and style(--sel-rse-max >= {nr}))")
    if nr < 7 and nc > 0:
        parts.append(f"(style(--sel-d4: {d4}) and style(--sel-r > {nr}) and style(--sel-rne-min <= {nr}))")
    if nr > 0 and nc < 7:
        parts.append(f"(style(--sel-d4: {d4}) and style(--sel-r < {nr}) and style(--sel-rsw-max >= {nr}))")
    return f"(style(--ev{nsq}: 1) and ({' or '.join(parts)}))"


def emit_fns() -> list[str]:
    fns = [
        # Reachable ray distance: full dist unless own or enemy king.
        """@function --rreach(--ray <integer>) returns <integer> {
  result: if(style(--ray < 24) or (style(--ray >= 32) and style(--ray <= 55)): mod(var(--ray), 8);
             else: calc(mod(var(--ray), 8) - 1));
}""",
    ]

    # Ray-reach lookup for --sel-n, called on slider clicks.
    for dn, dr, dc in DIRS:
        arms = []
        for sq in range(64):
            r, c = sq >> 3, sq & 7
            if 0 <= r + dr < 8 and 0 <= c + dc < 8:
                arms.append(f"style(--sel-n: {sq}): --rreach(var(--r{dn}{sq}))")
        fns.append(f"@function --fsel-{dn}() returns <integer> {{ result: if({'; '.join(arms)}; else: 0); }}")

    for nsq in range(64):
        nr, nc = nsq >> 3, nsq & 7
        d3, d4 = nr - nc, nr + nc

        pin_ok = (
            f"(style(--sel-pin: 0) or (style(--sel-pin: 1) and style(--sel-c: {nc})) or "
            f"(style(--sel-pin: 2) and style(--sel-r: {nr})) or "
            f"(style(--sel-pin: 3) and style(--sel-d3: {d3})) or "
            f"(style(--sel-pin: 4) and style(--sel-d4: {d4})))"
        )

        # Pawn (7)
        p_conds = []
        if nr >= 2:
            p_conds.append(f"(style(--sel-n: {nsq - 8}) and style(--b{nsq}: 0) and style(--ev{nsq}: 1))")
        if nr == 3:
            p_conds.append(f"(style(--sel-n: {nsq - 16}) and style(--b{nsq}: 0) and style(--sel-p1: 0) and style(--ev{nsq}: 1))")
        cfs = []
        if nr >= 2 and nc < 7:
            cfs.append(f"style(--sel-n: {nsq - 7})")
        if nr >= 2 and nc > 0:
            cfs.append(f"style(--sel-n: {nsq - 9})")
        if cfs:
            cf = " or ".join(cfs)
            p_conds.append(f"(({cf}) and style(--pv{nsq} > 0) and style(--ev{nsq}: 1))")
            if nr == 5:
                p_conds.append(f"(({cf}) and style(--ep-n: {nsq}) and style(--ep-hpin: 0) and (style(--ev{nsq}: 1) or style(--ev{nsq - 8}: 1)))")
        pawn_arm = f"style(--sel-pc: 7): if(({' or '.join(p_conds)}) and {pin_ok}: 1; else: 0)" if p_conds else "style(--sel-pc: 7): 0"

        # Knight (8)
        kn_f = [f"style(--sel-n: {(nr+dr)*8+(nc+dc)})" for dr, dc in ((-2,-1),(-2,1),(-1,-2),(-1,2),(1,-2),(1,2),(2,-1),(2,1)) if 0 <= nr+dr < 8 and 0 <= nc+dc < 8]
        knight_arm = f"style(--sel-pc: 8): if(style(--sel-pin: 0) and style(--ev{nsq}: 1) and ({' or '.join(kn_f)}): 1; else: 0)"

        # King (9) + castling
        k_f = [f"style(--sel-n: {(nr+dr)*8+(nc+dc)})" for dr in (-1,0,1) for dc in (-1,0,1) if (dr or dc) and 0 <= nr+dr < 8 and 0 <= nc+dc < 8]
        k_parts = [f"(style(--ea{nsq}: 0) and style(--xr{nsq}: 0) and ({' or '.join(k_f)}))"]
        if nsq == 6:
            k_parts.append("(style(--sel-n: 4) and style(--h-can-ck: 1) and style(--in-check: 0) and style(--b5: 0) and style(--b6: 0) and style(--b7: 10) and style(--ea5: 0) and style(--ea6: 0))")
        elif nsq == 2:
            k_parts.append("(style(--sel-n: 4) and style(--h-can-cq: 1) and style(--in-check: 0) and style(--b3: 0) and style(--b2: 0) and style(--b1: 0) and style(--b0: 10) and style(--ea3: 0) and style(--ea2: 0))")
        king_arm = f"style(--sel-pc: 9): if({' or '.join(k_parts)}: 1; else: 0)"

        r_lo, r_hi = max(0, nr - 2), min(7, nr + 2)
        c_lo, c_hi = max(0, nc - 2), min(7, nc + 2)
        near = f"(style(--sel-r >= {r_lo}) and style(--sel-r <= {r_hi}) and style(--sel-c >= {c_lo}) and style(--sel-c <= {c_hi}))"
        slider_hit = _slider_hit_cond(nsq)

        fns.append(
            f"@function --slm{nsq}() returns <integer> {{ result: if("
            f"style(--b{nsq} >= 7) or style(--b{nsq}: 3): 0; "
            f"style(--sel-pc <= 9): if({near}: if({pawn_arm}; {knight_arm}; {king_arm}; else: 0); else: 0); "
            f"else: if({slider_hit}: 1; else: 0)); }}"
        )

    # Pack 16-bit legal-move masks per board quadrant for spv0/spv1.
    def _flm_sq_expr(nsq: int) -> str:
        nr, nc = nsq >> 3, nsq & 7
        r_lo, r_hi = max(0, nr - 2), min(7, nr + 2)
        c_lo, c_hi = max(0, nc - 2), min(7, nc + 2)
        near = f"(style(--sel-r >= {r_lo}) and style(--sel-r <= {r_hi}) and style(--sel-c >= {c_lo}) and style(--sel-c <= {c_hi}))"
        return (
            f"if(style(--sel-pc >= 10): if({_slider_hit_cond(nsq)}: 1; else: 0); "
            f"style(--b{nsq} < 7) and (not style(--b{nsq}: 3)) and {near}: --slm{nsq}(); else: 0)"
        )

    for q in range(4):
        f_terms, n_terms = [], []
        for k in range(16):
            sq = q * 16 + k
            fsq = vflip(sq)
            fc = _flm_sq_expr(fsq)
            nc_e = _flm_sq_expr(sq)
            f_terms.append(fc if k == 0 else f"({fc}) * {1 << k}")
            n_terms.append(nc_e if k == 0 else f"({nc_e}) * {1 << k}")

        def _q_guard(r_lo: int, r_hi: int) -> str:
            parts = []
            if r_lo - 2 > 0:
                parts.append(f"style(--sel-r < {r_lo - 2})")
            if r_hi + 2 < 7:
                parts.append(f"style(--sel-r > {r_hi + 2})")
            return f"style(--sel-pc <= 9) and ({' or '.join(parts)})" if parts else ""

        fg = _q_guard(6 - 2 * q, 7 - 2 * q)
        ng = _q_guard(2 * q, 2 * q + 1)
        f_body = f"if({fg}: 0; else: calc({' + '.join(f_terms)}))" if fg else f"calc({' + '.join(f_terms)})"
        n_body = f"if({ng}: 0; else: calc({' + '.join(n_terms)}))" if ng else f"calc({' + '.join(n_terms)})"
        fns.append(
            f"@function --flm{q}() returns <integer> {{ result: if(style(--flip-view: 1): {f_body}; else: {n_body}); }}"
        )

    return fns


def emit_engine_decls() -> list[str]:
    decls: list[str] = [
        "--h-active: if(style(--cur-go: 0) and (style(--cur-turn: 0) or style(--ai-enabled: 0)): 1; else: 0);",
        "--click-new: if(style(--stub: 0) and style(--h-active: 1) and style(--input-sq >= 0) and "
        "((not style(--input-sq: var(--cur-last-sq))) or (not style(--input-gen: var(--cur-last-gen)))): 1; else: 0);",
        "--inp-n: if(style(--click-new: 0): -1; style(--flip-view: 1): --vflip(var(--input-sq)); else: var(--input-sq));",
    ]
    decls.append(
        "--inp-pc: if(style(--inp-n < 0): 0; " +
        "; ".join(f"style(--inp-n: {sq}): var(--b{sq})" for sq in range(64)) + "; else: 0);"
    )
    decls += [
        "--inp-own: if(style(--inp-pc >= 7): 1; else: 0);",
        # Evaluate clicked piece immediately so selection and dots latch together.
        "--eval-sel: if(style(--h-active: 0): -1; "
        "style(--click-new: 1) and style(--inp-own: 1): if(style(--input-sq: var(--cur-sel)): -1; else: var(--input-sq)); "
        "else: var(--cur-sel));",
        "--sel-n: if(style(--eval-sel < 0): -1; style(--flip-view: 1): --vflip(var(--eval-sel)); else: var(--eval-sel));",
        "--sel-r: if(style(--sel-n < 0): -1; else: round(down, var(--sel-n) / 8));",
        "--sel-c: if(style(--sel-n < 0): -1; else: mod(var(--sel-n), 8));",
        "--sel-d3: calc(var(--sel-r) - var(--sel-c));",
        "--sel-d4: calc(var(--sel-r) + var(--sel-c));",
        "--ep-n: if(style(--h-active: 0) or style(--cur-ep < 0): -1; style(--flip-view: 1): --vflip(var(--cur-ep)); else: var(--cur-ep));",
        "--ep-cap-n: if(style(--ep-n >= 8): calc(var(--ep-n) - 8); else: -1);",
    ]

    decls.append(
        "--sel-pc: if(style(--sel-n < 0): 0; " +
        "; ".join(f"style(--sel-n: {sq}): var(--b{sq})" for sq in range(64)) + "; else: 0);"
    )
    decls.append(
        "--sel-pin: if(style(--sel-n < 0): 0; " +
        "; ".join(f"style(--sel-n: {sq}): var(--pin{sq})" for sq in range(64)) + "; else: 0);"
    )
    decls.append(
        "--sel-p1: if(style(--sel-n < 0) or style(--sel-n >= 56): 99; " +
        "; ".join(f"style(--sel-n: {sq}): var(--b{sq + 8})" for sq in range(56)) + "; else: 99);"
    )

    ortho_pc = "(style(--sel-pc: 10) or style(--sel-pc: 11))"
    diag_pc = "(style(--sel-pc: 11) or style(--sel-pc: 12))"
    decls += [
        f"--sel-rn-min: if(style(--click-new: 1) and {ortho_pc} and (style(--sel-pin: 0) or style(--sel-pin: 1)): calc(var(--sel-r) - --fsel-n()); else: 8);",
        f"--sel-rs-max: if(style(--click-new: 1) and {ortho_pc} and (style(--sel-pin: 0) or style(--sel-pin: 1)): calc(var(--sel-r) + --fsel-s()); else: 0);",
        f"--sel-cw-min: if(style(--click-new: 1) and {ortho_pc} and (style(--sel-pin: 0) or style(--sel-pin: 2)): calc(var(--sel-c) - --fsel-w()); else: 8);",
        f"--sel-ce-max: if(style(--click-new: 1) and {ortho_pc} and (style(--sel-pin: 0) or style(--sel-pin: 2)): calc(var(--sel-c) + --fsel-e()); else: 0);",
        f"--sel-rnw-min: if(style(--click-new: 1) and {diag_pc} and (style(--sel-pin: 0) or style(--sel-pin: 3)): calc(var(--sel-r) - --fsel-nw()); else: 8);",
        f"--sel-rse-max: if(style(--click-new: 1) and {diag_pc} and (style(--sel-pin: 0) or style(--sel-pin: 3)): calc(var(--sel-r) + --fsel-se()); else: 0);",
        f"--sel-rne-min: if(style(--click-new: 1) and {diag_pc} and (style(--sel-pin: 0) or style(--sel-pin: 4)): calc(var(--sel-r) - --fsel-ne()); else: 8);",
        f"--sel-rsw-max: if(style(--click-new: 1) and {diag_pc} and (style(--sel-pin: 0) or style(--sel-pin: 4)): calc(var(--sel-r) + --fsel-sw()); else: 0);",
    ]

    decls.append(
        "--h-can-ck: if(style(--cur-turn: 0): "
        "if(style(--cur-cst: 1) or style(--cur-cst: 3) or style(--cur-cst: 5) or style(--cur-cst: 7) or "
        "style(--cur-cst: 9) or style(--cur-cst: 11) or style(--cur-cst: 13) or style(--cur-cst: 15): 1; else: 0); "
        "else: if(style(--cur-cst: 4) or style(--cur-cst: 5) or style(--cur-cst: 6) or style(--cur-cst: 7) or "
        "style(--cur-cst: 12) or style(--cur-cst: 13) or style(--cur-cst: 14) or style(--cur-cst: 15): 1; else: 0));"
    )
    decls.append(
        "--h-can-cq: if(style(--cur-turn: 0): "
        "if(style(--cur-cst: 2) or style(--cur-cst: 3) or style(--cur-cst: 6) or style(--cur-cst: 7) or "
        "style(--cur-cst: 10) or style(--cur-cst: 11) or style(--cur-cst: 14) or style(--cur-cst: 15): 1; else: 0); "
        "else: if(style(--cur-cst >= 8): 1; else: 0));"
    )

    ep_conds = []
    for s1 in range(32, 39):
        s2 = s1 + 1
        if (s1 & 7) == 0 or (s2 & 7) == 7:
            continue
        pm = f"((style(--sel-n: {s1}) and style(--ep-cap-n: {s2})) or (style(--sel-n: {s2}) and style(--ep-cap-n: {s1})))"
        e1 = f"(style(--rw{s1} >= 72) and style(--rw{s1} <= 79) and style(--re{s2} >= 32) and style(--re{s2} <= 47))"
        e2 = f"(style(--re{s2} >= 72) and style(--re{s2} <= 79) and style(--rw{s1} >= 32) and style(--rw{s1} <= 47))"
        ep_conds.append(f"({pm} and ({e1} or {e2}))")
    decls.append(f"--ep-hpin: if(style(--ep-n < 0): 0; {' or '.join(ep_conds)}: 1; else: 0);")

    # Read latched spv0/spv1 so legal dots match --vis-sel across frames.
    for sq in range(64):
        reg = "spv0" if sq < 32 else "spv1"
        bit = 1 << (sq % 32)
        latched = f"mod(var(--cur-{reg}), 2)" if bit == 1 else f"mod(round(down, var(--cur-{reg}) / {bit}), 2)"
        decls.append(
            f"--vis-lm{sq}: if(style(--cur-ai-st > 0) or style(--cur-go > 0) or style(--cur-sel < 0): 0; else: {latched});"
        )

    decls.append(
        "--inp-legal: if(style(--click-new: 0) or style(--inp-own: 1) or style(--cur-sel < 0) or style(--inp-n < 0): 0; " +
        "; ".join(f"style(--inp-n: {sq}): --slm{sq}()" for sq in range(64)) + "; else: 0);"
    )
    decls.append("--do-hmove: if(style(--click-new: 1) and style(--inp-own: 0) and style(--inp-legal: 1): 1; else: 0);")

    ep_any = []
    for nsq in range(40, 48):
        c = nsq & 7
        cap = nsq - 8
        p_froms = []
        for s_from, pin_ok in ((nsq - 9, 3) if c > 0 else (None, 0), (nsq - 7, 4) if c < 7 else (None, 0)):
            if s_from is None:
                continue
            s1, s2 = (s_from, cap) if s_from < cap else (cap, s_from)
            hpin = ""
            if (s1 & 7) > 0 and (s2 & 7) < 7:
                e1 = f"(style(--rw{s1} >= 72) and style(--rw{s1} <= 79) and style(--re{s2} >= 32) and style(--re{s2} <= 47))"
                e2 = f"(style(--re{s2} >= 72) and style(--re{s2} <= 79) and style(--rw{s1} >= 32) and style(--rw{s1} <= 47))"
                hpin = f" and (not ({e1} or {e2}))"
            p_froms.append(f"(style(--b{s_from}: 7) and (style(--pin{s_from}: 0) or style(--pin{s_from}: {pin_ok})){hpin})")
        ep_any.append(f"(style(--ep-n: {nsq}) and (style(--ev{nsq}: 1) or style(--ev{cap}: 1)) and ({' or '.join(p_froms)}))")
    decls.append(f"--h-has-move: if(style(--h-active: 0) or style(--cur-sel >= 0) or style(--cur-hchk: 1) or style(--click-new: 1): 1; style(--best-id >= 0) or {' or '.join(ep_any)}: 1; else: 0);")

    return decls
