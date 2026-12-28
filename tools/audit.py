#!/usr/bin/env python3
"""Static CSS auditor checking syntax, custom properties, Blink pitfalls."""
import re
import sys
from pathlib import Path

UI_INHERITED_ALLOWLIST = {
    "--awake", "--wake-name", "--input-sq", "--input-gen", "--ai-enabled",
    "--vis-turn", "--vis-sel", "--vis-mc", "--vis-go", "--vis-ai",
    "--vis-ticks", "--vis-depth", "--vis-last-from", "--vis-last-to",
    "--vis-eval", "--vis-in-check", "--vis-king-sq",
    "--pc", "--lm",
    "--hv", "--hn", "--hi",
} | {f"--vis-s{i}" for i in range(64)} | {f"--vis-lm{i}" for i in range(64)}


def audit_html(path: Path) -> int:
    text = path.read_text(encoding="utf-8")
    style_blocks = re.findall(r"<style[^>]*>(.*?)</style>", text, re.S)
    css = "\n".join(style_blocks)
    css_clean = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    body_m = re.search(r"<body[^>]*>(.*)</body>", text, re.S)
    body = body_m.group(1) if body_m else ""

    reg_props: dict[str, dict[str, str]] = {}
    for m in re.finditer(r"@property\s+(--[a-zA-Z0-9_-]+)\s*\{([^}]*)\}", css_clean):
        name, inner = m.group(1), m.group(2)
        inh_m = re.search(r"inherits\s*:\s*(true|false)", inner)
        syn_m = re.search(r'syntax\s*:\s*"([^"]+)"', inner)
        init_m = re.search(r"initial-value\s*:\s*([^;]+)", inner)
        reg_props[name] = {
            "inherits": inh_m.group(1) if inh_m else "?",
            "syntax": syn_m.group(1) if syn_m else "?",
            "init": init_m.group(1).strip() if init_m else "",
        }

    declared = set(re.findall(r"(?<![a-zA-Z0-9_-])(--[a-zA-Z0-9_-]+)\s*:", css_clean))
    declared |= set(re.findall(r"(?<![a-zA-Z0-9_-])(--[a-zA-Z0-9_-]+)\s*:", body))

    fn_names = set(re.findall(r"@function\s+(--[a-zA-Z0-9_-]+)\s*\(", css_clean))
    fn_params = set()
    for m in re.finditer(r"@function\s+--[a-zA-Z0-9_-]+\s*\(([^)]*)\)", css_clean):
        fn_params |= set(re.findall(r"--[a-zA-Z0-9_-]+", m.group(1)))

    var_refs = set(re.findall(r"var\(\s*(--[a-zA-Z0-9_-]+)", css_clean))
    var_refs |= set(re.findall(r"var\(\s*(--[a-zA-Z0-9_-]+)", body))
    style_refs = set(re.findall(r"style\(\s*(--[a-zA-Z0-9_-]+)\s*(?::|[<>]=?)", css_clean))

    errors: list[str] = []
    warnings: list[str] = []

    known = set(reg_props) | declared | fn_params
    dangling = sorted(v for v in var_refs if v not in known)
    if dangling:
        errors.append(f"Dangling var() references ({len(dangling)}): {dangling[:15]}")

    unreg_style = sorted(
        s for s in style_refs
        if s not in reg_props and s not in fn_params
    )
    if unreg_style:
        errors.append(f"Unregistered properties in style() ({len(unreg_style)}): {unreg_style[:15]}")

    bad_neq = re.findall(r"style\([^)]*!=", css_clean)
    if bad_neq:
        errors.append(f"Invalid '!=' in style() (use 'not style(...)'): {bad_neq[:5]}")

    # Unparenthesized and/or not style() drops declarations in Blink.
    bad_not = re.findall(r"(?:and|or)\s+not\s+style\(", css_clean)
    if bad_not:
        errors.append(f"Unparenthesized 'and/or not style(' (must be '(not style(...))'): {len(bad_not)} occurrences")

    # Chrome 154 bug: both-negative style() range always compares '<'.
    bad_neg_range = re.findall(r"style\([^)]*[<>]=?\s*-[0-9]+", css_clean)
    if bad_neg_range:
        errors.append(f"Negative literal in style() range (Chrome 154 both-negative bug): {bad_neg_range[:5]}")

    # Missing spaces around '+' in calc() causes IACVT.
    bad_calc = re.findall(r"calc\([^;{}]*[0-9a-zA-Z)]\+[0-9a-zA-Z(][^;{}]*\)", css_clean)
    if bad_calc:
        errors.append(f"Missing spaces around '+' in calc() ({len(bad_calc)}): {bad_calc[:5]}")

    inh_true = sorted(k for k, v in reg_props.items() if v["inherits"] == "true")
    leaks = [k for k in inh_true if k not in UI_INHERITED_ALLOWLIST]
    if leaks:
        warnings.append(f"Non-UI inherits:true properties ({len(leaks)}): {leaks[:15]}")

    for req_inh in ("--pc", "--lm"):
        if req_inh in reg_props and reg_props[req_inh]["inherits"] != "true":
            errors.append(f"{req_inh} must have inherits:true so .sq::before/.sq::after pseudo-elements render!")

    if css_clean.count("{") != css_clean.count("}"):
        errors.append(f"Unbalanced braces: {{={css_clean.count('{')} vs }}={css_clean.count('}')}")
    if css_clean.count("(") != css_clean.count(")"):
        errors.append(f"Unbalanced parens: (={css_clean.count('(')} vs )={css_clean.count(')')}")

    # Zero-JS invariant.
    if re.search(r"<script\b", text, re.I):
        errors.append("Found <script> tag — engine must be 100% zero-JavaScript!")

    # Browser-compatibility fallback banner invariant.
    if 'class="compat-banner"' not in body or not re.search(r"@supports\s*\([^)]*if\(", css_clean):
        errors.append("Missing @supports (if()) .compat-banner fallback for older browsers!")

    # Purely-latched --vis-* anti-flicker invariant (no combinational vars that reset on stub frames).
    for m in re.finditer(r"(?:^|[;{}]\s*)(--vis-[a-zA-Z0-9_-]+)\s*:\s*([^;{}]+);", css_clean, re.M):
        vname, vexpr = m.group(1), m.group(2)
        refs = set(re.findall(r"(?:var|style)\(\s*(--[a-zA-Z0-9_-]+)", vexpr))
        bad_refs = sorted(r for r in refs if not (r.startswith("--cur-") or r.startswith("--vis-")))
        if bad_refs:
            errors.append(f"Unlatched combinational dependency in {vname}: {bad_refs} (causes stub-frame flicker!)")

    # Complete .board-shell firewall invariant (clamps every latch-a/latch-b register + inputs).
    kf_a_m = re.search(r"@keyframes\s+latch-a\s*\{(.*?)\}\s*\}", css_clean, re.S)
    shell_m = re.search(r"\.board-shell\s*\{([^}]*)\}", css_clean, re.S)
    if kf_a_m and shell_m:
        latch_names = re.findall(r"--a-([a-zA-Z0-9_-]+)\s*:", kf_a_m.group(1))
        shell_decl = set(re.findall(r"(--[a-zA-Z0-9_-]+)\s*:", shell_m.group(1)))
        missing_fw = []
        for req in ("--input-sq", "--input-gen", "--awake"):
            if req not in shell_decl:
                missing_fw.append(req)
        for lname in latch_names:
            for pfx in ("--a-", "--b-"):
                if f"{pfx}{lname}" not in shell_decl:
                    missing_fw.append(f"{pfx}{lname}")
        if missing_fw:
            errors.append(f".board-shell firewall missing {len(missing_fw)} vars: {missing_fw[:10]}")

    dom_nodes = len(re.findall(r"<(?!/)([a-zA-Z][a-zA-Z0-9]*)\b", body))
    inh_false = sum(1 for v in reg_props.values() if v["inherits"] == "false")
    print(f"=== CSS Audit: {path} ===")
    print(f"  Size:       {len(text):,} B (CSS {len(css):,} B, HTML {len(body):,} B)")
    print(f"  DOM nodes:  {dom_nodes}")
    print(f"  @property:  {len(reg_props)} total ({len(inh_true)} inherits:true, {inh_false} inherits:false)")
    print(f"  @function:  {len(fn_names)}")
    print(f"  Expressions: {len(re.findall(r'if[(]', css_clean)):,} if(), "
          f"{len(re.findall(r'style[(]', css_clean)):,} style(), "
          f"{len(re.findall(r'var[(]', css_clean)):,} var(), "
          f"{len(re.findall(r'@keyframes', css_clean)):,} @keyframes, "
          f"{len(re.findall(r'@container', css_clean)):,} @container")

    for w in warnings:
        print(f"  [WARN]  {w}")
    for e in errors:
        print(f"  [ERROR] {e}")

    if not errors:
        print("  AUDIT OK (0 errors)")
        return 0
    return 1


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("chess.html")
    sys.exit(audit_html(target))
