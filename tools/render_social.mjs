#!/usr/bin/env node
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright-core';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(__dirname, '..');
const siteDir = path.join(repoRoot, 'site');
const cardHtmlPath = path.join(__dirname, 'social', 'card.html');
const faviconSvgPath = path.join(siteDir, 'favicon.svg');
const CHROME_PATH = process.env.CHROME_PATH || '/usr/bin/google-chrome';

// Pack PNG frames into a standard multi-size ICO buffer.
function buildIco(frames) {
  const headerSize = 6;
  const entrySize = 16;
  let offset = headerSize + entrySize * frames.length;
  const header = Buffer.alloc(headerSize);
  header.writeUInt16LE(0, 0);
  header.writeUInt16LE(1, 2);
  header.writeUInt16LE(frames.length, 4);

  const entries = frames.map(({ size, png }) => {
    const entry = Buffer.alloc(entrySize);
    entry.writeUInt8(size >= 256 ? 0 : size, 0);
    entry.writeUInt8(size >= 256 ? 0 : size, 1);
    entry.writeUInt8(0, 2);
    entry.writeUInt8(0, 3);
    entry.writeUInt16LE(1, 4);
    entry.writeUInt16LE(32, 6);
    entry.writeUInt32LE(png.length, 8);
    entry.writeUInt32LE(offset, 12);
    offset += png.length;
    return entry;
  });

  return Buffer.concat([header, ...entries, ...frames.map((f) => f.png)]);
}

function wrapSvg(svg, size, bg) {
  return (
    '<!DOCTYPE html><html><head><meta charset="utf-8"><style>' +
    `html,body{margin:0;padding:0;width:${size}px;height:${size}px;overflow:hidden;background:${bg};}` +
    `svg{display:block;width:${size}px;height:${size}px;}` +
    `</style></head><body>${svg}</body></html>`
  );
}

const cardHtml = fs.readFileSync(cardHtmlPath, 'utf8');
const faviconSvg = fs.readFileSync(faviconSvgPath, 'utf8');
const appleSvg = faviconSvg.replace(/\s*stroke="[^"]*"\s*stroke-width="[^"]*"/g, '');

fs.mkdirSync(siteDir, { recursive: true });

const browser = await chromium.launch({
  executablePath: CHROME_PATH,
  headless: true,
  args: ['--no-sandbox', '--disable-dev-shm-usage', '--disable-gpu'],
});

try {
  // Render 1200x630 Open Graph card.
  const ogPath = path.join(siteDir, 'og.png');
  {
    const page = await browser.newPage({
      viewport: { width: 1200, height: 630 },
      deviceScaleFactor: 1,
    });
    await page.setContent(cardHtml, { waitUntil: 'load' });
    await page.screenshot({ path: ogPath, type: 'png' });
    await page.close();
  }

  // Render 180x180 opaque Apple touch icon.
  const applePath = path.join(siteDir, 'apple-touch-icon.png');
  {
    const page = await browser.newPage({
      viewport: { width: 180, height: 180 },
      deviceScaleFactor: 1,
    });
    await page.setContent(wrapSvg(appleSvg, 180, '#14171c'), { waitUntil: 'load' });
    await page.screenshot({ path: applePath, type: 'png' });
    await page.close();
  }

  // Render 16, 32, and 48 pixel favicon frames.
  const icoFrames = [];
  for (const size of [16, 32, 48]) {
    const page = await browser.newPage({
      viewport: { width: size, height: size },
      deviceScaleFactor: 1,
    });
    await page.setContent(wrapSvg(faviconSvg, size, 'transparent'), { waitUntil: 'load' });
    const png = await page.screenshot({ type: 'png', omitBackground: true });
    await page.close();
    icoFrames.push({ size, png });
  }
  const icoPath = path.join(siteDir, 'favicon.ico');
  fs.writeFileSync(icoPath, buildIco(icoFrames));

  for (const out of [ogPath, applePath, icoPath]) {
    const bytes = fs.statSync(out).size;
    console.log(`Wrote ${path.relative(repoRoot, out)} (${bytes.toLocaleString()} bytes)`);
  }
  const ogBytes = fs.statSync(ogPath).size;
  if (ogBytes >= 300 * 1024) {
    throw new Error(`og.png is ${ogBytes} bytes; must be under 300 KB`);
  }
} finally {
  await browser.close();
}
