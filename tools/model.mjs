/** JavaScript reference model mirroring the CSS chess engine. */

export const EMPTY = 0;
export const WP = 1, WN = 2, WK = 3, WR = 4, WQ = 5, WB = 6;
export const BP = 7, BN = 8, BK = 9, BR = 10, BQ = 11, BB = 12;

export const PIECE_VAL = [0, 100, 320, 20000, 500, 900, 330, 100, 320, 20000, 500, 900, 330];

export const INIT_BOARD = [
  BR, BN, BB, BQ, BK, BB, BN, BR,
  BP, BP, BP, BP, BP, BP, BP, BP,
  0,  0,  0,  0,  0,  0,  0,  0,
  0,  0,  0,  0,  0,  0,  0,  0,
  0,  0,  0,  0,  0,  0,  0,  0,
  0,  0,  0,  0,  0,  0,  0,  0,
  WP, WP, WP, WP, WP, WP, WP, WP,
  WR, WN, WB, WQ, WK, WB, WN, WR,
];

const DIRS = [
  ['n',  -1,  0, 1, true],
  ['s',   1,  0, 1, true],
  ['w',   0, -1, 2, true],
  ['e',   0,  1, 2, true],
  ['nw', -1, -1, 3, false],
  ['ne', -1,  1, 4, false],
  ['sw',  1, -1, 4, false],
  ['se',  1,  1, 3, false],
];
const OPP = [1, 0, 3, 2, 7, 6, 5, 4];
const KN_OFF = [[-2,-1],[-2,1],[-1,-2],[-1,2],[1,-2],[1,2],[2,-1],[2,1]];

const PST_WHITE = {
  1: [
     0,  0,  0,  0,  0,  0,  0,  0,
    50, 50, 50, 50, 50, 50, 50, 50,
    10, 10, 20, 30, 30, 20, 10, 10,
     5,  5, 10, 25, 25, 10,  5,  5,
     0,  0, 10, 22, 22,  5,  0,  0,
     5, -5,  0,  5,  5, -5, -5,  5,
     5, 10,  0,-20,-20, 10, 10,  5,
     0,  0,  0,  0,  0,  0,  0,  0,
  ],
  2: [
   -50,-40,-30,-30,-30,-30,-40,-50,
   -40,-20,  0,  0,  0,  0,-20,-40,
   -30,  0, 10, 15, 15, 10,  0,-30,
   -30,  5, 15, 20, 20, 15,  5,-30,
   -30,  0, 15, 20, 20, 15,  0,-30,
   -30,  5, 12, 15, 15, 12,  5,-30,
   -40,-20,  0,  5,  5,  0,-20,-40,
   -50,-25,-30,-30,-30,-30,-25,-50,
  ],
  3: [
   -30,-40,-40,-50,-50,-40,-40,-30,
   -30,-40,-40,-50,-50,-40,-40,-30,
   -30,-40,-40,-50,-50,-40,-40,-30,
   -30,-40,-40,-50,-50,-40,-40,-30,
   -20,-30,-30,-40,-40,-30,-30,-20,
   -10,-20,-20,-20,-20,-20,-20,-10,
    20, 20,-15,-15,-15,-15, 20, 20,
    20, 30, 10,  0,  0, 10, 30, 20,
  ],
  4: [
     0,  0,  0,  0,  0,  0,  0,  0,
     5, 10, 10, 10, 10, 10, 10,  5,
    -5,  0,  0,  0,  0,  0,  0, -5,
    -5,  0,  0,  0,  0,  0,  0, -5,
    -5,  0,  0,  0,  0,  0,  0, -5,
    -5,  0,  0,  0,  0,  0,  0, -5,
    -5,  0,  0,  0,  0,  0,  0, -5,
     0,  0,  0,  5,  5,  0,  0,  0,
  ],
  5: [
   -20,-10,-10, -5, -5,-10,-10,-20,
   -10,  0,  0,  0,  0,  0,  0,-10,
   -10,  0,  5,  5,  5,  5,  0,-10,
    -5,  0,  5,  5,  5,  5,  0, -5,
    -5,  0,  0,  5,  5,  0,  0, -5,
   -10, -5, -5,  0,  0, -5, -5,-10,
   -10,  0,  5,  5,  5,  0,  0,-10,
   -20,-10,-10,  5,  0,-10,-10,-20,
  ],
  6: [
   -20,-10,-10,-10,-10,-10,-10,-20,
   -10,  0,  0,  0,  0,  0,  0,-10,
   -10,  0,  5, 10, 10,  5,  0,-10,
   -10,  5,  5, 10, 10,  5,  5,-10,
   -10,  0, 12, 10, 10, 12,  0,-10,
   -10, 10, 10, 12, 12, 10, 10,-10,
   -10,  5,  0,  5, 10,  0,  5,-10,
   -20,-10,-12,-10,-10,-12,-10,-20,
  ],
};

export const vflip = (sq) => (7 - (sq >> 3)) * 8 + (sq & 7);
export const cswap = (p) => (p === 0 ? 0 : p <= 6 ? p + 6 : p - 6);
export const PST = Object.fromEntries(
  [1, 2, 3, 4, 5, 6].map((t) => [t, Array.from({ length: 64 }, (_, sq) => PST_WHITE[t][vflip(sq)])])
);

export const ORD_BIAS = 1500;
export const PV_ORD = 12000;
export const W3 = [3, 2];
export const W5 = [5, 3, 2, 2];
export const CK_CAPS = [8, 4, 4, 3];
export const MAX_TICKS = 92;

export function fenToBoard(fen) {
  const parts = fen.split(' ');
  const map = { P: WP, N: WN, K: WK, R: WR, Q: WQ, B: WB, p: BP, n: BN, k: BK, r: BR, q: BQ, b: BB };
  const board = new Array(64).fill(0);
  const rows = parts[0].split('/');
  for (let r = 0; r < 8; r++) {
    let c = 0;
    for (const ch of rows[r]) {
      if (ch >= '1' && ch <= '8') c += parseInt(ch, 10);
      else board[r * 8 + c++] = map[ch] || 0;
    }
  }
  const turn = parts[1] === 'b' ? 1 : 0;
  let cst = 0;
  if (parts[2]?.includes('K')) cst |= 1;
  if (parts[2]?.includes('Q')) cst |= 2;
  if (parts[2]?.includes('k')) cst |= 4;
  if (parts[2]?.includes('q')) cst |= 8;
  let ep = -1;
  if (parts[3] && parts[3] !== '-') {
    const f = parts[3].charCodeAt(0) - 97;
    const rk = 8 - parseInt(parts[3][1], 10);
    ep = rk * 8 + f;
  }
  return { board, turn, cst, ep };
}

export function sqName(sq) {
  return sq >= 0 && sq < 64 ? 'abcdefgh'[sq & 7] + (8 - (sq >> 3)) : '--';
}

export function pvalEn(p) {
  return p >= 1 && p <= 6 && p !== 3 ? PIECE_VAL[p] : 0;
}
export function pvalOwn(p) {
  return p >= 7 && p <= 12 && p !== 9 ? PIECE_VAL[p] : 0;
}
export function dock(mv, ea, oa) {
  if (ea === 0) return 0;
  return oa >= 1 ? Math.max(0, mv - ea) : mv;
}

/** Compute systolic signals for mover-down board (mover 7..12). */
export function evalSystolic(b) {
  // 8-direction packed rays: piece * 8 + dist
  const rays = Array.from({ length: 8 }, () => new Int32Array(64));
  for (let d = 0; d < 8; d++) {
    const [, dr, dc] = DIRS[d];
    const rows = dr < 0 ? [0,1,2,3,4,5,6,7] : [7,6,5,4,3,2,1,0];
    const cols = dc < 0 ? [0,1,2,3,4,5,6,7] : [7,6,5,4,3,2,1,0];
    for (const r of rows) {
      for (const c of cols) {
        const sq = r * 8 + c;
        const nr = r + dr, nc = c + dc;
        if (nr < 0 || nr > 7 || nc < 0 || nc > 7) rays[d][sq] = 0;
        else {
          const nsq = nr * 8 + nc;
          rays[d][sq] = b[nsq] === 0 ? rays[d][nsq] + 1 : b[nsq] * 8 + 1;
        }
      }
    }
  }

  let okSq = -1, ekSq = -1, eqSq = -1;
  for (let sq = 0; sq < 64; sq++) {
    if (b[sq] === 9 && okSq < 0) okSq = sq;
    if (b[sq] === 3 && ekSq < 0) ekSq = sq;
    if (b[sq] === 5 && eqSq < 0) eqSq = sq;
  }
  const okR = okSq < 0 ? -1 : okSq >> 3, okC = okSq < 0 ? -1 : okSq & 7;
  const okD3 = okR - okC, okD4 = okR + okC;
  const ekR = ekSq < 0 ? -1 : ekSq >> 3, ekC = ekSq < 0 ? -1 : ekSq & 7;
  const ekD3 = ekR - ekC, ekD4 = ekR + ekC;
  const eqR = eqSq < 0 ? -1 : eqSq >> 3, eqC = eqSq < 0 ? -1 : eqSq & 7;
  const eqD3 = eqR - eqC, eqD4 = eqR + eqC;

  const ea = new Int32Array(64);
  // Count own defenders; moving pieces need cnt>=2 to exclude themselves.
  const soa = (sq) => {
    const r = sq >> 3, c = sq & 7;
    let cnt = 0;
    if (rays[4][sq] === 57) cnt++;
    if (rays[5][sq] === 57) cnt++;
    for (const [dr, dc] of KN_OFF) {
      const nr = r + dr, nc = c + dc;
      if (nr >= 0 && nr < 8 && nc >= 0 && nc < 8 && b[nr * 8 + nc] === 8) cnt++;
    }
    if (okSq >= 0 && okR >= Math.max(0, r - 1) && okR <= r + 1 && okC >= Math.max(0, c - 1) && okC <= c + 1 && okSq !== sq) cnt++;
    for (let d = 0; d < 4; d++) if (rays[d][sq] >= 80 && rays[d][sq] <= 95) cnt++;
    for (let d = 4; d < 8; d++) if (rays[d][sq] >= 88 && rays[d][sq] <= 103) cnt++;
    return cnt;
  };

  let inCheck = 0;
  for (let sq = 0; sq < 64; sq++) {
    const r = sq >> 3, c = sq & 7;
    if (rays[6][sq] === 9 || rays[7][sq] === 9) ea[sq] = 100;
    else {
      let kn = false;
      for (const [dr, dc] of KN_OFF) {
        const nr = r + dr, nc = c + dc;
        if (nr >= 0 && nr < 8 && nc >= 0 && nc < 8 && b[nr * 8 + nc] === 2) { kn = true; break; }
      }
      if (kn) ea[sq] = 320;
      else if ([4,5,6,7].some((d) => rays[d][sq] >= 48 && rays[d][sq] <= 55)) ea[sq] = 330;
      else if ([0,1,2,3].some((d) => rays[d][sq] >= 32 && rays[d][sq] <= 39)) ea[sq] = 500;
      else if ([0,1,2,3,4,5,6,7].some((d) => rays[d][sq] >= 40 && rays[d][sq] <= 47)) ea[sq] = 900;
      else if (ekR >= Math.max(0, r - 1) && ekR <= r + 1 && ekC >= Math.max(0, c - 1) && ekC <= c + 1 && ekSq !== sq) ea[sq] = 999;
      else ea[sq] = 0;
    }
    if (b[sq] === 9) {
      let ck = 0;
      for (let d = 0; d < 4; d++) if (rays[d][sq] >= 32 && rays[d][sq] <= 47) ck++;
      for (const d of [4, 5]) if (rays[d][sq] >= 40 && rays[d][sq] <= 55) ck++;
      for (const d of [6, 7]) if ((rays[d][sq] >= 40 && rays[d][sq] <= 55) || rays[d][sq] === 9) ck++;
      for (const [dr, dc] of KN_OFF) {
        const nr = r + dr, nc = c + dc;
        if (nr >= 0 && nr < 8 && nc >= 0 && nc < 8 && b[nr * 8 + nc] === 2) ck++;
      }
      inCheck += ck;
    }
  }
  const hasKcap = ekSq >= 0 ? Math.min(1, soa(ekSq)) : 0;

  const ev = new Int32Array(64);
  const xr = new Int32Array(64);
  const pin = new Int32Array(64);
  const dchk = new Int32Array(64);
  const pv = new Int32Array(64);
  const hg = new Int32Array(64);

  for (let sq = 0; sq < 64; sq++) {
    const r = sq >> 3, c = sq & 7;
    if (inCheck === 0) ev[sq] = 1;
    else if (inCheck >= 2) ev[sq] = 0;
    else {
      let ok = false;
      for (let d = 0; d < 4; d++) {
        const od = OPP[d];
        if (rays[d][sq] >= 72 && rays[d][sq] <= 79 && (b[sq] === 4 || b[sq] === 5 || (rays[od][sq] >= 32 && rays[od][sq] <= 47))) ok = true;
      }
      for (let d = 4; d < 8; d++) {
        const od = OPP[d];
        if (rays[d][sq] >= 72 && rays[d][sq] <= 79 && (b[sq] === 5 || b[sq] === 6 || (rays[od][sq] >= 40 && rays[od][sq] <= 55))) ok = true;
      }
      if (b[sq] === 2) {
        for (const [dr, dc] of KN_OFF) {
          const nr = r + dr, nc = c + dc;
          if (nr >= 0 && nr < 8 && nc >= 0 && nc < 8 && b[nr * 8 + nc] === 9) ok = true;
        }
      }
      if (b[sq] === 1) {
        if (r > 0 && c > 0 && b[(r - 1) * 8 + (c - 1)] === 9) ok = true;
        if (r > 0 && c < 7 && b[(r - 1) * 8 + (c + 1)] === 9) ok = true;
      }
      ev[sq] = ok ? 1 : 0;
    }

    if (inCheck > 0) {
      let x = 0;
      for (let d = 0; d < 8; d++) {
        const [, dr, dc, , isO] = DIRS[d];
        const nr = r + dr, nc = c + dc;
        if (nr >= 0 && nr < 8 && nc >= 0 && nc < 8) {
          const nsq = nr * 8 + nc;
          const lo = isO ? 32 : 40, hi = isO ? 47 : 55;
          if (rays[d][sq] === 73 && rays[d][nsq] >= lo && rays[d][nsq] <= hi) { x = 1; break; }
        }
      }
      xr[sq] = x;
    }

    if (b[sq] >= 7 && b[sq] !== 9 && (okC === c || okR === r || okD3 === r - c || okD4 === r + c)) {
      const ns = (rays[0][sq] >= 72 && rays[0][sq] <= 79 && rays[1][sq] >= 32 && rays[1][sq] <= 47) ||
                 (rays[1][sq] >= 72 && rays[1][sq] <= 79 && rays[0][sq] >= 32 && rays[0][sq] <= 47);
      const we = (rays[2][sq] >= 72 && rays[2][sq] <= 79 && rays[3][sq] >= 32 && rays[3][sq] <= 47) ||
                 (rays[3][sq] >= 72 && rays[3][sq] <= 79 && rays[2][sq] >= 32 && rays[2][sq] <= 47);
      const d3 = (rays[4][sq] >= 72 && rays[4][sq] <= 79 && rays[7][sq] >= 40 && rays[7][sq] <= 55) ||
                 (rays[7][sq] >= 72 && rays[7][sq] <= 79 && rays[4][sq] >= 40 && rays[4][sq] <= 55);
      const d4 = (rays[5][sq] >= 72 && rays[5][sq] <= 79 && rays[6][sq] >= 40 && rays[6][sq] <= 55) ||
                 (rays[6][sq] >= 72 && rays[6][sq] <= 79 && rays[5][sq] >= 40 && rays[5][sq] <= 55);
      if (okC === c && ns) pin[sq] = 1;
      else if (okR === r && we) pin[sq] = 2;
      else if (okD3 === r - c && d3) pin[sq] = 3;
      else if (okD4 === r + c && d4) pin[sq] = 4;
    }

    if (b[sq] >= 7 && ekSq >= 0 && (ekC === c || ekR === r || ekD3 === r - c || ekD4 === r + c)) {
      const ns = (rays[0][sq] >= 24 && rays[0][sq] <= 31 && rays[1][sq] >= 80 && rays[1][sq] <= 95) ||
                 (rays[1][sq] >= 24 && rays[1][sq] <= 31 && rays[0][sq] >= 80 && rays[0][sq] <= 95);
      const we = (rays[2][sq] >= 24 && rays[2][sq] <= 31 && rays[3][sq] >= 80 && rays[3][sq] <= 95) ||
                 (rays[3][sq] >= 24 && rays[3][sq] <= 31 && rays[2][sq] >= 80 && rays[2][sq] <= 95);
      const d3 = (rays[4][sq] >= 24 && rays[4][sq] <= 31 && rays[7][sq] >= 88 && rays[7][sq] <= 103) ||
                 (rays[7][sq] >= 24 && rays[7][sq] <= 31 && rays[4][sq] >= 88 && rays[4][sq] <= 103);
      const d4 = (rays[5][sq] >= 24 && rays[5][sq] <= 31 && rays[6][sq] >= 88 && rays[6][sq] <= 103) ||
                 (rays[6][sq] >= 24 && rays[6][sq] <= 31 && rays[5][sq] >= 88 && rays[5][sq] <= 103);
      if (ekC === c && ns) dchk[sq] = 1;
      else if (ekR === r && we) dchk[sq] = 2;
      else if (ekD3 === r - c && d3) dchk[sq] = 3;
      else if (ekD4 === r + c && d4) dchk[sq] = 4;
    }

    pv[sq] = pvalEn(b[sq]);
    hg[sq] = (b[sq] >= 7 && b[sq] !== 9 && ea[sq] > 0) ? dock(pvalOwn(b[sq]), ea[sq], soa(sq)) : 0;
  }

  let h1Val = 0, h1Sq = -1, h2Val = 0;
  for (let sq = 0; sq < 64; sq++) if (hg[sq] > h1Val) h1Val = hg[sq];
  if (h1Val > 0) {
    for (let sq = 0; sq < 64; sq++) if (hg[sq] === h1Val) { h1Sq = sq; break; }
    for (let sq = 0; sq < 64; sq++) if (sq !== h1Sq && hg[sq] > h2Val) h2Val = hg[sq];
  }

  const fco = (to) => {
    const tr = to >> 3, tc = to & 7;
    const ck = ((ekR === tr && ((rays[2][to] >= 24 && rays[2][to] <= 31) || (rays[3][to] >= 24 && rays[3][to] <= 31))) ||
                (ekC === tc && ((rays[0][to] >= 24 && rays[0][to] <= 31) || (rays[1][to] >= 24 && rays[1][to] <= 31)))) ? 1 : 0;
    const qa = (eqSq >= 0 && eqSq !== to && ((eqR === tr && ((rays[2][to] >= 40 && rays[2][to] <= 47) || (rays[3][to] >= 40 && rays[3][to] <= 47))) ||
                (eqC === tc && ((rays[0][to] >= 40 && rays[0][to] <= 47) || (rays[1][to] >= 40 && rays[1][to] <= 47))))) ? 2 : 0;
    return ck + qa;
  };
  const fcd = (to) => {
    const tr = to >> 3, tc = to & 7;
    const ck = ((ekD3 === tr - tc && ((rays[4][to] >= 24 && rays[4][to] <= 31) || (rays[7][to] >= 24 && rays[7][to] <= 31))) ||
                (ekD4 === tr + tc && ((rays[5][to] >= 24 && rays[5][to] <= 31) || (rays[6][to] >= 24 && rays[6][to] <= 31)))) ? 1 : 0;
    const qa = (eqSq >= 0 && eqSq !== to && ((eqD3 === tr - tc && ((rays[4][to] >= 40 && rays[4][to] <= 47) || (rays[7][to] >= 40 && rays[7][to] <= 47))) ||
                (eqD4 === tr + tc && ((rays[5][to] >= 40 && rays[5][to] <= 47) || (rays[6][to] >= 40 && rays[6][to] <= 47))))) ? 2 : 0;
    return ck + qa;
  };
  const fcn = (to) => {
    const tr = to >> 3, tc = to & 7;
    let ck = 0, qa = 0;
    for (const [dr, dc] of KN_OFF) {
      const nr = tr + dr, nc = tc + dc;
      if (nr >= 0 && nr < 8 && nc >= 0 && nc < 8) {
        const nsq = nr * 8 + nc;
        if (ekSq === nsq) ck = 1;
        if (eqSq === nsq) qa = 2;
      }
    }
    return ck + qa;
  };

  return { rays, okSq, okR, okC, ekSq, ekR, ekC, eqSq, eqR, eqC, ea, soa, inCheck, hasKcap, ev, xr, pin, dchk, pv, hg, h1Val, h1Sq, h2Val, fco, fcd, fcn };
}

/** Reference Stage 4 movegen with packed keys and argmax. */
export function runMovegen(b, sys, { isLeaf, prevOrd, prevId, pvId, klId, repId = 4096, canCk, canCq, mgEp = -1 }) {
  const prevFrom = Math.floor(prevId / 64);
  const prevTo = prevId % 64;
  const prevMk = (isLeaf || prevOrd >= 90000) ? 999999 : (prevOrd + ORD_BIAS) * 64 + prevTo;
  const { rays, ea, soa, inCheck, ev, xr, pin, dchk, pv, hg, h1Val, h1Sq, h2Val, fco, fcd, fcn } = sys;
  const leafQskip = isLeaf && inCheck === 0;

  let mgEpHpin = 0;
  if (mgEp >= 40 && mgEp <= 47) {
    for (let s1 = 32; s1 <= 38; s1++) {
      const s2 = s1 + 1;
      const pm = (b[s1] === 7 && mgEp === s2 + 8) || (b[s2] === 7 && mgEp === s1 + 8);
      const e1 = rays[2][s1] >= 72 && rays[2][s1] <= 79 && rays[3][s2] >= 32 && rays[3][s2] <= 47;
      const e2 = rays[3][s2] >= 72 && rays[3][s2] <= 79 && rays[2][s1] >= 32 && rays[2][s1] <= 47;
      if (pm && (e1 || e2)) { mgEpHpin = 1; break; }
    }
  }

  const moveAxis = (sq, to) => {
    const r1 = sq >> 3, c1 = sq & 7, r2 = to >> 3, c2 = to & 7;
    if (c1 === c2) return 1;
    if (r1 === r2) return 2;
    if (r1 - c1 === r2 - c2) return 3;
    if (r1 + c1 === r2 + c2) return 4;
    return 0;
  };

  const chkVal = (sq, to, afterT) => {
    if (isLeaf) return 0;
    const dc = (dchk[sq] > 0 && dchk[sq] !== moveAxis(sq, to)) ? 4 : 0;
    if (afterT === 3) return dc;
    if (afterT === 4) return dc + fco(to);
    if (afterT === 6) return dc + fcd(to);
    if (afterT === 5) return dc + (fco(to) | fcd(to));
    if (afterT === 2) return dc + fcn(to);
    const tr = to >> 3, tc = to & 7;
    const pck = ((tr < 7 && tc > 0 && b[to + 7] === 3) || (tr < 7 && tc < 7 && b[to + 9] === 3)) ? 1 : 0;
    const pqa = ((tr < 7 && tc > 0 && b[to + 7] === 5) || (tr < 7 && tc < 7 && b[to + 9] === 5)) ? 2 : 0;
    return dc + pck + pqa;
  };

  const ck = (sq, to, cap, base, mv, t8, chk, lim, isPawnPush = false) => {
    const id = sq * 64 + to;
    const e = ea[to];
    const o = mv === 0 || e === 0 ? 0 : (isPawnPush ? soa(to) : Math.max(0, soa(to) - 1));
    const dk = (mv === 0 || e === 0) ? 0
      : (!isLeaf && chk >= 4 && e < 999) ? 0
      : (o >= 1 ? Math.max(0, mv - e) : mv);
    let raw;
    if (isLeaf) raw = cap + base - dk;
    else if (pvId === id) raw = PV_ORD;
    else {
      let tac = 0;
      if (chk >= 6) tac = 1250;
      else if (chk === 5) tac = 700;
      else if (chk === 4) tac = 520;
      else if (chk === 3 && cap >= dk) tac = 680;
      else if (chk === 2 && cap >= dk) tac = 220;
      else if (chk === 1 && cap >= dk) tac = 450;
      raw = cap + base - dk
        + (cap > 0 && cap >= dk ? 300 + cap - t8 : 0)
        + (klId === id ? 250 : 0)
        + tac
        - (repId === id ? 120 : 0);
    }
    const cl = Math.max(-ORD_BIAS, Math.min(PV_ORD, raw));
    const k = (cl + ORD_BIAS) * 64 + to;
    return k < lim ? k : -1;
  };

  const candKey = (sq, to, t, lim, isPromo = false, castleBonus = 0, skipB = false, isPawnPush = false, isEp = false) => {
    if (!skipB && (b[to] >= 7 || b[to] === 3)) return -1;
    if (!isPromo && !isEp && leafQskip && pv[to] === 0) return -1;
    if (t === 3) { if (ea[to] !== 0 || xr[to] !== 0) return -1; }
    else if (isEp) { if (ev[to] !== 1 && ev[to - 8] !== 1) return -1; }
    else { if (ev[to] !== 1) return -1; }
    const afterT = isPromo ? 5 : t;
    const mv = t === 3 ? 0 : PIECE_VAL[afterT];
    const t8 = t === 3 ? 10 : (PIECE_VAL[t] >> 3);
    const pstD = PST[afterT][to] - PST[t][sq];
    const leafBase = pstD + (isPromo ? 800 : 0) + (castleBonus ? 35 : 0);
    const intBase = leafBase + (isPromo ? 700 : 0) + (castleBonus ? castleBonus - 35 : 0);
    const base = t === 3 ? (isLeaf ? leafBase : intBase) : (isLeaf ? leafBase : intBase + hg[sq]);
    const cap = isEp ? 100 : pv[to];
    return ck(sq, to, cap, base, mv, t8, chkVal(sq, to, afterT), lim, isPawnPush);
  };

  const sliderRay = (sq, dIdx, isOrtho, lim) => {
    const [, dr, dc, axis] = DIRS[dIdx];
    if (pin[sq] !== 0 && pin[sq] !== axis) return -1;
    const rv = rays[dIdx][sq];
    if (leafQskip && (rv < 8 || rv > 55)) return -1;
    const r = sq >> 3, c = sq & 7;
    const isQ = b[sq] === 11;
    const t = isQ ? 5 : (isOrtho ? 4 : 6);
    const mv = isQ ? 900 : (isOrtho ? 500 : 330);
    const t8 = isQ ? 112 : (isOrtho ? 62 : 41);
    const evalSq = (to) => ev[to] === 1
      ? ck(sq, to, pv[to], (PST[t][to] - PST[t][sq]) + (isLeaf ? 0 : hg[sq]), mv, t8, chkVal(sq, to, t), lim)
      : -1;

    let best = -1;
    let nr = r + dr, nc = c + dc;
    while (nr >= 0 && nr < 8 && nc >= 0 && nc < 8) {
      const to = nr * 8 + nc;
      if (b[to] === 0) {
        if (!leafQskip) best = Math.max(best, evalSq(to));
      } else {
        if (pv[to] > 0) best = Math.max(best, evalSq(to));
        break;
      }
      nr += dr; nc += dc;
    }
    return best;
  };

  let bestMk = -1, bestFrom = -1;
  for (let sq = 0; sq < 64; sq++) {
    const lim = (isLeaf || prevOrd >= 90000) ? 999999
      : (prevFrom > sq ? prevMk + 1 : prevMk);

    const p = b[sq];
    let mk = -1;
    if (p >= 7) {
      const r = sq >> 3, c = sq & 7;
      if (p === 7 && r < 7) {
        const promo = r === 6;
        if (b[sq + 8] === 0 && (pin[sq] === 0 || pin[sq] === 1))
          mk = Math.max(mk, candKey(sq, sq + 8, 1, lim, promo, 0, true, true));
        if (r === 1 && b[sq + 8] === 0 && b[sq + 16] === 0 && (pin[sq] === 0 || pin[sq] === 1))
          mk = Math.max(mk, candKey(sq, sq + 16, 1, lim, false, 0, true, true));
        if (c > 0 && pv[sq + 7] > 0 && (pin[sq] === 0 || pin[sq] === 4))
          mk = Math.max(mk, candKey(sq, sq + 7, 1, lim, promo, 0, true));
        if (r === 4 && c > 0 && mgEp === sq + 7 && mgEpHpin === 0 && (pin[sq] === 0 || pin[sq] === 4))
          mk = Math.max(mk, candKey(sq, sq + 7, 1, lim, false, 0, true, false, true));
        if (c < 7 && pv[sq + 9] > 0 && (pin[sq] === 0 || pin[sq] === 3))
          mk = Math.max(mk, candKey(sq, sq + 9, 1, lim, promo, 0, true));
        if (r === 4 && c < 7 && mgEp === sq + 9 && mgEpHpin === 0 && (pin[sq] === 0 || pin[sq] === 3))
          mk = Math.max(mk, candKey(sq, sq + 9, 1, lim, false, 0, true, false, true));
      } else if (p === 8 && pin[sq] === 0) {
        for (const [dr, dc] of KN_OFF) {
          const nr = r + dr, nc = c + dc;
          if (nr >= 0 && nr < 8 && nc >= 0 && nc < 8) mk = Math.max(mk, candKey(sq, nr * 8 + nc, 2, lim));
        }
      } else if (p === 9) {
        for (let d = 0; d < 8; d++) {
          const nr = r + DIRS[d][1], nc = c + DIRS[d][2];
          if (nr >= 0 && nr < 8 && nc >= 0 && nc < 8) mk = Math.max(mk, candKey(sq, nr * 8 + nc, 3, lim));
        }
        if (sq === 4) {
          if (canCk && inCheck === 0 && b[5] === 0 && b[6] === 0 && b[7] === 10 && ea[5] === 0)
            mk = Math.max(mk, candKey(4, 6, 3, lim, false, 40, true));
          if (canCq && inCheck === 0 && b[3] === 0 && b[2] === 0 && b[1] === 0 && b[0] === 10 && ea[3] === 0)
            mk = Math.max(mk, candKey(4, 2, 3, lim, false, 40, true));
        }
      } else if (p === 10) {
        for (let d = 0; d < 4; d++) mk = Math.max(mk, sliderRay(sq, d, true, lim));
      } else if (p === 12) {
        for (let d = 4; d < 8; d++) mk = Math.max(mk, sliderRay(sq, d, false, lim));
      } else if (p === 11) {
        for (let d = 0; d < 4; d++) mk = Math.max(mk, sliderRay(sq, d, true, lim));
        for (let d = 4; d < 8; d++) mk = Math.max(mk, sliderRay(sq, d, false, lim));
      }
    }
    // Higher square breaks --mk ties, matching reverse-order argmax.
    if (mk >= 0 && (mk > bestMk || (mk === bestMk && sq > bestFrom))) {
      bestMk = mk;
      bestFrom = sq;
    }
  }

  const bestTo = bestMk < 0 ? -1 : bestMk % 64;
  const bestOrd = bestMk < 0 ? -99999 : Math.floor(bestMk / 64) - ORD_BIAS;
  const bestId = bestFrom < 0 ? -1 : bestFrom * 64 + bestTo;
  const srcPc = bestFrom < 0 ? 0 : b[bestFrom];
  const capPc = bestTo < 0 ? 0 : b[bestTo];
  const isEpMove = (srcPc === 7 && bestTo === mgEp && mgEp >= 40);
  const placed = (srcPc === 7 && bestTo >= 56) ? 11 : srcPc;
  const bestDelta = bestId < 0 ? 0
    : pvalEn(capPc) + (isEpMove ? 100 : 0) + ((srcPc === 7 && bestTo >= 56) ? 800 : 0)
      + ((srcPc === 9 && bestFrom === 4 && (bestTo === 6 || bestTo === 2)) ? 35 : 0)
      + PST[placed - 6][bestTo] - PST[srcPc - 6][bestFrom];
  const bestOa = (bestId < 0 || ea[bestTo] === 0) ? 0
    : ((srcPc === 7 && capPc === 0) ? soa(bestTo) : Math.max(0, soa(bestTo) - 1));
  const bestSee = bestId < 0 ? 0 : srcPc === 9 ? bestDelta
    : bestDelta - dock(pvalOwn(placed), ea[bestTo], bestOa);
  const bestIsCap = (capPc > 0 || (srcPc === 7 && bestTo >= 56) || isEpMove) ? 1 : 0;
  const bestIsChk = (bestId < 0 || isLeaf) ? 0 : Math.min(1, chkVal(bestFrom, bestTo, placed - 6));

  const leafMate = (isLeaf && inCheck > 0 && bestId < 0) ? 1 : 0;
  let leafDelta = 0;
  if (isLeaf) {
    if (inCheck > 0) leafDelta = bestSee - (bestFrom === h1Sq ? h2Val : h1Val);
    else if (bestIsCap) leafDelta = Math.max(-h2Val, bestSee - (bestFrom === h1Sq ? h2Val : h1Val));
    else leafDelta = -h2Val;
  }

  return { bestOrd, bestId, bestFrom, bestTo, srcPc, capPc, placed, bestDelta, bestSee, bestIsCap, bestIsChk, leafMate, leafDelta };
}

/** Run 5-ply search FSM from a Black-to-move root board. */
export function searchCSSModel(rootBoard, cst = 15, { maxTicks = MAX_TICKS, w3 = W3, w5 = W5, repId = 4096, ep = -1, trace = false } = {}) {
  // Static root eval (ai-st=1), including king PST.
  let rootEv = 0;
  for (let sq = 0; sq < 64; sq++) {
    const p = rootBoard[sq];
    if (p >= 7) rootEv += (p === 9 ? 0 : PIECE_VAL[p - 6]) + PST[p - 6][sq];
    else if (p >= 1 && p <= 6) rootEv -= (p === 3 ? 0 : PIECE_VAL[p]) + PST[p][vflip(sq)];
  }

  let sd = 0, sIter = 3, sTicks = 0;
  let pvId = -1, pvSc = -99999, rbId = -1, rbSc = -99999;
  const m = [0, 0, 0, 0], mp = [0, 0, 0, 0], ic = [0, 0, 0, 0];
  const co = [99999, 99999, 99999, 99999], ci = [4096, 4096, 4096, 4096];
  const al = [-15000, -15000, -15000, -15000], be = [15000, 15000, 15000, 15000];
  const bs = [-99999, -99999, -99999, -99999], cn = [0, 0, 0, 0];
  const ck = [0, 0, 0, 0], kl = [-1, -1, -1, -1];
  const evS = [rootEv, 0, 0, 0, 0];
  const log = [];

  while (true) {
    // Overlay search stack onto root board and normalize perspective.
    const rb = rootBoard.slice();
    for (let p = 0; p < sd; p++) {
      const f = Math.floor(m[p] / 64), t = m[p] % 64;
      if (p === 1 || p === 3) {
        const rf = vflip(f), rt = vflip(t), rp = cswap(mp[p]);
        rb[rf] = 0;
        rb[rt] = rp;
        if (p === 1 && rp === 3 && rf === 60 && rt === 62) { rb[63] = 0; rb[61] = 4; }
        if (p === 1 && rp === 3 && rf === 60 && rt === 58) { rb[56] = 0; rb[59] = 4; }
      } else {
        rb[f] = 0;
        rb[t] = mp[p];
        if (p === 0 && mp[0] === 9 && f === 4 && t === 6) { rb[7] = 0; rb[5] = 10; }
        if (p === 0 && mp[0] === 9 && f === 4 && t === 2) { rb[0] = 0; rb[3] = 10; }
        if (p === 0 && mp[0] === 7 && t === ep && ep >= 40 && ep <= 47) rb[ep - 8] = 0;
      }
    }
    const flipView = (sd === 1 || sd === 3);
    const b = flipView ? Array.from({ length: 64 }, (_, sq) => cswap(rb[vflip(sq)])) : rb;

    const sys = evalSystolic(b);
    const isLeaf = sd === sIter - 1;
    const mg = runMovegen(b, sys, {
      isLeaf,
      prevOrd: sd < 4 ? co[sd] : 99999,
      prevId: sd < 4 ? ci[sd] : 4096,
      pvId: sd === 0 ? pvId : -1,
      klId: sd < 4 ? kl[sd] : -1,
      repId: (sd === 0 && pvSc >= 0) ? repId : 4096,
      canCk: (sd === 0 && (cst & 4) !== 0) || (sd === 1 && (cst & 1) !== 0),
      canCq: (sd === 0 && (cst & 8) !== 0) || (sd === 1 && (cst & 2) !== 0),
      mgEp: sd === 0 ? ep : -1,
    });

    // Leaf mop-up and positional terms (bishops, pawns, rooks, kings).
    let mop = 0, leafExtra = 0;
    if (isLeaf) {
      let ourM = 0, enM = 0, ownB = 0, enB = 0, hasQ = 0;
      const ownPFile = [0, 0, 0, 0, 0, 0, 0, 0], enPFile = [0, 0, 0, 0, 0, 0, 0, 0];
      for (let r = 1; r < 7; r++) for (let c = 0; c < 8; c++) {
        const p = b[r * 8 + c];
        if (p === 7) ownPFile[c] = 1;
        else if (p === 1) enPFile[c] = 1;
      }
      for (let sq = 0; sq < 64; sq++) {
        const p = b[sq], r = sq >> 3, c = sq & 7;
        if (p >= 7 && p !== 9) ourM += pvalOwn(p);
        else if (p >= 1 && p <= 6 && p !== 3) enM += pvalEn(p);
        if (p === 12) ownB++;
        else if (p === 6) enB++;
        if (p === 5 || p === 11) hasQ = 1;
        if (p === 7 && (r === 4 || r === 5 || r === 6) && sys.rays[1][sq] <= 7) {
          leafExtra += r === 4 ? 15 : r === 5 ? 35 : 70;
        } else if (p === 1 && (r === 1 || r === 2 || r === 3) && sys.rays[0][sq] <= 7) {
          leafExtra -= r === 3 ? 15 : r === 2 ? 35 : 70;
        } else if (p === 10 && !ownPFile[c]) {
          leafExtra += 18;
        } else if (p === 4 && !enPFile[c]) {
          leafExtra -= 18;
        }
      }
      if (ownB >= 2) leafExtra += 35;
      if (enB >= 2) leafExtra -= 35;
      if (hasQ) {
        if (sys.okSq === 6 || sys.okSq === 7) leafExtra += (b[13] === 7 ? 14 : 0) + (b[14] === 7 ? 20 : 0) + (b[15] === 7 ? 14 : 0);
        else if (sys.okSq === 1 || sys.okSq === 2) leafExtra += (b[8] === 7 ? 14 : 0) + (b[9] === 7 ? 20 : 0) + (b[10] === 7 ? 14 : 0);
        if (sys.ekSq === 62 || sys.ekSq === 63) leafExtra -= (b[53] === 1 ? 14 : 0) + (b[54] === 1 ? 20 : 0) + (b[55] === 1 ? 14 : 0);
        else if (sys.ekSq === 57 || sys.ekSq === 58) leafExtra -= (b[48] === 1 ? 14 : 0) + (b[49] === 1 ? 20 : 0) + (b[50] === 1 ? 14 : 0);
      } else if (sys.okSq >= 0 && sys.ekSq >= 0) {
        leafExtra += Math.round(((Math.abs(sys.ekR - 3.5) + Math.abs(sys.ekC - 3.5)) -
                                 (Math.abs(sys.okR - 3.5) + Math.abs(sys.okC - 3.5))) * 30);
      }
      if (sys.okSq >= 0 && sys.ekSq >= 0) {
        if (ourM >= enM + 400) {
          mop = Math.round((Math.abs(sys.ekR - 3.5) + Math.abs(sys.ekC - 3.5)) * 15) +
                (14 - Math.abs(sys.ekR - sys.okR) - Math.abs(sys.ekC - sys.okC)) * 6;
        } else if (enM >= ourM + 400) {
          mop = -Math.round((Math.abs(sys.okR - 3.5) + Math.abs(sys.okC - 3.5)) * 15) -
                (14 - Math.abs(sys.ekR - sys.okR) - Math.abs(sys.ekC - sys.okC)) * 6;
        }
      }
    }

    const sdAl = sd < 4 ? al[sd] : -15000;
    const sdBe = sd < 4 ? be[sd] : 15000;
    const sdBs = sd < 4 ? bs[sd] : -99999;
    const sdCn = sd < 4 ? cn[sd] : 0;
    const sdEv = evS[sd];

    const rfp = sd >= 2 && sd === sIter - 2 && sys.inCheck === 0 && mg.bestIsCap === 0 && mg.bestIsChk === 0 && sdCn === 0 && sdBe < 9000 && sdBe > -9000 && sdEv >= sdBe + 450;
    const lmr = sd === sIter - 2 && sys.inCheck === 0 && mg.bestIsCap === 0 && mg.bestIsChk === 0 && sdCn >= 1 && sdEv <= sdAl - mg.bestSee - 150;

    let sAct;
    if (sTicks >= maxTicks) sAct = 5;
    else if ((sd > 0 && sys.hasKcap === 1) || isLeaf || rfp || mg.bestId < 0) sAct = 1;
    else if (lmr) sAct = 2;
    else sAct = 3;

    let sPopV = 0;
    if (sd > 0 && sys.hasKcap === 1) sPopV = 20000 - sd * 100;
    else if (isLeaf) sPopV = mg.leafMate ? (-10000 + sd * 100) : (sdEv + mg.leafDelta + mop + leafExtra);
    else if (rfp) sPopV = sdEv;
    else if (mg.bestId < 0) sPopV = sdCn === 0 ? (sys.inCheck > 0 ? -10000 + sd * 100 : 0) : sdBs;
    else if (sAct === 2) sPopV = sdEv + mg.bestSee;

    const sPopFrom = sAct === 1 ? sd : sAct === 2 ? sd + 1 : -1;

    // 4-level cascade-pop ripple across plies 3..0.
    const pHit = [0,0,0,0], pV = [0,0,0,0], pIll = [0,0,0,0];
    const pCn = [0,0,0,0], pBs = [0,0,0,0], pAl = [0,0,0,0], pCut = [0,0,0,0], pDone = [0,0,0,0], pRet = [0,0,0,0];
    for (let p = 3; p >= 0; p--) {
      pHit[p] = (sPopFrom === p + 1 || (p < 3 && pHit[p + 1] === 1 && pDone[p + 1] === 1)) ? 1 : 0;
      pV[p] = sPopFrom === p + 1 ? (sAct === 2 ? sPopV : -sPopV) : (p < 3 ? -pRet[p + 1] : 0);
      if (p === 0 && m[0] === repId && pV[0] > 50 && pV[0] < 9000) pV[0] -= 90;
      pIll[p] = (pHit[p] === 1 && pV[p] <= -15000) ? 1 : 0;
      pCn[p] = (pHit[p] === 1 && pIll[p] === 0) ? cn[p] + 1 : cn[p];
      pBs[p] = (pHit[p] === 1 && pIll[p] === 0) ? Math.max(bs[p], pV[p]) : bs[p];
      pAl[p] = (pHit[p] === 1 && pIll[p] === 0) ? Math.max(al[p], pV[p]) : al[p];
      pCut[p] = (pHit[p] === 1 && pIll[p] === 0 && pAl[p] >= be[p]) ? 1 : 0;
      const cap = (pBs[p] <= -9000 || (p === 0 && sIter === 3 && pBs[0] <= rootEv - 350)) ? (p === 0 ? 12 : 15)
        : (ck[p] === 1 ? CK_CAPS[p] : (sIter === 3 ? (p < w3.length ? w3[p] : 2) : w5[p]));
      pDone[p] = (pHit[p] === 1 && pIll[p] === 0 && (pCut[p] === 1 || pCn[p] >= cap)) ? 1 : 0;
      pRet[p] = (p > 0 && pDone[p] === 1 && pCut[p] === 0 && pBs[p] <= -9000) ? -1200 : pBs[p];
    }

    const finishIter = (sAct === 1 && sd === 0) || (pHit[0] === 1 && pDone[0] === 1);
    const commitId = (pHit[0] === 1 && pIll[0] === 0 && pV[0] > bs[0]) ? m[0] : rbId;
    const commitSc = (pHit[0] === 1 && pIll[0] === 0 && pV[0] > bs[0]) ? pV[0] : rbSc;
    const promote5 = finishIter && sIter === 3 && commitSc < 9000 && sTicks < maxTicks - 15;
    const doneAll = sAct === 5 || (finishIter && !promote5);

    if (trace) {
      log.push({ tk: sTicks, sd, it: sIter, act: sAct, bestId: mg.bestId, bestOrd: mg.bestOrd, pvId, pvSc, rbId, rbSc });
    }

    // Update latched state matching src/stages/latch.py.
    const oldAl = al.slice(), oldBe = be.slice(), oldEv = evS.slice();
    const d5Accept = cn[0] >= 2 || pvId < 0 || rbId === pvId;
    if (finishIter && commitId >= 0) { pvId = commitId; pvSc = commitSc; }
    else if (sAct === 5 && rbId >= 0 && d5Accept) { pvId = rbId; pvSc = rbSc; }

    rbId = promote5 ? -1 : commitId;
    rbSc = promote5 ? -99999 : commitSc;

    for (let p = 0; p < 4; p++) {
      const resetRoot = (p === 0 && promote5);
      const enterP = (p > 0 && sAct === 3 && sd === p - 1);
      const pickP = ((sAct === 3 || sAct === 2) && sd === p);
      const hitP = (pHit[p] === 1);
      if (pickP) { m[p] = mg.bestId; mp[p] = mg.placed; ic[p] = mg.bestIsCap; }
      if (resetRoot || enterP) { co[p] = 99999; ci[p] = 4096; }
      else if (pickP) { co[p] = mg.bestOrd; ci[p] = mg.bestId; }
      if (p === 0) {
        if (resetRoot) { al[0] = -15000; be[0] = 15000; }
        else if (hitP) al[0] = pAl[0];
      } else {
        if (enterP) { al[p] = -oldBe[p - 1]; be[p] = -oldAl[p - 1]; }
        else if (hitP) al[p] = pAl[p];
      }
      if (resetRoot || enterP) { bs[p] = -99999; cn[p] = 0; ck[p] = 0; ic[p] = 0; }
      else {
        if (hitP) { bs[p] = pBs[p]; cn[p] = pCn[p]; }
        if (sd === p) ck[p] = sys.inCheck > 0 ? 1 : 0;
      }
      if (hitP && pCut[p] === 1 && (ic[p] === 0 || pV[p] >= 9000)) kl[p] = m[p];
    }
    if (promote5) evS[0] = rootEv;
    for (let p = 1; p < 5; p++) {
      if (sAct === 3 && sd === p - 1) evS[p] = -oldEv[p - 1] - mg.bestDelta;
    }

    sTicks++;
    if (promote5) { sIter = 5; sd = 0; }
    else if (sAct === 3) sd = sd + 1;
    else if (pHit[0] && !pDone[0]) sd = 0;
    else if (pHit[1] && !pDone[1]) sd = 1;
    else if (pHit[2] && !pDone[2]) sd = 2;
    else if (pHit[3] && !pDone[3]) sd = 3;
    else sd = 0;

    if (doneAll) {
      const finalId = pvId >= 0 ? pvId : rbId;
      const reportedDepth = (sIter === 5 && sAct === 5 && cn[0] < 2) ? 3 : sIter;
      return {
        moveId: finalId,
        from: finalId >= 0 ? Math.floor(finalId / 64) : -1,
        to: finalId >= 0 ? finalId % 64 : -1,
        move: finalId >= 0 ? sqName(Math.floor(finalId / 64)) + sqName(finalId % 64) : 'none',
        score: pvId >= 0 ? pvSc : rbSc,
        depth: reportedDepth,
        ticks: sTicks,
        completedD5: sIter === 5 && sAct !== 5,
        trace: log,
      };
    }
  }
}

// Self-test when run directly
if (import.meta.url === `file://${process.argv[1]}`) {
  // Position after 1.e4
  const pos = fenToBoard('rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1');
  console.log('1.e4 model result:', searchCSSModel(pos.board, pos.cst));
}
