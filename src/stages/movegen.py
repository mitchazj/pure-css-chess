"""Stage 4: 64-square parallel movegen and 8x8 argmax."""
from ..config import DIRS, KNIGHT_OFFSETS, ORD_BIAS, PV_ORD, PIECE_VAL, PST
from ..state import reg_prop

DIR_TO_AXIS = {"n": 1, "s": 1, "w": 2, "e": 2, "nw": 3, "se": 3, "ne": 4, "sw": 4}


def emit_props() -> list[str]:
    props = [
        reg_prop("--mg-active", 0),
        reg_prop("--mg-is-leaf", 0),
        reg_prop("--mg-leaf-qskip", 0),
        reg_prop("--dk", 0),
        reg_prop("--sdc", 0),
        reg_prop("--dc1", 0),
        reg_prop("--dc2", 0),
        reg_prop("--dc3", 0),
        reg_prop("--dc4", 0),
        reg_prop("--k", 0),
        reg_prop("--isq", 0),
        reg_prop("--smv", 0),
        reg_prop("--st8", 0),
        reg_prop("--mg-ep", -1),
        reg_prop("--mg-ep-hpin", 0),
        reg_prop("--mg-prev-ord", 99999),
        reg_prop("--mg-prev-from", 64),
        reg_prop("--mg-prev-to", 64),
        reg_prop("--mg-prev-mk", 999999),
        reg_prop("--mg-lim-lo", 999999),
        reg_prop("--mg-lim-hi", 999999),
        reg_prop("--mg-pv-id", -1),
        reg_prop("--mg-kl-id", -1),
        reg_prop("--mg-rep-id", 4096),
        reg_prop("--mg-can-ck", 0),
        reg_prop("--mg-can-cq", 0),
        reg_prop("--lim", 999999),
    ]
    for sq in range(64):
        props.append(reg_prop(f"--mk{sq}", -1))
    for g in range(8):
        props.append(reg_prop(f"--gm{g}", -1))

    props += [
        reg_prop("--best-mk", -1),
        reg_prop("--best-g", -1),
        reg_prop("--best-ord", -99999),
        reg_prop("--best-id", -1),
        reg_prop("--best-from", -1),
        reg_prop("--best-to", -1),
        reg_prop("--best-src-pc", 0),
        reg_prop("--best-cap-pc", 0),
        reg_prop("--best-placed", 0),
        reg_prop("--best-delta", 0),
        reg_prop("--best-see", 0),
        reg_prop("--best-iscap", 0),
        reg_prop("--best-ischk", 0),
        reg_prop("--leaf-mate", 0),
        reg_prop("--leaf-delta", 0),
    ]
    return props


def _move_axis(sq: int, to: int) -> int:
    r1, c1 = sq >> 3, sq & 7
    r2, c2 = to >> 3, to & 7
    if c1 == c2:
        return 1
    if r1 == r2:
        return 2
    if r1 - c1 == r2 - c2:
        return 3
    if r1 + c1 == r2 + c2:
        return 4
    return 0


def _direct_chk_call(to: int, after_t: int) -> str:
    """Emit alignment-guarded direct check (+1) and enemy-queen threat (+2)."""
    if after_t == 3:
        return "0"
    tr, tc = to >> 3, to & 7
    o_aln = f"style(--ek-r: {tr}) or style(--ek-c: {tc}) or style(--eq-r: {tr}) or style(--eq-c: {tc})"
    d_aln = f"style(--ek-d3: {tr - tc}) or style(--ek-d4: {tr + tc}) or style(--eq-d3: {tr - tc}) or style(--eq-d4: {tr + tc})"
    if after_t == 4:
        return f"if({o_aln}: --fco{to}(); else: 0)"
    if after_t == 6:
        return f"if({d_aln}: --fcd{to}(); else: 0)"
    if after_t == 5:
        return f"--fcq{to}()"
    if after_t == 2:
        r_lo, r_hi = max(0, tr - 2), min(7, tr + 2)
        c_lo, c_hi = max(0, tc - 2), min(7, tc + 2)
        ek_box = f"(style(--ek-r >= {r_lo}) and style(--ek-r <= {r_hi}) and style(--ek-c >= {c_lo}) and style(--ek-c <= {c_hi}))"
        eq_box = f"(style(--eq-r >= {r_lo}) and style(--eq-r <= {r_hi}) and style(--eq-c >= {c_lo}) and style(--eq-c <= {c_hi}))"
        return f"if({ek_box} or {eq_box}: --fcn{to}(); else: 0)"
    pck = []
    pqa = []
    if tr < 7 and tc > 0:
        pck.append(f"style(--b{to + 7}: 3)")
        pqa.append(f"style(--b{to + 7}: 5)")
    if tr < 7 and tc < 7:
        pck.append(f"style(--b{to + 9}: 3)")
        pqa.append(f"style(--b{to + 9}: 5)")
    if not pck:
        return "0"
    return f"calc(if({' or '.join(pck)}: 1; else: 0) + if({' or '.join(pqa)}: 2; else: 0))"


def _chk_call(to: int, after_t: int) -> str:
    """Emit leaf-guarded direct check (+1) and queen threat (+2); discovered check folds in --ck."""
    dc = _direct_chk_call(to, after_t)
    if dc == "0":
        return "0"
    return f"if(style(--mg-is-leaf: 1): 0; else: {dc})"


def _chk_call_slider(to: int, is_ortho: bool) -> str:
    """Emit slider direct check/queen-attack call; queens delegate to --fcq{to}()."""
    tr, tc = to >> 3, to & 7
    if is_ortho:
        aln = f"style(--ek-r: {tr}) or style(--ek-c: {tc}) or style(--eq-r: {tr}) or style(--eq-c: {tc})"
        fn = f"--fco{to}()"
    else:
        aln = f"style(--ek-d3: {tr - tc}) or style(--ek-d4: {tr + tc}) or style(--eq-d3: {tr - tc}) or style(--eq-d4: {tr + tc})"
        fn = f"--fcd{to}()"
    return f"if(style(--mg-is-leaf: 1): 0; style(--isq: 1): --fcq{to}(); {aln}: {fn}; else: 0)"


def _oa_lazy(to: int, is_king: bool = False, is_pawn_push: bool = False) -> str:
    """Return cached --oa count; pawn pushes add 1 for --ck."""
    if is_king:
        return "0"
    if is_pawn_push:
        return f"calc(var(--oa{to}) + 1)"
    return f"var(--oa{to})"


def _cand_key(sq: int, to: int, t: int, is_promo: bool = False, extra: str = "", castle_bonus: int = 0, skip_b_guard: bool = False, is_pawn_push: bool = False, is_ep: bool = False) -> str:
    after_t = 5 if is_promo else t
    mv_val = 0 if t == 3 else PIECE_VAL[after_t]
    # Use t8=10 for king so king captures order properly.
    t8 = 10 if t == 3 else (PIECE_VAL[t] >> 3)
    pst_d = PST[after_t][to] - PST[t][sq]
    leaf_base = pst_d + (800 if is_promo else 0) + (35 if castle_bonus else 0)
    ord_extra = (700 if is_promo else 0) + (castle_bonus - 35 if castle_bonus else 0)
    hg_e = "0" if t == 3 else (f"calc(var(--hg{sq}) + {ord_extra})" if ord_extra else f"var(--hg{sq})")
    if t == 3 and ord_extra:
        hg_e = f"{ord_extra}"
    cap_e = "100" if is_ep else f"var(--pv{to})"
    dchk_var = None
    if sq not in (0, 7, 56, 63):
        ax = _move_axis(sq, to)
        dchk_var = "var(--dc1)" if ax == 0 else f"var(--dc{ax})"
    direct = _chk_call(to, after_t)
    if dchk_var is None:
        chk_arg = direct
    elif direct == "0":
        chk_arg = dchk_var
    else:
        chk_arg = f"calc({dchk_var} + {direct})"
    call = (
        f"--ck({sq * 64 + to},{to},{cap_e},{leaf_base},{hg_e},{mv_val},{t8},"
        f"var(--ea{to}),{_oa_lazy(to, t == 3, is_pawn_push)},{chk_arg},var(--lim))"
    )
    guards = []
    if not skip_b_guard:
        guards += [f"style(--b{to} < 7)", f"(not style(--b{to}: 3))"]
    if not is_promo and not is_ep:
        guards.append(f"(style(--mg-leaf-qskip: 0) or style(--pv{to} > 0))")
    if t == 3:
        guards += [f"style(--ea{to}: 0)", f"style(--xr{to}: 0)"]
    elif is_ep:
        guards.append(f"(style(--ev{to}: 1) or style(--ev{to - 8}: 1))")
    else:
        guards.append(f"style(--ev{to}: 1)")
    if extra:
        guards.append(extra)
    return f"if({' and '.join(guards)}: {call}; else: -1)" if guards else call


def _cand_key_slider(sq: int, to: int, axis: int, is_ortho: bool) -> str:
    t = 4 if is_ortho else 6
    rb_pst = PST[t][to] - PST[t][sq]
    q_pst = PST[5][to] - PST[5][sq]
    pst_e = f"{rb_pst}" if rb_pst == q_pst else f"if(style(--isq: 1): {q_pst}; else: {rb_pst})"
    direct = _chk_call_slider(to, is_ortho)
    chk_arg = direct if sq in (0, 7, 56, 63) else f"calc(var(--dc{axis}) + {direct})"
    call = (
        f"--ck({sq * 64 + to},{to},var(--pv{to}),{pst_e},var(--hg{sq}),var(--smv),var(--st8),"
        f"var(--ea{to}),{_oa_lazy(to)},{chk_arg},var(--lim))"
    )
    return f"if(style(--ev{to}: 1): {call}; else: -1)"


def _slider_ray_key_full(sq: int, dn: str, is_ortho: bool) -> str:
    """Emit full-ray slider scan stopping at the first blocker."""
    r, c = sq >> 3, sq & 7
    dr, dc = next((dr_, dc_) for name_, dr_, dc_ in DIRS if name_ == dn)
    axis = DIR_TO_AXIS[dn]
    pin_g = f"(style(--pin{sq}: 0) or style(--pin{sq}: {axis}))"

    steps = []
    nr, nc = r + dr, c + dc
    while 0 <= nr < 8 and 0 <= nc < 8:
        steps.append(nr * 8 + nc)
        nr += dr
        nc += dc
    if not steps:
        return "-1"

    # Inside-out chain stops at blocker; qskip skips non-enemy rays.
    rvar = f"--r{dn}{sq}"
    last_to = steps[-1]
    chain = f"if(style(--pv{last_to} > 0) or (style(--b{last_to}: 0) and style(--mg-leaf-qskip: 0)): {_cand_key_slider(sq, last_to, axis, is_ortho)}; else: -1)"
    for to in reversed(steps[:-1]):
        ev_sq = _cand_key_slider(sq, to, axis, is_ortho)
        chain = (
            f"max("
            f"if(style(--pv{to} > 0) or (style(--b{to}: 0) and style(--mg-leaf-qskip: 0)): {ev_sq}; else: -1), "
            f"if(style(--b{to}: 0): {chain}; else: -1))"
        )

    return (
        f"if((not {pin_g}) or style(--b{steps[0]} >= 7) or (style(--mg-leaf-qskip: 1) and (style({rvar} < 8) or style({rvar} > 55))): -1; "
        f"else: {chain})"
    )


def emit_fns() -> list[str]:
    fns = [
        """@function --pval-en(--p <integer>) returns <integer> {
  result: if(style(--p: 0): 0; style(--p: 1): 100; style(--p: 2): 320; style(--p: 4): 500; style(--p: 5): 900; style(--p: 6): 330; else: 0);
}""",
        """@function --pval-own(--p <integer>) returns <integer> {
  result: if(style(--p: 7): 100; style(--p: 8): 320; style(--p: 10): 500; style(--p: 11): 900; style(--p: 12): 330; else: 0);
}""",
        """@function --dock(--mv <integer>, --ea <integer>, --oa <integer>) returns <integer> {
  result: if(style(--ea: 0): 0; style(--oa >= 1): max(0, calc(var(--mv) - var(--ea))); else: var(--mv));
}""",
        f"""@function --ck(--id <integer>, --to <integer>, --cap <integer>, --base <integer>, --hg <integer>, --mv <integer>, --t8 <integer>, --ea <integer>, --oa <integer>, --chk <integer>, --lim <integer>) returns <integer> {{
  --dk: if(style(--mv: 0) or style(--ea: 0): 0; style(--mg-is-leaf: 0) and style(--chk >= 4) and style(--ea < 999): 0; style(--oa >= 2): max(0, calc(var(--mv) - var(--ea))); else: var(--mv));
  --k: calc((clamp(-{ORD_BIAS}, if(
    style(--mg-is-leaf: 1): calc(var(--cap) + var(--base) - var(--dk));
    style(--mg-pv-id: var(--id)): {PV_ORD};
    else: calc(var(--cap) + var(--base) + var(--hg) - var(--dk)
      + if(style(--cap > 0) and style(--cap >= var(--dk)): calc(300 + var(--cap) - var(--t8)); else: 0)
      + if(style(--mg-kl-id: var(--id)): 250; else: 0)
      + if(style(--chk >= 6): 1250; style(--chk: 5): 700; style(--chk: 4): 520; style(--chk: 3) and style(--cap >= var(--dk)): 680; style(--chk: 2) and style(--cap >= var(--dk)): 220; style(--chk: 1) and style(--cap >= var(--dk)): 450; else: 0)
      - if(style(--mg-rep-id: var(--id)): 120; else: 0))
  ), {PV_ORD}) + {ORD_BIAS}) * 64 + var(--to));
  result: if(style(--k < var(--lim)): var(--k); else: -1);
}}""",
    ]

    # Check (+1) and enemy-queen threat (+2) delivery helpers.
    for to in range(64):
        tr, tc = to >> 3, to & 7
        co_r_p = [f"(style(--r{d}{to} >= 24) and style(--r{d}{to} <= 31))" for d, ok in (("w", tc > 0), ("e", tc < 7)) if ok]
        co_c_p = [f"(style(--r{d}{to} >= 24) and style(--r{d}{to} <= 31))" for d, ok in (("n", tr > 0), ("s", tr < 7)) if ok]
        qo_r_p = [f"(style(--r{d}{to} >= 40) and style(--r{d}{to} <= 47))" for d, ok in (("w", tc > 0), ("e", tc < 7)) if ok]
        qo_c_p = [f"(style(--r{d}{to} >= 40) and style(--r{d}{to} <= 47))" for d, ok in (("n", tr > 0), ("s", tr < 7)) if ok]
        cd_3_p = [f"(style(--r{d}{to} >= 24) and style(--r{d}{to} <= 31))" for d, ok in (("nw", tr > 0 and tc > 0), ("se", tr < 7 and tc < 7)) if ok]
        cd_4_p = [f"(style(--r{d}{to} >= 24) and style(--r{d}{to} <= 31))" for d, ok in (("ne", tr > 0 and tc < 7), ("sw", tr < 7 and tc > 0)) if ok]
        qd_3_p = [f"(style(--r{d}{to} >= 40) and style(--r{d}{to} <= 47))" for d, ok in (("nw", tr > 0 and tc > 0), ("se", tr < 7 and tc < 7)) if ok]
        qd_4_p = [f"(style(--r{d}{to} >= 40) and style(--r{d}{to} <= 47))" for d, ok in (("ne", tr > 0 and tc < 7), ("sw", tr < 7 and tc > 0)) if ok]
        co_r = f"(style(--ek-r: {tr}) and ({' or '.join(co_r_p)}))"
        co_c = f"(style(--ek-c: {tc}) and ({' or '.join(co_c_p)}))"
        qo_r = f"(style(--eq-r: {tr}) and ({' or '.join(qo_r_p)}))"
        qo_c = f"(style(--eq-c: {tc}) and ({' or '.join(qo_c_p)}))"
        cd_parts = []
        qd_parts = []
        if cd_3_p:
            cd_parts.append(f"(style(--ek-d3: {tr - tc}) and ({' or '.join(cd_3_p)}))")
            qd_parts.append(f"(style(--eq-d3: {tr - tc}) and ({' or '.join(qd_3_p)}))")
        if cd_4_p:
            cd_parts.append(f"(style(--ek-d4: {tr + tc}) and ({' or '.join(cd_4_p)}))")
            qd_parts.append(f"(style(--eq-d4: {tr + tc}) and ({' or '.join(qd_4_p)}))")
        cn_k = [f"style(--ek-sq: {(tr+dr)*8+(tc+dc)})" for dr, dc in KNIGHT_OFFSETS if 0 <= tr+dr < 8 and 0 <= tc+dc < 8]
        cn_q = [f"style(--eq-sq: {(tr+dr)*8+(tc+dc)})" for dr, dc in KNIGHT_OFFSETS if 0 <= tr+dr < 8 and 0 <= tc+dc < 8]
        fns.append(
            f"@function --fco{to}() returns <integer> {{ result: calc("
            f"if({co_r} or {co_c}: 1; else: 0) + "
            f"if((not style(--eq-sq: {to})) and ({qo_r} or {qo_c}): 2; else: 0)); }}"
        )
        fns.append(
            f"@function --fcd{to}() returns <integer> {{ result: calc("
            f"if({' or '.join(cd_parts)}: 1; else: 0) + "
            f"if((not style(--eq-sq: {to})) and ({' or '.join(qd_parts)}): 2; else: 0)); }}"
        )
        fns.append(
            f"@function --fcn{to}() returns <integer> {{ result: calc("
            f"if({' or '.join(cn_k)}: 1; else: 0) + "
            f"if({' or '.join(cn_q)}: 2; else: 0)); }}"
        )
        o_aln = f"style(--ek-r: {tr}) or style(--ek-c: {tc}) or style(--eq-r: {tr}) or style(--eq-c: {tc})"
        d_aln = f"style(--ek-d3: {tr - tc}) or style(--ek-d4: {tr + tc}) or style(--eq-d3: {tr - tc}) or style(--eq-d4: {tr + tc})"
        fns.append(
            f"@function --fcq{to}() returns <integer> {{ result: calc("
            f"if({o_aln}: --fco{to}(); else: 0) + "
            f"if({d_aln}: --fcd{to}(); else: 0)); }}"
        )

    # Rank argmax winners; higher square breaks --mk ties.
    for g in range(8):
        base = g * 8
        arms_f = "; ".join(f"style(--mk{base + k}: var(--best-mk)): {base + k}" for k in range(7, -1, -1))
        fns.append(f"@function --wg{g}() returns <integer> {{ result: if({arms_f}; else: -1); }}")

    # Lazy helpers for winning-move delta, SEE, check.
    pst_from = "; ".join(
        f"style(--best-from: {sq}): if(" +
        "; ".join(f"style(--best-src-pc: {t + 6}): {PST[t][sq]}" for t in range(1, 7)) + "; else: 0)"
        for sq in range(64)
    )
    pst_to = "; ".join(
        f"style(--best-to: {sq}): if(" +
        "; ".join(f"style(--best-placed: {t + 6}): {PST[t][sq]}" for t in range(1, 7)) + "; else: 0)"
        for sq in range(64)
    )
    dock_to = "; ".join(
        f"style(--best-to: {sq}): --dock(--pval-own(var(--best-placed)), var(--ea{sq}), "
        f"if(style(--ea{sq}: 0): 0; style(--best-src-pc: 7) and style(--best-cap-pc: 0): var(--oa{sq}); else: max(0, calc(var(--oa{sq}) - 1))))"
        for sq in range(64)
    )
    chk_arms = []
    for to in range(64):
        per_t_parts = []
        for t in (1, 2, 4, 5, 6):
            dc_call = _direct_chk_call(to, t)
            if dc_call != "0":
                per_t_parts.append(f"style(--best-placed: {t + 6}): {dc_call}")
        chk_arms.append(f"style(--best-to: {to}): min(1, if({'; '.join(per_t_parts)}; else: 0))")
    dchk_from = "; ".join(f"style(--best-from: {sq}): --sdchk{sq}()" for sq in range(64) if sq not in (0, 7, 56, 63))

    fns.append(
        "@function --f-dchk-ok(--dc <integer>, --fc <integer>, --tc <integer>, --fr <integer>, --tr <integer>, "
        "--fd3 <integer>, --td3 <integer>, --fd4 <integer>, --td4 <integer>) returns <integer> { result: if("
        "style(--dc: 0): 0; "
        "style(--dc: 1) and style(--fc: var(--tc)): 0; "
        "style(--dc: 2) and style(--fr: var(--tr)): 0; "
        "style(--dc: 3) and style(--fd3: var(--td3)): 0; "
        "style(--dc: 4) and style(--fd4: var(--td4)): 0; "
        "else: 1); }"
    )
    fns.append(
        "@function --f-best-dchk(--dc <integer>, --fr <integer>, --fc <integer>, --tr <integer>, --tc <integer>) returns <integer> { "
        "result: --f-dchk-ok(var(--dc), var(--fc), var(--tc), var(--fr), var(--tr), "
        "calc(var(--fr) - var(--fc)), calc(var(--tr) - var(--tc)), calc(var(--fr) + var(--fc)), calc(var(--tr) + var(--tc))); }"
    )

    fns.append(
        f"@function --f-best-delta() returns <integer> {{ result: calc("
        f"--pval-en(var(--best-cap-pc)) + "
        f"if(style(--best-src-pc: 7) and style(--best-to: var(--mg-ep)) and style(--mg-ep >= 40): 100; else: 0) + "
        f"if(style(--best-src-pc: 7) and style(--best-to >= 56): 800; else: 0) + "
        f"if(style(--best-src-pc: 9) and style(--best-from: 4) and (style(--best-to: 6) or style(--best-to: 2)): 35; else: 0) + "
        f"if({pst_to}; else: 0) - if({pst_from}; else: 0)); }}"
    )
    fns.append(
        f"@function --f-best-see() returns <integer> {{ result: calc(var(--best-delta) - if({dock_to}; else: 0)); }}"
    )
    fns.append(
        f"@function --f-best-ischk() returns <integer> {{ result: max("
        f"--f-best-dchk(if({dchk_from}; else: 0), round(down, var(--best-from) / 8), mod(var(--best-from), 8), round(down, var(--best-to) / 8), mod(var(--best-to), 8)), "
        f"if({'; '.join(chk_arms)}; else: 0)); }}"
    )

    # Per-square movegen functions; compute local --lim, --sdc/--dc*, and queen params once.
    for sq in range(64):
        r, c = sq >> 3, sq & 7
        lim_decl = f"--lim: if(style(--mg-prev-from > {sq}): var(--mg-lim-hi); else: var(--mg-lim-lo));"
        sdc_base = (
            "" if sq in (0, 7, 56, 63) else
            f" --sdc: if(style(--mg-is-leaf: 1) or style(--ek-sq < 0): 0; "
            f"style(--ek-c: {c}) or style(--ek-r: {r}) or style(--ek-d3: {r - c}) or style(--ek-d4: {r + c}): --sdchk{sq}(); else: 0);"
        )
        def _dc_axes(axes: tuple[int, ...]) -> str:
            if not sdc_base:
                return ""
            parts = [sdc_base]
            for ax in axes:
                if ax == 0:
                    parts.append(" --dc1: if(style(--sdc > 0): 4; else: 0);")
                else:
                    parts.append(f" --dc{ax}: if(style(--sdc > 0) and (not style(--sdc: {ax})): 4; else: 0);")
            return "".join(parts)

        q_ortho = f"--isq: if(style(--b{sq}: 11): 1; else: 0); --smv: if(style(--isq: 1): 900; else: 500); --st8: if(style(--isq: 1): 112; else: 62);"
        q_diag = f"--isq: if(style(--b{sq}: 11): 1; else: 0); --smv: if(style(--isq: 1): 900; else: 330); --st8: if(style(--isq: 1): 112; else: 41);"
        ro_e = f"max({', '.join(_slider_ray_key_full(sq, d, True) for d in ('n', 's', 'w', 'e'))})"
        rd_e = f"max({', '.join(_slider_ray_key_full(sq, d, False) for d in ('nw', 'ne', 'sw', 'se'))})"
        fns.append(f"@function --sro{sq}() returns <integer> {{ {lim_decl}{_dc_axes((1, 2))} {q_ortho} result: {ro_e}; }}")
        fns.append(f"@function --srd{sq}() returns <integer> {{ {lim_decl}{_dc_axes((3, 4))} {q_diag} result: {rd_e}; }}")

        if r < 7:
            promo = (r == 6)
            p_axes = [1]
            p_keys = [
                _cand_key(sq, sq + 8, 1, is_promo=promo, skip_b_guard=True, is_pawn_push=True,
                          extra=f"style(--b{sq+8}: 0) and (style(--pin{sq}: 0) or style(--pin{sq}: 1))")
            ]
            if r == 1:
                p_keys.append(_cand_key(sq, sq + 16, 1, skip_b_guard=True, is_pawn_push=True,
                                        extra=f"style(--b{sq+8}: 0) and style(--b{sq+16}: 0) and (style(--pin{sq}: 0) or style(--pin{sq}: 1))"))
            if c > 0:
                p_axes.append(4)
                p_keys.append(_cand_key(sq, sq + 7, 1, is_promo=promo, skip_b_guard=True,
                                        extra=f"style(--pv{sq+7} > 0) and (style(--pin{sq}: 0) or style(--pin{sq}: 4))"))
                if r == 4:
                    p_keys.append(_cand_key(sq, sq + 7, 1, skip_b_guard=True, is_ep=True,
                                            extra=f"style(--mg-ep: {sq+7}) and style(--mg-ep-hpin: 0) and (style(--pin{sq}: 0) or style(--pin{sq}: 4))"))
            if c < 7:
                p_axes.append(3)
                p_keys.append(_cand_key(sq, sq + 9, 1, is_promo=promo, skip_b_guard=True,
                                        extra=f"style(--pv{sq+9} > 0) and (style(--pin{sq}: 0) or style(--pin{sq}: 3))"))
                if r == 4:
                    p_keys.append(_cand_key(sq, sq + 9, 1, skip_b_guard=True, is_ep=True,
                                            extra=f"style(--mg-ep: {sq+9}) and style(--mg-ep-hpin: 0) and (style(--pin{sq}: 0) or style(--pin{sq}: 3))"))
            fns.append(f"@function --sp{sq}() returns <integer> {{ {lim_decl}{_dc_axes(tuple(p_axes))} result: max({', '.join(p_keys)}); }}")

        n_keys = [
            _cand_key(sq, (r + dr) * 8 + (c + dc), 2)
            for dr, dc in KNIGHT_OFFSETS if 0 <= r + dr < 8 and 0 <= c + dc < 8
        ]
        fns.append(f"@function --sn{sq}() returns <integer> {{ {lim_decl}{_dc_axes((0,))} result: max({', '.join(n_keys)}); }}")

        k_keys = [
            _cand_key(sq, (r + dr) * 8 + (c + dc), 3)
            for _, dr, dc in DIRS if 0 <= r + dr < 8 and 0 <= c + dc < 8
        ]
        if sq == 4:
            k_keys.append(_cand_key(
                4, 6, 3, castle_bonus=40, skip_b_guard=True,
                extra="style(--mg-can-ck: 1) and style(--in-check: 0) and style(--b5: 0) and style(--b6: 0) and style(--b7: 10) and style(--ea5: 0)"
            ))
            k_keys.append(_cand_key(
                4, 2, 3, castle_bonus=40, skip_b_guard=True,
                extra="style(--mg-can-cq: 1) and style(--in-check: 0) and style(--b3: 0) and style(--b2: 0) and style(--b1: 0) and style(--b0: 10) and style(--ea3: 0)"
            ))
        fns.append(f"@function --sk{sq}() returns <integer> {{ {lim_decl}{_dc_axes((1, 2, 3, 4))} result: max({', '.join(k_keys)}); }}")

    return fns


def emit_engine_decls() -> list[str]:
    decls: list[str] = [
        "--mg-active: if(style(--cur-ai-st: 2) or (style(--h-active: 1) and style(--cur-sel < 0) and style(--cur-hchk: 0) and style(--click-new: 0)): 1; else: 0);",
        "--mg-leaf-qskip: if(style(--mg-is-leaf: 1) and style(--in-check: 0): 1; else: 0);",
        f"--mg-prev-mk: if(style(--mg-is-leaf: 1) or style(--mg-prev-ord >= 90000): 999999; else: calc((var(--mg-prev-ord) + {ORD_BIAS}) * 64 + var(--mg-prev-to)));",
        "--mg-lim-lo: var(--mg-prev-mk);",
        "--mg-lim-hi: if(style(--mg-is-leaf: 1) or style(--mg-prev-ord >= 90000): 999999; else: calc(var(--mg-prev-mk) + 1));",
    ]

    for sq in range(64):
        r = sq >> 3
        pawn_call = f"--sp{sq}()" if r < 7 else "-1"
        decls.append(
            f"--mk{sq}: if(style(--mg-active: 0) or style(--b{sq} < 7): -1; "
            f"style(--b{sq}: 7): {pawn_call}; "
            f"style(--b{sq}: 8): if(style(--pin{sq}: 0): --sn{sq}(); else: -1); "
            f"style(--b{sq}: 9): --sk{sq}(); "
            f"style(--b{sq}: 10): --sro{sq}(); style(--b{sq}: 12): --srd{sq}(); "
            f"else: max(--sro{sq}(), --srd{sq}()));"
        )

    # 8x8 max() argmax; reverse scan breaks rank ties.
    for g in range(8):
        decls.append(f"--gm{g}: max({', '.join(f'var(--mk{g * 8 + k})' for k in range(8))});")
    decls.append(f"--best-mk: max({', '.join(f'var(--gm{g})' for g in range(8))});")
    decls.append(
        "--best-g: if(style(--best-mk < 0): -1; " +
        "; ".join(f"style(--gm{g}: var(--best-mk)): {g}" for g in range(7, -1, -1)) +
        "; else: -1);"
    )
    decls.append(
        "--best-from: if(style(--best-g < 0): -1; " +
        "; ".join(f"style(--best-g: {g}): --wg{g}()" for g in range(8)) +
        "; else: -1);"
    )
    decls.append("--best-to: if(style(--best-mk < 0): -1; else: mod(var(--best-mk), 64));")
    decls.append(f"--best-ord: if(style(--best-mk < 0): -99999; else: calc(round(down, var(--best-mk) / 64) - {ORD_BIAS}));")
    decls.append("--best-id: if(style(--best-from < 0): -1; else: calc(var(--best-from) * 64 + var(--best-to)));")

    decls.append(
        "--best-src-pc: if(style(--best-from < 0): 0; " +
        "; ".join(f"style(--best-from: {sq}): var(--b{sq})" for sq in range(64)) + "; else: 0);"
    )
    decls.append(
        "--best-cap-pc: if(style(--best-to < 0): 0; " +
        "; ".join(f"style(--best-to: {sq}): var(--b{sq})" for sq in range(64)) + "; else: 0);"
    )
    # Detect horizontal rank-4 pin exposed by root en passant.
    ep_mg_conds = []
    for s1 in range(32, 39):
        s2 = s1 + 1
        if (s1 & 7) == 0 or (s2 & 7) == 7:
            continue
        pm = f"((style(--b{s1}: 7) and style(--mg-ep: {s2 + 8})) or (style(--b{s2}: 7) and style(--mg-ep: {s1 + 8})))"
        e1 = f"(style(--rw{s1} >= 72) and style(--rw{s1} <= 79) and style(--re{s2} >= 32) and style(--re{s2} <= 47))"
        e2 = f"(style(--re{s2} >= 72) and style(--re{s2} <= 79) and style(--rw{s1} >= 32) and style(--rw{s1} <= 47))"
        ep_mg_conds.append(f"({pm} and ({e1} or {e2}))")
    decls.append(f"--mg-ep-hpin: if(style(--mg-ep < 40) or style(--mg-ep > 47): 0; {' or '.join(ep_mg_conds)}: 1; else: 0);")

    decls.append("--best-placed: if(style(--best-src-pc: 7) and style(--best-to >= 56): 11; else: var(--best-src-pc));")
    decls.append("--best-delta: if(style(--best-id < 0): 0; else: --f-best-delta());")
    decls.append("--best-see: if(style(--best-id < 0): 0; style(--best-src-pc: 9): var(--best-delta); else: --f-best-see());")
    decls.append(
        "--best-iscap: if(style(--best-cap-pc > 0) or (style(--best-src-pc: 7) and style(--best-to >= 56)) "
        "or (style(--best-src-pc: 7) and style(--best-to: var(--mg-ep)) and style(--mg-ep >= 40)): 1; else: 0);"
    )
    decls.append("--best-ischk: if(style(--best-id < 0) or style(--mg-is-leaf: 1): 0; else: --f-best-ischk());")

    decls.append("--leaf-mate: if(style(--mg-is-leaf: 1) and style(--in-check > 0) and style(--best-id < 0): 1; else: 0);")
    decls.append(
        "--leaf-delta: if(style(--mg-is-leaf: 0): 0; "
        "style(--in-check > 0): calc(var(--best-see) - if(style(--best-from: var(--h1-sq)): var(--h2-val); else: var(--h1-val))); "
        "style(--best-iscap: 1): max(calc(0 - var(--h2-val)), calc(var(--best-see) - if(style(--best-from: var(--h1-sq)): var(--h2-val); else: var(--h1-val)))); "
        "else: calc(0 - var(--h2-val)));"
    )

    return decls
