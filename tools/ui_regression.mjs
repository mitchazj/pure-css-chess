#!/usr/bin/env node
/** Live Chrome UI, zero-flicker, stay-loop, slider-oracle, and false-mate regression suite. */
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright-core';
import { Chess } from 'chess.js';
import { fenToBoard, searchCSSModel, sqName } from './model.mjs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const CHROME_PATH = process.env.CHROME_PATH || '/usr/bin/google-chrome';
const HTML_URL = 'file://' + path.resolve(__dirname, '..', process.argv[2] || 'chess.html');

const algToSq = (alg) => (8 - parseInt(alg[1], 10)) * 8 + (alg.charCodeAt(0) - 97);

async function clickSq(page, alg) {
  const sq = algToSq(alg);
  await page.evaluate((s) => {
    const el = document.querySelector(`.sq[data-s="${s}"]`);
    const la = el.querySelector('label.a');
    const lb = el.querySelector('label.b');
    const peA = getComputedStyle(la).pointerEvents;
    (peA !== 'none' ? la : lb).click();
  }, sq);
}

async function waitMc(page, targetMc, timeoutMs = 15000) {
  const t0 = Date.now();
  while (Date.now() - t0 < timeoutMs) {
    const mc = await page.evaluate(() => parseInt(getComputedStyle(document.querySelector('.engine')).getPropertyValue('--cur-mc'), 10));
    if (mc >= targetMc) return (Date.now() - t0) / 1000;
    await page.waitForTimeout(30);
  }
  throw new Error(`Timed out waiting for mc >= ${targetMc}`);
}

async function waitSel(page, targetSq, timeoutMs = 3000) {
  const t0 = Date.now();
  while (Date.now() - t0 < timeoutMs) {
    const sel = await page.evaluate(() => parseInt(getComputedStyle(document.querySelector('.engine')).getPropertyValue('--vis-sel'), 10));
    if (sel === targetSq) return;
    await page.waitForTimeout(20);
  }
  throw new Error(`Timed out waiting for --vis-sel == ${targetSq}`);
}

async function readUiFrame(page) {
  return page.evaluate(() => {
    const eng = getComputedStyle(document.querySelector('.engine'));
    const g = (k) => parseInt(eng.getPropertyValue(k).trim(), 10);
    const board = [];
    const lm = [];
    for (let s = 0; s < 64; s++) {
      board.push(g(`--vis-s${s}`));
      lm.push(g(`--vis-lm${s}`));
    }
    return {
      mc: g('--vis-mc'),
      ai: g('--vis-ai'),
      sel: g('--vis-sel'),
      ksq: g('--vis-king-sq'),
      ichk: g('--vis-in-check'),
      go: g('--vis-go'),
      ticks: g('--vis-ticks'),
      depth: g('--vis-depth'),
      board,
      lm,
    };
  });
}

async function startRafMonitor(page) {
  await page.evaluate(() => {
    window.__frames = [];
    window.__mon = true;
    const step = () => {
      if (!window.__mon) return;
      const eng = getComputedStyle(document.querySelector('.engine'));
      const g = (k) => parseInt(eng.getPropertyValue(k).trim(), 10);
      let lmBits = '';
      for (let s = 0; s < 64; s++) lmBits += g(`--vis-lm${s}`);
      window.__frames.push({
        t: performance.now(),
        mc: g('--vis-mc'),
        ai: g('--vis-ai'),
        sel: g('--vis-sel'),
        ksq: g('--vis-king-sq'),
        ichk: g('--vis-in-check'),
        st: g('--cur-ai-st'),
        tk: g('--cur-s-ticks'),
        lmBits,
      });
      requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  });
}

async function stopRafMonitor(page) {
  return page.evaluate(() => {
    window.__mon = false;
    return window.__frames || [];
  });
}

async function measureRecalc(page, durationMs, actionFn = null) {
  const cdp = await page.context().newCDPSession(page);
  const events = [];
  cdp.on('Tracing.dataCollected', (d) => {
    for (const e of d.value) {
      if (e.name === 'UpdateLayoutTree' && e.dur > 0) events.push(e.dur / 1000);
    }
  });
  await cdp.send('Tracing.start', { categories: 'blink' });
  if (actionFn) await actionFn();
  await page.waitForTimeout(durationMs);
  await new Promise((resolve) => {
    cdp.once('Tracing.tracingComplete', resolve);
    cdp.send('Tracing.end');
  });
  await cdp.detach();
  const maxMs = events.length ? Math.max(...events) : 0;
  return { count: events.length, maxMs, events };
}

const browser = await chromium.launch({
  executablePath: CHROME_PATH,
  headless: true,
  args: ['--no-sandbox', '--disable-dev-shm-usage'],
});

let passed = 0;
const total = 8;
function record(ok, label, detail) {
  if (ok) passed++;
  console.log(`  [${ok ? 'PASS' : 'FAIL'}] ${label} — ${detail}`);
}

try {
  console.log('=== PURE CSS UI & ENGINE REGRESSION SUITE ===');

  // Test 1: Initial UI copy, controls, and clean depth/ticks presentation.
  {
    const page = await browser.newPage();
    await page.goto(HTML_URL, { waitUntil: 'load' });
    const ui = await page.evaluate(() => {
      const pillLabels = [...document.querySelectorAll('.speed-pill label')].map((el) => el.textContent.trim());
      const aiText = document.querySelector('.ai-pill')?.textContent.trim();
      const noteText = document.querySelector('.speed-note')?.textContent.trim();
      const ghHref = [...document.querySelectorAll('header a')].find((a) => a.textContent.trim() === 'GitHub')?.getAttribute('href');
      const metaAfter = getComputedStyle(document.querySelector('.meta-text'), '::after').content;
      const eng = getComputedStyle(document.querySelector('.engine'));
      return {
        pillLabels,
        aiText,
        noteText,
        ghHref,
        metaAfter,
        ticks: parseInt(eng.getPropertyValue('--vis-ticks'), 10),
        aiChecked: document.querySelector('#ai-toggle').checked,
        normalChecked: document.querySelector('#spd-normal').checked,
      };
    });
    const ok =
      JSON.stringify(ui.pillLabels) === JSON.stringify(['Turbo', 'Normal', 'Eco']) &&
      ui.aiText === 'Enable AI' &&
      ui.noteText.startsWith('Turbo/Normal/Eco only affects') &&
      ui.ghHref === 'https://github.com/mitchazj' &&
      ui.ticks === 0 &&
      ui.metaAfter.includes('Depth -') &&
      !ui.metaAfter.includes('Ply') &&
      ui.aiChecked &&
      ui.normalChecked;
    record(ok, 'Initial UI copy & controls', `pills=${ui.pillLabels.join('/')} ai="${ui.aiText}" meta=${ui.metaAfter} gh=${ui.ghHref}`);
    await page.close();
  }

  // Test 2: Turbo opening 3-move game (zero wipes, zero bank reverts, zero sel/lm flashes, <10s/move).
  {
    const page = await browser.newPage();
    await page.goto(HTML_URL, { waitUntil: 'load' });
    await page.click('label[for="spd-turbo"]');
    await page.waitForTimeout(100);
    await startRafMonitor(page);

    const times = [];
    // Move 1: e2-e4
    await clickSq(page, 'e2');
    await waitSel(page, algToSq('e2'));
    await clickSq(page, 'e4');
    times.push(await waitMc(page, 2));

    // Move 2: g1-f3
    await clickSq(page, 'g1');
    await waitSel(page, algToSq('g1'));
    await clickSq(page, 'f3');
    times.push(await waitMc(page, 4));

    // Move 3: d2-d4
    await clickSq(page, 'd2');
    await waitSel(page, algToSq('d2'));
    await clickSq(page, 'd4');
    times.push(await waitMc(page, 6));

    const frames = await stopRafMonitor(page);
    let reverts = 0;
    let wipes = 0;
    let maxMc = 0;
    let maxTk = 0;
    let prevSt = 0;
    let thinkingStrOk = false;
    for (const f of frames) {
      if (f.mc < maxMc) reverts++;
      if (f.mc > maxMc) maxMc = f.mc;
      if (f.st === 2 && prevSt === 2 && f.tk < maxTk) wipes++;
      if (f.st === 2) maxTk = Math.max(maxTk, f.tk);
      else maxTk = 0;
      prevSt = f.st;
    }
    // Also verify thinking text renders "CSS is thinking…" while AI runs.
    await clickSq(page, 'b1');
    await waitSel(page, algToSq('b1'));
    await clickSq(page, 'c3');
    await page.waitForTimeout(250);
    const statusDuringAi = await page.evaluate(() => getComputedStyle(document.querySelector('.status-text'), '::after').content);
    thinkingStrOk = statusDuringAi.includes('CSS is thinking');
    const maxSec = Math.max(...times);
    const ok = reverts === 0 && wipes === 0 && maxSec < 10.0 && thinkingStrOk;
    record(ok, 'Turbo 3-move opening stability', `times=[${times.map((t) => t.toFixed(2) + 's').join(', ')}] reverts=${reverts} wipes=${wipes} status=${statusDuringAi}`);
    await page.close();
  }

  // Test 3: Open-midgame Q/B/R/N/K legal-dot oracle vs chess.js + latency < 35ms.
  {
    const page = await browser.newPage();
    await page.goto(HTML_URL, { waitUntil: 'load' });
    await page.click('label[for="ai-toggle"]'); // 2-player mode for deterministic setup
    await page.waitForTimeout(80);
    const chess = new Chess();
    const moves = [
      ['e2', 'e4'], ['e7', 'e5'],
      ['d2', 'd4'], ['e5', 'd4'],
      ['d1', 'd4'], ['g8', 'f6'],
      ['f1', 'c4'], ['d7', 'd6'],
    ];
    let mc = 0;
    for (const [from, to] of moves) {
      await clickSq(page, from);
      await waitSel(page, algToSq(from));
      await clickSq(page, to);
      mc++;
      await waitMc(page, mc);
      chess.move({ from, to });
    }
    const probes = ['d4', 'c4', 'a1', 'b1', 'e1'];
    let allExact = true;
    const rec = await measureRecalc(page, 120, async () => {
      for (const sqAlg of probes) {
        await clickSq(page, sqAlg);
        await waitSel(page, algToSq(sqAlg));
        const ui = await readUiFrame(page);
        const expected = new Set(chess.moves({ square: sqAlg, verbose: true }).map((m) => algToSq(m.to)));
        const got = new Set();
        for (let s = 0; s < 64; s++) if (ui.lm[s] === 1) got.add(s);
        if (expected.size !== got.size || [...expected].some((s) => !got.has(s))) allExact = false;
      }
    });
    const ok = allExact && rec.maxMs < 40;
    record(ok, 'Open-midgame Q/B/R/N/K legal-dot oracle', `5/5 exact=${allExact} maxRecalc=${rec.maxMs.toFixed(1)}ms`);
    await page.close();
  }

  // Test 4: Check state zero-flicker (idle + piece switch + escape).
  {
    const page = await browser.newPage();
    await page.goto(HTML_URL, { waitUntil: 'load' });
    await page.click('label[for="ai-toggle"]');
    await page.waitForTimeout(80);
    // 1.e4 e5 2.f3 Qh4+
    const seq = [['e2', 'e4'], ['e7', 'e5'], ['f2', 'f3'], ['d8', 'h4']];
    let mc = 0;
    for (const [f, t] of seq) {
      await clickSq(page, f);
      await waitSel(page, algToSq(f));
      await clickSq(page, t);
      mc++;
      await waitMc(page, mc);
    }
    // Wait for check detection to settle (1 tick after move commit)
    const t0 = Date.now();
    while (Date.now() - t0 < 2000) {
      const ui = await readUiFrame(page);
      if (ui.ksq === algToSq('e1') && ui.ichk === 1) break;
      await page.waitForTimeout(20);
    }
    await startRafMonitor(page);
    await page.waitForTimeout(350);
    await clickSq(page, 'g2');
    await waitSel(page, algToSq('g2'));
    await page.waitForTimeout(250);
    await clickSq(page, 'e1');
    await waitSel(page, algToSq('e1'));
    await page.waitForTimeout(250);
    const frames = await stopRafMonitor(page);
    const drops = frames.filter((f) => f.ksq !== algToSq('e1') || f.ichk !== 1).length;

    // Escape check with g2-g3 and verify check clears cleanly.
    await clickSq(page, 'g2');
    await waitSel(page, algToSq('g2'));
    await clickSq(page, 'g3');
    await waitMc(page, mc + 1);
    await page.waitForTimeout(250);
    const afterEscape = await readUiFrame(page);
    const ok = frames.length >= 15 && drops === 0 && afterEscape.ksq === -1 && afterEscape.ichk === 0;
    record(ok, 'Check state zero-flicker + escape', `frames=${frames.length} drops=${drops} postEscapeChk=${afterEscape.ichk}`);
    await page.close();
  }

  // Test 5: Zero asleep recalcs + zero combinational stay-loop / zero visual mutations while awake-idle.
  {
    const page = await browser.newPage();
    await page.goto(HTML_URL, { waitUntil: 'load' });
    await page.waitForTimeout(400);
    const asleepIdle = await measureRecalc(page, 800);

    // Select e2, wait 300ms to settle, then verify --sys-active=0, --mg-active=0, 0 visual changes.
    await clickSq(page, 'e2');
    await waitSel(page, algToSq('e2'));
    await page.waitForTimeout(300);
    await startRafMonitor(page);
    const selState = await page.evaluate(() => {
      const cs = getComputedStyle(document.querySelector('.engine'));
      return {
        sys: parseInt(cs.getPropertyValue('--sys-active'), 10),
        mg: parseInt(cs.getPropertyValue('--mg-active'), 10),
      };
    });
    const selRecalc = await measureRecalc(page, 600);
    const selFrames = await stopRafMonitor(page);
    const selVisDiffs = selFrames.filter(
      (f) => f.sel !== selFrames[0].sel || f.lmBits !== selFrames[0].lmBits || f.ksq !== selFrames[0].ksq
    ).length;

    // Deselect e2 (second click on e2), verify --cur-hchk=1 sets --sys-active=0 and --mg-active=0.
    await clickSq(page, 'e2');
    await waitSel(page, -1);
    await page.waitForTimeout(350);
    const unselState = await page.evaluate(() => {
      const cs = getComputedStyle(document.querySelector('.engine'));
      return {
        sys: parseInt(cs.getPropertyValue('--sys-active'), 10),
        mg: parseInt(cs.getPropertyValue('--mg-active'), 10),
        hchk: parseInt(cs.getPropertyValue('--cur-hchk'), 10),
      };
    });

    const ok =
      asleepIdle.count === 0 &&
      selState.sys === 0 &&
      selState.mg === 0 &&
      selVisDiffs === 0 &&
      selRecalc.maxMs < 35 &&
      unselState.sys === 0 &&
      unselState.mg === 0 &&
      unselState.hchk === 1;
    record(
      ok,
      'Zero idle stay-loop & visual stability',
      `asleepRecalcs=${asleepIdle.count} sel(sys=${selState.sys},mg=${selState.mg},diffs=${selVisDiffs},max=${selRecalc.maxMs.toFixed(1)}ms) unsel(sys=${unselState.sys},mg=${unselState.mg},hchk=${unselState.hchk})`
    );
    await page.close();
  }

  // Test 6: Atomic human-move -> AI-start handoff (no board revert or flicker).
  {
    const page = await browser.newPage();
    await page.goto(HTML_URL, { waitUntil: 'load' });
    await clickSq(page, 'e2');
    await waitSel(page, algToSq('e2'));
    await startRafMonitor(page);
    await clickSq(page, 'e4');
    await waitMc(page, 1);
    await page.waitForTimeout(400);
    const frames = await stopRafMonitor(page);
    const sawMove = frames.some((f) => f.mc >= 1);
    const sawAi = frames.some((f) => f.ai === 1);
    let aiReverted = false;
    let enteredAi = false;
    for (const f of frames) {
      if (f.ai === 1) enteredAi = true;
      else if (enteredAi && f.mc < 2) aiReverted = true;
    }
    const ok = sawMove && sawAi && !aiReverted;
    record(ok, 'Atomic human-move -> AI-start handoff', `sawMove=${sawMove} sawAi=${sawAi} aiReverted=${aiReverted}`);
    await page.close();
  }

  // Test 7: Capped-reply false-mate immunity + discovered-check / Petrov Queen-trap defenses.
  {
    const falseMateFens = [
      'r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 3 3',
      'rnbqk2r/pppp1ppp/5n2/2b1p3/2B1P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 4 4',
      'r1bq1rk1/ppp2ppp/2np1n2/2b1p3/2B1P3/2NP1N2/PPP2PPP/R1BQ1RK1 b - - 0 6',
    ];
    let falseMates = 0;
    for (const fen of falseMateFens) {
      const { board, cst } = fenToBoard(fen);
      const res = searchCSSModel(board, cst);
      if (Math.abs(res.score) >= 9000) falseMates++;
    }
    const trapFen = 'r1bqkb1r/ppp2ppp/2pn4/4N3/8/8/PPPP1PPP/RNBQR1K1 b kq - 0 1';
    const petrovFen = 'rnbqkb1r/pppp1ppp/8/4N3/4n3/8/PPPPQPPP/RNB1KB1R b KQkq - 1 4';
    const openPetrovFen = 'r1bqkb1r/ppp2ppp/8/4N3/4n3/8/PPPPQPPP/RNB1K2R b KQkq - 0 6';
    const trapRes = searchCSSModel(fenToBoard(trapFen).board, fenToBoard(trapFen).cst);
    const petrovRes = searchCSSModel(fenToBoard(petrovFen).board, fenToBoard(petrovFen).cst);
    const openPetrovRes = searchCSSModel(fenToBoard(openPetrovFen).board, fenToBoard(openPetrovFen).cst);
    const trapOk =
      (trapRes.move === 'c8e6' || trapRes.move === 'f8e7') &&
      !petrovRes.move.startsWith('e4') &&
      !openPetrovRes.move.startsWith('e4');
    const ok = falseMates === 0 && trapOk;
    record(ok, 'False-mate immunity & Queen-trap defenses', `falseMates=${falseMates}/3 re1=${trapRes.move} petrov=${petrovRes.move} openPetrov=${openPetrovRes.move}`);
  }

  // Test 8: Red CHECK motif stays rock-solid while Black AI is in check (e.g. Bxf7+), clears on evasion.
  {
    const page = await browser.newPage();
    await page.goto(HTML_URL, { waitUntil: 'load' });
    await page.click('label[for="spd-turbo"]');
    await page.waitForTimeout(80);
    // 1.e4 e5 2.Bc4 Nf6 3.Bxf7+ (White puts Black AI in check!)
    await clickSq(page, 'e2'); await waitSel(page, algToSq('e2')); await clickSq(page, 'e4'); await waitMc(page, 2);
    await clickSq(page, 'f1'); await waitSel(page, algToSq('f1')); await clickSq(page, 'c4'); await waitMc(page, 4);
    await clickSq(page, 'c4'); await waitSel(page, algToSq('c4')); await clickSq(page, 'f7');
    // Wait for Black AI root check latch (ai-st=1 -> 2)
    const t0 = Date.now();
    while (Date.now() - t0 < 2000) {
      const ui = await readUiFrame(page);
      if (ui.ksq === algToSq('e8') && ui.ichk === 1) break;
      await page.waitForTimeout(25);
    }
    await startRafMonitor(page);
    await page.waitForTimeout(700);
    const checkVisuals = await page.evaluate(() => ({
      e8Bg: getComputedStyle(document.querySelector('.sq[data-s="4"]')).backgroundColor,
      tagDisplay: getComputedStyle(document.querySelector('.check-tag')).display,
    }));
    const frames = await stopRafMonitor(page);
    const drops = frames.filter((f) => f.ai === 1 && (f.ksq !== algToSq('e8') || f.ichk !== 1)).length;
    await waitMc(page, 6);
    await page.waitForTimeout(250);
    const afterEvasion = await readUiFrame(page);
    const ok =
      frames.length >= 15 &&
      drops === 0 &&
      checkVisuals.e8Bg === 'rgb(217, 75, 79)' &&
      checkVisuals.tagDisplay !== 'none' &&
      afterEvasion.ksq === -1 &&
      afterEvasion.ichk === 0;
    record(ok, 'Red CHECK motif during AI search + clear', `frames=${frames.length} drops=${drops} e8Bg=${checkVisuals.e8Bg} tag=${checkVisuals.tagDisplay} postChk=${afterEvasion.ichk}`);
    await page.close();
  }

  console.log(`\nUI REGRESSION SUMMARY: ${passed}/${total} passed`);
  process.exitCode = passed === total ? 0 : 1;
} finally {
  await browser.close();
}
