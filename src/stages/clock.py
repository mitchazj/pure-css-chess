"""Stage 0: radio input capture, wake timer, Ping-Pong clock."""
from ..config import CLOCK_MS, TURBO_MS, ECO_MS, WAKE_CYCLES, WAKE_MS
from ..state import reg_prop


def emit_props() -> list[str]:
    return [
        reg_prop("--awake", 0, inherits=True),
        reg_prop("--input-sq", -1, inherits=True),
        reg_prop("--input-gen", 0, inherits=True),
        reg_prop("--ai-enabled", 1, inherits=True),
        reg_prop("--clk-bank", 0, inherits=False),
        reg_prop("--clk-run-a", 0, inherits=False),
        reg_prop("--clk-run-b", 0, inherits=False),
        reg_prop("--stub", 0, inherits=False),
    ]


def emit_css() -> list[str]:
    out: list[str] = []

    # Sibling combinators avoid body-level :has() invalidation on square clicks.
    out.append("body { --ai-enabled: 1; }")
    out.append("body:has(#ai-toggle:not(:checked)) { --ai-enabled: 0; }")

    for sq in range(64):
        out.append(f"#sq{sq}:checked ~ .wake {{ --input-sq: {sq}; --input-gen: 0; --wake-name: wk{sq}; }}")
        out.append(f"#sqb{sq}:checked ~ .wake {{ --input-sq: {sq}; --input-gen: 1; --wake-name: wkb{sq}; }}")
        out.append(f"@keyframes wk{sq} {{ 0%, 99% {{ --awake: 1; }} 100% {{ --awake: 0; }} }}")
        out.append(f"@keyframes wkb{sq} {{ 0%, 99% {{ --awake: 1; }} 100% {{ --awake: 0; }} }}")

    # Wake container stays off body to limit style invalidation.
    out.append(f"""
.wake {{
  container-name: wake;
  --wake-name: none;
  --input-sq: -1;
  --input-gen: 0;
  --awake: 0;
  animation-name: var(--wake-name);
  animation-duration: {WAKE_MS}ms;
  animation-timing-function: step-end;
  animation-fill-mode: forwards;
}}
body:has(#spd-turbo:checked) .wake {{ animation-duration: {int(WAKE_CYCLES * TURBO_MS)}ms; }}
body:has(#spd-eco:checked) .wake {{ animation-duration: {int(WAKE_CYCLES * ECO_MS)}ms; }}
""")

    # Blink samples --next-* on pause (15%/65%); 0-15%/50-65% run stubbed.
    out.append(f"""
@keyframes master-clk {{
  0%   {{ --clk-bank: 0; --clk-run-a: 0; --clk-run-b: 1; }}
  15%  {{ --clk-bank: 0; --clk-run-a: 0; --clk-run-b: 0; }}
  50%  {{ --clk-bank: 1; --clk-run-a: 1; --clk-run-b: 0; }}
  65%  {{ --clk-bank: 1; --clk-run-a: 0; --clk-run-b: 0; }}
  100% {{ --clk-bank: 1; --clk-run-a: 0; --clk-run-b: 0; }}
}}
.clock {{
  container-name: clk;
  --clk-bank: 0;
  --clk-run-a: 0;
  --clk-run-b: 0;
  animation-name: master-clk;
  animation-duration: {CLOCK_MS}ms;
  animation-timing-function: step-end;
  animation-iteration-count: infinite;
  animation-play-state: paused;
}}
body:has(#spd-turbo:checked) .clock {{ animation-duration: {TURBO_MS}ms; }}
body:has(#spd-eco:checked) .clock {{ animation-duration: {ECO_MS}ms; }}
@container wake style(--awake: 1) {{
  .clock {{ animation-play-state: running; }}
}}
""")
    return out
