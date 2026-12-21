"""Tiling diagram for gemm_tiled: Y[T, F] = X[T, D] * W[D, F] with a 32x32
threadgroup tile (BT = BF = 32), BD = 16, and 4 simdgroups each owning a 16x16
quadrant of the tile.

    python3 tiling.py ../../images/prefill-vs-decode/

Schematic, drawn to scale in elements but with small D, F, T so it fits.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "gpu-latency-hiding"))
from svgfonts import fix_fonts  # noqa: E402

import matplotlib  # noqa: E402

matplotlib.use("Agg")
matplotlib.rcParams["svg.fonttype"] = "none"
matplotlib.rcParams["hatch.linewidth"] = 0.8
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, Rectangle  # noqa: E402

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
OUT.mkdir(parents=True, exist_ok=True)

SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK2 = "#52514e"
EDGE = "#b8b7b2"
STRIP = "#f0efec"   # the row/column strip this threadgroup walks over
SLAB = "#b8b7b2"    # the current d0 slab, resident in threadgroup memory
SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100"]  # validated, fixed order

BT = BF = 32
BD = 16
D, F = 96, 128
GAP = 14
REAL_H = 5  # decode's single real row, drawn thicker than 1 element


def rect(ax, x, y, w, h, fc, ec=EDGE, lw=0.8, hatch=None, z=1):
    ax.add_patch(Rectangle((x, y), w, h, facecolor=fc, edgecolor=ec, linewidth=lw,
                           hatch=hatch, zorder=z))


def label(ax, x, y, s, ha="center", va="center", color=INK, size=9, **kw):
    ax.text(x, y, s, ha=ha, va=va, color=color, fontsize=size, **kw)


def arrow(ax, p, q):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=10,
                                 color=INK2, linewidth=1, zorder=5))


def panel(ax, ox, T, real_rows, title, tile_row, tile_col, d_step):
    """Draw X (left), W (top), Y (bottom right) with one threadgroup's tile."""
    xx, xy = ox, D + GAP                 # X origin
    wx, wy = ox + D + GAP, 0             # W origin
    yx, yy = wx, xy                      # Y origin
    t0, f0, d0 = tile_row * BT, tile_col * BF, d_step * BD

    # whole matrices
    rect(ax, xx, xy, D, T, SURFACE)
    rect(ax, wx, wy, F, D, SURFACE)
    rect(ax, yx, yy, F, T, SURFACE)

    # strips this threadgroup walks over, and the current d0 slab
    rect(ax, xx, xy + t0, D, BT, STRIP, z=2)
    rect(ax, wx + f0, wy, BF, D, STRIP, z=2)
    rect(ax, xx + d0, xy + t0, BD, BT, SLAB, ec=INK2, lw=1, z=3)
    rect(ax, wx + f0, wy + d0, BF, BD, SLAB, ec=INK2, lw=1, z=3)

    if real_rows >= BT:
        # Y tile: 2x2 simdgroup quadrants
        for sg in range(4):
            st, sf = (sg // 2) * 16, (sg % 2) * 16
            rect(ax, yx + f0 + sf, yy + t0 + st, 16, 16, SERIES[sg], ec=SURFACE, lw=1.5, z=3)
            label(ax, yx + f0 + sf + 8, yy + t0 + st + 8, f"SG{sg}", color=INK, size=8, zorder=6)
        # each slab is two 16x16 chunks, each read by the 2 simdgroups that share it:
        # X's top/bottom half feeds the top/bottom row of quadrants, W's left/right
        # half the left/right column of quadrants
        ax.plot([xx + d0, xx + d0 + BD], [xy + t0 + 16] * 2, color=INK2, linewidth=1, linestyle=(0, (2, 2)), zorder=4)
        ax.plot([wx + f0 + 16] * 2, [wy + d0, wy + d0 + BD], color=INK2, linewidth=1, linestyle=(0, (2, 2)), zorder=4)
        for half, sgs in [(0, "SG0\nSG1"), (1, "SG2\nSG3")]:
            label(ax, xx + d0 + 8, xy + t0 + 16 * half + 8, sgs, color=INK, size=7, zorder=6,
                  linespacing=1.1)
        for half, sgs in [(0, "SG0\nSG2"), (1, "SG1\nSG3")]:
            label(ax, wx + f0 + 16 * half + 8, wy + d0 + 8, sgs, color=INK, size=7, zorder=6,
                  linespacing=1.1)
    else:
        # decode: the real row (drawn REAL_H tall so it's visible) and padding below it
        rh = REAL_H
        for sg in range(2):  # only SG0/SG1's quadrants contain the real row
            rect(ax, yx + f0 + 16 * sg, yy + t0, 16, rh, SERIES[sg], ec=SURFACE, lw=1.5, z=3)
        rect(ax, yx + f0, yy + t0 + rh, BF, BT - rh, "none", ec=INK2, lw=0, hatch="////", z=4)
        rect(ax, yx + f0, yy + t0, BF, BT, "none", ec=INK2, lw=1, z=5)
        rect(ax, xx, xy + t0 + rh, D, BT - rh, SURFACE, ec=SURFACE, lw=0, z=3.5)
        rect(ax, xx + d0, xy + t0 + rh, BD, BT - rh, SLAB, ec=INK2, lw=0, z=3.6)
        rect(ax, xx, xy + t0 + rh, D, BT - rh, "none", ec=INK2, lw=0, hatch="////", z=4)
        rect(ax, xx + d0, xy + t0, BD, BT, "none", ec=INK2, lw=1, z=5)
        rect(ax, xx, xy, D, T, "none", ec=EDGE, z=6)
        rect(ax, yx, yy, F, T, "none", ec=EDGE, z=6)
        label(ax, xx - 3, xy + t0 + rh / 2, "1 token", ha="right", color=INK2, size=8)

    # matrix names
    label(ax, xx + D / 2, xy + T + 7, "X  (T × D)", va="top", color=INK2)
    label(ax, wx + F + 6, wy + D / 2, "W  (D × F)", ha="left", color=INK2)
    label(ax, yx + F + 6, yy + T / 2 if T > BT else yy + BT / 2, "Y  (T × F)", ha="left", color=INK2)

    # d0 sweeps along D in both slabs
    arrow(ax, (xx + d0 + BD + 2, xy + t0 - 4), (xx + d0 + BD + 18, xy + t0 - 4))
    label(ax, xx + d0 + BD + 20, xy + t0 - 4, "d₀", ha="left", color=INK2)
    arrow(ax, (wx + f0 - 4, wy + d0 + BD + 2), (wx + f0 - 4, wy + d0 + BD + 18))
    label(ax, wx + f0 - 4, wy + d0 + BD + 21, "d₀", va="top", color=INK2)

    label(ax, ox, -12, title, ha="left", va="bottom", size=10.5, fontweight="bold")
    return xx, xy, t0, d0, wx, wy, f0, yx, yy


fig, ax = plt.subplots(figsize=(8, 6.6), facecolor=SURFACE)
ax.set_facecolor(SURFACE)

# prefill: T = 128 rows shown (not to scale against a real 2048-token prompt)
T_PRE = 128
xx, xy, t0, d0, wx, wy, f0, yx, yy = panel(
    ax, 0, T_PRE, T_PRE, "Tiled GEMM: one threadgroup computes a 32 × 32 tile of Y", 1, 2, 2)
label(ax, xx + D / 2, xy + t0 + BT + 6,
      "Xs: loaded once;\neach 16 × 16 chunk is\nread by 2 simdgroups", va="top", color=INK)
label(ax, wx + F + 6, wy + D / 2 + 16,
      "Ws: loaded once;\neach 16 × 16 chunk is\nread by 2 simdgroups", ha="left", va="top", color=INK)

# legend, bottom right (below the Y label)
lx, ly = D + GAP + F + 6, D + GAP + T_PRE - 22
items = [(STRIP, "strip this threadgroup walks over"),
         (SLAB, "current d₀ slab (in threadgroup memory)")]
for i, (fc, s_) in enumerate(items):
    rect(ax, lx, ly + i * 12, 8, 8, fc, ec=INK2, lw=0.8, z=6)
    label(ax, lx + 12, ly + i * 12 + 4, s_, ha="left", color=INK2)

ax.set_xlim(-4, D + GAP + F + 160)
ax.set_ylim(D + GAP + T_PRE + 12, -16)
ax.set_aspect("equal")
ax.axis("off")
fig.tight_layout()
fig.savefig(OUT / "tiling.svg", dpi=160, bbox_inches="tight", facecolor=SURFACE)
fix_fonts(OUT / "tiling.svg")
print("wrote", OUT / "tiling.svg")
