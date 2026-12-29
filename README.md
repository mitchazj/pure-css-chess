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

---
a love letter to chess and CSS, by @mitchazj
