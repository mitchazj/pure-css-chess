I wrote my own chess engine from scratch, and stuffed it into css rules so you don’t have to.

**How does it work?** It runs a 5-ply alpha-beta search in a single standalone HTML/CSS file with _zero_ JavaScript or WASM — using Chrome 154+ CSS `if()`, range `style()` queries, `@function`, `@container`, and paused `@keyframes` animation latches to store board state, generate legal moves across all 64 squares, and evaluate the game tree.

**What does that^ mean?** Basically it's a _very_ complex CSS animation, that happens to change its course depending on user interaction with the page. I managed to hide a real, novel chess engine in the logic of the animation so that it genuinely does real pruned alpha/beta eval. There's also a lot of deliberate engineering so that the performance is ~reasonable. If you're careless, it's way too easy to trigger a re-render cascade which destabilises the CSS hacks that make this possible 👍

**How strong is it?** I think it's about ~1400 ELO.

**Try it out:** Open `chess.html` in Chrome 154+ (or play live at [canyoubeatastylesheet.com](https://canyoubeatastylesheet.com))

**Build:** run `npm run build` and `npm test` to poke around the generator.

### Timeline
- Where it all started: https://x.com/mitchazj/status/1761720814523867467?M5=SL6iZnpLSofLuUnpDDI&s=20
- April 2026: https://x.com/mitchazj/status/2039526358704115730?M5=jf_EWzLHFSmb_9ezlWs&s=20
- 28th Dec 2026: published online at [canyoubeatastylesheet.com](https://canyoubeatastylesheet.com) after doing some perf & ELO strength optimisation

### Blowing Opus / Fable's mind with this, earlier this year:

| Question | Reveal | Result |
| - | - | - |
| <img width="1508" height="2088" alt="CleanShot 2026-12-28 at 16 10 56@2x" src="https://github.com/user-attachments/assets/cd01934a-bdda-47fc-925e-69a6073c7140" /> | <img width="1508" height="2088" alt="CleanShot 2026-12-28 at 16 11 07@2x" src="https://github.com/user-attachments/assets/c2d55292-aec2-47cc-ac18-3739918710b7" /> | <img width="1508" height="2088" alt="CleanShot 2026-12-28 at 16 11 17@2x" src="https://github.com/user-attachments/assets/9996dba5-f886-4db1-a78c-65cf9bd7bfda" /> |

### I don't believe my eyes, how on earth can CSS do this?

There's a few magnificant hacks that all come together to make this possible:

- ✨ the dark horse is that it's possible to write a real `for` loop in CSS ✨
- I implemented a gajillion perf optimisations around that dark horse to make chess feasible
  - eg: all 130+ board and search variables are bit/base-13 packed into 30 registers, so Blink doesn't 💩 the 🛌 entirely
  - careful separation of concerns and heavy usage of `inherits: false` to prevent style recalc churn
- dual radio buttons per square, working in tandem, that makes user input smooth / seamless or "feel like buttons"

### What's that, a `for` loop in CSS?

We probably all know what a simple `for` loop in `js` looks like:

```js
let n = 0;
for (;;) {
  n = n + 1;
}
```

This is that same for loop in `css` (try pasting this into an `.html` file and open it in Chrome 154+)

```html
<!doctype html>
<style>
@property --clock { syntax: "<integer>"; inherits: true; initial-value: 0; }
@property --n     { syntax: "<integer>"; inherits: true; initial-value: 0; }
@property --next  { syntax: "<integer>"; inherits: true; initial-value: 0; }

/* for (;;) */
@keyframes clock {
  0% { --clock: 0; }  25% { --clock: 1; }  50% { --clock: 2; }  75%, 100% { --clock: 3; }
}
.clock { animation: clock 400ms step-end infinite; }

/* set the stage so we can self-reference _between_ keyframes */
@keyframes save-a { 0%, 100% { --a: var(--next); } }
@keyframes save-b { 0%, 100% { --b: var(--next); } }

.loop {
  animation: save-a 1s steps(1) infinite paused, save-b 1s steps(1) infinite paused;

  --n: var(--b, 0);              /* let n = 0 */
  --next: calc(var(--n) + 1);    /* to quote Q_rsqrt from Quake III Arena: `what the fuck?` */

  /* first half: read B, write A */
  @container style(--clock: 0) { animation-play-state: running, paused; }

  /* second half: read A, write B */
  @container style(--clock >= 2) { --n: var(--a, 0); }
  @container style(--clock: 2) { animation-play-state: paused, running; }
}

/* print it */
.loop::after { counter-reset: n var(--n); content: counter(n); }
</style>

<div class="clock"><div class="loop"></div></div>
```

TLDR of the above:

- **`@property --clock / --n / --next`** — this tells CSS these are real integers, so `calc()` evaluates them, instead of treating them as text.
- **`@keyframes clock` + `.clock`** — ticks `--clock` through `0 → 1 → 2 → 3 → 0…` forever (`for (;;)`).
- **`@keyframes save-a` / `save-b`** — the core of the hack. A paused animation freezes whatever value it last read, so unpausing and re-pausing it snapshots `--next`.
- **`--n` & `--next`** — `--n` reads from the active save. `--next` computes `--n + 1`.
- **`--clock: 0`** — Blink reads `save-b`, unpauses `save-a` to snapshot `--next` into `save-a`.
- **`--clock: 1`** — Quiet gap so `A` finishes freezing before anything reads it.
- **`--clock: 2`** — Blink switches `--n` to read from `A`, unpauses `save-b` to snapshot `--next` into `save-b`.
- **`--clock: 3`** — Another quiet gap, so `B` finishes freezing, then the loop repeats etc etc.
- **`.loop::after`** — prints `--n` to the screen using a CSS `counter()`

In table form:

| Clock | Reads | Writes |
| --- | --- | --- |
| `0` | `B` | `A` |
| `1` | `B` | *(quiet)* |
| `2` | `A` | `B` |
| `3` | `A` | *(quiet)* |

That's the core of it. What this engine does is swap `calc(var(--n) + 1)` for a full 64-square ray scan, move generator, and 5-ply alpha-beta search. We then just have to perf-maxx to keep blink's style recalc fast enough to beat the clock, otherwise the animation becomes unstable.

---
The world heading the way that it is; this project is probably the last cool thing that I built an MVP of with entirely my own brain, without LLM assistance. :)

a love letter to chess and CSS, by @mitchazj
