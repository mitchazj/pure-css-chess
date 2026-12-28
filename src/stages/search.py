"""Stage 5: 5-ply alpha-beta search FSM and evaluation."""
from ..config import W3, W5, CK_CAPS, MAX_TICKS, PIECE_VAL, PST, vflip
from ..state import reg_prop


def emit_props() -> list[str]:
    props = [
        reg_prop("--root-ev", 0),
        reg_prop("--our-mat", 0),
        reg_prop("--en-mat", 0),
        reg_prop("--mop-bonus", 0),
        reg_prop("--leaf-has-q", 0),
        reg_prop("--leaf-extra", 0),

        reg_prop("--sd-co", 99999),
        reg_prop("--sd-ci", 4096),
        reg_prop("--sd-al", -15000),
        reg_prop("--sd-be", 15000),
        reg_prop("--sd-bs", -99999),
        reg_prop("--sd-cn", 0),
        reg_prop("--sd-ev", 0),
        reg_prop("--sd-kl", -1),

        reg_prop("--iter-m1", 2),
        reg_prop("--iter-m2", 1),
        reg_prop("--rfp-be-d", 24000),
        reg_prop("--rfp-ev-d", -15350),
        reg_prop("--lmr-ev-d", -15150),
        reg_prop("--p0-v-raw", 0),
        reg_prop("--p0-imp-d", -1),
        reg_prop("--p0-drop-d", 1),
        reg_prop("--en-p400", 400),
        reg_prop("--our-p400", 400),
        reg_prop("--s-act", 0),
        reg_prop("--s-pop-v", 0),
        reg_prop("--s-pop-from", 0),

        reg_prop("--s-final-sd", 0),
        reg_prop("--s-finish-iter", 0),
        reg_prop("--s-promote-5", 0),
        reg_prop("--s-done-all", 0),
        reg_prop("--s-commit-id", -1),
        reg_prop("--s-commit-sc", -99999),
    ]
    for p in range(4):
        props += [
            reg_prop(f"--p{p}-hit", 0),
            reg_prop(f"--p{p}-v", 0),
            reg_prop(f"--p{p}-ill-d", -1),
            reg_prop(f"--p{p}-ill", 0),
            reg_prop(f"--p{p}-cn", 0),
            reg_prop(f"--p{p}-bs", -99999),
            reg_prop(f"--p{p}-al", -15000),
            reg_prop(f"--p{p}-cut-d", -1),
            reg_prop(f"--p{p}-cut", 0),
            reg_prop(f"--p{p}-mate-d", 1),
            reg_prop(f"--p{p}-done", 0),
            reg_prop(f"--p{p}-cap", 2),
            reg_prop(f"--p{p}-ret", -99999),
        ]
    return props


def emit_fns() -> list[str]:
    ev_terms = []
    for sq in range(64):
        fsq = vflip(sq)
        arms = []
        for t in (1, 2, 3, 4, 5, 6):
            pv = 0 if t == 3 else PIECE_VAL[t]
            arms.append(f"style(--cur-s{sq}: {t + 6}): {pv + PST[t][sq]}")
            arms.append(f"style(--cur-s{sq}: {t}): {-(pv + PST[t][fsq])}")
        ev_terms.append(f"if({'; '.join(arms)}; else: 0)")

    our_m = [f"if(style(--b{sq} >= 7) and (not style(--b{sq}: 9)): --pval-own(var(--b{sq})); else: 0)" for sq in range(64)]
    en_m = [f"if(style(--b{sq} >= 1) and style(--b{sq} <= 6) and (not style(--b{sq}: 3)): --pval-en(var(--b{sq})); else: 0)" for sq in range(64)]

    # Queen presence switches king eval between shield and centralization.
    q_conds = " or ".join(f"style(--b{sq}: 5) or style(--b{sq}: 11)" for sq in range(64))

    own_b = " + ".join(f"if(style(--b{sq}: 12): 1; else: 0)" for sq in range(64))
    en_b = " + ".join(f"if(style(--b{sq}: 6): 1; else: 0)" for sq in range(64))

    # File pawn checks cover ranks 1..6 for rook bonuses.
    file_no_own_p = [
        "(not (" + " or ".join(f"style(--b{r * 8 + c}: 7)" for r in range(1, 7)) + "))"
        for c in range(8)
    ]
    file_no_en_p = [
        "(not (" + " or ".join(f"style(--b{r * 8 + c}: 1)" for r in range(1, 7)) + "))"
        for c in range(8)
    ]
    pos_terms = []
    for sq in range(64):
        r, c = sq >> 3, sq & 7
        arms = []
        # Own pawn bonus when south ray is clear (<=7).
        if r in (4, 5, 6):
            bonus = {4: 15, 5: 35, 6: 70}[r]
            arms.append(f"style(--b{sq}: 7) and style(--rs{sq} <= 7): {bonus}")
        # Enemy pawn penalty when north ray is clear (<=7).
        if r in (3, 2, 1):
            pen = {3: -15, 2: -35, 1: -70}[r]
            arms.append(f"style(--b{sq}: 1) and style(--rn{sq} <= 7): {pen}")
        arms.append(f"style(--b{sq}: 10) and {file_no_own_p[c]}: 18")
        arms.append(f"style(--b{sq}: 4) and {file_no_en_p[c]}: -18")
        pos_terms.append(f"if({'; '.join(arms)}; else: 0)")

    # King eval: castled pawn shield (middlegame) or centralization (endgame).
    king_mg = (
        "calc("
        "if(style(--ok-sq: 6) or style(--ok-sq: 7): calc("
        "if(style(--b13: 7): 14; else: 0) + if(style(--b14: 7): 20; else: 0) + if(style(--b15: 7): 14; else: 0)); "
        "style(--ok-sq: 1) or style(--ok-sq: 2): calc("
        "if(style(--b8: 7): 14; else: 0) + if(style(--b9: 7): 20; else: 0) + if(style(--b10: 7): 14; else: 0)); else: 0) - "
        "if(style(--ek-sq: 62) or style(--ek-sq: 63): calc("
        "if(style(--b53: 1): 14; else: 0) + if(style(--b54: 1): 20; else: 0) + if(style(--b55: 1): 14; else: 0)); "
        "style(--ek-sq: 57) or style(--ek-sq: 58): calc("
        "if(style(--b48: 1): 14; else: 0) + if(style(--b49: 1): 20; else: 0) + if(style(--b50: 1): 14; else: 0)); else: 0))"
    )
    king_eg = (
        "if(style(--ok-sq < 0) or style(--ek-sq < 0): 0; else: "
        "round(nearest, ((abs(var(--ek-r) - 3.5) + abs(var(--ek-c) - 3.5)) - "
        "(abs(var(--ok-r) - 3.5) + abs(var(--ok-c) - 3.5))) * 30))"
    )

    return [
        f"@function --f-root-ev() returns <integer> {{ result: calc({' + '.join(ev_terms)}); }}",
        f"@function --f-our-mat() returns <integer> {{ result: calc({' + '.join(our_m)}); }}",
        f"@function --f-en-mat() returns <integer> {{ result: calc({' + '.join(en_m)}); }}",
        f"@function --f-leaf-q() returns <integer> {{ result: if({q_conds}: 1; else: 0); }}",
        f"@function --f-leaf-extra() returns <integer> {{ result: calc("
        f"min(1, max(0, calc({own_b} - 1))) * 35 - min(1, max(0, calc({en_b} - 1))) * 35 + "
        f"{' + '.join(pos_terms)} + "
        f"if(style(--leaf-has-q: 1): {king_mg}; else: {king_eg})); }}",
    ]


def emit_engine_decls() -> list[str]:
    decls: list[str] = []

    decls.append("--root-ev: if(style(--cur-ai-st: 1): --f-root-ev(); else: var(--cur-r-ev));")
    decls.append("--our-mat: if(style(--mg-is-leaf: 1): --f-our-mat(); else: 0);")
    decls.append("--en-mat: if(style(--mg-is-leaf: 1): --f-en-mat(); else: 0);")
    decls.append("--leaf-has-q: if(style(--mg-is-leaf: 1): --f-leaf-q(); else: 0);")
    decls.append("--leaf-extra: if(style(--mg-is-leaf: 1): --f-leaf-extra(); else: 0);")
    decls.append("--en-p400: calc(var(--en-mat) + 400);")
    decls.append("--our-p400: calc(var(--our-mat) + 400);")
    decls.append(
        "--mop-bonus: if(style(--mg-is-leaf: 0) or style(--ok-sq < 0) or style(--ek-sq < 0): 0; "
        "style(--our-mat >= var(--en-p400)): "
        "calc(round(nearest, (abs(var(--ek-r) - 3.5) + abs(var(--ek-c) - 3.5)) * 15) + "
        "(14 - abs(var(--ek-r) - var(--ok-r)) - abs(var(--ek-c) - var(--ok-c))) * 6); "
        "style(--en-mat >= var(--our-p400)): "
        "calc(0 - round(nearest, (abs(var(--ok-r) - 3.5) + abs(var(--ok-c) - 3.5)) * 15) - "
        "(14 - abs(var(--ek-r) - var(--ok-r)) - abs(var(--ek-c) - var(--ok-c))) * 6); "
        "else: 0);"
    )

    def mux4(prefix: str, default: int) -> str:
        return (
            f"if(style(--cur-sd: 0): var(--cur-{prefix}0); "
            f"style(--cur-sd: 1): var(--cur-{prefix}1); "
            f"style(--cur-sd: 2): var(--cur-{prefix}2); "
            f"style(--cur-sd: 3): var(--cur-{prefix}3); else: {default})"
        )

    decls += [
        f"--sd-co: {mux4('co', 99999)};",
        f"--sd-ci: {mux4('ci', 4096)};",
        f"--sd-al: {mux4('al', -15000)};",
        f"--sd-be: {mux4('be', 15000)};",
        f"--sd-bs: {mux4('bs', -99999)};",
        f"--sd-cn: {mux4('cn', 0)};",
        "--sd-ev: if(style(--cur-sd: 0): var(--cur-ev0); style(--cur-sd: 1): var(--cur-ev1); "
        "style(--cur-sd: 2): var(--cur-ev2); style(--cur-sd: 3): var(--cur-ev3); else: var(--cur-ev4));",
        f"--sd-kl: {mux4('kl', -1)};",
    ]

    decls += [
        "--iter-m1: calc(var(--cur-s-iter) - 1);",
        "--iter-m2: calc(var(--cur-s-iter) - 2);",
        "--mg-is-leaf: if(style(--cur-ai-st: 2) and style(--cur-sd: var(--iter-m1)): 1; else: 0);",
        "--mg-prev-ord: if(style(--cur-ai-st: 2): var(--sd-co); else: 99999);",
        "--mg-prev-from: if(style(--cur-ai-st: 2): round(down, var(--sd-ci) / 64); else: 64);",
        "--mg-prev-to: if(style(--cur-ai-st: 2): mod(var(--sd-ci), 64); else: 64);",
        "--mg-pv-id: if(style(--cur-ai-st: 2) and style(--cur-sd: 0): var(--cur-pv-id); else: -1);",
        "--mg-kl-id: if(style(--cur-ai-st: 2): var(--sd-kl); else: -1);",
        "--mg-rep-id: if(style(--cur-ai-st: 2) and style(--cur-sd: 0) and style(--cur-pv-sc >= 0): var(--cur-rep-id); else: 4096);",
        "--mg-ep: if(style(--cur-ai-st: 2) and style(--cur-sd: 0): var(--cur-ep); else: -1);",
        "--mg-can-ck: if(style(--cur-ai-st: 2) and style(--cur-sd: 0) and (style(--cur-cst: 4) or style(--cur-cst: 5) or style(--cur-cst: 6) or style(--cur-cst: 7) or style(--cur-cst: 12) or style(--cur-cst: 13) or style(--cur-cst: 14) or style(--cur-cst: 15)): 1; "
        "style(--cur-ai-st: 2) and style(--cur-sd: 1) and (style(--cur-cst: 1) or style(--cur-cst: 3) or style(--cur-cst: 5) or style(--cur-cst: 7) or style(--cur-cst: 9) or style(--cur-cst: 11) or style(--cur-cst: 13) or style(--cur-cst: 15)): 1; else: 0);",
        "--mg-can-cq: if(style(--cur-ai-st: 2) and style(--cur-sd: 0) and style(--cur-cst >= 8): 1; "
        "style(--cur-ai-st: 2) and style(--cur-sd: 1) and (style(--cur-cst: 2) or style(--cur-cst: 3) or style(--cur-cst: 6) or style(--cur-cst: 7) or style(--cur-cst: 10) or style(--cur-cst: 11) or style(--cur-cst: 14) or style(--cur-cst: 15)): 1; else: 0);",
    ]

    # Compare signed diffs against 0 to avoid Chrome negative-range bug.
    decls.append("--rfp-be-d: calc(var(--sd-be) + 9000);")
    decls.append("--rfp-ev-d: calc(var(--sd-ev) - var(--sd-be) - 450);")
    decls.append("--lmr-ev-d: calc(var(--sd-al) - var(--best-see) - 150 - var(--sd-ev));")
    rfp_cond = (
        "style(--cur-sd >= 2) and style(--cur-sd: var(--iter-m2)) and "
        "style(--in-check: 0) and style(--best-iscap: 0) and style(--best-ischk: 0) and style(--sd-cn: 0) and "
        "style(--sd-be < 9000) and style(--rfp-be-d > 0) and style(--rfp-ev-d >= 0)"
    )
    lmr_cond = (
        "style(--cur-sd: var(--iter-m2)) and style(--in-check: 0) and "
        "style(--best-iscap: 0) and style(--best-ischk: 0) and style(--sd-cn >= 1) and "
        "style(--lmr-ev-d >= 0)"
    )
    decls.append(
        f"--s-act: if(not style(--cur-ai-st: 2): 0; "
        f"style(--cur-s-ticks >= {MAX_TICKS}): 5; "
        f"(style(--cur-sd > 0) and style(--has-kcap: 1)) or style(--mg-is-leaf: 1) or ({rfp_cond}) or style(--best-id < 0): 1; "
        f"{lmr_cond}: 2; "
        f"else: 3);"
    )

    decls.append(
        "--s-pop-v: if("
        "style(--cur-sd > 0) and style(--has-kcap: 1): calc(20000 - var(--cur-sd) * 100); "
        "style(--mg-is-leaf: 1): if(style(--leaf-mate: 1): calc(-10000 + var(--cur-sd) * 100); else: calc(var(--sd-ev) + var(--leaf-delta) + var(--mop-bonus) + var(--leaf-extra))); "
        f"{rfp_cond}: var(--sd-ev); "
        "style(--best-id < 0): if(style(--sd-cn: 0): if(style(--in-check > 0): calc(-10000 + var(--cur-sd) * 100); else: 0); else: var(--sd-bs)); "
        "style(--s-act: 2): calc(var(--sd-ev) + var(--best-see)); "
        "else: 0);"
    )
    decls.append(
        "--s-pop-from: if(style(--s-act: 1): var(--cur-sd); style(--s-act: 2): calc(var(--cur-sd) + 1); else: -1);"
    )

    for p in (3, 2, 1, 0):
        w3_p = W3[p] if p < len(W3) else 2
        w5_p = W5[p]
        ck_p = CK_CAPS[p]
        if p == 3:
            decls.append("--p3-hit: if(style(--s-pop-from: 4): 1; else: 0);")
            decls.append(
                "--p3-v: if(style(--s-act: 2): var(--s-pop-v); else: calc(0 - var(--s-pop-v)));"
            )
        else:
            np = p + 1
            decls.append(
                f"--p{p}-hit: if(style(--s-pop-from: {np}) or (style(--p{np}-hit: 1) and style(--p{np}-done: 1)): 1; else: 0);"
            )
            raw_expr = (
                f"if(style(--s-pop-from: {np}): "
                f"if(style(--s-act: 2): var(--s-pop-v); else: calc(0 - var(--s-pop-v))); "
                f"else: calc(0 - var(--p{np}-ret)))"
            )
            if p == 0:
                # Penalize reversing previous AI move by 90cp when ahead.
                decls.append(f"--p0-v-raw: {raw_expr};")
                decls.append(
                    "--p0-v: if(style(--cur-m0: var(--cur-rep-id)) and style(--p0-v-raw > 50) and style(--p0-v-raw < 9000): "
                    "calc(var(--p0-v-raw) - 90); else: var(--p0-v-raw));"
                )
            else:
                decls.append(f"--p{p}-v: {raw_expr};")
        decls.append(f"--p{p}-ill-d: calc(-15000 - var(--p{p}-v));")
        decls.append(f"--p{p}-ill: if(style(--p{p}-hit: 1) and style(--p{p}-ill-d >= 0): 1; else: 0);")
        decls.append(
            f"--p{p}-cn: if(style(--p{p}-hit: 1) and style(--p{p}-ill: 0): calc(var(--cur-cn{p}) + 1); else: var(--cur-cn{p}));"
        )
        decls.append(
            f"--p{p}-bs: if(style(--p{p}-hit: 1) and style(--p{p}-ill: 0): max(var(--cur-bs{p}), var(--p{p}-v)); else: var(--cur-bs{p}));"
        )
        decls.append(
            f"--p{p}-al: if(style(--p{p}-hit: 1) and style(--p{p}-ill: 0): max(var(--cur-al{p}), var(--p{p}-v)); else: var(--cur-al{p}));"
        )
        decls.append(f"--p{p}-cut-d: calc(var(--p{p}-al) - var(--cur-be{p}));")
        decls.append(
            f"--p{p}-cut: if(style(--p{p}-hit: 1) and style(--p{p}-ill: 0) and style(--p{p}-cut-d >= 0): 1; else: 0);"
        )
        # Widen cap when mated (or losing >=3.5p at D3 root); clamp unexhausted non-root mate returns.
        mate_cap = 12 if p == 0 else 15
        decls.append(f"--p{p}-mate-d: calc(var(--p{p}-bs) + 9000);")
        if p == 0:
            decls.append("--p0-drop-d: calc(var(--p0-bs) - var(--cur-r-ev) + 350);")
            decls.append(
                f"--p0-cap: if(style(--p0-mate-d <= 0) or (style(--cur-s-iter: 3) and style(--p0-drop-d <= 0)): {mate_cap}; style(--cur-ck0: 1): {ck_p}; style(--cur-s-iter: 3): {w3_p}; else: {w5_p});"
            )
        else:
            decls.append(
                f"--p{p}-cap: if(style(--p{p}-mate-d <= 0): {mate_cap}; style(--cur-ck{p}: 1): {ck_p}; style(--cur-s-iter: 3): {w3_p}; else: {w5_p});"
            )
        decls.append(
            f"--p{p}-done: if(style(--p{p}-hit: 1) and style(--p{p}-ill: 0) and (style(--p{p}-cut: 1) or style(--p{p}-cn >= var(--p{p}-cap))): 1; else: 0);"
        )
        if p == 0:
            decls.append("--p0-ret: var(--p0-bs);")
        else:
            decls.append(
                f"--p{p}-ret: if(style(--p{p}-done: 1) and style(--p{p}-cut: 0) and style(--p{p}-mate-d <= 0): -1200; else: var(--p{p}-bs));"
            )

    decls.append(
        "--s-finish-iter: if("
        "(style(--s-act: 1) and style(--cur-sd: 0)) or "
        "(style(--p0-hit: 1) and style(--p0-done: 1)): 1; else: 0);"
    )
    decls.append("--p0-imp-d: calc(var(--p0-v) - var(--cur-bs0));")
    decls.append(
        "--s-commit-id: if("
        "style(--p0-hit: 1) and style(--p0-ill: 0) and style(--p0-imp-d > 0): var(--cur-m0); "
        "else: var(--cur-rb-id));"
    )
    decls.append(
        "--s-commit-sc: if("
        "style(--p0-hit: 1) and style(--p0-ill: 0) and style(--p0-imp-d > 0): var(--p0-v); "
        "else: var(--cur-rb-sc));"
    )
    decls.append(
        f"--s-promote-5: if(style(--s-finish-iter: 1) and style(--cur-s-iter: 3) and "
        f"style(--s-commit-sc < 9000) and style(--cur-s-ticks < {MAX_TICKS - 15}): 1; else: 0);"
    )
    decls.append(
        "--s-done-all: if(style(--s-act: 5) or (style(--s-finish-iter: 1) and style(--s-promote-5: 0)): 1; else: 0);"
    )
    decls.append(
        "--s-final-sd: if("
        "style(--s-promote-5: 1): 0; "
        "style(--s-act: 3): calc(var(--cur-sd) + 1); "
        "style(--p0-hit: 1) and style(--p0-done: 0): 0; "
        "style(--p1-hit: 1) and style(--p1-done: 0): 1; "
        "style(--p2-hit: 1) and style(--p2-done: 0): 2; "
        "style(--p3-hit: 1) and style(--p3-done: 0): 3; "
        "else: 0);"
    )

    return decls
