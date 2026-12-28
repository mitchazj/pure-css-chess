"""Engine configuration: piece codes, PSTs, clock periods, search widths."""

# Contiguous piece codes for style() ranges; rays pack piece*8+dist.

EMPTY = 0
WP, WN, WK, WR, WQ, WB = 1, 2, 3, 4, 5, 6
BP, BN, BK, BR, BQ, BB = 7, 8, 9, 10, 11, 12

PIECE_VAL = {
    0: 0,
    1: 100, 2: 320, 3: 20000, 4: 500, 5: 900, 6: 330,
    7: 100, 8: 320, 9: 20000, 10: 500, 11: 900, 12: 330,
}

# Starting board: sq 0=a8 to sq 63=h1.
INIT_BOARD = [
    BR, BN, BB, BQ, BK, BB, BN, BR,
    BP, BP, BP, BP, BP, BP, BP, BP,
    0,  0,  0,  0,  0,  0,  0,  0,
    0,  0,  0,  0,  0,  0,  0,  0,
    0,  0,  0,  0,  0,  0,  0,  0,
    0,  0,  0,  0,  0,  0,  0,  0,
    WP, WP, WP, WP, WP, WP, WP, WP,
    WR, WN, WB, WQ, WK, WB, WN, WR,
]

# Indices 0..3 are orthogonal; 4..7 are diagonal.
DIRS = [
    ("n",  -1,  0),
    ("s",   1,  0),
    ("w",   0, -1),
    ("e",   0,  1),
    ("nw", -1, -1),
    ("ne", -1,  1),
    ("sw",  1, -1),
    ("se",  1,  1),
]
OPP_DIR = {"n": "s", "s": "n", "w": "e", "e": "w", "nw": "se", "se": "nw", "ne": "sw", "sw": "ne"}
KNIGHT_OFFSETS = [(-2, -1), (-2, 1), (-1, -2), (-1, 2), (1, -2), (1, 2), (2, -1), (2, 1)]

# Piece-square tables from White perspective: row 0 is rank 8.
_PST_WHITE = {
    1: [  # Pawn: balanced c4/c3 avoids penalizing c5 and c6.
         0,  0,  0,  0,  0,  0,  0,  0,
        50, 50, 50, 50, 50, 50, 50, 50,
        10, 10, 20, 30, 30, 20, 10, 10,
         5,  5, 10, 25, 25, 10,  5,  5,
         0,  0, 10, 22, 22,  5,  0,  0,
         5, -5,  0,  5,  5, -5, -5,  5,
         5, 10,  0,-20,-20, 10, 10,  5,
         0,  0,  0,  0,  0,  0,  0,  0,
    ],
    2: [  # Knight: -25 home penalty avoids crowding root beam slots.
        -50,-40,-30,-30,-30,-30,-40,-50,
        -40,-20,  0,  0,  0,  0,-20,-40,
        -30,  0, 10, 15, 15, 10,  0,-30,
        -30,  5, 15, 20, 20, 15,  5,-30,
        -30,  0, 15, 20, 20, 15,  0,-30,
        -30,  5, 12, 15, 15, 12,  5,-30,
        -40,-20,  0,  5,  5,  0,-20,-40,
        -50,-25,-30,-30,-30,-30,-25,-50,
    ],
    3: [  # King
        -30,-40,-40,-50,-50,-40,-40,-30,
        -30,-40,-40,-50,-50,-40,-40,-30,
        -30,-40,-40,-50,-50,-40,-40,-30,
        -30,-40,-40,-50,-50,-40,-40,-30,
        -20,-30,-30,-40,-40,-30,-30,-20,
        -10,-20,-20,-20,-20,-20,-20,-10,
         20, 20,-15,-15,-15,-15, 20, 20,
         20, 30, 10,  0,  0, 10, 30, 20,
    ],
    4: [  # Rook
         0,  0,  0,  0,  0,  0,  0,  0,
         5, 10, 10, 10, 10, 10, 10,  5,
        -5,  0,  0,  0,  0,  0,  0, -5,
        -5,  0,  0,  0,  0,  0,  0, -5,
        -5,  0,  0,  0,  0,  0,  0, -5,
        -5,  0,  0,  0,  0,  0,  0, -5,
        -5,  0,  0,  0,  0,  0,  0, -5,
         0,  0,  0,  5,  5,  0,  0,  0,
    ],
    5: [  # Queen: discourages early opening outings like Qf6.
        -20,-10,-10, -5, -5,-10,-10,-20,
        -10,  0,  0,  0,  0,  0,  0,-10,
        -10,  0,  5,  5,  5,  5,  0,-10,
         -5,  0,  5,  5,  5,  5,  0, -5,
         -5,  0,  0,  5,  5,  0,  0, -5,
        -10, -5, -5,  0,  0, -5, -5,-10,
        -10,  0,  5,  5,  5,  0,  0,-10,
        -20,-10,-10,  5,  0,-10,-10,-20,
    ],
    6: [  # Bishop
        -20,-10,-10,-10,-10,-10,-10,-20,
        -10,  0,  0,  0,  0,  0,  0,-10,
        -10,  0,  5, 10, 10,  5,  0,-10,
        -10,  5,  5, 10, 10,  5,  5,-10,
        -10,  0, 12, 10, 10, 12,  0,-10,
        -10, 10, 10, 12, 12, 10, 10,-10,
        -10,  5,  0,  5, 10,  0,  5,-10,
        -20,-10,-12,-10,-10,-12,-10,-20,
    ],
}

# Mover-perspective PST: row 0 home, row 7 promotion (+8).
PST = {
    t: [_PST_WHITE[t][(7 - (sq >> 3)) * 8 + (sq & 7)] for sq in range(64)]
    for t in range(1, 7)
}

def vflip(sq: int) -> int:
    return (7 - (sq >> 3)) * 8 + (sq & 7)

# Two steps per cycle; WAKE_MS ends mid-pause at +0.35 cycles.
CLOCK_MS = 200
TURBO_MS = 185
ECO_MS   = 360   # Slower clock preset for throttled CPUs.
WAKE_CYCLES = 90.35  # Fractional .35 offset lands auto-sleep in pause gap.
WAKE_MS  = int(WAKE_CYCLES * CLOCK_MS)

W3 = (3, 2)          # Depth-3 iterative-deepening beam widths per ply.
W5 = (5, 3, 2, 2)    # Depth-5 beam widths per ply.
CK_CAPS = (8, 4, 4, 3)  # Check-evasion move caps per ply; root expands to 12.
MAX_TICKS = 92

# Packed key (order+ORD_BIAS)*64 + to; stays under 1,000,000.
ORD_BIAS = 1500
PV_ORD = 12000       # Max key (12000+1500)*64+63 = 864063, stays under 1,000,000.
