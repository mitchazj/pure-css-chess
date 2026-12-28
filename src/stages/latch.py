"""Stage 7: 30-register Ping-Pong latches and next-state transitions."""
from ..config import DIRS, MAX_TICKS
from ..state import LATCH_REGS, UNPACKED_VARS, reg_prop


def emit_props() -> list[str]:
    props: list[str] = []
    for name, init, syn in LATCH_REGS:
        props.append(reg_prop(f"--cur-{name}", init, inherits=False, syntax=syn))
        props.append(reg_prop(f"--next-{name}", init, inherits=False, syntax=syn))
    for name, init in UNPACKED_VARS:
        props.append(reg_prop(f"--cur-{name}", init, inherits=False))
        # Board squares encode via --fbp0..12() without --next-s* properties.
        if not (name.startswith("s") and name[1:].isdigit()):
            props.append(reg_prop(f"--next-{name}", init, inherits=False))

    props += [
        reg_prop("--cm-go", 0),
        reg_prop("--cm-from", -1),
        reg_prop("--cm-to", -1),
        reg_prop("--cm-src-pc", 0),
        reg_prop("--cm-placed", 0),
        reg_prop("--cm-ep-cap", -1),
        reg_prop("--cm-rk-from", -1),
        reg_prop("--cm-rk-to", -1),
        reg_prop("--cm-rk-pc", 0),
        reg_prop("--ai-final-id", -1),
        reg_prop("--ai-no-move", 0),
        reg_prop("--cst-clear", 0),
        reg_prop("--rb-imp-d", -1),
        reg_prop("--pv-ok-d", -1),
        reg_prop("--cur-hchk", 0),
    ]

    # Inherited UI properties stay constant during AI search ticks.
    for sq in range(64):
        props.append(reg_prop(f"--vis-s{sq}", 0, inherits=True))
    props += [
        reg_prop("--vis-turn", 0, inherits=True),
        reg_prop("--vis-sel", -1, inherits=True),
        reg_prop("--vis-mc", 0, inherits=True),
        reg_prop("--vis-go", 0, inherits=True),
        reg_prop("--vis-ai", 0, inherits=True),
        reg_prop("--vis-ticks", 0, inherits=True),
        reg_prop("--vis-depth", 3, inherits=True),
        reg_prop("--vis-last-from", -1, inherits=True),
        reg_prop("--vis-last-to", -1, inherits=True),
        reg_prop("--vis-in-check", 0, inherits=True),
        reg_prop("--vis-king-sq", -1, inherits=True),
    ]
    return props


def emit_engine_decls() -> list[str]:
    decls: list[str] = []

    for g in range(13):
        pw = 1
        for k in range(5):
            sq = g * 5 + k
            if sq >= 64:
                break
            expr = f"mod(var(--cur-bp{g}), 13)" if pw == 1 else f"mod(round(down, var(--cur-bp{g}) / {pw}), 13)"
            decls.append(f"--cur-s{sq}: {expr};")
            pw *= 13

    # g0 layout: turn, go*2, cst*8, last_gen*128, (sel+1)*256
    decls += [
        "--cur-turn: mod(var(--cur-g0), 2);",
        "--cur-go: mod(round(down, var(--cur-g0) / 2), 4);",
        "--cur-cst: mod(round(down, var(--cur-g0) / 8), 16);",
        "--cur-last-gen: mod(round(down, var(--cur-g0) / 128), 2);",
        "--cur-sel: calc(round(down, var(--cur-g0) / 256) - 1);",
    ]
    # g1: last_sq+1, (ep+1)*2^7, (lf+1)*2^14, (lt+1)*2^21, mc*2^28, (chk_sq+1)*2^38
    decls += [
        "--cur-last-sq: calc(mod(var(--cur-g1), 128) - 1);",
        "--cur-ep: calc(mod(round(down, var(--cur-g1) / 128), 128) - 1);",
        "--cur-lf: calc(mod(round(down, var(--cur-g1) / 16384), 128) - 1);",
        "--cur-lt: calc(mod(round(down, var(--cur-g1) / 2097152), 128) - 1);",
        "--cur-mc: mod(round(down, var(--cur-g1) / 268435456), 1024);",
        "--cur-chk-sq: calc(round(down, var(--cur-g1) / 274877906944) - 1);",
    ]
    # sc: ai_st, sd*2^2, d5*2^5, ticks*2^6, lticks*2^14, ld5*2^22, rep*2^23
    decls += [
        "--cur-ai-st: mod(var(--cur-sc), 4);",
        "--cur-sd: mod(round(down, var(--cur-sc) / 4), 8);",
        "--cur-s-iter: calc(3 + mod(round(down, var(--cur-sc) / 32), 2) * 2);",
        "--cur-s-ticks: mod(round(down, var(--cur-sc) / 64), 256);",
        "--cur-last-ticks: mod(round(down, var(--cur-sc) / 16384), 256);",
        "--cur-last-iter: calc(3 + mod(round(down, var(--cur-sc) / 4194304), 2) * 2);",
        "--cur-rep-id: round(down, var(--cur-sc) / 8388608);",
    ]
    # spv0: PV pair during AI, lm0..31 if sel>=0, else hchk.
    decls += [
        "--cur-pv-id: calc(mod(var(--cur-spv0), 8192) - 1);",
        "--cur-pv-sc: calc(round(down, var(--cur-spv0) / 8192) - 100000);",
        "--cur-hchk: if(style(--cur-ai-st: 0) and style(--cur-sel < 0): mod(var(--cur-spv0), 2); else: 0);",
        "--cur-rb-id: calc(mod(var(--cur-spv1), 8192) - 1);",
        "--cur-rb-sc: calc(round(down, var(--cur-spv1) / 8192) - 100000);",
    ]
    # sev0/sev1 pack (ev+50000) triples at strides 1, 2^17, 2^34.
    decls += [
        "--cur-ev0: calc(mod(var(--cur-sev0), 131072) - 50000);",
        "--cur-ev1: calc(mod(round(down, var(--cur-sev0) / 131072), 131072) - 50000);",
        "--cur-ev2: calc(round(down, var(--cur-sev0) / 17179869184) - 50000);",
        "--cur-ev3: calc(mod(var(--cur-sev1), 131072) - 50000);",
        "--cur-ev4: calc(mod(round(down, var(--cur-sev1) / 131072), 131072) - 50000);",
        "--cur-r-ev: calc(round(down, var(--cur-sev1) / 17179869184) - 50000);",
    ]
    # pf01/pf23 ply: m + mp*2^12 + ck*2^16 + ic*2^17
    for pair_name, p0, p1 in (("pf01", 0, 1), ("pf23", 2, 3)):
        decls += [
            f"--cur-m{p0}: mod(var(--cur-{pair_name}), 4096);",
            f"--cur-mp{p0}: mod(round(down, var(--cur-{pair_name}) / 4096), 16);",
            f"--cur-ck{p0}: mod(round(down, var(--cur-{pair_name}) / 65536), 2);",
            f"--cur-ic{p0}: mod(round(down, var(--cur-{pair_name}) / 131072), 2);",
            f"--cur-m{p1}: mod(round(down, var(--cur-{pair_name}) / 262144), 4096);",
            f"--cur-mp{p1}: mod(round(down, var(--cur-{pair_name}) / 1073741824), 16);",
            f"--cur-ck{p1}: mod(round(down, var(--cur-{pair_name}) / 17179869184), 2);",
            f"--cur-ic{p1}: round(down, var(--cur-{pair_name}) / 34359738368);",
        ]
    # sb packs al/be/bs (+100000); sk packs ci/cn/kl/co with power-of-2 strides.
    for p in range(4):
        decls += [
            f"--cur-al{p}: calc(mod(var(--cur-sb{p}), 131072) - 100000);",
            f"--cur-be{p}: calc(mod(round(down, var(--cur-sb{p}) / 131072), 131072) - 100000);",
            f"--cur-bs{p}: calc(round(down, var(--cur-sb{p}) / 17179869184) - 100000);",
            f"--cur-ci{p}: mod(var(--cur-sk{p}), 8192);",
            f"--cur-cn{p}: mod(round(down, var(--cur-sk{p}) / 8192), 16);",
            f"--cur-kl{p}: calc(mod(round(down, var(--cur-sk{p}) / 131072), 8192) - 1);",
            f"--cur-co{p}: calc(round(down, var(--cur-sk{p}) / 1073741824) - 1501);",
        ]

    decls.append(
        "--ai-final-id: if(not style(--cur-ai-st: 3): -1; "
        "style(--cur-pv-id >= 0): var(--cur-pv-id); else: var(--cur-rb-id));"
    )
    decls.append("--ai-no-move: if(style(--cur-ai-st: 3) and style(--ai-final-id < 0): 1; else: 0);")
    decls.append("--cm-go: if(style(--do-hmove: 1) or (style(--cur-ai-st: 3) and style(--ai-final-id >= 0)): 1; else: 0);")
    decls.append(
        "--cm-from: if(style(--do-hmove: 1): var(--cur-sel); "
        "style(--cur-ai-st: 3) and style(--ai-final-id >= 0): round(down, var(--ai-final-id) / 64); else: -1);"
    )
    decls.append(
        "--cm-to: if(style(--do-hmove: 1): var(--input-sq); "
        "style(--cur-ai-st: 3) and style(--ai-final-id >= 0): mod(var(--ai-final-id), 64); else: -1);"
    )
    decls.append(
        "--cm-src-pc: if(style(--cm-go: 0): 0; " +
        "; ".join(f"style(--cm-from: {sq}): var(--cur-s{sq})" for sq in range(64)) +
        "; else: 0);"
    )
    decls.append(
        "--cm-placed: if("
        "style(--cm-src-pc: 1) and style(--cm-to <= 7): 5; "
        "style(--cm-src-pc: 7) and style(--cm-to >= 56): 11; "
        "else: var(--cm-src-pc));"
    )
    decls.append(
        "--cm-ep-cap: if(style(--cm-go: 0) or style(--cur-ep < 0) or (not style(--cm-to: var(--cur-ep))): -1; "
        "style(--cm-src-pc: 1): calc(var(--cur-ep) + 8); "
        "style(--cm-src-pc: 7): calc(var(--cur-ep) - 8); else: -1);"
    )
    decls.append(
        "--cm-rk-from: if(style(--cm-go: 0): -1; "
        "style(--cm-src-pc: 3) and style(--cm-from: 60) and style(--cm-to: 62): 63; "
        "style(--cm-src-pc: 3) and style(--cm-from: 60) and style(--cm-to: 58): 56; "
        "style(--cm-src-pc: 9) and style(--cm-from: 4) and style(--cm-to: 6): 7; "
        "style(--cm-src-pc: 9) and style(--cm-from: 4) and style(--cm-to: 2): 0; else: -1);"
    )
    decls.append(
        "--cm-rk-to: if(style(--cm-rk-from: 63): 61; style(--cm-rk-from: 56): 59; "
        "style(--cm-rk-from: 7): 5; style(--cm-rk-from: 0): 3; else: -1);"
    )
    decls.append("--cm-rk-pc: if(style(--cm-rk-from >= 56): 4; style(--cm-rk-from >= 0): 10; else: 0);")

    for g in range(13):
        decls.append(f"--next-bp{g}: if(style(--cm-go: 0): var(--cur-bp{g}); else: --fbp{g}());")

    decls.append("--next-turn: if(style(--cm-go: 1): calc(1 - var(--cur-turn)); else: var(--cur-turn));")
    decls.append("--next-mc: if(style(--cm-go: 1): calc(var(--cur-mc) + 1); else: var(--cur-mc));")
    decls.append("--next-lf: if(style(--cm-go: 1): var(--cm-from); else: var(--cur-lf));")
    decls.append("--next-lt: if(style(--cm-go: 1): var(--cm-to); else: var(--cur-lt));")
    decls.append(
        "--next-sel: if(style(--cm-go: 1): -1; "
        "style(--click-new: 1) and style(--inp-own: 1): if(style(--input-sq: var(--cur-sel)): -1; else: var(--input-sq)); "
        "style(--click-new: 1): -1; else: var(--cur-sel));"
    )
    decls.append("--next-last-sq: if(style(--click-new: 1): var(--input-sq); else: var(--cur-last-sq));")
    decls.append("--next-last-gen: if(style(--click-new: 1): var(--input-gen); else: var(--cur-last-gen));")
    decls.append(
        "--next-ep: if(style(--cm-go: 0): var(--cur-ep); "
        "style(--cm-src-pc: 1) and style(--cm-from >= 48) and style(--cm-from <= 55) and style(--cm-to >= 32) and style(--cm-to <= 39): calc(var(--cm-from) - 8); "
        "style(--cm-src-pc: 7) and style(--cm-from >= 8) and style(--cm-from <= 15) and style(--cm-to >= 24) and style(--cm-to <= 31): calc(var(--cm-from) + 8); "
        "else: -1);"
    )

    w_k_set = "(style(--cur-cst: 1) or style(--cur-cst: 3) or style(--cur-cst: 5) or style(--cur-cst: 7) or style(--cur-cst: 9) or style(--cur-cst: 11) or style(--cur-cst: 13) or style(--cur-cst: 15))"
    w_q_set = "(style(--cur-cst: 2) or style(--cur-cst: 3) or style(--cur-cst: 6) or style(--cur-cst: 7) or style(--cur-cst: 10) or style(--cur-cst: 11) or style(--cur-cst: 14) or style(--cur-cst: 15))"
    b_k_set = "(style(--cur-cst: 4) or style(--cur-cst: 5) or style(--cur-cst: 6) or style(--cur-cst: 7) or style(--cur-cst: 12) or style(--cur-cst: 13) or style(--cur-cst: 14) or style(--cur-cst: 15))"
    b_q_set = "style(--cur-cst >= 8)"
    decls.append(
        f"--cst-clear: if(style(--cm-go: 0): 0; else: calc("
        f"if({w_k_set} and (style(--cm-from: 60) or style(--cm-from: 63) or style(--cm-to: 63)): 1; else: 0) + "
        f"if({w_q_set} and (style(--cm-from: 60) or style(--cm-from: 56) or style(--cm-to: 56)): 2; else: 0) + "
        f"if({b_k_set} and (style(--cm-from: 4) or style(--cm-from: 7) or style(--cm-to: 7)): 4; else: 0) + "
        f"if({b_q_set} and (style(--cm-from: 4) or style(--cm-from: 0) or style(--cm-to: 0)): 8; else: 0)));"
    )
    decls.append("--next-cst: calc(var(--cur-cst) - var(--cst-clear));")
    decls.append(
        "--next-go: if(not style(--cur-go: 0): var(--cur-go); "
        "style(--h-active: 1) and style(--h-has-move: 0): if(style(--in-check > 0): if(style(--cur-turn: 0): 2; else: 1); else: 3); "
        "style(--ai-no-move: 1): if(style(--in-check > 0): 1; else: 3); "
        "else: 0);"
    )

    # Latch checked-king square in g1 (including Black AI root on ai-st=1) to avoid stub flicker.
    decls.append(
        "--next-chk-sq: if(style(--cm-go: 1): -1; "
        "style(--cur-ai-st: 1): if(style(--stub: 1): var(--cur-chk-sq); style(--in-check > 0): var(--ok-sq); else: -1); "
        "style(--cur-ai-st > 1): var(--cur-chk-sq); "
        "style(--stub: 1) or style(--sys-active: 0): var(--cur-chk-sq); "
        "style(--in-check > 0): if(style(--flip-view: 1): --vflip(var(--ok-sq)); else: var(--ok-sq)); "
        "else: -1);"
    )

    # Pack from registered <integer> vars to keep token length constant.
    decls += [
        "--next-g0: calc(var(--next-turn) + var(--next-go) * 2 + var(--next-cst) * 8 + var(--next-last-gen) * 128 + (var(--next-sel) + 1) * 256);",
        "--next-g1: calc((var(--next-last-sq) + 1) + (var(--next-ep) + 1) * 128 + (var(--next-lf) + 1) * 16384 + (var(--next-lt) + 1) * 2097152 + var(--next-mc) * 268435456 + (var(--next-chk-sq) + 1) * 274877906944);",
    ]

    decls.append(
        "--next-ai-st: if("
        "not style(--cur-go: 0): 0; "
        "style(--cur-ai-st: 0) and style(--ai-enabled: 1) and (style(--cur-turn: 1) or style(--do-hmove: 1)): 1; "
        "style(--cur-ai-st: 1): 2; "
        "style(--cur-ai-st: 2) and style(--s-done-all: 1): 3; "
        "style(--cur-ai-st: 2): 2; "
        "else: 0);"
    )
    decls.append("--next-sd: if(style(--cur-ai-st: 1): 0; style(--cur-ai-st: 2): var(--s-final-sd); else: 0);")
    decls.append(
        "--next-s-iter: if(style(--cur-ai-st: 1): 3; "
        "style(--cur-ai-st: 2) and style(--s-promote-5: 1): 5; "
        "style(--cur-ai-st: 2): var(--cur-s-iter); else: 3);"
    )
    decls.append(
        "--next-s-ticks: if(style(--cur-ai-st: 1): 0; "
        "style(--cur-ai-st: 2): calc(var(--cur-s-ticks) + 1); "
        "else: var(--cur-s-ticks));"
    )
    decls.append("--next-last-ticks: if(style(--cur-ai-st: 3): var(--cur-s-ticks); else: var(--cur-last-ticks));")
    # Report depth 3 when D5 times out before 2 moves.
    decls.append(
        f"--next-last-iter: if(style(--cur-ai-st: 3): "
        f"if(style(--cur-s-iter: 5) and style(--cur-s-ticks >= {MAX_TICKS}) and style(--cur-cn0 < 2): 3; else: var(--cur-s-iter)); "
        f"else: var(--cur-last-iter));"
    )
    # Store reversed last AI move (to*64+from) for repetition penalty.
    decls.append(
        "--next-rep-id: if(style(--cur-ai-st: 3) and style(--ai-final-id >= 0): calc(var(--cm-to) * 64 + var(--cm-from)); "
        "else: var(--cur-rep-id));"
    )
    decls.append(
        "--next-sc: calc(var(--next-ai-st) + var(--next-sd) * 4 + if(style(--next-s-iter: 5): 32; else: 0) "
        "+ var(--next-s-ticks) * 64 + var(--next-last-ticks) * 16384 "
        "+ if(style(--next-last-iter: 5): 4194304; else: 0) + var(--next-rep-id) * 8388608);"
    )
    decls.append("--next-r-ev: if(style(--cur-ai-st: 1): var(--root-ev); else: var(--cur-r-ev));")

    # On D5 timeout, prefer D5 best after >=2 root moves.
    decls.append("--rb-imp-d: calc(var(--cur-rb-sc) - var(--cur-pv-sc));")
    decls.append("--pv-ok-d: calc(var(--cur-pv-sc) + 50000);")
    d5_accept = "(style(--cur-cn0 >= 2) or style(--cur-pv-id < 0) or style(--cur-rb-id: var(--cur-pv-id)))"
    decls.append(
        "--next-pv-id: if(style(--cur-ai-st: 1): -1; "
        "style(--cur-ai-st: 2) and style(--s-finish-iter: 1) and style(--s-commit-id >= 0): var(--s-commit-id); "
        f"style(--cur-ai-st: 2) and style(--s-act: 5) and style(--cur-rb-id >= 0) and {d5_accept}: var(--cur-rb-id); "
        "else: var(--cur-pv-id));"
    )
    decls.append(
        "--next-pv-sc: if(style(--cur-ai-st: 1): -99999; "
        "style(--cur-ai-st: 2) and style(--s-finish-iter: 1) and style(--s-commit-id >= 0): var(--s-commit-sc); "
        f"style(--cur-ai-st: 2) and style(--s-act: 5) and style(--cur-rb-id >= 0) and {d5_accept}: var(--cur-rb-sc); "
        "else: var(--cur-pv-sc));"
    )
    decls.append(
        "--next-rb-id: if(style(--cur-ai-st: 1) or (style(--cur-ai-st: 2) and style(--s-promote-5: 1)): -1; "
        "style(--cur-ai-st: 2): var(--s-commit-id); else: var(--cur-rb-id));"
    )
    decls.append(
        "--next-rb-sc: if(style(--cur-ai-st: 1) or (style(--cur-ai-st: 2) and style(--s-promote-5: 1)): -99999; "
        "style(--cur-ai-st: 2): var(--s-commit-sc); else: var(--cur-rb-sc));"
    )
    decls += [
        # Human turns reuse spv0/spv1 for hchk bit or legal-move bitmask.
        "--next-spv0: if(style(--next-ai-st: 0): "
        "if(style(--cm-go: 1): 0; "
        "style(--next-sel < 0): if(style(--stub: 0) and style(--click-new: 0): 1; else: var(--cur-hchk)); "
        "style(--click-new: 1) and style(--inp-own: 1): calc(--flm0() + --flm1() * 65536); "
        "else: var(--cur-spv0)); "
        "else: calc((var(--next-pv-id) + 1) + (var(--next-pv-sc) + 100000) * 8192));",
        "--next-spv1: if(style(--next-ai-st: 0): "
        "if(style(--cm-go: 1) or style(--next-sel < 0): 0; "
        "style(--click-new: 1) and style(--inp-own: 1): calc(--flm2() + --flm3() * 65536); "
        "else: var(--cur-spv1)); "
        "else: calc((var(--next-rb-id) + 1) + (var(--next-rb-sc) + 100000) * 8192));",
    ]

    for p in range(4):
        is_reset_root = (
            "style(--cur-ai-st: 1) or (style(--cur-ai-st: 2) and style(--s-promote-5: 1))"
            if p == 0 else "style(--cur-ai-st: 1)"
        )
        enter_p = f"(style(--cur-ai-st: 2) and style(--s-act: 3) and style(--cur-sd: {p - 1}))" if p > 0 else "style(--cur-ai-st: 99)"
        pick_p = f"(style(--cur-ai-st: 2) and (style(--s-act: 3) or style(--s-act: 2)) and style(--cur-sd: {p}))"
        hit_p = f"(style(--cur-ai-st: 2) and style(--p{p}-hit: 1))"

        decls.append(f"--next-m{p}: if({pick_p}: var(--best-id); else: var(--cur-m{p}));")
        decls.append(f"--next-mp{p}: if({pick_p}: var(--best-placed); else: var(--cur-mp{p}));")
        decls.append(f"--next-ic{p}: if({is_reset_root} or {enter_p}: 0; {pick_p}: var(--best-iscap); else: var(--cur-ic{p}));")
        decls.append(f"--next-co{p}: if({is_reset_root} or {enter_p}: 99999; {pick_p}: var(--best-ord); else: var(--cur-co{p}));")
        decls.append(f"--next-ci{p}: if({is_reset_root} or {enter_p}: 4096; {pick_p}: var(--best-id); else: var(--cur-ci{p}));")
        if p == 0:
            decls.append(f"--next-al0: if({is_reset_root}: -15000; {hit_p}: var(--p0-al); else: var(--cur-al0));")
            decls.append(f"--next-be0: if({is_reset_root}: 15000; else: var(--cur-be0));")
        else:
            decls.append(f"--next-al{p}: if({is_reset_root}: -15000; {enter_p}: calc(0 - var(--cur-be{p - 1})); {hit_p}: var(--p{p}-al); else: var(--cur-al{p}));")
            decls.append(f"--next-be{p}: if({is_reset_root}: 15000; {enter_p}: calc(0 - var(--cur-al{p - 1})); else: var(--cur-be{p}));")
        decls.append(f"--next-bs{p}: if({is_reset_root} or {enter_p}: -99999; {hit_p}: var(--p{p}-bs); else: var(--cur-bs{p}));")
        decls.append(f"--next-cn{p}: if({is_reset_root} or {enter_p}: 0; {hit_p}: var(--p{p}-cn); else: var(--cur-cn{p}));")
        decls.append(
            f"--next-ck{p}: if({is_reset_root} or {enter_p}: 0; "
            f"style(--cur-ai-st: 2) and style(--cur-sd: {p}): if(style(--in-check > 0): 1; else: 0); "
            f"else: var(--cur-ck{p}));"
        )
        # Ordinary captures keep existing quiet killer; mate captures (>=9000) overwrite.
        decls.append(
            f"--next-kl{p}: if(style(--cur-ai-st: 1): -1; "
            f"{hit_p} and style(--p{p}-cut: 1) and (style(--cur-ic{p}: 0) or style(--p{p}-v >= 9000)): var(--cur-m{p}); else: var(--cur-kl{p}));"
        )
        decls.append(
            f"--next-sb{p}: calc((var(--next-al{p}) + 100000) + (var(--next-be{p}) + 100000) * 131072 "
            f"+ (var(--next-bs{p}) + 100000) * 17179869184);"
        )
        decls.append(
            f"--next-sk{p}: calc(var(--next-ci{p}) + var(--next-cn{p}) * 8192 "
            f"+ (var(--next-kl{p}) + 1) * 131072 + (var(--next-co{p}) + 1501) * 1073741824);"
        )

    decls += [
        "--next-pf01: calc(var(--next-m0) + var(--next-mp0) * 4096 + var(--next-ck0) * 65536 + var(--next-ic0) * 131072 + var(--next-m1) * 262144 + var(--next-mp1) * 1073741824 + var(--next-ck1) * 17179869184 + var(--next-ic1) * 34359738368);",
        "--next-pf23: calc(var(--next-m2) + var(--next-mp2) * 4096 + var(--next-ck2) * 65536 + var(--next-ic2) * 131072 + var(--next-m3) * 262144 + var(--next-mp3) * 1073741824 + var(--next-ck3) * 17179869184 + var(--next-ic3) * 34359738368);",
    ]

    decls.append(
        "--next-ev0: if(style(--cur-ai-st: 1) or (style(--cur-ai-st: 2) and style(--s-promote-5: 1)): var(--root-ev); else: var(--cur-ev0));"
    )
    for p in range(1, 5):
        decls.append(
            f"--next-ev{p}: if(style(--cur-ai-st: 2) and style(--s-act: 3) and style(--cur-sd: {p - 1}): "
            f"calc(0 - var(--cur-ev{p - 1}) - var(--best-delta)); else: var(--cur-ev{p}));"
        )
    decls += [
        "--next-sev0: calc((var(--next-ev0) + 50000) + (var(--next-ev1) + 50000) * 131072 + (var(--next-ev2) + 50000) * 17179869184);",
        "--next-sev1: calc((var(--next-ev3) + 50000) + (var(--next-ev4) + 50000) * 131072 + (var(--next-r-ev) + 50000) * 17179869184);",
    ]

    for sq in range(64):
        decls.append(f"--vis-s{sq}: var(--cur-s{sq});")
    decls += [
        "--vis-turn: var(--cur-turn);",
        "--vis-sel: var(--cur-sel);",
        "--vis-mc: var(--cur-mc);",
        "--vis-go: var(--cur-go);",
        "--vis-ai: if(style(--cur-ai-st: 0): 0; else: 1);",
        "--vis-ticks: var(--cur-last-ticks);",
        "--vis-depth: var(--cur-last-iter);",
        "--vis-last-from: var(--cur-lf);",
        "--vis-last-to: var(--cur-lt);",
        "--vis-king-sq: var(--cur-chk-sq);",
        "--vis-in-check: if(style(--vis-king-sq >= 0): 1; else: 0);",
    ]

    return decls


def emit_fns() -> list[str]:
    """Emit base-13 board-pack encoders called on move commits."""
    fns: list[str] = []
    for g in range(13):
        sqs = [g * 5 + k for k in range(5) if g * 5 + k < 64]
        def _sq_expr(sq: int) -> str:
            return (
                f"if(style(--cm-to: {sq}): var(--cm-placed); "
                f"style(--cm-from: {sq}) or style(--cm-ep-cap: {sq}) or style(--cm-rk-from: {sq}): 0; "
                f"style(--cm-rk-to: {sq}): var(--cm-rk-pc); else: var(--cur-s{sq}))"
            )
        enc = _sq_expr(sqs[-1])
        for sq in reversed(sqs[:-1]):
            enc = f"({enc} * 13 + {_sq_expr(sq)})"
        fns.append(f"@function --fbp{g}() returns <integer> {{ result: calc({enc}); }}")
    return fns


def emit_css() -> list[str]:
    """Emit 30-register latch keyframes and Ping-Pong bank switching."""
    kf_a = "\n".join(f"  --a-{name}: var(--next-{name});" for name, _, _ in LATCH_REGS)
    kf_b = "\n".join(f"  --b-{name}: var(--next-{name});" for name, _, _ in LATCH_REGS)
    cur_a = "\n".join(f"  --cur-{name}: var(--a-{name}, {init});" for name, init, _ in LATCH_REGS)
    cur_b = "\n".join(f"  --cur-{name}: var(--b-{name}, {init});" for name, init, _ in LATCH_REGS)

    fw = "--input-sq: -1; --input-gen: 0; --awake: 0; " + " ".join(f"--a-{name}: 0; --b-{name}: 0;" for name, _, _ in LATCH_REGS)
    # Stub combinational props while running; real compute runs on pause.
    stub_parts: list[str] = ["--stub: 1"]
    for sq in range(64):
        stub_parts += [
            f"--b{sq}: 0", f"--ea{sq}: 0", f"--oa{sq}: 0", f"--ev{sq}: 1",
            f"--xr{sq}: 0", f"--pin{sq}: 0", f"--hg{sq}: 0", f"--pv{sq}: 0", f"--mk{sq}: -1",
        ]
    for dn, dr, dc in DIRS:
        for sq in range(64):
            r, c = sq >> 3, sq & 7
            if 0 <= r + dr < 8 and 0 <= c + dc < 8:
                stub_parts.append(f"--r{dn}{sq}: 0")
    for g in range(8):
        stub_parts.append(f"--gm{g}: -1")
    stub_parts += [
        "--ok-sq: -1", "--ek-sq: -1", "--eq-sq: -1", "--eq-r: -1", "--eq-c: -1", "--eq-d3: 99", "--eq-d4: 99",
        "--in-check: 0", "--has-kcap: 0",
        "--mg-active: 0", "--mg-is-leaf: 0",
        "--best-mk: -1", "--best-g: -1", "--best-from: -1", "--best-to: -1",
        "--best-ord: -99999", "--best-id: -1", "--best-delta: 0", "--best-see: 0",
        "--best-iscap: 0", "--best-ischk: 0", "--leaf-mate: 0", "--leaf-delta: 0",
        "--our-mat: 0", "--en-mat: 0", "--leaf-has-q: 0", "--leaf-extra: 0", "--mop-bonus: 0",
        "--h1-val: 0", "--h1-sq: -1", "--h2-val: 0",
    ]
    stub_css = "; ".join(stub_parts) + ";"

    return [
        f"@keyframes latch-a {{\n  0%, 100% {{\n{kf_a}\n  }}\n}}",
        f"@keyframes latch-b {{\n  0%, 100% {{\n{kf_b}\n  }}\n}}",
        f"/* Clamp unregistered latch vars on .board-shell to stop descendant invalidation. */\n.board-shell {{ {fw} }}",
        f"""
.engine {{
  animation: latch-a 1s steps(1) 1ms infinite paused, latch-b 1s steps(1) 1ms infinite paused;
{cur_a}
}}
@container clk style(--clk-bank: 1) {{
  .engine {{
{cur_b}
  }}
}}
@container wake style(--awake: 1) {{
  @container clk style(--clk-run-a: 1) {{
    .engine {{ animation-play-state: running, paused; {stub_css} }}
  }}
  @container clk style(--clk-run-b: 1) {{
    .engine {{ animation-play-state: paused, running; {stub_css} }}
  }}
}}
@container wake style(--awake: 0) {{
  .engine {{ animation-play-state: paused, paused; --stub: 0; }}
}}
""",
    ]
