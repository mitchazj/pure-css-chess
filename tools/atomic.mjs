#!/usr/bin/env node
/** Subsystem test suite verifying chess.html in Chrome against independent oracles. */
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright-core';
import { Chess } from 'chess.js';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const CHROME_PATH = process.env.CHROME_PATH || '/usr/bin/google-chrome';
const HTML_PATH = path.resolve(__dirname, '..', process.argv[2] || 'chess.html');

const WP = 1, WN = 2, WK = 3, WR = 4, WQ = 5, WB = 6;
const BP = 7, BN = 8, BK = 9, BR = 10, BQ = 11, BB = 12;
const FEN_MAP = { P: WP, N: WN, K: WK, R: WR, Q: WQ, B: WB, p: BP, n: BN, k: BK, r: BR, q: BQ, b: BB };
const KN = [[-2,-1],[-2,1],[-1,-2],[-1,2],[1,-2],[1,2],[2,-1],[2,1]];
const ORTHO = [[-1,0],[1,0],[0,-1],[0,1]];
const DIAG = [[-1,-1],[-1,1],[1,-1],[1,1]];

function sqName(sq) { return String.fromCharCode(97 + (sq & 7)) + (8 - (sq >> 3)); }
function sqIdx(name) { return (8 - parseInt(name[1], 10)) * 8 + (name.charCodeAt(0) - 97); }
function vflip(sq) { return (7 - (sq >> 3)) * 8 + (sq & 7); }
function cswap(p) { return p === 0 ? 0 : p <= 6 ? p + 6 : p - 6; }

function parseFen(fen) {
  const parts = fen.split(' ');
  const board = new Array(64).fill(0);
  const rows = parts[0].split('/');
  for (let r = 0; r < 8; r++) {
    let c = 0;
    for (const ch of rows[r]) {
      if (ch >= '1' && ch <= '8') c += parseInt(ch, 10);
      else board[r * 8 + c++] = FEN_MAP[ch];
    }
  }
  const turn = parts[1] === 'b' ? 1 : 0;
  let cst = 0;
  const cs = parts[2] || '-';
  if (cs.includes('K')) cst |= 1;
  if (cs.includes('Q')) cst |= 2;
  if (cs.includes('k')) cst |= 4;
  if (cs.includes('q')) cst |= 8;
  const ep = parts[3] && parts[3] !== '-' ? sqIdx(parts[3]) : -1;
  return { board, turn, cst, ep };
}

/** Normalize board to mover-down: flip/swap when White moves. */
function normalizeBoard(board, turn) {
  if (turn === 1) return board.slice();
  const out = new Array(64).fill(0);
  for (let sq = 0; sq < 64; sq++) out[sq] = cswap(board[vflip(sq)]);
  return out;
}

/** Reference cheapest enemy attacker value on a normalized board. */
function oracleEA(b, sq) {
  const r = sq >> 3, c = sq & 7;
  // Enemy pawns move up (-8), attacking from r+1, c+-1.
  if (r < 7 && ((c > 0 && b[(r + 1) * 8 + (c - 1)] === 1) || (c < 7 && b[(r + 1) * 8 + (c + 1)] === 1))) return 100;
  for (const [dr, dc] of KN) {
    const nr = r + dr, nc = c + dc;
    if (nr >= 0 && nr < 8 && nc >= 0 && nc < 8 && b[nr * 8 + nc] === 2) return 320;
  }
  let best = 0;
  const upd = (v) => { if (!best || v < best) best = v; };
  for (const [dr, dc] of DIAG) {
    let nr = r + dr, nc = c + dc;
    while (nr >= 0 && nr < 8 && nc >= 0 && nc < 8) {
      const p = b[nr * 8 + nc];
      if (p) { if (p === 6) upd(330); else if (p === 5) upd(900); break; }
      nr += dr; nc += dc;
    }
  }
  for (const [dr, dc] of ORTHO) {
    let nr = r + dr, nc = c + dc;
    while (nr >= 0 && nr < 8 && nc >= 0 && nc < 8) {
      const p = b[nr * 8 + nc];
      if (p) { if (p === 4) upd(500); else if (p === 5) upd(900); break; }
      nr += dr; nc += dc;
    }
  }
  if (best) return best;
  for (let dr = -1; dr <= 1; dr++) for (let dc = -1; dc <= 1; dc++) {
    if (!dr && !dc) continue;
    const nr = r + dr, nc = c + dc;
    if (nr >= 0 && nr < 8 && nc >= 0 && nc < 8 && b[nr * 8 + nc] === 3) return 999;
  }
  return 0;
}

/** Reference own-attacker count on a normalized board. */
function oracleOA(b, sq) {
  const r = sq >> 3, c = sq & 7;
  let cnt = 0;
  if (r > 0 && c > 0 && b[(r - 1) * 8 + (c - 1)] === 7) cnt++;
  if (r > 0 && c < 7 && b[(r - 1) * 8 + (c + 1)] === 7) cnt++;
  for (const [dr, dc] of KN) {
    const nr = r + dr, nc = c + dc;
    if (nr >= 0 && nr < 8 && nc >= 0 && nc < 8 && b[nr * 8 + nc] === 8) cnt++;
  }
  for (let dr = -1; dr <= 1; dr++) for (let dc = -1; dc <= 1; dc++) {
    if (!dr && !dc) continue;
    const nr = r + dr, nc = c + dc;
    if (nr >= 0 && nr < 8 && nc >= 0 && nc < 8 && b[nr * 8 + nc] === 9) cnt++;
  }
  for (const [dr, dc] of ORTHO) {
    let nr = r + dr, nc = c + dc;
    while (nr >= 0 && nr < 8 && nc >= 0 && nc < 8) {
      const p = b[nr * 8 + nc];
      if (p) { if (p === 10 || p === 11) cnt++; break; }
      nr += dr; nc += dc;
    }
  }
  for (const [dr, dc] of DIAG) {
    let nr = r + dr, nc = c + dc;
    while (nr >= 0 && nr < 8 && nc >= 0 && nc < 8) {
      const p = b[nr * 8 + nc];
      if (p) { if (p === 11 || p === 12) cnt++; break; }
      nr += dr; nc += dc;
    }
  }
  return cnt;
}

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

/** Build paused probe HTML with FEN and register overrides. */
function makeProbeHtml(baseHtml, fen, extraEngineCss = '') {
  const { board, turn, cst, ep } = parseFen(fen);
  const bps = packBoardRegs(board);
  const g0 = turn + cst * 8;
  const g1 = (ep + 1) * 128;
  // Set ai-st=2 to enable movegen and systolic evaluation.
  const sc = 2 + 4096 * 8388608;
  let out = baseHtml;
  for (let g = 0; g < 13; g++) {
    out = out.replace(new RegExp(`--cur-bp${g}: var\\(--a-bp${g}, \\d+\\);`), `--cur-bp${g}: var(--a-bp${g}, ${bps[g]});`);
    out = out.replace(new RegExp(`--cur-bp${g}: var\\(--b-bp${g}, \\d+\\);`), `--cur-bp${g}: var(--b-bp${g}, ${bps[g]});`);
  }
  out = out.replace(/--cur-g0: var\(--a-g0, \d+\);/, `--cur-g0: var(--a-g0, ${g0});`);
  out = out.replace(/--cur-g0: var\(--b-g0, \d+\);/, `--cur-g0: var(--b-g0, ${g0});`);
  out = out.replace(/--cur-g1: var\(--a-g1, \d+\);/, `--cur-g1: var(--a-g1, ${g1});`);
  out = out.replace(/--cur-g1: var\(--b-g1, \d+\);/, `--cur-g1: var(--b-g1, ${g1});`);
  out = out.replace(/--cur-sc: var\(--a-sc, \d+\);/, `--cur-sc: var(--a-sc, ${sc});`);
  out = out.replace(/--cur-sc: var\(--b-sc, \d+\);/, `--cur-sc: var(--b-sc, ${sc});`);
  if (extraEngineCss) {
    out = out.replace('</style>', `\n.engine { ${extraEngineCss} }\n</style>`);
  }
  return out;
}

const baseHtml = fs.readFileSync(HTML_PATH, 'utf8');
const browser = await chromium.launch({
  executablePath: CHROME_PATH,
  headless: true,
  args: ['--no-sandbox', '--disable-dev-shm-usage'],
});

let passed = 0, failed = 0;
function check(name, ok, detail = '') {
  if (ok) { passed++; console.log(`  [PASS] ${name}${detail ? ' — ' + detail : ''}`); }
  else { failed++; console.log(`  [FAIL] ${name}${detail ? ' — ' + detail : ''}`); }
}

try {
  const page = await browser.newPage();

  console.log('\n=== ATOMIC SUITE 1: SYSTOLIC --ea, --oa, --in-check, --hg ===');
  const SYSTOLIC_FENS = [
    ['Start after 1.e4', 'rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1'],
    ['Queen vs defended Queen (diag)', '4k3/8/2p5/3q4/8/8/6Q1/4K3 b - - 0 1'],
    ['Queen vs defended Rook (diag)', '4k3/8/2p5/3r4/8/8/6Q1/4K3 b - - 0 1'],
    ['Queen vs defended Queen (ortho)', '4k3/8/2p5/3q4/8/8/3Q4/4K3 b - - 0 1'],
    ['Double check (N + R)', '4k3/8/3N4/8/8/8/4R3/4K3 b - - 0 1'],
    ['Pin + X-ray check', '4k3/4r3/8/8/8/8/4R3/4K3 b - - 0 1'],
    ['Complex midgame', 'r1bq1rk1/ppp2ppp/2np1n2/2b1p3/2B1P3/2NP1N2/PPP2PPP/R1BQ1RK1 b - - 0 6'],
  ];

  for (const [label, fen] of SYSTOLIC_FENS) {
    const { board, turn } = parseFen(fen);
    const nb = normalizeBoard(board, turn);
    await page.setContent(makeProbeHtml(baseHtml, fen), { waitUntil: 'load' });
    const css = await page.evaluate(() => {
      const cs = getComputedStyle(document.querySelector('.engine'));
      const g = (k) => parseInt(cs.getPropertyValue(k).trim(), 10);
      const ea = [], oa = [], hg = [], b = [];
      for (let sq = 0; sq < 64; sq++) {
        b.push(g(`--b${sq}`));
        ea.push(g(`--ea${sq}`));
        oa.push(g(`--oa${sq}`));
        hg.push(g(`--hg${sq}`));
      }
      return { b, ea, oa, hg, inCheck: g('--in-check') };
    });
    const eaDiffs = [], oaDiffs = [], hgDiffs = [];
    for (let sq = 0; sq < 64; sq++) {
      const expEa = oracleEA(nb, sq);
      if (css.ea[sq] !== expEa) eaDiffs.push(`${sqName(sq)}:css=${css.ea[sq]}!=exp=${expEa}`);
      if (expEa > 0) {
        const expOa = oracleOA(nb, sq);
        if (css.oa[sq] !== expOa) oaDiffs.push(`${sqName(sq)}:css=${css.oa[sq]}!=exp=${expOa}`);
        if (nb[sq] >= 7 && nb[sq] !== 9) {
          const mv = { 7: 100, 8: 320, 10: 500, 11: 900, 12: 330 }[nb[sq]];
          const expHg = expOa >= 1 ? Math.max(0, mv - expEa) : mv;
          if (css.hg[sq] !== expHg) hgDiffs.push(`${sqName(sq)}:css=${css.hg[sq]}!=exp=${expHg}`);
        }
      }
    }
    const ok = eaDiffs.length === 0 && oaDiffs.length === 0 && hgDiffs.length === 0;
    check(label, ok, ok ? '64/64 --ea, --oa, --hg exact' :
      [eaDiffs.length ? `ea[${eaDiffs.slice(0,3).join(',')}]` : '',
       oaDiffs.length ? `oa[${oaDiffs.slice(0,3).join(',')}]` : '',
       hgDiffs.length ? `hg[${hgDiffs.slice(0,3).join(',')}]` : ''].filter(Boolean).join(' '));
  }

  console.log('\n=== ATOMIC SUITE 2: LIVE CSS MOVEGEN PERFT(1) vs CHESS.JS ===');
  const PERFT_FENS = [
    ['After 1.e4 (20 moves)', 'rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1'],
    ['Castling O-O & O-O-O', 'r3k2r/pppppppp/8/8/8/8/PPPPPPPP/R3K2R b KQkq - 0 1'],
    ['En Passant check evasion!', '6R1/5N2/8/7k/5pP1/5N2/8/4K3 b - g3 0 1'],
    ['En Passant normal capture', 'rnbqkbnr/ppp1pppp/8/8/3pP3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 2'],
    ['En Passant horizontal pin (illegal EP!)', '8/8/8/8/k2pP2R/8/8/4K3 b - e3 0 1'],
    ['Double check (King only)', '4k3/8/3N4/8/8/8/4R3/4K3 b - - 0 1'],
    ['Pinned pieces + check block', '4k3/3rb3/8/8/8/8/4R3/4K3 b - - 0 1'],
    ['Queen promotions (push + cap)', '4k3/8/8/8/8/8/1p6/R1N1K3 b - - 0 1'],
  ];

  for (const [label, fen] of PERFT_FENS) {
    const ch = new Chess(fen);
    // Deduplicate promotions to single queen-promotion (engine auto-promotes to Q)
    const expSet = new Set(ch.moves({ verbose: true }).map((m) => m.from + m.to));
    await page.setContent(makeProbeHtml(baseHtml, fen), { waitUntil: 'load' });
    const cssMoves = await page.evaluate(() => {
      const eng = document.querySelector('.engine');
      const seen = [];
      let prevOrd = 99999, prevFrom = 64, prevTo = 64;
      for (let i = 0; i < 120; i++) {
        eng.style.setProperty('--mg-prev-ord', String(prevOrd));
        eng.style.setProperty('--mg-prev-from', String(prevFrom));
        eng.style.setProperty('--mg-prev-to', String(prevTo));
        const cs = getComputedStyle(eng);
        const id = parseInt(cs.getPropertyValue('--best-id').trim(), 10);
        if (id < 0) break;
        const ord = parseInt(cs.getPropertyValue('--best-ord').trim(), 10);
        const f = parseInt(cs.getPropertyValue('--best-from').trim(), 10);
        const t = parseInt(cs.getPropertyValue('--best-to').trim(), 10);
        const chk = parseInt(cs.getPropertyValue('--best-ischk').trim(), 10);
        seen.push({ id, f, t, ord, chk });
        prevOrd = ord; prevFrom = f; prevTo = t;
      }
      return seen;
    });
    const gotSet = new Set(cssMoves.map((m) => sqName(m.f) + sqName(m.t)));
    const missing = [...expSet].filter((m) => !gotSet.has(m));
    const extra = [...gotSet].filter((m) => !expSet.has(m));
    check(label, missing.length === 0 && extra.length === 0,
      missing.length === 0 && extra.length === 0
        ? `${gotSet.size}/${expSet.size} exact legal moves`
        : `missing=[${missing.join(',')}] extra=[${extra.join(',')}]`);
  }

  console.log('\n=== ATOMIC SUITE 3: QUEEN SEE & ALL-DIRECTION CHECKS ===');
  {
    const fen = '4kr2/8/8/3q4/8/5P2/6B1/4K3 b - - 0 1';
    await page.setContent(makeProbeHtml(baseHtml, fen), { waitUntil: 'load' });
    const top = await page.evaluate(() => {
      const cs = getComputedStyle(document.querySelector('.engine'));
      return {
        f: parseInt(cs.getPropertyValue('--best-from').trim(), 10),
        t: parseInt(cs.getPropertyValue('--best-to').trim(), 10),
        ord: parseInt(cs.getPropertyValue('--best-ord').trim(), 10),
        see: parseInt(cs.getPropertyValue('--best-see').trim(), 10),
      };
    });
    const mv = sqName(top.f) + sqName(top.t);
    check('Queen suicidal QxP into Bg2 is NOT ranked #1 good capture', mv !== 'd5f3' || top.ord < 0,
      `top=${mv} ord=${top.ord} bestSee=${top.see}`);
  }
  {
    const fen = '4k3/8/8/8/q7/8/8/4K3 b - - 0 1';
    await page.setContent(makeProbeHtml(baseHtml, fen), { waitUntil: 'load' });
    const moves = await page.evaluate(() => {
      const eng = document.querySelector('.engine');
      const out = [];
      let po = 99999, pf = 64, pt = 64;
      for (let i = 0; i < 40; i++) {
        eng.style.setProperty('--mg-prev-ord', String(po));
        eng.style.setProperty('--mg-prev-from', String(pf));
        eng.style.setProperty('--mg-prev-to', String(pt));
        const cs = getComputedStyle(eng);
        const id = parseInt(cs.getPropertyValue('--best-id').trim(), 10);
        if (id < 0) break;
        const ord = parseInt(cs.getPropertyValue('--best-ord').trim(), 10);
        const f = parseInt(cs.getPropertyValue('--best-from').trim(), 10);
        const t = parseInt(cs.getPropertyValue('--best-to').trim(), 10);
        const chk = parseInt(cs.getPropertyValue('--best-ischk').trim(), 10);
        out.push({ f, t, ord, chk });
        po = ord; pf = f; pt = t;
      }
      return out;
    });
    const a4a5 = moves.find((m) => sqName(m.f) + sqName(m.t) === 'a4a5');
    check('Queen ortho move delivering diagonal check (a4a5+) gets +450 check bonus',
      Boolean(a4a5 && a4a5.ord >= 400 && a4a5.chk === 1),
      a4a5 ? `a4a5 ord=${a4a5.ord} chk=${a4a5.chk}` : 'a4a5 NOT FOUND');
  }
  {
    const fen = 'r1b1k2r/pppp1ppp/8/8/1b1nB3/2P5/PP3PPP/RNB1K2R b KQkq - 0 10';
    await page.setContent(makeProbeHtml(baseHtml, fen), { waitUntil: 'load' });
    const top = await page.evaluate(() => {
      const cs = getComputedStyle(document.querySelector('.engine'));
      return {
        f: parseInt(cs.getPropertyValue('--best-from').trim(), 10),
        t: parseInt(cs.getPropertyValue('--best-to').trim(), 10),
        ord: parseInt(cs.getPropertyValue('--best-ord').trim(), 10),
      };
    });
    const mv = sqName(top.f) + sqName(top.t);
    check('Suicidal check Nf3+ does NOT hijack #1 root ordering slot', mv !== 'd4f3',
      `top=${mv} ord=${top.ord}`);
  }

  console.log('\n=== ATOMIC SUITE 4: STACK OVERLAY ON CASTLING & EN PASSANT ===');
  {
    // Push Black O-O (m0=262, mp0=9) at flipped ply sd=1.
    const fen = 'r3k2r/p1pp1p1p/8/8/8/8/P1PP1PPP/Q3K2R b KQkq - 0 1';
    const scSd1 = 2 + 1 * 4 + 4096 * 8388608;
    const pf01Castle = 262 + 9 * 4096;
    await page.setContent(
      makeProbeHtml(baseHtml, fen, `--cur-sc: ${scSd1}; --cur-pf01: ${pf01Castle};`),
      { waitUntil: 'load' }
    );
    const res = await page.evaluate(() => {
      const cs = getComputedStyle(document.querySelector('.engine'));
      const g = (k) => parseInt(cs.getPropertyValue(k).trim(), 10);
      // At sd=1, vflip maps e8..h8 to squares 60..63.
      return { b60_e8: g('--b60'), b61_f8: g('--b61'), b62_g8: g('--b62'), b63_h8: g('--b63') };
    });
    check('Search stack overlay moves Rook h8->f8 on Black O-O',
      res.b60_e8 === 0 && res.b61_f8 === 4 && res.b62_g8 === 3 && res.b63_h8 === 0,
      JSON.stringify(res));
  }
  {
    // Push Black en passant f4xg3 (37->46, mp0=7) at sd=1.
    const fen = '6R1/5N2/8/7k/5pP1/5N2/8/4K3 b - g3 0 1';
    const scSd1 = 2 + 1 * 4 + 4096 * 8388608;
    const pf01Ep = (37 * 64 + 46) + 7 * 4096;
    await page.setContent(
      makeProbeHtml(baseHtml, fen, `--cur-sc: ${scSd1}; --cur-pf01: ${pf01Ep};`),
      { waitUntil: 'load' }
    );
    const res = await page.evaluate(() => {
      const cs = getComputedStyle(document.querySelector('.engine'));
      const g = (k) => parseInt(cs.getPropertyValue(k).trim(), 10);
      // vflip maps g4->30, g3->22, and f4->29 at sd=1.
      return { victim_g4_b30: g('--b30'), dst_g3_b22: g('--b22'), src_f4_b29: g('--b29') };
    });
    check('Search stack overlay removes EP victim pawn on g4',
      res.victim_g4_b30 === 0 && res.dst_g3_b22 === 1 && res.src_f4_b29 === 0,
      JSON.stringify(res));
  }

  console.log('\n=== ATOMIC SUITE 5: LEAF QUIESCENCE & POSITIONAL EVAL ===');
  {
    // Leaf probe (sd=2, iter=3): safe evasion vs defended Qxf7.
    const fen = '6k1/3q1P2/3N4/8/8/8/8/4K3 b - - 0 1';
    const scLeaf = 2 + 2 * 4 + 4096 * 8388608;
    await page.setContent(makeProbeHtml(baseHtml, fen, `--cur-sc: ${scLeaf};`), { waitUntil: 'load' });
    const r = await page.evaluate(() => {
      const cs = getComputedStyle(document.querySelector('.engine'));
      const g = (k) => parseInt(cs.getPropertyValue(k).trim(), 10);
      return { f: g('--best-from'), t: g('--best-to'), leafDelta: g('--leaf-delta'), inCheck: g('--in-check') };
    });
    const mv = sqName(r.f) + sqName(r.t);
    check('Leaf in-check chooses safe King move (NOT suicidal Qxf7!)', mv !== 'd7f7' && r.leafDelta > -100,
      `leafMove=${mv} leafDelta=${r.leafDelta}`);
  }
  {
    const fen = '4k3/8/8/3p4/4P3/8/p7/4K3 b - - 0 1';
    const scLeaf = 2 + 2 * 4 + 4096 * 8388608;
    await page.setContent(makeProbeHtml(baseHtml, fen, `--cur-sc: ${scLeaf};`), { waitUntil: 'load' });
    const r = await page.evaluate(() => {
      const cs = getComputedStyle(document.querySelector('.engine'));
      const g = (k) => parseInt(cs.getPropertyValue(k).trim(), 10);
      return { f: g('--best-from'), t: g('--best-to'), leafDelta: g('--leaf-delta') };
    });
    const mv = sqName(r.f) + sqName(r.t);
    check('Leaf prefers quiet promotion a2a1=Q over pawn capture dxe4', mv === 'a2a1' && r.leafDelta >= 600,
      `leafMove=${mv} leafDelta=${r.leafDelta}`);
  }
  {
    const fen = '8/2q3k1/4N3/8/8/8/8/4K3 b - - 0 1';
    const scLeaf = 2 + 2 * 4 + 4096 * 8388608;
    await page.setContent(makeProbeHtml(baseHtml, fen, `--cur-sc: ${scLeaf};`), { waitUntil: 'load' });
    const r = await page.evaluate(() => {
      const cs = getComputedStyle(document.querySelector('.engine'));
      const g = (k) => parseInt(cs.getPropertyValue(k).trim(), 10);
      return { f: g('--best-from'), t: g('--best-to'), h1: g('--h1-val'), leafDelta: g('--leaf-delta') };
    });
    check('Leaf detects royal fork (subtracts forked Queen h1 when in check)', r.leafDelta <= -700,
      `leafMove=${sqName(r.f)}${sqName(r.t)} h1=${r.h1} leafDelta=${r.leafDelta}`);
  }
  {
    const fen = '3r2k1/3q1ppp/3p4/8/8/8/5PPP/6K1 b - - 0 1';
    const fenOpen = '3r2k1/5ppp/8/8/8/8/5PPP/6K1 b - - 0 1';
    const scLeaf = 2 + 2 * 4 + 4096 * 8388608;
    await page.setContent(makeProbeHtml(baseHtml, fen, `--cur-sc: ${scLeaf};`), { waitUntil: 'load' });
    const exClosed = await page.evaluate(() => parseInt(getComputedStyle(document.querySelector('.engine')).getPropertyValue('--leaf-extra').trim(), 10));
    await page.setContent(makeProbeHtml(baseHtml, fenOpen, `--cur-sc: ${scLeaf};`), { waitUntil: 'load' });
    const exOpen = await page.evaluate(() => parseInt(getComputedStyle(document.querySelector('.engine')).getPropertyValue('--leaf-extra').trim(), 10));
    check('Open-file Rook bonus applies ONLY to open files (not blocked by own Q+P)', exOpen > exClosed,
      `open=${exOpen} closed=${exClosed}`);
  }

  console.log(`\n=== ATOMIC SUMMARY: ${passed} PASSED, ${failed} FAILED ===`);
  process.exitCode = failed === 0 ? 0 : 1;
} finally {
  await browser.close();
}
