"""Packed 30-register Ping-Pong state layout (<32 animated keyframe properties)."""
from .config import INIT_BOARD


def _pack_board_init(group: int) -> int:
    sqs = [group * 5 + k for k in range(5) if group * 5 + k < 64]
    val = 0
    for sq in reversed(sqs):
        val = val * 13 + INIT_BOARD[sq]
    return val


# Initial packed register values; power-of-2 strides stay under 2^53.

_INIT_SC   = 4096 * 8388608
_INIT_SPV  = 8192
_INIT_SEV  = 50000 + 50000 * 131072 + 50000 * 17179869184
_INIT_SB   = 85000 + 115000 * 131072 + 1 * 17179869184
_INIT_SK   = 4096 + 101500 * 1073741824

# (name, init_value, syntax)
LATCH_REGS: list[tuple[str, int, str]] = []
for _g in range(13):
    LATCH_REGS.append((f"bp{_g}", _pack_board_init(_g), "<integer>"))

LATCH_REGS += [
    ("g0",   120,       "<integer>"),
    ("g1",   0,         "*"),
    ("sc",   _INIT_SC,  "*"),
    ("spv0", _INIT_SPV, "*"),
    ("spv1", _INIT_SPV, "*"),
    ("sev0", _INIT_SEV, "*"),
    ("sev1", _INIT_SEV, "*"),
    ("pf01", 0,         "*"),
    ("pf23", 0,         "*"),
]
for _p in range(4):
    LATCH_REGS.append((f"sb{_p}", _INIT_SB, "*"))
    LATCH_REGS.append((f"sk{_p}", _INIT_SK, "*"))

# Unpacked lanes registered as <integer> in latch.py.
UNPACKED_VARS: list[tuple[str, int]] = [(f"s{sq}", INIT_BOARD[sq]) for sq in range(64)] + [
    ("turn", 0), ("sel", -1), ("last-sq", -1), ("last-gen", 0),
    ("mc", 0), ("ep", -1), ("cst", 15), ("go", 0), ("lf", -1), ("lt", -1), ("chk-sq", -1),
    ("ai-st", 0), ("sd", 0), ("s-iter", 3), ("s-ticks", 0),
    ("last-ticks", 0), ("last-iter", 3), ("rep-id", 4096),
    ("pv-id", -1), ("pv-sc", -99999), ("rb-id", -1), ("rb-sc", -99999), ("r-ev", 0),
] + [
    (f"{k}{p}", d)
    for p in range(4)
    for k, d in (
        ("m", 0), ("mp", 0), ("ck", 0), ("ic", 0), ("ci", 4096), ("cn", 0),
        ("co", 99999), ("al", -15000), ("be", 15000), ("bs", -99999), ("kl", -1),
    )
] + [(f"ev{p}", 0) for p in range(5)]


def reg_prop(name: str, init: int | str = 0, inherits: bool = False, syntax: str = "<integer>") -> str:
    inh = "true" if inherits else "false"
    if syntax == "*":
        return f'@property {name} {{ syntax: "*"; inherits: {inh}; }}'
    return f'@property {name} {{ syntax: "{syntax}"; inherits: {inh}; initial-value: {init}; }}'
