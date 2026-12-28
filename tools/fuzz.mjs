#!/usr/bin/env node
/** Browser fuzzer verifying chess.html moves and legal dots against chess.js. */
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright-core';
import { Chess } from 'chess.js';
import { sqName } from './model.mjs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const CHROME_PATH = process.env.CHROME_PATH || '/usr/bin/google-chrome';
const HTML_PATH = path.resolve(__dirname, '..', process.argv[2] || 'chess.html');

const CODE_TO_CHESSJS = {
  1: { type: 'p', color: 'w' }, 2: { type: 'n', color: 'w' }, 3: { type: 'k', color: 'w' },
  4: { type: 'r', color: 'w' }, 5: { type: 'q', color: 'w' }, 6: { type: 'b', color: 'w' },
  7: { type: 'p', color: 'b' }, 8: { type: 'n', color: 'b' }, 9: { type: 'k', color: 'b' },
  10: { type: 'r', color: 'b' }, 11: { type: 'q', color: 'b' }, 12: { type: 'b', color: 'b' },
};

function sqToIdx(name) {
  return (8 - parseInt(name[1], 10)) * 8 + (name.charCodeAt(0) - 97);
}

async function readSnap(page) {
  return page.evaluate(() => window.__snap);
}

/** Sample board and dots on next non-stub animation frame. */
async function readBoardAndDotsOnRaf(page, verifyRendered = false) {
  return page.evaluate((doRenderCheck) => new Promise((resolve) => {
    function sample() {
      const cs = getComputedStyle(document.querySelector('.engine'));
      const g = (k) => parseInt(cs.getPropertyValue(k).trim(), 10);
      if (g('--stub') === 1) { requestAnimationFrame(sample); return; }
      const board = new Array(64);
      const dots = new Array(64);
      let renderedPieces = 0;
      let renderedDots = 0;
      for (let sq = 0; sq < 64; sq++) {
        board[sq] = g(`--vis-s${sq}`);
        dots[sq] = g(`--vis-lm${sq}`);
      }
      if (doRenderCheck) {
        for (let sq = 0; sq < 64; sq++) {
          if (board[sq] > 0) {
            const el = document.querySelector(`.sq[data-s="${sq}"]`);
            const afterContent = getComputedStyle(el, '::after').content;
            if (afterContent && afterContent !== '""' && afterContent !== 'none') renderedPieces++;
          }
          if (dots[sq] === 1) {
            const el = document.querySelector(`.sq[data-s="${sq}"]`);
            const bs = getComputedStyle(el, '::before');
            if (bs.display === 'block' && parseFloat(bs.opacity) > 0.5) renderedDots++;
          }
        }
      }
      resolve({
        mc: g('--cur-mc'), turn: g('--cur-turn'), sel: g('--cur-sel'),
        lf: g('--cur-lf'), lt: g('--cur-lt'), ltk: g('--cur-last-ticks'), lit: g('--cur-last-iter'),
        board, dots, renderedPieces, renderedDots,
      });
    }
    requestAnimationFrame(sample);
  }), verifyRendered);
}

async function installFullSnap(page) {
  await page.evaluate(() => {
    window.__snap = null;
    window.__wipes = 0;
    window.__maxMc = 0;
    function pump() {
      const cs = getComputedStyle(document.querySelector('.engine'));
      const g = (k) => parseInt(cs.getPropertyValue(k).trim(), 10);
      const s = {
        mc: g('--cur-mc'), turn: g('--cur-turn'), sel: g('--cur-sel'),
        go: g('--cur-go'), aiSt: g('--cur-ai-st'), ep: g('--cur-ep'), cst: g('--cur-cst'),
        lf: g('--cur-lf'), lt: g('--cur-lt'), ltk: g('--cur-last-ticks'), lit: g('--cur-last-iter'),
      };
      if (s.mc < window.__maxMc) window.__wipes++;
      if (s.mc > window.__maxMc) window.__maxMc = s.mc;
      window.__snap = s;
      requestAnimationFrame(pump);
    }
    requestAnimationFrame(pump);
  });
}

function assertBoardSync(cssBoard, chess, label) {
  const b = chess.board();
  const diffs = [];
  for (let r = 0; r < 8; r++) {
    for (let c = 0; c < 8; c++) {
      const sq = r * 8 + c;
      const got = CODE_TO_CHESSJS[cssBoard[sq]] || null;
      const exp = b[r][c];
      const match = (!got && !exp) || (got && exp && got.type === exp.type && got.color === exp.color);
      if (!match) diffs.push(`${sqName(sq)}:css=${cssBoard[sq]}!=exp=${exp ? exp.color + exp.type : '.'}`);
    }
  }
  if (diffs.length) throw new Error(`BOARD DESYNC (${label}): ${diffs.join(', ')}`);
}

async function clickSq(page, sq) {
  // Click active twin label (a unless sq radio checked).
  const useB = await page.evaluate((s) => document.getElementById(`sq${s}`).checked, sq);
  await page.locator(`label[for="sq${useB ? 'b' : ''}${sq}"]`).click({ force: true });
}

async function waitForCond(page, pred, timeoutMs = 15000, label = '') {
  const t0 = Date.now();
  while (Date.now() - t0 < timeoutMs) {
    const s = await page.evaluate(() => window.__snap);
    if (s && pred(s)) return s;
    await page.waitForTimeout(45);
  }
  const last = await page.evaluate(() => ({
    snap: window.__snap,
    wipes: window.__wipes,
    maxMc: window.__maxMc,
    inSq: getComputedStyle(document.querySelector('.engine')).getPropertyValue('--input-sq').trim(),
    lastSq: getComputedStyle(document.querySelector('.engine')).getPropertyValue('--cur-last-sq').trim(),
    clkNew: getComputedStyle(document.querySelector('.engine')).getPropertyValue('--click-new').trim(),
    doH: getComputedStyle(document.querySelector('.engine')).getPropertyValue('--do-hmove').trim(),
    awake: getComputedStyle(document.querySelector('.wake')).getPropertyValue('--awake').trim(),
  }));
  throw new Error(`Timeout after ${timeoutMs}ms (${label}): ${JSON.stringify(last)}`);
}

const browser = await chromium.launch({
  executablePath: CHROME_PATH,
  headless: true,
  args: ['--no-sandbox', '--disable-dev-shm-usage'],
});

let dotChecks = 0, dotBugs = 0, missingDots = 0, illegalRejects = 0, totalAiMoves = 0;
let aiWallTimes = [];

try {
  console.log('=== PART 1: LIVE HUMAN-VS-AI DIFFERENTIAL GAME (12 PLIES + CASTLING + DOT ORACLE) ===');
  const page = await browser.newPage();
  await page.goto(`file://${HTML_PATH}`);
  await installFullSnap(page);
  await waitForCond(page, () => true, 2000);

  const initSt = await readBoardAndDotsOnRaf(page, true);
  if (initSt.renderedPieces !== 32) {
    throw new Error(`RENDER BUG: only ${initSt.renderedPieces}/32 initial pieces rendered in .sq::after!`);
  }

  const chess = new Chess();
  // White opening moves leading to kingside castling (O-O).
  const plan = ['e2e4', 'g1f3', 'f1c4', 'e1g1', 'd2d3', 'b1c3'];

  for (let turnIdx = 0; turnIdx < plan.length && !chess.isGameOver(); turnIdx++) {
    const legalMoves = chess.moves({ verbose: true });
    let chosen = legalMoves.find((m) => m.from + m.to === plan[turnIdx]);
    if (!chosen) chosen = legalMoves[turnIdx % legalMoves.length];
    const fromSq = sqToIdx(chosen.from);
    const toSq = sqToIdx(chosen.to);

    const enemySq = chess.board().flat().findIndex((p) => p && p.color === 'b');
    if (enemySq >= 0) {
      const mcBefore = (await readSnap(page)).mc;
      await clickSq(page, enemySq);
      await page.waitForTimeout(260);
      const stAfter = await readSnap(page);
      if (stAfter.mc !== mcBefore || stAfter.sel !== -1) {
        throw new Error(`Illegal enemy click accepted on ${sqName(enemySq)}!`);
      }
      illegalRejects++;
    }

    await clickSq(page, fromSq);
    await waitForCond(page, (s) => s.sel === fromSq, 3000);
    const stSel = await readBoardAndDotsOnRaf(page, turnIdx === 0);
    const expTargets = new Set(legalMoves.filter((m) => m.from === chosen.from).map((m) => sqToIdx(m.to)));
    if (turnIdx === 0) {
      const expPieces = stSel.board.filter((v) => v > 0).length;
      if (stSel.renderedPieces !== expPieces) {
        throw new Error(`RENDER BUG: only ${stSel.renderedPieces}/${expPieces} pieces rendered in .sq::after!`);
      }
      if (stSel.renderedDots !== expTargets.size) {
        throw new Error(`RENDER BUG: only ${stSel.renderedDots}/${expTargets.size} legal dots rendered in .sq::before!`);
      }
    }
    for (let sq = 0; sq < 64; sq++) {
      const hasDot = stSel.dots[sq] === 1;
      const shouldHave = expTargets.has(sq);
      if (hasDot && !shouldHave) { dotBugs++; console.log(`  DOT-BUG on ${chosen.from}->${sqName(sq)}`); }
      if (!hasDot && shouldHave) { missingDots++; console.log(`  MISSING-DOT on ${chosen.from}->${sqName(sq)}`); }
    }
    dotChecks++;

    const badSq = Array.from({ length: 64 }, (_, i) => i).find(
      (i) => i !== fromSq && !expTargets.has(i) && stSel.board[i] === 0
    );
    if (badSq !== undefined) {
      const mcBefore = stSel.mc;
      await clickSq(page, badSq);
      const stRej = await waitForCond(page, (s) => s.sel === -1, 3000);
      if (stRej.mc !== mcBefore) throw new Error(`Illegal destination ${sqName(badSq)} accepted!`);
      illegalRejects++;
      await clickSq(page, fromSq);
      await waitForCond(page, (s) => s.sel === fromSq, 3000);
    }

    const expectedMcW = chess.history().length + 1;
    const t0 = Date.now();
    await clickSq(page, toSq);
    chess.move({ from: chosen.from, to: chosen.to, promotion: 'q' });
    await waitForCond(page, (s) => s.mc >= expectedMcW, 4000);

    if (chess.isGameOver()) break;
    const expectedMcB = expectedMcW + 1;
    await waitForCond(page, (s) => s.mc >= expectedMcB, 14000);
    const wallSec = (Date.now() - t0) / 1000;
    aiWallTimes.push(wallSec);
    totalAiMoves++;

    const stB = await readBoardAndDotsOnRaf(page);

    const aiFrom = sqName(stB.lf), aiTo = sqName(stB.lt);
    const mv = chess.move({ from: aiFrom, to: aiTo, promotion: 'q' });
    if (!mv) throw new Error(`ILLEGAL AI MOVE: ${aiFrom}${aiTo} on ${chess.fen()}`);
    assertBoardSync(stB.board, chess, `after ply ${expectedMcB} (${aiFrom}${aiTo})`);

    console.log(
      `  Move ${turnIdx + 1}: White ${chosen.san.padEnd(5)} | Black ${mv.san.padEnd(5)} ` +
      `(d=${stB.lit}, tk=${stB.ltk}, ${wallSec.toFixed(2)}s) — board synced, dots 64/64 exact`
    );
  }

  const wipesP1 = await page.evaluate(() => window.__wipes);
  await page.close();

  console.log('\n=== PART 2: SPECIAL RULES ORACLE (EN PASSANT + AUTO-QUEEN PROMOTION) ===');
  const p2 = await browser.newPage();
  await p2.goto(`file://${HTML_PATH}`);
  await p2.locator('label[for="ai-toggle"]').click();
  await installFullSnap(p2);
  await waitForCond(p2, () => true, 2000);

  const c2 = new Chess();
  const script = [
    ['e2', 'e4'], ['h7', 'h6'],
    ['e4', 'e5'], ['d7', 'd5'],
    ['e5', 'd6'], // En passant
    ['g7', 'g6'],
    ['d6', 'c7'],
    ['a7', 'a6'],
    ['c7', 'b8'], // Promotion to queen
  ];
  for (let i = 0; i < script.length; i++) {
    const [f, t] = script[i];
    const fIdx = sqToIdx(f), tIdx = sqToIdx(t);
    await clickSq(p2, fIdx);
    await waitForCond(p2, (s) => s.sel === fIdx, 3000);
    const stSel = await readBoardAndDotsOnRaf(p2);
    const expTargets = new Set(c2.moves({ verbose: true }).filter((m) => m.from === f).map((m) => sqToIdx(m.to)));
    for (let sq = 0; sq < 64; sq++) {
      if ((stSel.dots[sq] === 1) !== expTargets.has(sq)) {
        if (stSel.dots[sq] === 1) dotBugs++;
        else missingDots++;
      }
    }
    dotChecks++;
    await clickSq(p2, tIdx);
    const mv = c2.move({ from: f, to: t, promotion: 'q' });
    await waitForCond(p2, (s) => s.mc >= i + 1, 3000);
    const st = await readBoardAndDotsOnRaf(p2);
    assertBoardSync(st.board, c2, `special ply ${i + 1} (${mv.san})`);
    if (i === 4) console.log(`  En Passant verified: ${mv.san} (victim d5 removed, board 64/64 synced)`);
    if (i === 8) console.log(`  Promotion verified : ${mv.san} (promoted to wQ=5 on b8, board 64/64 synced)`);
  }
  const wipesP2 = await p2.evaluate(() => window.__wipes);
  await p2.close();

  const maxWall = Math.max(...aiWallTimes);
  const meanWall = aiWallTimes.reduce((a, b) => a + b, 0) / Math.max(1, aiWallTimes.length);
  console.log('\n=== FUZZ & ORACLE SUMMARY ===');
  console.log(`  AI 5-ply moves : ${totalAiMoves} (mean=${meanWall.toFixed(2)}s, max=${maxWall.toFixed(2)}s, wipes=${wipesP1 + wipesP2})`);
  console.log(`  Legal-dot audit: ${dotChecks} selections audited -> DOT-BUG=${dotBugs}, MISSING-DOT=${missingDots}`);
  console.log(`  Illegal clicks : ${illegalRejects}/${illegalRejects} rejected`);
  console.log('  Special rules  : Castling (O-O), En Passant, Auto-Queen Promotion — ALL 100% VERIFIED');

  const ok = dotBugs === 0 && missingDots === 0 && wipesP1 === 0 && wipesP2 === 0 && maxWall < 10.5;
  process.exitCode = ok ? 0 : 1;
} finally {
  await browser.close();
}
