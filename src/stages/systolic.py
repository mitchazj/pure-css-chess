"""Stages 2-3: packed ray scans, attack, check, pin masks."""
from ..config import DIRS, OPP_DIR, KNIGHT_OFFSETS
from ..state import reg_prop


def _has_ray(sq: int, dr: int, dc: int) -> bool:
    r, c = sq >> 3, sq & 7
    return 0 <= r + dr < 8 and 0 <= c + dc < 8


def emit_props() -> list[str]:
    props: list[str] = []
    for dn, dr, dc in DIRS:
        for sq in range(64):
            if _has_ray(sq, dr, dc):
                props.append(reg_prop(f"--r{dn}{sq}", 0))
    for sq in range(64):
        props.append(reg_prop(f"--ea{sq}", 0))
        props.append(reg_prop(f"--oa{sq}", 0))
        props.append(reg_prop(f"--ev{sq}", 1))
        props.append(reg_prop(f"--xr{sq}", 0))
        props.append(reg_prop(f"--pin{sq}", 0))
        props.append(reg_prop(f"--hg{sq}", 0))
        props.append(reg_prop(f"--pv{sq}", 0))
    props += [
        reg_prop("--in-check", 0),
        reg_prop("--has-kcap", 0),
        reg_prop("--ok-sq", 4),
        reg_prop("--ok-r", 0),
        reg_prop("--ok-c", 4),
        reg_prop("--ok-d3", -4),
        reg_prop("--ok-d4", 4),
        reg_prop("--ek-sq", 60),
        reg_prop("--ek-r", 7),
        reg_prop("--ek-c", 4),
        reg_prop("--ek-d3", 3),
        reg_prop("--ek-d4", 11),
        reg_prop("--eq-sq", -1),
        reg_prop("--eq-r", -1),
        reg_prop("--eq-c", -1),
        reg_prop("--eq-d3", 99),
        reg_prop("--eq-d4", 99),
        reg_prop("--h1-val", 0),
        reg_prop("--h1-sq", -1),
        reg_prop("--h2-val", 0),
    ]
    return props


def emit_fns() -> list[str]:
    fns: list[str] = []
    dir_delta = {dn: (dr, dc) for dn, dr, dc in DIRS}
    for sq in range(64):
        r, c = sq >> 3, sq & 7
        hr = lambda d: _has_ray(sq, *dir_delta[d])

        # Cheapest enemy attacker value (P..Q, 999 king, 0 none).
        kn_e = [f"style(--b{(r+dr)*8+(c+dc)}: 2)" for dr, dc in KNIGHT_OFFSETS if 0 <= r+dr < 8 and 0 <= c+dc < 8]
        ek_parts = []
        if r > 0:
            ek_parts.append(f"style(--ek-r >= {r - 1})")
        if r < 7:
            ek_parts.append(f"style(--ek-r <= {r + 1})")
        if c > 0:
            ek_parts.append(f"style(--ek-c >= {c - 1})")
        if c < 7:
            ek_parts.append(f"style(--ek-c <= {c + 1})")
        ek_parts.append(f"(not style(--ek-sq: {sq}))")
        ek_box = "(" + " and ".join(ek_parts) + ")"
        pawn_e = [f"style(--r{d}{sq}: 9)" for d in ("sw", "se") if hr(d)]
        diag_bq = [f"(style(--r{d}{sq} >= 40) and style(--r{d}{sq} <= 55))" for d in ("nw", "ne", "sw", "se") if hr(d)]
        ortho_rq = [f"(style(--r{d}{sq} >= 32) and style(--r{d}{sq} <= 47))" for d in ("n", "s", "w", "e") if hr(d)]
        diag_b = [f"(style(--r{d}{sq} >= 48) and style(--r{d}{sq} <= 55))" for d in ("nw", "ne", "sw", "se") if hr(d)]
        ortho_r = [f"(style(--r{d}{sq} >= 32) and style(--r{d}{sq} <= 39))" for d in ("n", "s", "w", "e") if hr(d)]
        sea_arms = []
        if pawn_e:
            sea_arms.append(f"{' or '.join(pawn_e)}: 100")
        sea_arms.append(f"{' or '.join(kn_e)}: 320")
        if diag_bq:
            ortho_r_arm = f"{' or '.join(ortho_r)}: 500; " if ortho_r else ""
            sea_arms.append(f"{' or '.join(diag_bq)}: if({' or '.join(diag_b)}: 330; {ortho_r_arm}else: 900)")
        if ortho_rq:
            sea_arms.append(f"{' or '.join(ortho_rq)}: if({' or '.join(ortho_r)}: 500; else: 900)")
        sea_arms.append(f"{ek_box}: 999")
        fns.append(
            f"@function --sea{sq}() returns <integer> {{ result: if({'; '.join(sea_arms)}; else: 0); }}"
        )

        # Own-defender count per square; omits edge rays.
        soa_terms = [f"if(style(--r{d}{sq}: 57): 1; else: 0)" for d in ("nw", "ne") if hr(d)]
        for dr, dc in KNIGHT_OFFSETS:
            nr, nc = r + dr, c + dc
            if 0 <= nr < 8 and 0 <= nc < 8:
                soa_terms.append(f"if(style(--b{nr*8+nc}: 8): 1; else: 0)")
        ok_parts = [f"style(--ok-sq >= 0)"]
        if r > 0:
            ok_parts.append(f"style(--ok-r >= {r - 1})")
        if r < 7:
            ok_parts.append(f"style(--ok-r <= {r + 1})")
        if c > 0:
            ok_parts.append(f"style(--ok-c >= {c - 1})")
        if c < 7:
            ok_parts.append(f"style(--ok-c <= {c + 1})")
        ok_parts.append(f"(not style(--ok-sq: {sq}))")
        ok_box = "(" + " and ".join(ok_parts) + ")"
        soa_terms.append(f"if({ok_box}: 1; else: 0)")
        for d in ("n", "s", "w", "e"):
            if hr(d):
                soa_terms.append(f"if(style(--r{d}{sq} >= 80) and style(--r{d}{sq} <= 95): 1; else: 0)")
        for d in ("nw", "ne", "sw", "se"):
            if hr(d):
                # Max ray is 103, so >=88 needs no upper bound.
                soa_terms.append(f"if(style(--r{d}{sq} >= 88): 1; else: 0)")
        fns.append(
            f"@function --soa{sq}() returns <integer> {{ result: calc({' + '.join(soa_terms)}); }}"
        )

        # Checker count, called on own king square.
        terms = []
        for d in ("n", "s", "w", "e"):
            if hr(d):
                terms.append(f"if(style(--r{d}{sq} >= 32) and style(--r{d}{sq} <= 47): 1; else: 0)")
        for d in ("nw", "ne"):
            if hr(d):
                terms.append(f"if(style(--r{d}{sq} >= 40) and style(--r{d}{sq} <= 55): 1; else: 0)")
        for d in ("sw", "se"):
            if hr(d):
                terms.append(f"if((style(--r{d}{sq} >= 40) and style(--r{d}{sq} <= 55)) or style(--r{d}{sq}: 9): 1; else: 0)")
        for dr, dc in KNIGHT_OFFSETS:
            nr, nc = r + dr, c + dc
            if 0 <= nr < 8 and 0 <= nc < 8:
                terms.append(f"if(style(--b{nr*8+nc}: 2): 1; else: 0)")
        fns.append(f"@function --sck{sq}() returns <integer> {{ result: calc({' + '.join(terms)}); }}")

        # Single-check evasion mask (block or capture checker).
        ev_conds = []
        for d in ("n", "s", "w", "e"):
            if not hr(d):
                continue
            od = OPP_DIR[d]
            if hr(od):
                ev_conds.append(
                    f"(style(--r{d}{sq} >= 72) and style(--r{d}{sq} <= 79) and "
                    f"(style(--b{sq}: 4) or style(--b{sq}: 5) or (style(--r{od}{sq} >= 32) and style(--r{od}{sq} <= 47))))"
                )
            else:
                ev_conds.append(
                    f"(style(--r{d}{sq} >= 72) and style(--r{d}{sq} <= 79) and (style(--b{sq}: 4) or style(--b{sq}: 5)))"
                )
        for d in ("nw", "ne", "sw", "se"):
            if not hr(d):
                continue
            od = OPP_DIR[d]
            if hr(od):
                ev_conds.append(
                    f"(style(--r{d}{sq} >= 72) and style(--r{d}{sq} <= 79) and "
                    f"(style(--b{sq}: 5) or style(--b{sq}: 6) or (style(--r{od}{sq} >= 40) and style(--r{od}{sq} <= 55))))"
                )
            else:
                ev_conds.append(
                    f"(style(--r{d}{sq} >= 72) and style(--r{d}{sq} <= 79) and (style(--b{sq}: 5) or style(--b{sq}: 6)))"
                )
        kn_k = [f"style(--b{(r+dr)*8+(c+dc)}: 9)" for dr, dc in KNIGHT_OFFSETS if 0 <= r+dr < 8 and 0 <= c+dc < 8]
        ev_conds.append(f"(style(--b{sq}: 2) and ({' or '.join(kn_k)}))")
        pawn_k = []
        if r > 0 and c > 0:
            pawn_k.append(f"style(--b{(r-1)*8+(c-1)}: 9)")
        if r > 0 and c < 7:
            pawn_k.append(f"style(--b{(r-1)*8+(c+1)}: 9)")
        if pawn_k:
            ev_conds.append(f"(style(--b{sq}: 1) and ({' or '.join(pawn_k)}))")
        fns.append(f"@function --sev{sq}() returns <integer> {{ result: if({' or '.join(ev_conds)}: 1; else: 0); }}")

        # King retreat squares attacked through own king.
        xr_conds = []
        for dn, dr, dc in DIRS:
            nr, nc = r + dr, c + dc
            if 0 <= nr < 8 and 0 <= nc < 8:
                nsq = nr * 8 + nc
                if _has_ray(nsq, dr, dc):
                    lo, hi = (32, 47) if dn in ("n", "s", "w", "e") else (40, 55)
                    xr_conds.append(
                        f"(style(--r{dn}{sq}: 73) and style(--r{dn}{nsq} >= {lo}) and style(--r{dn}{nsq} <= {hi}))"
                    )
        fns.append(f"@function --sxr{sq}() returns <integer> {{ result: if({' or '.join(xr_conds)}: 1; else: 0); }}")

        # Pin axis (1=NS, 2=WE, 3=NWSE, 4=NESW); omits edge axes.
        pin_arms = []
        if hr("n") and hr("s"):
            c_ns = f"(style(--rn{sq} >= 72) and style(--rn{sq} <= 79) and style(--rs{sq} >= 32) and style(--rs{sq} <= 47)) or (style(--rs{sq} >= 72) and style(--rs{sq} <= 79) and style(--rn{sq} >= 32) and style(--rn{sq} <= 47))"
            pin_arms.append(f"style(--ok-c: {c}) and ({c_ns}): 1")
        if hr("w") and hr("e"):
            c_we = f"(style(--rw{sq} >= 72) and style(--rw{sq} <= 79) and style(--re{sq} >= 32) and style(--re{sq} <= 47)) or (style(--re{sq} >= 72) and style(--re{sq} <= 79) and style(--rw{sq} >= 32) and style(--rw{sq} <= 47))"
            pin_arms.append(f"style(--ok-r: {r}) and ({c_we}): 2")
        if hr("nw") and hr("se"):
            c_d3 = f"(style(--rnw{sq} >= 72) and style(--rnw{sq} <= 79) and style(--rse{sq} >= 40) and style(--rse{sq} <= 55)) or (style(--rse{sq} >= 72) and style(--rse{sq} <= 79) and style(--rnw{sq} >= 40) and style(--rnw{sq} <= 55))"
            pin_arms.append(f"style(--ok-d3: {r - c}) and ({c_d3}): 3")
        if hr("ne") and hr("sw"):
            c_d4 = f"(style(--rne{sq} >= 72) and style(--rne{sq} <= 79) and style(--rsw{sq} >= 40) and style(--rsw{sq} <= 55)) or (style(--rsw{sq} >= 72) and style(--rsw{sq} <= 79) and style(--rne{sq} >= 40) and style(--rne{sq} <= 55))"
            pin_arms.append(f"style(--ok-d4: {r + c}) and ({c_d4}): 4")
        if pin_arms:
            fns.append(f"@function --spin{sq}() returns <integer> {{ result: if({'; '.join(pin_arms)}; else: 0); }}")
        else:
            fns.append(f"@function --spin{sq}() returns <integer> {{ result: 0; }}")

        # Discovered-check axis (1=NS, 2=WE, 3=NWSE, 4=NESW); mirror of pin.
        dchk_arms = []
        if hr("n") and hr("s"):
            d_ns = f"(style(--rn{sq} >= 24) and style(--rn{sq} <= 31) and style(--rs{sq} >= 80) and style(--rs{sq} <= 95)) or (style(--rs{sq} >= 24) and style(--rs{sq} <= 31) and style(--rn{sq} >= 80) and style(--rn{sq} <= 95))"
            dchk_arms.append(f"style(--ek-c: {c}) and ({d_ns}): 1")
        if hr("w") and hr("e"):
            d_we = f"(style(--rw{sq} >= 24) and style(--rw{sq} <= 31) and style(--re{sq} >= 80) and style(--re{sq} <= 95)) or (style(--re{sq} >= 24) and style(--re{sq} <= 31) and style(--rw{sq} >= 80) and style(--rw{sq} <= 95))"
            dchk_arms.append(f"style(--ek-r: {r}) and ({d_we}): 2")
        if hr("nw") and hr("se"):
            d_d3 = f"(style(--rnw{sq} >= 24) and style(--rnw{sq} <= 31) and style(--rse{sq} >= 88)) or (style(--rse{sq} >= 24) and style(--rse{sq} <= 31) and style(--rnw{sq} >= 88))"
            dchk_arms.append(f"style(--ek-d3: {r - c}) and ({d_d3}): 3")
        if hr("ne") and hr("sw"):
            d_d4 = f"(style(--rne{sq} >= 24) and style(--rne{sq} <= 31) and style(--rsw{sq} >= 88)) or (style(--rsw{sq} >= 24) and style(--rsw{sq} <= 31) and style(--rne{sq} >= 88))"
            dchk_arms.append(f"style(--ek-d4: {r + c}) and ({d_d4}): 4")
        if dchk_arms:
            fns.append(f"@function --sdchk{sq}() returns <integer> {{ result: if({'; '.join(dchk_arms)}; else: 0); }}")

    # Largest and second-largest hanging own-piece values at leaves.
    fns.append(f"@function --f-h1-val() returns <integer> {{ result: max({', '.join(f'var(--hg{sq})' for sq in range(64))}); }}")
    fns.append(
        "@function --f-h1-sq() returns <integer> { result: if(style(--h1-val: 0): -1; " +
        "; ".join(f"style(--hg{sq}: var(--h1-val)): {sq}" for sq in range(64)) +
        "; else: -1); }"
    )
    fns.append(
        "@function --f-h2-val() returns <integer> { result: if(style(--h1-val: 0): 0; else: max(" +
        ", ".join(f"if(style(--h1-sq: {sq}): 0; else: var(--hg{sq}))" for sq in range(64)) +
        ")); }"
    )
    return fns


def emit_engine_decls() -> list[str]:
    decls: list[str] = []

    # Non-edge ray prefix scans emitted in topological dependency order.
    for dn, dr, dc in DIRS:
        rows = range(8) if dr < 0 else range(7, -1, -1)
        cols = range(8) if dc < 0 else range(7, -1, -1)
        for r in rows:
            for c in cols:
                sq = r * 8 + c
                nr, nc = r + dr, c + dc
                if nr < 0 or nr > 7 or nc < 0 or nc > 7:
                    continue
                nsq = nr * 8 + nc
                if _has_ray(nsq, dr, dc):
                    empty_expr = f"calc(var(--r{dn}{nsq}) + 1)"
                else:
                    empty_expr = "1"
                decls.append(
                    f"--r{dn}{sq}: if(style(--b{nsq}: 0): {empty_expr}; "
                    f"else: calc(var(--b{nsq}) * 8 + 1));"
                )

    decls.append("--ok-sq: if(" + "; ".join(f"style(--b{sq}: 9): {sq}" for sq in range(64)) + "; else: -1);")
    decls.append("--ok-r: if(style(--ok-sq < 0): -1; else: round(down, var(--ok-sq) / 8));")
    decls.append("--ok-c: if(style(--ok-sq < 0): -1; else: mod(var(--ok-sq), 8));")
    decls.append("--ok-d3: calc(var(--ok-r) - var(--ok-c));")
    decls.append("--ok-d4: calc(var(--ok-r) + var(--ok-c));")

    decls.append("--ek-sq: if(" + "; ".join(f"style(--b{sq}: 3): {sq}" for sq in range(64)) + "; else: -1);")
    decls.append("--ek-r: if(style(--ek-sq < 0): -1; else: round(down, var(--ek-sq) / 8));")
    decls.append("--ek-c: if(style(--ek-sq < 0): -1; else: mod(var(--ek-sq), 8));")
    decls.append("--ek-d3: calc(var(--ek-r) - var(--ek-c));")
    decls.append("--ek-d4: calc(var(--ek-r) + var(--ek-c));")

    decls.append(
        "--eq-sq: if(style(--mg-active: 0) or style(--mg-is-leaf: 1): -1; " +
        "; ".join(f"style(--b{sq}: 5): {sq}" for sq in range(64)) +
        "; else: -1);"
    )
    decls.append("--eq-r: if(style(--eq-sq < 0): -1; else: round(down, var(--eq-sq) / 8));")
    decls.append("--eq-c: if(style(--eq-sq < 0): -1; else: mod(var(--eq-sq), 8));")
    decls.append("--eq-d3: if(style(--eq-sq < 0): 99; else: calc(var(--eq-r) - var(--eq-c)));")
    decls.append("--eq-d4: if(style(--eq-sq < 0): 99; else: calc(var(--eq-r) + var(--eq-c)));")

    # Compute --in-check via --ok-sq and --has-kcap independent of --ea.
    decls.append(
        "--in-check: if(style(--ok-sq < 0): 0; " +
        "; ".join(f"style(--ok-sq: {sq}): --sck{sq}()" for sq in range(64)) +
        "; else: 0);"
    )
    decls.append(
        "--has-kcap: if(style(--ek-sq < 0): 0; " +
        "; ".join(f"style(--ek-sq: {sq}): min(1, --soa{sq}())" for sq in range(64)) +
        "; else: 0);"
    )

    for sq in range(64):
        r, c = sq >> 3, sq & 7
        promo_guard = f" and (not style(--b{sq - 8}: 7))" if sq >= 56 else ""
        k_near = (
            f"(style(--click-new: 1) and style(--sel-pc: 9) and "
            f"style(--sel-r >= {max(0, r - 1)}) and style(--sel-r <= {min(7, r + 1)}) and "
            f"style(--sel-c >= {max(0, c - 2)}) and style(--sel-c <= {min(7, c + 2)}))"
        )
        decls.append(
            f"--ea{sq}: if("
            f"(style(--mg-active: 0) and (not {k_near})) or "
            f"(style(--mg-leaf-qskip: 1) and style(--b{sq}: 0){promo_guard}): 0; "
            f"else: --sea{sq}());"
        )
        decls.append(
            f"--oa{sq}: if(style(--mg-active: 0) or style(--ea{sq}: 0): 0; else: --soa{sq}());"
        )

    for sq in range(64):
        r, c = sq >> 3, sq & 7
        decls.append(f"--ev{sq}: if(style(--in-check: 0): 1; style(--in-check >= 2): 0; else: --sev{sq}());")
        decls.append(f"--xr{sq}: if(style(--in-check: 0): 0; else: --sxr{sq}());")
        decls.append(
            f"--pin{sq}: if(style(--b{sq} < 7) or style(--b{sq}: 9): 0; "
            f"style(--ok-c: {c}) or style(--ok-r: {r}) or style(--ok-d3: {r - c}) or style(--ok-d4: {r + c}): --spin{sq}(); "
            f"else: 0);"
        )

    for sq in range(64):
        decls.append(
            f"--pv{sq}: if(style(--b{sq}: 0) or style(--b{sq} >= 7): 0; "
            f"style(--b{sq}: 1): 100; style(--b{sq}: 2): 320; style(--b{sq}: 4): 500; style(--b{sq}: 5): 900; style(--b{sq}: 6): 330; else: 0);"
        )
        decls.append(
            f"--hg{sq}: if(style(--mg-active: 0) or style(--b{sq} < 7) or style(--b{sq}: 9) or style(--ea{sq}: 0): 0; "
            f"else: --dock(--pval-own(var(--b{sq})), var(--ea{sq}), var(--oa{sq})));"
        )

    decls.append("--h1-val: if(style(--mg-is-leaf: 1): --f-h1-val(); else: 0);")
    decls.append("--h1-sq: if(style(--mg-is-leaf: 1): --f-h1-sq(); else: -1);")
    decls.append("--h2-val: if(style(--mg-is-leaf: 1): --f-h2-val(); else: 0);")

    return decls
