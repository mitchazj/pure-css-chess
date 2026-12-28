#!/usr/bin/env node
/** Profile chess.html style recalculations and hit-testing via Chrome CDP. */
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright-core';
import { fenToBoard } from './model.mjs';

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

function patchFenAwake(html, fen) {
  const { board, cst, ep } = fenToBoard(fen);
  const bps = packBoardRegs(board);
  let out = html;
  for (let g = 0; g < 13; g++) {
    out = out.replace(new RegExp(`--cur-bp${g}: var\\(--a-bp${g}, \\d+\\);`), `--cur-bp${g}: var(--a-bp${g}, ${bps[g]});`);
    out = out.replace(new RegExp(`--cur-bp${g}: var\\(--b-bp${g}, \\d+\\);`), `--cur-bp${g}: var(--b-bp${g}, ${bps[g]});`);
  }
  out = out.replace(/--cur-g0: var\(--a-g0, \d+\);/, `--cur-g0: var(--a-g0, ${1 + cst * 8});`);
  out = out.replace(/--cur-g0: var\(--b-g0, \d+\);/, `--cur-g0: var(--b-g0, ${1 + cst * 8});`);
  out = out.replace(/--cur-g1: var\(--a-g1, \d+\);/, `--cur-g1: var(--a-g1, ${(ep + 1) * 128});`);
  out = out.replace(/--cur-g1: var\(--b-g1, \d+\);/, `--cur-g1: var(--b-g1, ${(ep + 1) * 128});`);
  out = out.replace('--wake-name: none;', '--wake-name: wk0;');
  return out;
}

function summarize(arr) {
  if (!arr.length) return { n: 0 };
  const s = arr.slice().sort((a, b) => a - b);
  const mean = s.reduce((a, b) => a + b, 0) / s.length;
  return {
    n: s.length,
    minMs: +s[0].toFixed(2),
    medMs: +s[s.length >> 1].toFixed(2),
    meanMs: +mean.toFixed(2),
    p95Ms: +s[Math.floor(s.length * 0.95)].toFixed(2),
    maxMs: +s[s.length - 1].toFixed(2),
  };
}

async function traceWindow(page, cdp, fn) {
  await cdp.send('Tracing.start', { categories: 'blink,devtools.timeline' });
  await fn();
  const events = [];
  cdp.on('Tracing.dataCollected', (d) => events.push(...d.value));
  const done = new Promise((r) => cdp.once('Tracing.tracingComplete', r));
  await cdp.send('Tracing.end');
  await done;
  return events;
}

const html = fs.readFileSync(HTML_PATH, 'utf8');
const browser = await chromium.launch({
  executablePath: CHROME_PATH,
  headless: true,
  args: ['--no-sandbox', '--disable-dev-shm-usage'],
});

try {
  const p1 = await browser.newPage();
  const cdp1 = await p1.context().newCDPSession(p1);
  await cdp1.send('Performance.enable');
  await p1.goto(`file://${HTML_PATH}`);
  await p1.waitForTimeout(300);
  const mA = Object.fromEntries((await cdp1.send('Performance.getMetrics')).metrics.map((x) => [x.name, x.value]));
  await p1.waitForTimeout(800);
  const mB = Object.fromEntries((await cdp1.send('Performance.getMetrics')).metrics.map((x) => [x.name, x.value]));
  console.log('IDLE (asleep):', { recalcsPerSec: +(((mB.RecalcStyleCount - mA.RecalcStyleCount) / (mB.Timestamp - mA.Timestamp))).toFixed(2) });

  await p1.locator('label[for="sq52"]').click({ force: true });
  await p1.waitForTimeout(300);
  const box = await p1.locator('.board').boundingBox();
  const hoverEv = await traceWindow(p1, cdp1, async () => {
    for (let i = 0; i < 40; i++) {
      await p1.mouse.move(box.x + ((i * 43) % Math.floor(box.width)), box.y + ((i * 57) % Math.floor(box.height)));
      await p1.waitForTimeout(20);
    }
  });
  const hitTests = hoverEv.filter((e) => e.name === 'HitTest' && e.dur > 1000).map((e) => e.dur / 1000);
  const hoverRecalcs = hoverEv.filter((e) => e.name === 'UpdateLayoutTree' && e.dur > 2000).map((e) => e.dur / 1000);
  console.log('HUMAN HOVER (awake):', { hitTest: summarize(hitTests), updateLayoutTree: summarize(hoverRecalcs) });
  await p1.close();

  // Filter >2ms UpdateLayoutTree events to exclude .progress-fill frames.
  const openFen = 'r1bq1rk1/ppp2ppp/2np1n2/2b1p3/2B1P3/2NP1N2/PPP2PPP/R1BQ1RK1 b - - 0 6';
  const p2 = await browser.newPage();
  const cdp2 = await p2.context().newCDPSession(p2);
  await p2.setContent(patchFenAwake(html, openFen), { waitUntil: 'load' });
  const aiEv = await traceWindow(p2, cdp2, () => p2.waitForTimeout(4500));
  const engineRecalcs = aiEv
    .filter((e) => e.name === 'UpdateLayoutTree' && e.dur > 2000)
    .map((e) => ({ ms: e.dur / 1000, cnt: e.args?.elementCount || 0 }));
  const allMs = engineRecalcs.map((x) => x.ms);
  const cntBig = engineRecalcs.filter((x) => x.cnt > 20).length;
  console.log('OPEN MIDGAME AI (UpdateLayoutTree > 2ms):', {
    ...summarize(allMs),
    domFullWalks: `${cntBig}/${engineRecalcs.length}`,
    sampleFirst12Ms: allMs.slice(0, 12).map((x) => +x.toFixed(1)),
  });
  await p2.close();
} finally {
  await browser.close();
}
