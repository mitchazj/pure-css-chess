#!/usr/bin/env node
/** Compare chess.html search ticks in Chrome against tools/model.mjs. */
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright-core';
import { INIT_BOARD, searchCSSModel, sqName } from './model.mjs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const CHROME_PATH = process.env.CHROME_PATH || '/usr/bin/google-chrome';
const HTML_PATH = path.resolve(__dirname, '..', process.argv[2] || 'chess.html');

function makeBoardAfterMoves(moves) {
  const b = INIT_BOARD.slice();
  let cst = 15, ep = -1;
  for (const [f, t] of moves) {
    const pc = b[f];
    ep = -1;
    if (pc === 1 && f >= 48 && f <= 55 && t >= 32 && t <= 39) ep = f - 8;
    if (pc === 7 && f >= 8 && f <= 15 && t >= 24 && t <= 31) ep = f + 8;
    b[t] = (pc === 1 && t <= 7) ? 5 : (pc === 7 && t >= 56) ? 11 : pc;
    b[f] = 0;
    if (f === 60 || f === 63 || t === 63) cst &= ~1;
    if (f === 60 || f === 56 || t === 56) cst &= ~2;
    if (f === 4 || f === 7 || t === 7) cst &= ~4;
    if (f === 4 || f === 0 || t === 0) cst &= ~8;
  }
  return { board: b, cst, ep };
}

const html = fs.readFileSync(HTML_PATH, 'utf8');

const browser = await chromium.launch({
  executablePath: CHROME_PATH,
  headless: true,
  args: ['--no-sandbox', '--disable-dev-shm-usage'],
});

try {
  const page = await browser.newPage();
  await page.setContent(html, { waitUntil: 'load' });
  await page.evaluate(() => {
    window.__trace = [];
    window.__snap = null;
    let lastTk = -1;
    function pump() {
      const cs = getComputedStyle(document.querySelector('.engine'));
      const g = (k) => parseInt(cs.getPropertyValue(k).trim(), 10);
      const s = {
        mc: g('--cur-mc'), turn: g('--cur-turn'), st: g('--cur-ai-st'),
        sd: g('--cur-sd'), it: g('--cur-s-iter'), tk: g('--cur-s-ticks'),
        ltk: g('--cur-last-ticks'), lit: g('--cur-last-iter'),
        act: g('--s-act'), bestId: g('--best-id'), bestOrd: g('--best-ord'),
        pvId: g('--cur-pv-id'), pvSc: g('--cur-pv-sc'),
        rbId: g('--cur-rb-id'), rbSc: g('--cur-rb-sc'),
        lf: g('--cur-lf'), lt: g('--cur-lt'),
      };
      window.__snap = s;
      if (s.st === 2 && s.tk !== lastTk) {
        lastTk = s.tk;
        window.__trace.push(s);
      }
      requestAnimationFrame(pump);
    }
    requestAnimationFrame(pump);
  });

  const whiteOpenings = [[52, 36], [62, 45]]; // e2->e4, g1->f3
  const played = [];
  let repId = 4096;
  let allMatch = true;

  for (let moveNum = 0; moveNum < whiteOpenings.length; moveNum++) {
    const [wf, wt] = whiteOpenings[moveNum];
    const targetMc = (moveNum + 1) * 2;
    await page.evaluate(() => { window.__trace = []; });

    await page.locator(`label[for="sq${wf}"]`).click({ force: true });
    await page.waitForTimeout(350);
    await page.locator(`label[for="sq${wt}"]`).click({ force: true });
    played.push([wf, wt]);

    const t0 = Date.now();
    while (Date.now() - t0 < 25000) {
      const s = await page.evaluate(() => window.__snap);
      if (s && s.mc >= targetMc) break;
      await page.waitForTimeout(80);
    }

    const { snap, trace } = await page.evaluate(() => ({ snap: window.__snap, trace: window.__trace }));
    const { board, cst, ep } = makeBoardAfterMoves(played);
    const model = searchCSSModel(board, cst, { repId, ep, trace: true });

    const cssMove = sqName(snap.lf) + sqName(snap.lt);
    const moveOk = cssMove === model.move;
    const tickOk = snap.ltk === model.ticks;
    console.log(`Move ${moveNum + 1} after ${sqName(wf)}${sqName(wt)}:`);
    console.log(`  CSS  : move=${cssMove} depth=${snap.lit} ticks=${snap.ltk} pvSc=${snap.pvSc}`);
    console.log(`  Model: move=${model.move} depth=${model.depth} ticks=${model.ticks} score=${model.score}`);

    if (!moveOk || !tickOk) {
      allMatch = false;
      for (const c of trace) {
        const m = model.trace[c.tk];
        if (!m || c.sd !== m.sd || c.it !== m.it || c.bestId !== m.bestId || c.bestOrd !== m.bestOrd || c.act !== m.act) {
          console.log(`  FIRST DIFF at tk=${c.tk}:`);
          console.log('    CSS  :', c);
          console.log('    Model:', m);
          break;
        }
      }
    }
    played.push([snap.lf, snap.lt]);
    repId = snap.lt * 64 + snap.lf;
  }

  console.log(allMatch ? '\nPARITY 100% PASS (exact move & tick match!)' : '\nPARITY DIFF DETECTED (see above)');
  process.exitCode = allMatch ? 0 : 1;
} finally {
  await browser.close();
}
