"""Diagram for the two-level reduction in tg_sum: (a) the butterfly within one
simdgroup (32 lanes, 5 steps);
(b) the partial sums of 4 simdgroups combined through threadgroup memory.

    python3 reduction.py ../../images/gpu-latency-hiding/
"""

import sys
from pathlib import Path

from svgfonts import fix_fonts

import matplotlib

matplotlib.use("Agg")
matplotlib.rcParams["svg.fonttype"] = "none"
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle  # noqa: E402

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
OUT.mkdir(parents=True, exist_ok=True)

SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK2 = "#52514e"
LINE = "#b8b7b2"
SOFT = "#f0efec"
SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100"]  # validated, fixed order

fig, (a1, a2) = plt.subplots(2, 1, figsize=(12, 10.8), gridspec_kw={"height_ratios": [1.25, 1.05]},
                             facecolor=SURFACE)

# --- (a) butterfly within one simdgroup ---------------------------------------
LANES = 32
masks = [16, 8, 4, 2, 1]
vals = [list(range(1, LANES + 1))]
for m in masks:
    prev = vals[-1]
    vals.append([prev[i] + prev[i ^ m] for i in range(LANES)])

W, H = 0.84, 0.5
row_y = lambda r: (len(masks) - r) * 1.3  # row 0 at the top
for r, row in enumerate(vals):
    y = row_y(r)
    for i, v in enumerate(row):
        last = r == len(masks)
        a1.add_patch(Rectangle((i - W / 2, y - H / 2), W, H, facecolor=SERIES[0] if last else SOFT,
                               edgecolor=SURFACE, linewidth=2))
        a1.text(i, y, str(v), ha="center", va="center", fontsize=6.5,
                color="white" if last else INK)
    a1.text(-0.8, y, "start" if r == 0 else f"x += simd_shuffle_xor(x, {masks[r - 1]})",
            ha="right", va="center", fontsize=8.5, color=INK2, family="monospace")
    if r < len(masks):  # wires to the next row: own value + partner (lane ^ mask)
        m, y2 = masks[r], row_y(r + 1)
        for i in range(LANES):
            for src in (i, i ^ m):
                a1.plot([src, i], [y - H / 2, y2 + H / 2], color=LINE, linewidth=0.6, zorder=0)
for i in range(LANES):
    a1.text(i, row_y(0) + 0.4, str(i), ha="center", va="bottom", fontsize=6.5, color=INK2)
a1.text(-0.8, row_y(0) + 0.5, "lane", ha="right", va="center", fontsize=8.5, color=INK2)
a1.set_xlim(-12.5, LANES - 0.4)
a1.set_ylim(-0.5, row_y(0) + 1.1)
a1.axis("off")
a1.set_title("(a) Butterfly within a simdgroup: lane i starts with i + 1; after log2(32) = 5 steps every lane holds the sum",
             loc="left", fontsize=10, color=INK)


# --- (b) across simdgroups via threadgroup memory -----------------------------
def box(ax, x, y, w, h, text, fc, tc=INK, fs=9.5):
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                facecolor=fc, edgecolor=SURFACE, linewidth=2))
    ax.text(x, y, text, ha="center", va="center", fontsize=fs, color=tc)


def arrow(ax, p, q, color=INK2):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=10, color=color, linewidth=1))


NSG = 4
sg_x = [1.6 + 2.6 * k for k in range(NSG)]
slot_x = [4.1 + 0.9 * k for k in range(NSG)]
for k in range(NSG):
    tc = "white" if k in (0, 1) else INK
    box(a2, sg_x[k], 6.0, 2.45, 0.75, f"SG{k}: butterfly → s{k}", SERIES[k], tc, fs=9)
    arrow(a2, (sg_x[k], 5.6), (slot_x[k], 4.45))
a2.text(sg_x[-1] + 1.3, 5.25, "lane 0 writes\nsg_sums[sg] = s", ha="left", va="center", fontsize=8.5, color=INK2)

# threadgroup memory array
a2.add_patch(Rectangle((slot_x[0] - 0.55, 3.55), 0.9 * 8 + 0.2, 0.85, facecolor="none", edgecolor=INK2,
                       linewidth=1, linestyle=(0, (2, 2))))
for k in range(NSG):
    a2.add_patch(Rectangle((slot_x[k] - 0.4, 3.65), 0.8, 0.65, facecolor=SERIES[k], edgecolor=SURFACE))
    a2.text(slot_x[k], 3.975, f"s{k}", ha="center", va="center", fontsize=9.5,
            color="white" if k in (0, 1) else INK)
a2.text(slot_x[-1] + 1.8, 3.975, "unused …", ha="center", va="center", fontsize=8.5, color=INK2)
a2.text(slot_x[0] - 0.7, 3.975, "threadgroup float sg_sums[32]\n(threadgroup memory)", ha="right", va="center",
        fontsize=9, color=INK, family="monospace")

# barrier
a2.plot([0.3, 11.2], [3.05, 3.05], color=INK, linewidth=1.5, linestyle=(0, (6, 3)))
a2.text(11.25, 3.05, "threadgroup_barrier", ha="left", va="center", fontsize=9, color=INK, family="monospace")

# simdgroup 0 reads the partials
lane_x = [4.1 + 0.9 * k for k in range(NSG)]
for k in range(NSG):
    arrow(a2, (slot_x[k], 3.6), (lane_x[k], 2.25))
    box(a2, lane_x[k], 1.95, 0.8, 0.55, f"s{k}", SERIES[k], "white" if k in (0, 1) else INK)
    a2.text(lane_x[k], 1.45, f"lane {k}", ha="center", va="center", fontsize=8, color=INK2)
box(a2, lane_x[-1] + 1.55, 1.95, 1.9, 0.55, "0  (lanes 4–31)", SOFT, INK2, fs=8.5)
a2.text(lane_x[0] - 0.7, 1.95, "SG0, lane i reads sg_sums[i]", ha="right", va="center", fontsize=9, color=INK)

arrow(a2, (5.45, 1.25), (5.45, 0.75))
box(a2, 5.45, 0.4, 7.4, 0.6, "SG0: butterfly → s0 + s1 + s2 + s3   →   partial[tg]", SERIES[0], "white")

a2.set_xlim(-2.6, 13.6)
a2.set_ylim(-0.1, 6.6)
a2.axis("off")
a2.set_title("(b) Across simdgroups: partial sums meet in threadgroup memory", loc="left",
             fontsize=10, color=INK)

fig.tight_layout()
fig.savefig(OUT / "reduction.svg", bbox_inches="tight", facecolor=SURFACE)
fix_fonts(OUT / "reduction.svg")
print("wrote", OUT / "reduction.svg")
