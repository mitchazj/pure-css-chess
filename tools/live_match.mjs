#!/usr/bin/env node
/** Play chess.html in Chrome as Black against Stockfish 19. */
import path from 'node:path';
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright-core';
import { Chess } from 'chess.js';
import { sqName } from './model.mjs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const CHROME_PATH = process.env.CHROME_PATH || '/usr/bin/google-chrome';
const HTML_PATH = path.resolve(__dirname, '..', 'chess.html');
const SF_BIN = path.resolve(__dirname, '..', 'node_modules/stockfish/bin/stockfish-19-lite-single.js');

function arg(name, def) {
  const idx = process.argv.indexOf(`--${name}`);
  return idx >= 0 && process.argv[idx + 1] ? process.argv[idx + 1] : def;
}
const NUM_GAMES = parseInt(arg('games', '4'), 10);
const ELO = parseInt(arg('elo', '1320'), 10);
const MAX_PLIES = parseInt(arg('max-plies', '80'), 10);
const SPEED = arg('speed', 'normal');

function sqIdx(name) { return (8 - parseInt(name[1], 10)) * 8 + (name.charCodeAt(0) - 97); }

function spawnSF(elo) {
  const p = spawn(process.execPath, [SF_BIN], { stdio: ['pipe', 'pipe', 'pipe'] });
  let buf = ''; const lines = []; let wake = null;
  p.stdout.on('data', (d) => {
    buf += d.toString();
    let i;
    while ((i = buf.indexOf('\n')) >= 0) {
      lines.push(buf.slice(0, i).trim()); buf = buf.slice(i + 1);
      if (wake) { const w = wake; wake = null; w(); }
    }
  });
  const nextLine = async () => { while (!lines.length) await new Promise((r) => { wake = r; }); return lines.shift(); };
  const send = (s) => p.stdin.write(s + '\n');
  return {
    async init() {
      send('uci'); while ((await nextLine()) !== 'uciok') {}
      if (elo) {
        send('setoption name UCI_LimitStrength value true');
        send(`setoption name UCI_Elo value ${elo}`);
      }
      send('isready'); while ((await nextLine()) !== 'readyok') {}
    },
    async move(fen) {
      send('ucinewgame'); send('isready'); while ((await nextLine()) !== 'readyok') {}
      send(`position fen ${fen}`); send('go movetime 80');
      while (true) { const l = await nextLine(); if (l.startsWith('bestmove ')) return l.split(' ')[1]; }
    },
    close() { send('quit'); p.kill(); },
  };
}

async function clickSq(page, sq) {
  const useB = await page.evaluate((s) => document.getElementById(`sq${s}`).checked, sq);
  await page.locator(`label[for="sq${useB ? 'b' : ''}${sq}"]`).click({ force: true });
}

const OPENINGS = [
  ['e2e4'],
  ['d2d4'],
  ['c2c4'],
  ['g1f3'],
  ['e2e4', 'e7e5', 'g1f3'],
  ['d2d4', 'd7d5', 'c2c4'],
];

const sf = spawnSF(ELO);
await sf.init();
const browser = await chromium.launch({
  executablePath: CHROME_PATH,
  headless: true,
  args: ['--no-sandbox', '--disable-dev-shm-usage'],
});

let wins = 0, draws = 0, losses = 0, totalWipes = 0, totalIllegal = 0;
const allWall = [];
let d5Count = 0, totalCssMoves = 0;

try {
  console.log(`=== LIVE CHROME PURE-CSS vs STOCKFISH 19 (UCI_Elo=${ELO}, speed=${SPEED}, games=${NUM_GAMES}) ===`);
  for (let g = 0; g < NUM_GAMES; g++) {
    const page = await browser.newPage();
    await page.goto(`file://${HTML_PATH}`);
    if (SPEED === 'turbo') await page.locator('label[for="spd-turbo"]').click();
    if (SPEED === 'eco') await page.locator('label[for="spd-eco"]').click();

    await page.evaluate(() => {
      window.__snap = null; window.__wipes = 0; window.__maxMc = 0;
      function pump() {
        const cs = getComputedStyle(document.querySelector('.engine'));
        const rv = (k) => parseInt(cs.getPropertyValue(k).trim(), 10);
        const s = {
          mc: rv('--cur-mc'), turn: rv('--cur-turn'), sel: rv('--cur-sel'),
          go: rv('--cur-go'), lf: rv('--cur-lf'), lt: rv('--cur-lt'),
          ltk: rv('--cur-last-ticks'), lit: rv('--cur-last-iter'),
        };
        if (s.mc < window.__maxMc) window.__wipes++;
        if (s.mc > window.__maxMc) window.__maxMc = s.mc;
        window.__snap = s;
        requestAnimationFrame(pump);
      }
      requestAnimationFrame(pump);
    });

    const ch = new Chess();
    let aborted = null;

    while (!ch.isGameOver() && ch.history().length < MAX_PLIES) {
      const uci = ch.history().length === 0 ? OPENINGS[g % OPENINGS.length][0] : await sf.move(ch.fen());
      const wf = sqIdx(uci.slice(0, 2)), wt = sqIdx(uci.slice(2, 4));
      const expMcW = ch.history().length + 1;

      await clickSq(page, wf);
      let selOk = false;
      for (let t = 0; t < 40; t++) {
        const s = await page.evaluate(() => window.__snap);
        if (s && s.sel === wf) { selOk = true; break; }
        await page.waitForTimeout(50);
      }
      if (!selOk) { aborted = `Select timeout on ${uci}`; break; }
      await page.waitForTimeout(120);

      const t0 = Date.now();
      await clickSq(page, wt);
      ch.move({ from: uci.slice(0, 2), to: uci.slice(2, 4), promotion: uci[4] || 'q' });

      let wCommit = false;
      for (let t = 0; t < 60; t++) {
        const s = await page.evaluate(() => window.__snap);
        if (s && s.mc >= expMcW) { wCommit = true; break; }
        await page.waitForTimeout(50);
      }
      if (!wCommit) { aborted = `White commit timeout on ${uci}`; break; }
      if (ch.isGameOver()) break;

      const expMcB = expMcW + 1;
      let bSnap = null;
      while (Date.now() - t0 < 20000) {
        const { snap, wipes } = await page.evaluate(() => ({ snap: window.__snap, wipes: window.__wipes }));
        if (wipes > 0) { aborted = `BOARD WIPE on ply ${expMcB}`; totalWipes += wipes; break; }
        if (snap && (snap.mc >= expMcB || snap.go > 0)) { bSnap = snap; break; }
        await page.waitForTimeout(50);
      }
      if (aborted) break;
      if (!bSnap) { aborted = `AI timeout on ply ${expMcB}`; break; }
      if (bSnap.mc < expMcB) break; // CSS engine flagged checkmate or stalemate (go>0).

      const wallSec = (Date.now() - t0) / 1000;
      allWall.push(wallSec);
      totalCssMoves++;
      if (bSnap.lit >= 5) d5Count++;

      const bMove = sqName(bSnap.lf) + sqName(bSnap.lt);
      try {
        ch.move({ from: bMove.slice(0, 2), to: bMove.slice(2, 4), promotion: 'q' });
      } catch {
        totalIllegal++;
        aborted = `ILLEGAL CSS MOVE ${bMove} on ${ch.fen()}`;
        break;
      }
    }

    let res = 'D';
    if (aborted) res = `ABORT(${aborted})`;
    else if (ch.isCheckmate()) res = ch.turn() === 'w' ? 'W' : 'L';
    else if (!ch.isDraw()) {
      const val = { p: 1, n: 3, b: 3, r: 5, q: 9, k: 0 };
      let mat = 0;
      for (const row of ch.board()) for (const p of row) if (p) mat += (p.color === 'b' ? 1 : -1) * val[p.type];
      if (mat >= 3) res = 'W'; else if (mat <= -3) res = 'L';
    }
    if (res === 'W') wins++; else if (res === 'L') losses++; else if (res === 'D') draws++;
    const wipesG = await page.evaluate(() => window.__wipes);
    console.log(`  Game ${g + 1}: ${res} (${ch.history().length} plies, wipes=${wipesG})`);
    console.log(`    PGN: ${ch.pgn().replace(/\n+/g, ' ')}`);
    await page.close();
  }

  const meanWall = allWall.length ? allWall.reduce((a, b) => a + b, 0) / allWall.length : 0;
  const maxWall = allWall.length ? Math.max(...allWall) : 0;
  console.log('\n=== LIVE CHROME MATCH SUMMARY ===');
  console.log(`  Result (CSS as Black vs SF19 Elo=${ELO}): ${wins}W - ${draws}D - ${losses}L`);
  console.log(`  CSS moves played : ${totalCssMoves} (illegal=${totalIllegal}, wipes=${totalWipes})`);
  console.log(`  Live wall time   : mean=${meanWall.toFixed(2)}s, max=${maxWall.toFixed(2)}s`);
  console.log(`  Depth-5 reported : ${totalCssMoves ? ((d5Count / totalCssMoves) * 100).toFixed(1) : 0}%`);
  process.exitCode = (totalWipes === 0 && totalIllegal === 0) ? 0 : 1;
} finally {
  sf.close();
  await browser.close();
}
