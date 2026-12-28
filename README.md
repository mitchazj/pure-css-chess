I wrote my own chess engine from scratch, and stuffed it into css rules so you don’t have to.

It runs a 5-ply alpha-beta search in a single standalone HTML file with zero JavaScript — using Chrome 154+ CSS `if()`, range `style()` queries, `@function`, `@container`, and paused `@keyframes` animation latches to store board state, generate legal moves across all 64 squares, and evaluate the game tree. Open `chess.html` in Chrome 154+ (or play live at [canyoubeatastylesheet.com](https://canyoubeatastylesheet.com)), or run `npm run build` and `npm test` to poke around the generator.

a love letter to chess and CSS by @mitchazj
