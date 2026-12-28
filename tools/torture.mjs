#!/usr/bin/env node
/** Stress-test chess.html timing, hover, throttling, and wipe resistance. */
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright-core';
import { Chess } from 'chess.js';
import { sqName } from './model.mjs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const CHROME_PATH = process.env.CHROME_PATH || '/usr/bin/google-chrome';
const HTML_PATH = path.resolve(__dirname, '..', process.argv[2] || 'chess.html');

async function attachMonitor(page) {
  await page.evaluate(() => {
    window.__snap = null;
    window.__wipes = 0;
    window.__selWipes = 0;
    window.__maxMc = 0;
    window.__prevSel = -1;
    window.__prevInp = -1;
    window.__wipeEvents = [];
    function pump() {
      const eng = document.querySelector('.engine');
      if (eng) {
        const cs = getComputedStyle(eng);
        const g = (k) => parseInt(cs.getPropertyValue(k).trim(), 10);
        const s = {
          t: performance.now(),
          mc: g('--cur-mc'), turn: g('--cur-turn'), sel: g('--cur-sel'),
          inp: g('--input-sq'),
          st: g('--cur-ai-st'), tk: g('--cur-s-ticks'),
          ltk: g('--cur-last-ticks'), lit: g('--cur-last-iter'),
          lf: g('--cur-lf'), lt: g('--cur-lt'),
          awake: parseInt(getComputedStyle(document.querySelector('.wake')).getPropertyValue('--awake').trim(), 10),
        };
        if (s.mc < window.__maxMc) {
          window.__wipes++;
          if (window.__wipeEvents.length < 5) window.__wipeEvents.push({ ...s, prevMaxMc: window.__maxMc });
        }
        // Detect selection reset to -1 without click or commit.
        if (window.__prevSel >= 0 && s.sel === -1 && s.mc === window.__maxMc && s.inp === window.__prevInp && s.st === 0) {
          window.__selWipes++;
          if (window.__wipeEvents.length < 5) window.__wipeEvents.push({ ...s, kind: 'sel-wipe', prevSel: window.__prevSel });
        }
        if (s.mc > window.__maxMc) window.__maxMc = s.mc;
        window.__prevSel = s.sel;
        window.__prevInp = s.inp;
        window.__snap = s;
      }
      requestAnimationFrame(pump);
    }
    requestAnimationFrame(pump);
  });
}

async function clickSq(page, sq) {
  const useB = await page.evaluate((s) => document.getElementById(`sq${s}`).checked, sq);
  await page.locator(`label[for="sq${useB ? 'b' : ''}${sq}"]`).click({ force: true });
}

async function waitMc(page, target, timeoutMs = 20000) {
  const t0 = Date.now();
  while (Date.now() - t0 < timeoutMs) {
    const s = await page.evaluate(() => window.__snap);
    if (s && s.mc >= target) return { ok: true, sec: +((Date.now() - t0) / 1000).toFixed(2), snap: s };
    if (await page.evaluate(() => window.__wipes > 0)) {
      return { ok: false, wiped: true, events: await page.evaluate(() => window.__wipeEvents) };
    }
    await page.waitForTimeout(45);
  }
  return { ok: false, timeout: true, snap: await page.evaluate(() => window.__snap) };
}

const browser = await chromium.launch({
  executablePath: CHROME_PATH,
  headless: true,
  args: ['--no-sandbox', '--disable-dev-shm-usage'],
});

let passed = 0, failed = 0;
function report(name, ok, info) {
  if (ok) { passed++; console.log(`  [PASS] ${name} — ${info}`); }
  else { failed++; console.log(`  [FAIL] ${name} — ${info}`); }
}

try {
  console.log('=== ADVERSARIAL WIPE & TIMING TORTURE SUITE ===');

  {
    const page = await browser.newPage({ viewport: { width: 900, height: 900 } });
    await page.goto(`file://${HTML_PATH}`);
    await attachMonitor(page);
    const box = await page.locator('.board').boundingBox();
    let hovering = true;
    const hoverLoop = (async () => {
      let step = 0;
      while (hovering) {
        const x = box.x + ((step * 37) % Math.floor(box.width));
        const y = box.y + ((step * 53) % Math.floor(box.height));
        try { await page.mouse.move(x, y); } catch {}
        step++;
        await page.waitForTimeout(18);
      }
    })();

    const moves = [[52, 36], [62, 45], [61, 34], [60, 62]]; // 1.e4 2.Nf3 3.Bc4 4.O-O
    let ok = true, detail = '';
    const times = [];
    for (let i = 0; i < moves.length; i++) {
      const [f, t] = moves[i];
      await clickSq(page, f);
      await page.waitForTimeout(380);
      await clickSq(page, t);
      const r = await waitMc(page, (i + 1) * 2, 18000);
      if (!r.ok) { ok = false; detail = `move ${i + 1} failed: ${JSON.stringify(r)}`; break; }
      times.push(`${r.sec}s(d${r.snap.lit}/${r.snap.ltk}tk)`);
    }
    hovering = false;
    await hoverLoop;
    const wipes = await page.evaluate(() => window.__wipes);
    report('Test 1: Continuous 60Hz mouse hover storm + 4 moves (Normal)', ok && wipes === 0,
      ok && wipes === 0 ? `0 wipes, moves=[${times.join(', ')}]` : `${detail} wipes=${wipes}`);
    await page.close();
  }

  {
    const page = await browser.newPage();
    const cdp = await page.context().newCDPSession(page);
    await page.goto(`file://${HTML_PATH}`);
    await page.locator('label[for="spd-eco"]').click();
    await attachMonitor(page);
    await cdp.send('Emulation.setCPUThrottlingRate', { rate: 2 });
    const moves = [[52, 36], [62, 45], [61, 34]];
    let ok = true, detail = '';
    const times = [];
    for (let i = 0; i < moves.length; i++) {
      const [f, t] = moves[i];
      await clickSq(page, f);
      for (let w = 0; w < 40; w++) {
        const s = await page.evaluate(() => window.__snap);
        if (s && s.sel === f) break;
        await page.waitForTimeout(50);
      }
      await page.waitForTimeout(200);
      await clickSq(page, t);
      const r = await waitMc(page, (i + 1) * 2, 26000);
      if (!r.ok) { ok = false; detail = `move ${i + 1} failed: ${JSON.stringify(r)}`; break; }
      times.push(`${r.sec}s`);
    }
    const wipes = await page.evaluate(() => window.__wipes);
    report('Test 2: 2x CPU throttling (simulated slow laptop) + 3 moves (Eco)', ok && wipes === 0,
      ok && wipes === 0 ? `0 wipes, times=[${times.join(', ')}]` : `${detail} wipes=${wipes}`);
    await page.close();
  }

  {
    const page = await browser.newPage();
    await page.goto(`file://${HTML_PATH}`);
    await attachMonitor(page);
    await page.evaluate(() => {
      window.__jankTimer = setInterval(() => {
        const end = performance.now() + 45;
        while (performance.now() < end) {}
      }, 420);
    });
    const moves = [[52, 36], [62, 45]];
    let ok = true, detail = '';
    for (let i = 0; i < moves.length; i++) {
      await clickSq(page, moves[i][0]);
      await page.waitForTimeout(400);
      await clickSq(page, moves[i][1]);
      const r = await waitMc(page, (i + 1) * 2, 20000);
      if (!r.ok) { ok = false; detail = `move ${i + 1} failed: ${JSON.stringify(r)}`; break; }
    }
    await page.evaluate(() => clearInterval(window.__jankTimer));
    const wipes = await page.evaluate(() => window.__wipes);
    report('Test 3: Periodic 45ms main-thread GC/jank stalls during search', ok && wipes === 0,
      ok && wipes === 0 ? '0 wipes across 2 moves' : `${detail} wipes=${wipes}`);
    await page.close();
  }

  {
    const page = await browser.newPage({ viewport: { width: 900, height: 900 } });
    await page.goto(`file://${HTML_PATH}`);
    await page.locator('label[for="spd-turbo"]').click();
    await attachMonitor(page);
    const box = await page.locator('.board').boundingBox();
    let hovering = true;
    const hoverLoop = (async () => {
      let step = 0;
      while (hovering) {
        try { await page.mouse.move(box.x + ((step * 41) % Math.floor(box.width)), box.y + ((step * 59) % Math.floor(box.height))); } catch {}
        step++;
        await page.waitForTimeout(20);
      }
    })();
    const moves = [[52, 36], [62, 45], [61, 34]];
    let ok = true, detail = '';
    const times = [];
    for (let i = 0; i < moves.length; i++) {
      await clickSq(page, moves[i][0]);
      await page.waitForTimeout(350);
      await clickSq(page, moves[i][1]);
      const r = await waitMc(page, (i + 1) * 2, 16000);
      if (!r.ok) { ok = false; detail = `move ${i + 1} failed: ${JSON.stringify(r)}`; break; }
      times.push(`${r.sec}s`);
    }
    hovering = false;
    await hoverLoop;
    const wipes = await page.evaluate(() => window.__wipes);
    report('Test 4: Turbo mode + continuous 60Hz hover storm (3 moves)', ok && wipes === 0,
      ok && wipes === 0 ? `0 wipes, times=[${times.join(', ')}]` : `${detail} wipes=${wipes}`);
    await page.close();
  }

  {
    const page = await browser.newPage();
    await page.goto(`file://${HTML_PATH}`);
    await attachMonitor(page);
    await clickSq(page, 52);
    await page.waitForTimeout(350);
    await clickSq(page, 36);
    const m1 = await waitMc(page, 2, 18000);
    let ok = m1.ok;
    if (ok) {
      const sqs = [62, 0, 57, 62, 51, 36, 61, 1, 50, 62, 53, 62, 51, 57, 62, 61];
      for (let i = 0; i < sqs.length; i++) {
        await clickSq(page, sqs[i]);
        await page.waitForTimeout(65 + (i * 19) % 130);
      }
      await page.waitForTimeout(400);
      // Play 2.d3 (51 -> 43).
      await clickSq(page, 51);
      await page.waitForTimeout(380);
      await clickSq(page, 43);
      const m2 = await waitMc(page, 4, 18000);
      ok = m2.ok;
    }
    const wipes = await page.evaluate(() => window.__wipes);
    report('Test 5: 16 rapid random-phase clicks + continuation move', ok && wipes === 0,
      ok && wipes === 0 ? '0 wipes, mc reached 4' : `failed, wipes=${wipes}`);
    await page.close();
  }

  {
    const page = await browser.newPage();
    await page.goto(`file://${HTML_PATH}`);
    await attachMonitor(page);
    await clickSq(page, 52);
    await page.waitForTimeout(350);
    await clickSq(page, 36);
    await page.waitForTimeout(1200);
    const pe = await page.evaluate(() => getComputedStyle(document.querySelector('label[for="spd-turbo"]')).pointerEvents);
    const box = await page.locator('label[for="spd-turbo"]').boundingBox();
    await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
    const turboChecked = await page.evaluate(() => document.getElementById('spd-turbo').checked);
    const r = await waitMc(page, 2, 16000);
    const wipes = await page.evaluate(() => window.__wipes + window.__selWipes);
    report('Test 6: Speed controls locked during AI search (prevents phase-teleport wipe)',
      pe === 'none' && !turboChecked && r.ok && wipes === 0,
      `pointerEvents=${pe}, turboChecked=${turboChecked}, ok=${r.ok}, wipes=${wipes}`);
    await page.close();
  }

  {
    let firstMoveFails = 0;
    for (let trial = 0; trial < 10; trial++) {
      const page = await browser.newPage();
      const cdp = await page.context().newCDPSession(page);
      await page.goto(`file://${HTML_PATH}`);
      await page.locator('label[for="spd-eco"]').click();
      await cdp.send('Emulation.setCPUThrottlingRate', { rate: 2 });
      await clickSq(page, 52);
      for (let t = 0; t < 60; t++) {
        const sel = await page.evaluate(() => +getComputedStyle(document.querySelector('.engine')).getPropertyValue('--cur-sel'));
        if (sel === 52) break;
        await page.waitForTimeout(25);
      }
      await clickSq(page, 36);
      await page.waitForTimeout(1000);
      const mc = await page.evaluate(() => +getComputedStyle(document.querySelector('.engine')).getPropertyValue('--cur-mc'));
      if (mc === 0) firstMoveFails++;
      await page.close();
    }
    report('Test 7: Rapid first-move click reliability (10 fresh pages, Eco + 2x CPU)',
      firstMoveFails === 0,
      `${10 - firstMoveFails}/10 first moves committed cleanly`);
  }

  {
    const page = await browser.newPage();
    await page.goto(`file://${HTML_PATH}`);
    await page.locator('label[for="spd-turbo"]').click();
    await page.locator('label[for="ai-toggle"]').click();
    await page.waitForTimeout(80);
    // Part A: rapid piece switching on Turbo mode.
    await page.evaluate(() => {
      window.__f = [];
      const eng = document.querySelector('.engine');
      const sqs = [...document.querySelectorAll('.sq')];
      const tag = document.querySelector('.check-tag');
      function step() {
        const cs = getComputedStyle(eng);
        const dots = [];
        for (let i = 0; i < 64; i++) if (getComputedStyle(sqs[i], '::before').display !== 'none') dots.push(i);
        window.__f.push({
          t: Math.round(performance.now()),
          mc: +cs.getPropertyValue('--cur-mc'),
          sel: +cs.getPropertyValue('--cur-sel'),
          ksq: +cs.getPropertyValue('--vis-king-sq'),
          chk: getComputedStyle(tag).display !== 'none' ? 1 : 0,
          dots: dots.join(','),
        });
        if (!window.__stop) requestAnimationFrame(step);
      }
      requestAnimationFrame(step);
    });
    for (const sq of [52, 51, 52, 53, 60, 62, 50, 52, 51]) {
      await clickSq(page, sq);
      await page.waitForTimeout(260);
    }
    // Part B: 1.e4 e5 2.f3 Qh4+, switch pieces, play g3.
    await clickSq(page, 51); await page.waitForTimeout(240); // deselect d2
    for (const [f, t] of [[52, 36], [12, 28], [53, 45], [3, 39]]) {
      await clickSq(page, f); await page.waitForTimeout(240);
      await clickSq(page, t); await page.waitForTimeout(280);
    }
    for (const sq of [60, 54, 60, 48, 54, 46]) {
      await clickSq(page, sq);
      await page.waitForTimeout(260);
    }
    const frames = await page.evaluate(() => { window.__stop = true; return window.__f; });
    const knownDots = new Map();
    const states = [];
    let prev = '';
    for (const f of frames) {
      const k = `${f.mc}|${f.sel}`;
      if (!knownDots.has(k)) knownDots.set(k, new Set());
      knownDots.get(k).add(f.dots);
      const sk = `${f.mc}|${f.sel}|${f.ksq}|${f.chk}|${f.dots}`;
      if (sk !== prev) { states.push(f); prev = sk; }
    }
    const badDots = [...knownDots.entries()].filter(([, s]) => s.size > 1);
    let reverts = 0;
    for (let i = 2; i < states.length; i++) {
      if (states[i].sel === states[i - 2].sel && states[i].mc === states[i - 2].mc && states[i].t - states[i - 2].t < 300) {
        reverts++;
      }
    }
    const ok = badDots.length === 0 && reverts === 0 && frames[frames.length - 1].mc === 5 && frames[frames.length - 1].ksq === -1;
    report('Test 8: Zero UI flicker & zero bank reverts (Turbo piece switching + check + escape)',
      ok,
      ok ? `${frames.length} rAF frames audited: 0 dot flashes, 0 check flashes, 0 reverts`
         : JSON.stringify({ badDots: badDots.length, reverts, last: frames[frames.length - 1] }));
    await page.close();
  }

  console.log(`\n=== TORTURE SUMMARY: ${passed}/${passed + failed} PASSED ===`);
  process.exitCode = failed === 0 ? 0 : 1;
} finally {
  await browser.close();
}
