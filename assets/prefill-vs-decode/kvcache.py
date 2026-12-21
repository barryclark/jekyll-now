"""One decode step of single-head attention, without and with a K/V cache.
Rows are tokens (n - 1 previous tokens + 1 new one), aligned across panels.

    python3 kvcache.py ../../images/prefill-vs-decode/

Without a cache the whole sequence goes through again, and every row except the
last is identical to what the previous step computed (attention is causal, so
row i only depends on tokens j <= i). With a cache only the new token's row is
computed; the previous tokens' keys and values are read from the cache.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "gpu-latency-hiding"))
from svgfonts import fix_fonts  # noqa: E402

import matplotlib  # noqa: E402

matplotlib.use("Agg")
matplotlib.rcParams["svg.fonttype"] = "none"
matplotlib.rcParams["hatch.linewidth"] = 0.8
matplotlib.rcParams["mathtext.fontset"] = "dejavusans"  # so math text matches the sans labels
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, Rectangle  # noqa: E402

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
OUT.mkdir(parents=True, exist_ok=True)

SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK2 = "#52514e"
EDGE = "#b8b7b2"
NEW = "#2a78d6"      # computed this step, and needed
CACHED = "#b8b7b2"   # read from the K/V cache
REDO = "#2a78d6"     # hatch color: recomputed, identical to the last step

NT = 7               # tokens: NT - 1 previous + 1 new
DM, DK = 4, 3        # widths of X and of Q/K/V (schematic)
G, g = 2.6, 0.6      # gap between stages, gap between Q/K/V

# x positions of each block
X0 = 0
Q0 = X0 + DM + G
K0 = Q0 + DK + g
V0 = K0 + DK + g
S0 = V0 + DK + G
O0 = S0 + NT + G
W = O0 + DK


def cell(ax, x, y, w, h, kind):
    if kind == "new":
        ax.add_patch(Rectangle((x, y), w, h, facecolor=NEW, edgecolor=SURFACE, linewidth=1.2, zorder=2))
    elif kind == "cached":
        ax.add_patch(Rectangle((x, y), w, h, facecolor=CACHED, edgecolor=SURFACE, linewidth=1.2, zorder=2))
    elif kind == "redo":
        ax.add_patch(Rectangle((x, y), w, h, facecolor=SURFACE, edgecolor=REDO, linewidth=0,
                               hatch="////", zorder=2))
        ax.add_patch(Rectangle((x, y), w, h, facecolor="none", edgecolor=SURFACE, linewidth=1.2, zorder=3))


def outline(ax, x, y, w, h):
    ax.add_patch(Rectangle((x, y), w, h, facecolor="none", edgecolor=EDGE, linewidth=0.8, zorder=4))


def arrow(ax, x0, x1, y):
    ax.add_patch(FancyArrowPatch((x0, y), (x1, y), arrowstyle="-|>", mutation_scale=10,
                                 color=INK2, linewidth=1, zorder=5))


def text(ax, x, y, s, ha="center", va="center", color=INK, size=9, weight="normal"):
    ax.text(x, y, s, ha=ha, va=va, color=color, fontsize=size, fontweight=weight)


def panel(ax, y0, cached, title):
    """y0 = top of the panel's token rows; row r occupies [y0 + r, y0 + r + 1]."""
    last = NT - 1
    old = "cached" if cached else "redo"

    def row_kind(r, is_kv):
        if r == last:
            return "new"
        if cached:
            return "cached" if is_kv else None   # not computed at all
        return "redo"

    for r in range(NT):
        y = y0 + r
        k = row_kind(r, False)
        if k:
            cell(ax, X0, y, DM, 1, k)
            cell(ax, Q0, y, DK, 1, k)
            cell(ax, O0, y, DK, 1, k)
        kv = row_kind(r, True)
        cell(ax, K0, y, DK, 1, kv)
        cell(ax, V0, y, DK, 1, kv)
        # scores: row r has entries for columns j <= r (causal mask)
        for j in range(r + 1):
            if k:
                cell(ax, S0 + j, y, 1, 1, k)

    for x, w in [(X0, DM), (Q0, DK), (K0, DK), (V0, DK), (S0, NT), (O0, DK)]:
        outline(ax, x, y0, w, NT)
    # masked upper triangle of the score matrix
    if not cached:
        text(ax, S0 + NT - 1.6, y0 + 1.6, "masked\n(j > i)", color=INK2, size=8)

    ym = y0 + NT / 2
    arrow(ax, X0 + DM + 0.2, Q0 - 0.2, ym)
    arrow(ax, V0 + DK + 0.2, S0 - 0.2, ym)
    arrow(ax, S0 + NT + 0.2, O0 - 0.2, ym)

    hy = y0 - 0.6
    text(ax, X0 + DM / 2, hy, "X", va="bottom")
    text(ax, Q0 + DK / 2, hy, "Q", va="bottom")
    text(ax, K0 + DK / 2, hy, "K", va="bottom")
    text(ax, V0 + DK / 2, hy, "V", va="bottom")
    text(ax, S0 + NT / 2, hy, r"scores  softmax(QKᵀ/$\sqrt{d_N}$ + M)", va="bottom")
    text(ax, O0 + DK / 2, hy, "output", va="bottom")

    text(ax, X0 - 0.4, y0 + last / 2, "previous\ntokens", ha="right", color=INK2, size=8.5)
    text(ax, X0 - 0.4, y0 + last + 0.5, "new token", ha="right", color=INK2, size=8.5)
    text(ax, X0 - 5.2, y0 - 2.2, title, ha="left", va="bottom", size=10.5, weight="bold")


fig, ax = plt.subplots(figsize=(12, 7.4), facecolor=SURFACE)
ax.set_facecolor(SURFACE)

TOP1, TOP2 = 0, NT + 5
panel(ax, TOP1, False,
      "Without a K/V cache: the whole sequence goes through again; all but the last row repeat the previous step")
panel(ax, TOP2, True,
      "With a K/V cache: only the new token goes through; previous tokens' keys and values come from the cache")

# legend
ly = TOP2 + NT + 1.4
items = [("new", "computed this step, and needed"),
         ("redo", "recomputed this step, identical to the last step"),
         ("cached", "read from the K/V cache"),
         (None, "blank: not computed this step")]
for i, (kind, s_) in enumerate(items):
    y = ly + i * 1.2
    if kind:
        cell(ax, X0, y, 0.8, 0.8, kind)
    outline(ax, X0, y, 0.8, 0.8)
    text(ax, X0 + 1.2, y + 0.4, s_, ha="left", color=INK2)
ly += 1.2 * (len(items) - 1)

ax.set_xlim(-5.4, W + 0.5)
ax.set_ylim(ly + 1.4, TOP1 - 2.8)
ax.set_aspect("equal")
ax.axis("off")
fig.tight_layout()
fig.savefig(OUT / "kvcache.svg", dpi=160, bbox_inches="tight", facecolor=SURFACE)
fix_fonts(OUT / "kvcache.svg")
print("wrote", OUT / "kvcache.svg")
