#!/usr/bin/env node
/** Verify chess.html tactical puzzles in Chrome against tools/model.mjs. */
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright-core';
import { fenToBoard, searchCSSModel, sqName } from './model.mjs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const CHROME_PATH = process.env.CHROME_PATH || '/usr/bin/google-chrome';
const HTML_PATH = path.resolve(__dirname, '..', process.argv[2] || 'chess.html');

function packBoardRegs(board) {
  const regs = [];
  for (let g = 0; g < 13; g++) {
    const sqs = [];
    for (let k = 0; k < 5 && g * 5 + k < 64; k++) sqs.push(g * 5 + k);
    let val = 0;
    for (let k = sqs.length - 1; k >= 0; k--) val = val * 13 + board[sqs[k]];
    regs.push(val);
  }
  return regs;
}

/** Patch chess.html fallback registers for a Black-to-move starting FEN. */
function patchFenStart(html, fen) {
  const { board, cst, ep } = fenToBoard(fen);
  const bps = packBoardRegs(board);
  // g0 with turn=1, sel=-1, given castling.
  const g0 = 1 + cst * 8;
  // g1 with ep set, others initial.
  const g1 = (ep + 1) * 128;

  let out = html;
  for (let g = 0; g < 13; g++) {
    out = out.replace(new RegExp(`--cur-bp${g}: var\\(--a-bp${g}, \\d+\\);`), `--cur-bp${g}: var(--a-bp${g}, ${bps[g]});`);
    out = out.replace(new RegExp(`--cur-bp${g}: var\\(--b-bp${g}, \\d+\\);`), `--cur-bp${g}: var(--b-bp${g}, ${bps[g]});`);
  }
  out = out.replace(/--cur-g0: var\(--a-g0, \d+\);/, `--cur-g0: var(--a-g0, ${g0});`);
  out = out.replace(/--cur-g0: var\(--b-g0, \d+\);/, `--cur-g0: var(--b-g0, ${g0});`);
  out = out.replace(/--cur-g1: var\(--a-g1, \d+\);/, `--cur-g1: var(--a-g1, ${g1});`);
  out = out.replace(/--cur-g1: var\(--b-g1, \d+\);/, `--cur-g1: var(--b-g1, ${g1});`);
  // Start awake so Black AI searches on load.
  out = out.replace('--wake-name: none;', '--wake-name: wk0;');
  return out;
}

const PUZZLES = [
  {
    name: 'Back-rank Mate-in-1 (Ra1#)',
    fen: 'r5k1/5ppp/8/8/8/8/5PPP/6K1 b - - 0 1',
    ok: (m) => m === 'a8a1',
  },
  {
    name: 'Mate-in-2 (1...Qxe1+! 2.Rxe1 Rxe1#)',
    fen: '4r1k1/5ppp/8/8/8/2q5/5PPP/R3R1K1 b - - 0 1',
    ok: (m) => m === 'c3e1' || m === 'e8e1',
  },
  {
    name: '5-Ply Mate-in-3 (1...Rxe2! 2.Rxe2 Rd1+ 3.Re1 Rxe1#)',
    fen: '3rr1k1/5ppp/8/8/8/8/4RPPP/4R1K1 b - - 0 1',
    ok: (m) => m === 'e8e2',
  },
  {
    name: 'Kd8 regression (block/defend f7, NOT Kd8)',
    fen: 'r1bqkbnr/pppp1ppp/2n5/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 0 1',
    ok: (m) => ['g7g6', 'd8e7', 'd8f6', 'g8h6'].includes(m),
  },
  {
    name: 'Scholar mate defense (defend f7)',
    fen: 'r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5Q2/PPPP1PPP/RNB1K1NR b KQkq - 0 1',
    ok: (m) => ['g8f6', 'g8h6', 'd8f6', 'd8e7'].includes(m),
  },
  {
    name: 'Win hanging Queen (Rxd4)',
    fen: '4k3/8/8/8/3Q4/8/6K1/3r4 b - - 0 1',
    ok: (m) => m === 'd1d4',
  },
  {
    name: 'Pinned Rook captures pinner (Rxe2)',
    fen: '4k3/4r3/8/8/8/8/4R3/4K3 b - - 0 1',
    ok: (m) => m === 'e7e2',
  },
  {
    name: 'Avoid Nc6+ discovered-check Queen trap (Be6/Be7)',
    fen: 'r1bqkb1r/ppp2ppp/2pn4/4N3/8/8/PPPP1PPP/RNBQR1K1 b kq - 0 1',
    ok: (m) => m === 'c8e6' || m === 'f8e7',
  },
  {
    name: 'Win Queen via discovered check (1...Nxc3+!)',
    fen: 'r1b1r1k1/pppp1ppp/8/8/4n3/2P5/PPP2PPP/RNBQK2R b KQ - 0 1',
    ok: (m) => m === 'e4c3',
  },
  {
    name: 'Petrov 4.Qe2 trap (do NOT retreat Ne4 into Nc6+!)',
    fen: 'rnbqkb1r/pppp1ppp/8/4N3/4n3/8/PPPPQPPP/RNB1KB1R b KQkq - 1 4',
    ok: (m) => !m.startsWith('e4'),
  },
  {
    name: 'Open Petrov Qe2 trap (do NOT retreat Ne4 into Nc6+!)',
    fen: 'r1bqkb1r/ppp2ppp/8/4N3/4n3/8/PPPPQPPP/RNB1K2R b KQkq - 0 6',
    ok: (m) => !m.startsWith('e4'),
  },
];

const htmlBase = fs.readFileSync(HTML_PATH, 'utf8');
const browser = await chromium.launch({
  executablePath: CHROME_PATH,
  headless: true,
  args: ['--no-sandbox', '--disable-dev-shm-usage'],
});

let passed = 0;
try {
  console.log('=== LIVE CHROME 154 PURE-CSS TACTICAL SUITE ===');
  for (const pz of PUZZLES) {
    const { board, cst } = fenToBoard(pz.fen);
    const model = searchCSSModel(board, cst);

    const page = await browser.newPage();
    await page.setContent(patchFenStart(htmlBase, pz.fen), { waitUntil: 'load' });
    await page.evaluate(() => {
      window.__snap = null;
      window.__wipes = 0;
      window.__maxTk = 0;
      function pump() {
        const cs = getComputedStyle(document.querySelector('.engine'));
        const g = (k) => parseInt(cs.getPropertyValue(k).trim(), 10);
        const s = {
          mc: g('--cur-mc'), st: g('--cur-ai-st'), tk: g('--cur-s-ticks'),
          ltk: g('--cur-last-ticks'), lit: g('--cur-last-iter'),
          pvSc: g('--cur-pv-sc'), lf: g('--cur-lf'), lt: g('--cur-lt'),
        };
        if (s.st === 2 && s.tk < window.__maxTk) window.__wipes++;
        if (s.st === 2 && s.tk > window.__maxTk) window.__maxTk = s.tk;
        window.__snap = s;
        requestAnimationFrame(pump);
      }
      requestAnimationFrame(pump);
    });

    const t0 = Date.now();
    while (Date.now() - t0 < 15000) {
      const s = await page.evaluate(() => window.__snap);
      if (s && s.mc >= 1) break;
      await page.waitForTimeout(50);
    }
    const wallSec = (Date.now() - t0) / 1000;
    const { snap, wipes } = await page.evaluate(() => ({ snap: window.__snap, wipes: window.__wipes }));
    const cssMove = snap && snap.mc >= 1 ? sqName(snap.lf) + sqName(snap.lt) : 'TIMEOUT';
    const tacticOk = pz.ok(cssMove);
    const parityOk = cssMove === model.move && snap.ltk === model.ticks && snap.lit === model.depth;
    const speedOk = wallSec < 10.0;
    const allOk = tacticOk && parityOk && speedOk && wipes === 0;
    if (allOk) passed++;

    console.log(
      `  [${allOk ? 'PASS' : 'FAIL'}] ${pz.name.padEnd(50)} -> ${cssMove} ` +
      `(d=${snap?.lit}, tk=${snap?.ltk}, ${wallSec.toFixed(2)}s, wipes=${wipes}, parity=${parityOk ? 'EXACT' : 'DIFF:' + model.move + '/' + model.ticks})`
    );
    await page.close();
  }
  console.log(`\nTACTICS SUMMARY: ${passed}/${PUZZLES.length} passed (all < 10s, 0 wipes, 100% parity)`);
  process.exitCode = passed === PUZZLES.length ? 0 : 1;
} finally {
  await browser.close();
}
