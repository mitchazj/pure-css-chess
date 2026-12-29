"""Stage 8: board DOM markup and UI styles."""
from ..config import MAX_TICKS
from ..state import reg_prop


def emit_props() -> list[str]:
    return [
        reg_prop("--si", 0, inherits=False),
        # --pc and --lm must inherit for .sq::after and .sq::before.
        reg_prop("--pc", 0, inherits=True),
        reg_prop("--lm", 0, inherits=True),
    ]


def emit_css() -> list[str]:
    return [f"""
*, *::before, *::after {{ box-sizing: border-box; }}
body {{
  margin: 0;
  min-height: 100vh;
  background: #14171c;
  color: #e7ebf0;
  font-family: ui-sans-serif, system-ui, -apple-system, sans-serif;
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 20px 16px 32px;
  gap: 14px;
}}
.sr-only {{
  position: absolute; top: 0; left: 0; width: 1px; height: 1px; margin: -1px; overflow: hidden; clip: rect(0 0 0 0); border: 0; pointer-events: none;
}}
header {{
  display: flex; flex-direction: column; align-items: center; gap: 4px; text-align: center;
}}
h1 {{
  margin: 0; font-size: 1.35rem; font-weight: 700; letter-spacing: -0.02em; color: #f5f7fa;
}}
.subtitle {{
  font-size: 0.82rem; color: #8c96a6;
}}
.subtitle a {{
  color: #b7c2d4; text-decoration: none; border-bottom: 1px solid rgba(183, 194, 212, 0.3);
  transition: color 0.15s ease, border-color 0.15s ease;
}}
.subtitle a:hover {{
  color: #f5f7fa; border-color: rgba(245, 247, 250, 0.65);
}}
.star-icon {{
  color: #f3cf5c;
}}
.subtitle a.star-inline {{
  color: #d5dce6;
}}
.subtitle a.star-inline:hover {{
  color: #f5f7fa; border-color: rgba(243, 207, 92, 0.65);
}}
.compat-banner {{
  width: 518px; max-width: 94vw;
  background: rgba(229, 72, 77, 0.14); border: 1px solid rgba(229, 72, 77, 0.45);
  color: #ffb3b5; border-radius: 8px; padding: 10px 14px;
  font-size: 0.82rem; line-height: 1.45; text-align: center;
}}
@supports (color: if(style(--si: 0): red; else: blue)) {{
  .compat-banner {{ display: none; }}
}}

.board-shell {{
  display: flex; flex-direction: column; align-items: center; gap: 10px;
}}
.board {{
  display: grid;
  grid-template-columns: repeat(8, 64px);
  grid-template-rows: repeat(8, 64px);
  border: 3px solid #2c3340;
  border-radius: 6px;
  overflow: hidden;
  box-shadow: 0 18px 48px rgba(0, 0, 0, 0.5);
  user-select: none;
  contain: layout paint;
}}
@media (max-width: 560px) {{
  .board {{ grid-template-columns: repeat(8, 11.5vw); grid-template-rows: repeat(8, 11.5vw); }}
}}
.sq {{
  position: relative;
  display: flex; align-items: center; justify-content: center;
  background-color: if(
    style(--vis-king-sq: var(--si)): #d94b4f;
    else: var(--bg)
  );
  outline: 4px solid if(style(--vis-king-sq: var(--si)): #f05252; else: transparent);
  outline-offset: -4px;
  box-shadow: if(
    style(--vis-sel: var(--si)): inset 0 0 0 4px #f3cf5c;
    style(--vis-last-from: var(--si)) or style(--vis-last-to: var(--si)): inset 0 0 0 99px rgba(243, 207, 92, 0.34);
    else: none
  );
}}
.sq.l {{ --bg: #ead6b5; }}
.sq.d {{ --bg: #a97c52; }}
/* U+FE0E text selector prevents macOS color emoji pawns. */
.sq::after {{
  content: if(
    style(--pc: 1) or style(--pc: 7): "♟\\FE0E";
    style(--pc: 2) or style(--pc: 8): "♞\\FE0E";
    style(--pc: 3) or style(--pc: 9): "♚\\FE0E";
    style(--pc: 4) or style(--pc: 10): "♜\\FE0E";
    style(--pc: 5) or style(--pc: 11): "♛\\FE0E";
    style(--pc: 6) or style(--pc: 12): "♝\\FE0E";
    else: ""
  );
  font-family: "Apple Symbols", "Segoe UI Symbol", "Noto Sans Symbols 2", "DejaVu Sans", serif;
  font-size: 44px;
  line-height: 1;
  pointer-events: none;
  z-index: 2;
  color: if(style(--pc >= 7): #17191e; else: #ffffff);
  text-shadow: if(
    style(--pc >= 7): 0 1px 1px rgba(255,255,255,0.28);
    else: 0 1px 2px rgba(0,0,0,0.9)
  );
}}
/* Legal move dot; --vis-lm stays constant on stub frames. */
.sq::before {{
  content: "";
  position: absolute;
  pointer-events: none;
  z-index: 3;
  display: if(style(--lm: 1): block; else: none);
  width: if(style(--pc > 0): 54px; else: 18px);
  height: if(style(--pc > 0): 54px; else: 18px);
  border-radius: 50%;
  background: if(style(--pc > 0): transparent; else: rgba(20, 23, 28, 0.32));
  border: if(style(--pc > 0): 5px solid rgba(20, 23, 28, 0.35); else: none);
}}
/* Twin radio click targets, disabled during AI search. */
.sq label {{
  position: absolute; inset: 0; cursor: pointer; z-index: 4;
  pointer-events: if(style(--vis-ai: 1) or style(--vis-go > 0): none; else: auto);
}}
.sq label.b {{ z-index: 3; }}
""" + "\n".join(
        f"#sq{sq}:checked ~ .wake .sq[data-s=\"{sq}\"] label.a {{ pointer-events: none; }}"
        for sq in range(64)
    ) + f"""

.hud {{
  width: 518px; max-width: 94vw;
  background: #1c2129; border: 1px solid #2b323f; border-radius: 8px;
  padding: 10px 14px;
  display: flex; flex-direction: column; gap: 8px;
}}
.hud-row {{
  display: flex; align-items: center; justify-content: space-between; font-size: 0.88rem;
}}
.status-wrap {{
  display: inline-flex; align-items: baseline; font-weight: 600;
}}
.status-text::after {{
  content: if(
    style(--vis-go: 1): "Checkmate — White wins!";
    style(--vis-go: 2): "Checkmate — Black wins!";
    style(--vis-go: 3): "Draw — Stalemate";
    style(--vis-ai: 1): "CSS is thinking…";
    style(--vis-turn: 0): "White to move";
    else: "Black to move"
  );
  color: if(
    style(--vis-go > 0): #f3cf5c;
    style(--vis-ai: 1): #7cc4ff;
    style(--vis-in-check: 1): #ff6b6b;
    else: #e7ebf0
  );
}}
.check-tag {{
  color: #ff6b6b;
  display: if(style(--vis-go: 0) and style(--vis-in-check: 1): inline; else: none);
  pointer-events: none;
}}
.meta-text {{
  font-variant-numeric: tabular-nums;
  font-size: 0.78rem; color: #8c96a6;
  counter-reset: tk var(--vis-ticks) dp var(--vis-depth);
}}
.meta-text::after {{
  content: if(
    style(--vis-ticks: 0): "Depth - · 0 ticks";
    else: "Depth " counter(dp) " · " counter(tk) " ticks"
  );
}}
@keyframes think-bar {{
  0%   {{ transform: translateX(-100%); }}
  100% {{ transform: translateX(350%); }}
}}
.progress-track {{
  height: 5px; background: #12151a; border-radius: 3px; overflow: hidden;
  opacity: if(style(--vis-ai: 1): 1; else: 0.25);
}}
.progress-fill {{
  height: 100%; width: 32%;
  background: linear-gradient(90deg, #4ea1ff, #7ce0b8);
  display: if(style(--vis-ai: 1): block; else: none);
  animation: think-bar 1.1s ease-in-out infinite;
}}

/* Controls lock during AI search to prevent phase-change wipes. */
.controls-panel {{
  width: 518px; max-width: 94vw;
  display: flex; flex-direction: column; align-items: center; gap: 10px;
  margin-top: 4px;
}}
.controls-row {{
  display: flex; flex-wrap: wrap; align-items: center; justify-content: center; gap: 10px;
}}
.speed-pill {{
  display: inline-flex; align-items: center; gap: 2px;
  background: #1b2028; border: 1px solid #2b3340; border-radius: 999px;
  padding: 4px;
  box-shadow: inset 0 1px 2px rgba(0, 0, 0, 0.35);
}}
.speed-pill label {{
  display: inline-flex; align-items: center; gap: 6px;
  padding: 6px 15px; border-radius: 999px;
  font-size: 0.82rem; font-weight: 500; color: #8c96a6;
  cursor: pointer; user-select: none;
  pointer-events: if(style(--vis-ai: 1): none; else: auto);
  opacity: if(style(--vis-ai: 1): 0.55; else: 1);
  transition: background-color 0.15s ease, color 0.15s ease, box-shadow 0.15s ease;
}}
.speed-pill label:hover {{ color: #d5dce6; }}
#spd-turbo:checked ~ .wake .speed-pill label[for="spd-turbo"],
#spd-normal:checked ~ .wake .speed-pill label[for="spd-normal"],
#spd-eco:checked ~ .wake .speed-pill label[for="spd-eco"] {{
  background: #f5f7fa; color: #14171c; font-weight: 600;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.38);
}}
.ai-pill {{
  display: inline-flex; align-items: center; gap: 6px;
  background: #1b2028; border: 1px solid #2b3340; border-radius: 999px;
  padding: 9px 14px; font-size: 0.8rem; font-weight: 500; color: #8c96a6;
  cursor: pointer; user-select: none;
  pointer-events: if(style(--vis-ai: 1): none; else: auto);
  opacity: if(style(--vis-ai: 1): 0.55; else: 1);
  transition: border-color 0.15s ease, color 0.15s ease;
}}
.ai-pill::before {{
  content: ""; width: 8px; height: 8px; border-radius: 50%;
  background: #525d6e; display: inline-block;
}}
#ai-toggle:checked ~ .wake .ai-pill {{
  border-color: rgba(124, 196, 255, 0.45); color: #e7ebf0;
}}
#ai-toggle:checked ~ .wake .ai-pill::before {{
  background: #4ea1ff; box-shadow: 0 0 8px rgba(78, 161, 255, 0.7);
}}
.speed-note {{
  margin: 0; max-width: 470px; text-align: center;
  font-size: 0.76rem; line-height: 1.45; color: #7c8696;
}}
.about {{
  width: 518px; max-width: 94vw;
  margin-top: 28px; padding-top: 24px;
  border-top: 1px solid #242a35;
  display: flex; flex-direction: column; align-items: center; gap: 18px;
  text-align: center;
}}
.about-qa {{
  width: 100%;
  border-collapse: collapse;
  border: 0;
  text-align: left;
}}
.about-qa th, .about-qa td {{
  border: 0;
  padding: 0;
  vertical-align: top;
  font-size: 0.82rem;
  line-height: 1.55;
}}
.about-qa th {{
  width: 38%;
  padding-right: 18px;
  color: #e7ebf0;
  font-weight: 600;
}}
.about-qa td {{
  color: #9aa4b4;
}}
.about-qa tr + tr th, .about-qa tr + tr td {{
  padding-top: 14px;
}}
.about .about-nudge {{
  color: #c2cbd8;
}}
.about .about-nudge strong {{
  color: #f5f7fa; font-weight: 600;
}}
.about code {{
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 0.78rem;
  background: #1c2129; border: 1px solid #2b323f; border-radius: 4px;
  padding: 1px 5px; color: #e7ebf0;
}}
.about a:not(.star-cta) {{
  color: #7cc4ff; text-decoration: none;
  border-bottom: 1px solid rgba(124, 196, 255, 0.35);
  transition: color 0.15s ease, border-color 0.15s ease;
}}
.about a:not(.star-cta):hover {{
  color: #b4ddff; border-color: rgba(180, 221, 255, 0.75);
}}
.star-cta {{
  display: inline-flex; align-items: center; gap: 6px;
  margin-top: 10px;
  background: #1b2028; border: 1px solid #2e3645; border-radius: 999px;
  padding: 8px 16px;
  font-size: 0.82rem; font-weight: 600; color: #e7ebf0; text-decoration: none;
  transition: border-color 0.15s ease, background-color 0.15s ease, color 0.15s ease;
}}
.star-cta:hover {{
  border-color: rgba(243, 207, 92, 0.55); background: #222833; color: #f5f7fa;
}}
"""]


def emit_html_body() -> str:
    radios = []
    for sq in range(64):
        radios.append(f'<input class="sr-only" type="radio" name="sq" id="sq{sq}">')
        radios.append(f'<input class="sr-only" type="radio" name="sq" id="sqb{sq}">')

    squares = []
    for sq in range(64):
        r, c = sq >> 3, sq & 7
        cls = "l" if (r + c) % 2 == 0 else "d"
        squares.append(
            f'<div class="sq {cls}" data-s="{sq}" style="--si:{sq};--pc:var(--vis-s{sq});--lm:var(--vis-lm{sq})">'
            f'<label class="b" for="sqb{sq}"></label><label class="a" for="sq{sq}"></label></div>'
        )

    return f"""<body>
{''.join(radios)}
<input class="sr-only" type="checkbox" id="ai-toggle" checked>
<input class="sr-only" type="radio" name="spd" id="spd-turbo">
<input class="sr-only" type="radio" name="spd" id="spd-normal" checked>
<input class="sr-only" type="radio" name="spd" id="spd-eco">
<header>
  <h1>Pure CSS Chess Engine</h1>
  <div class="subtitle">Zero JavaScript. Built by <a href="https://x.com/mitchazj" target="_blank" rel="noopener">@mitchazj</a> · <a class="star-inline" href="https://github.com/mitchazj/pure-css-chess" target="_blank" rel="noopener"><span class="star-icon" aria-hidden="true">★</span> Star the GitHub Repo</a></div>
</header>
<div class="compat-banner" role="alert">This engine uses CSS <code>if()</code>, range <code>style()</code> queries, and <code>@function</code>, which require <strong>Chrome 154+</strong> (or another browser with CSS Values 5 &amp; Functions support).</div>
<div class="wake">
  <div class="clock">
    <div class="engine">
      <div class="board-shell">
        <div class="board">
          {''.join(squares)}
        </div>
        <div class="hud">
          <div class="hud-row">
            <span class="status-wrap"><span class="status-text"></span><span class="check-tag">&nbsp;— CHECK!</span></span>
            <span class="meta-text"></span>
          </div>
          <div class="progress-track"><div class="progress-fill"></div></div>
        </div>
        <div class="controls-panel">
          <div class="controls-row">
            <div class="speed-pill" role="radiogroup" aria-label="Clock speed">
              <label for="spd-turbo">Turbo</label>
              <label for="spd-normal">Normal</label>
              <label for="spd-eco">Eco</label>
            </div>
            <label class="ai-pill" for="ai-toggle">Enable AI</label>
          </div>
          <p class="speed-note">Turbo/Normal/Eco only affects move computation speed, not playing strength. M-series Macs should handle Turbo comfortably; step down to Normal or Eco if the board ever resets or feels unstable.</p>
        </div>
      </div>
    </div>
  </div>
</div>
<footer class="about">
  <table class="about-qa">
    <tbody>
      <tr>
        <th scope="row">Don't believe me?</th>
        <td class="about-nudge">Right click, click <strong>View Source</strong>, see for yourself that there are no <code>&lt;script&gt;</code> tags here!</td>
      </tr>
      <tr>
        <th scope="row">How is this remotely possible?</th>
        <td class="about-explain"><a href="https://github.com/mitchazj/pure-css-chess#i-dont-believe-my-eyes-how-on-earth-can-css-do-this" target="_blank" rel="noopener">See this brief explanation</a>. I'm working on a youtube video to explain the depths of it.</td>
      </tr>
    </tbody>
  </table>
  <a class="star-cta" href="https://github.com/mitchazj/pure-css-chess" target="_blank" rel="noopener"><span class="star-icon" aria-hidden="true">★</span> Star the GitHub Repo</a>
</footer>
</body>"""
