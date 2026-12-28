#!/usr/bin/env node
/** Run model.mjs games as Black against Elo-limited Stockfish 19. */
import { spawn } from 'node:child_process';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { Chess } from 'chess.js';
import { fenToBoard, searchCSSModel } from './model.mjs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const SF_BIN = path.resolve(__dirname, '..', 'node_modules/stockfish/bin/stockfish-19-lite-single.js');

function arg(name, def) {
  const idx = process.argv.indexOf(`--${name}`);
  return idx >= 0 && process.argv[idx + 1] ? process.argv[idx + 1] : def;
}
const NUM_GAMES = parseInt(arg('games', '30'), 10);
const ELOS = arg('elos', '1320,1500').split(',').map((s) => parseInt(s.trim(), 10));

const OPENINGS = [
  ['e2e4'], ['d2d4'], ['c2c4'], ['g1f3'],
  ['e2e4', 'e7e5', 'g1f3'], ['d2d4', 'd7d5', 'c2c4'],
  ['e2e4', 'c7c5', 'g1f3'], ['e2e4', 'e7e6', 'd2d4'],
  ['d2d4', 'g8f6', 'c2c4'], ['e2e4', 'e7e5', 'f1c4'],
  ['e2e4', 'e7e5', 'f1b5'], ['d2d4', 'd7d5', 'g1f3'],
  ['c2c4', 'e7e5', 'b1c3'], ['g1f3', 'd7d5', 'd2d4'],
  ['e2e4', 'c7c6', 'd2d4'], ['d2d4', 'f7f5', 'g2g3'],
  ['e2e4', 'd7d6', 'd2d4'], ['b1c3', 'd7d5', 'e2e4'],
  ['f2f4', 'd7d5', 'g1f3'], ['b2b3', 'e7e5', 'c1b2'],
  ['e2e4', 'e7e5', 'b1c3'], ['d2d4', 'd7d5', 'c1f4'],
  ['e2e4', 'c7c5', 'b1c3'], ['d2d4', 'g8f6', 'c1f4'],
  ['e2e4', 'e7e5', 'f2f4'], ['c2c4', 'c7c5', 'b1c3'],
  ['g1f3', 'g8f6', 'c2c4'], ['e2e4', 'g8f6', 'e4e5'],
  ['d2d4', 'e7e6', 'c2c4'], ['e2e4', 'e7e5', 'd2d4'],
];

class StockfishPlayer {
  constructor(elo) {
    this.proc = spawn(process.execPath, [SF_BIN], { stdio: ['pipe', 'pipe', 'ignore'] });
    this.buf = '';
    this.queue = [];
    this.waiter = null;
    this.elo = elo;
    this.proc.stdout.on('data', (chunk) => {
      this.buf += chunk.toString();
      const lines = this.buf.split('\n');
      this.buf = lines.pop();
      for (const raw of lines) {
        const line = raw.trim();
        if (this.waiter && this.waiter.match(line)) {
          const w = this.waiter;
          this.waiter = null;
          w.res(line);
        } else {
          this.queue.push(line);
        }
      }
    });
  }
  send(cmd) { this.proc.stdin.write(cmd + '\n'); }
  wait(pred) {
    const idx = this.queue.findIndex(pred);
    if (idx >= 0) {
      const line = this.queue[idx];
      this.queue.splice(0, idx + 1);
      return Promise.resolve(line);
    }
    this.queue.length = 0;
    return new Promise((res) => { this.waiter = { match: pred, res }; });
  }
  async init() {
    this.send('uci');
    await this.wait((l) => l === 'uciok');
    this.send('setoption name UCI_LimitStrength value true');
    this.send(`setoption name UCI_Elo value ${this.elo}`);
    this.send('isready');
    await this.wait((l) => l === 'readyok');
  }
  async move(fen) {
    this.queue.length = 0;
    this.send(`position fen ${fen}`);
    this.send('go movetime 50');
    const line = await this.wait((l) => l.startsWith('bestmove '));
    return line.split(' ')[1];
  }
  close() { this.proc.kill(); }
}

async function runTier(elo) {
  const openings = Array.from({ length: NUM_GAMES }, (_, i) => OPENINGS[i % OPENINGS.length]);
  let w = 0, d = 0, l = 0, illegal = 0, moves = 0, fullD5 = 0, totTicks = 0, maxTicks = 0;

  async function playOne(op) {
    const sf = new StockfishPlayer(elo);
    await sf.init();
    const ch = new Chess();
    for (const uci of op) ch.move({ from: uci.slice(0, 2), to: uci.slice(2, 4), promotion: uci[4] });
    let repId = 4096;

    while (!ch.isGameOver() && ch.history().length < 160) {
      if (ch.turn() === 'w') {
        const bm = await sf.move(ch.fen());
        ch.move({ from: bm.slice(0, 2), to: bm.slice(2, 4), promotion: bm[4] });
      } else {
        const { board, cst, ep } = fenToBoard(ch.fen());
        const r = searchCSSModel(board, cst, { repId, ep });
        moves++;
        totTicks += r.ticks;
        if (r.ticks > maxTicks) maxTicks = r.ticks;
        if (r.completedD5) fullD5++;
        if (r.moveId < 0) { illegal++; break; }
        const ok = ch.move({ from: r.move.slice(0, 2), to: r.move.slice(2, 4), promotion: 'q' });
        if (!ok) { illegal++; break; }
        repId = r.to * 64 + r.from;
      }
    }
    sf.close();
    if (ch.isCheckmate()) return ch.turn() === 'w' ? 1 : -1;
    return 0;
  }

  for (let i = 0; i < openings.length; i += 5) {
    const res = await Promise.all(openings.slice(i, i + 5).map(playOne));
    for (const r of res) {
      if (r === 1) w++;
      else if (r === -1) l++;
      else d++;
    }
  }

  const score = (w + 0.5 * d) / NUM_GAMES;
  const eloDiff = score <= 0.01 ? -400 : score >= 0.99 ? 400 : Math.round(-400 * Math.log10(1 / score - 1));
  const meanTk = totTicks / Math.max(1, moves);
  console.log(`\n=== vs Stockfish 19 UCI_Elo=${elo} (${NUM_GAMES} games as Black) ===`);
  console.log(`  Score (Black)         : ${w}W - ${d}D - ${l}L (${(score * 100).toFixed(1)}%, ~${elo + eloDiff} Elo as Black)`);
  console.log(`  Moves evaluated       : ${moves} (illegal: ${illegal})`);
  console.log(`  Full D5 completion    : ${((fullD5 / Math.max(1, moves)) * 100).toFixed(1)}%`);
  console.log(`  Search ticks          : mean=${meanTk.toFixed(1)}, max=${maxTicks}`);
  console.log(`  Wall time @ 10.0/s    : mean=${(meanTk / 10).toFixed(2)}s, max=${(maxTicks / 10).toFixed(2)}s`);
  return { elo, w, d, l, score, estElo: elo + eloDiff, illegal };
}

let allOk = true;
for (const elo of ELOS) {
  const r = await runTier(elo);
  if (r.illegal > 0) allOk = false;
}
process.exitCode = allOk ? 0 : 1;
