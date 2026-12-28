#!/usr/bin/env node
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(__dirname, '..');
const distDir = path.join(repoRoot, 'dist');
const chessHtml = path.join(repoRoot, 'chess.html');
const siteDir = path.join(repoRoot, 'site');

if (
  path.dirname(distDir) !== repoRoot ||
  path.basename(distDir) !== 'dist' ||
  repoRoot === path.parse(repoRoot).root
) {
  throw new Error(`Refusing to remove unexpected dist path: ${distDir}`);
}

if (!fs.existsSync(chessHtml)) {
  throw new Error(`Missing source file: ${chessHtml}`);
}
if (!fs.existsSync(siteDir)) {
  throw new Error(`Missing source directory: ${siteDir}`);
}

fs.rmSync(distDir, { recursive: true, force: true });
fs.cpSync(siteDir, distDir, { recursive: true });

fs.copyFileSync(chessHtml, path.join(distDir, 'index.html'));
fs.copyFileSync(chessHtml, path.join(distDir, 'chess.html'));
