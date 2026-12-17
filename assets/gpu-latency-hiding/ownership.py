"""Which elements each simdgroup owns in the blocked vector-add kernel, for
n = 512 and 1, 2 and 4 simdgroups (matching the timeline diagram).

    python3 ownership.py ../../images/gpu-latency-hiding/

The kernel takes `chunk` as a parameter; here chunk = N / simdgroups.
"""

import sys
from pathlib import Path

from svgfonts import fix_fonts

import matplotlib

matplotlib.use("Agg")
matplotlib.rcParams["svg.fonttype"] = "none"
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
OUT.mkdir(parents=True, exist_ok=True)

SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK2 = "#52514e"
# validated categorical palette, fixed order (same as timeline.py)
SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100"]

N, LANES = 512, 32
CONFIGS = [1, 2, 4]
XMAX = N


def draw(ax, nsg):
    n, chunk = N, N // nsg
    lines_per_chunk = chunk // LANES
    for line in range(n // LANES):
        x0 = line * LANES
        sg, it = divmod(line, lines_per_chunk)
        ax.add_patch(Rectangle((x0, 0), LANES, 1, facecolor=SERIES[sg], edgecolor=SURFACE, linewidth=3))
        ax.text(x0 + LANES / 2, -0.3, str(it), ha="center", va="top", fontsize=8, color=INK)
    # faint element boundaries, one collection for the whole panel
    ax.vlines([x for x in range(1, n) if x % LANES], 0.08, 0.92, color=SURFACE, linewidth=0.4, alpha=0.6)
    for x in range(0, n + 1, chunk):
        ax.text(x, 1.1, str(x), ha="center", va="bottom", fontsize=8, color=INK2)
    for sg in range(nsg):
        x0, x1 = sg * chunk, (sg + 1) * chunk
        ax.annotate("", xy=(x0 + 2, 1.75), xytext=(x1 - 2, 1.75),
                    arrowprops=dict(arrowstyle="<->", color=INK2, linewidth=1))
        ax.text((x0 + x1) / 2, 1.85, f"SG{sg}", ha="center", va="bottom", fontsize=9, color=INK)
    ax.set_xlim(-6, XMAX + 6)
    ax.set_ylim(-1.0, 2.5)
    ax.axis("off")
    ax.set_title(f"{nsg} simdgroup{'s' if nsg > 1 else ''}: chunk = {chunk}, {lines_per_chunk} loop iterations each", loc="left",
                 fontsize=10, color=INK)


fig, axes = plt.subplots(len(CONFIGS), 1, figsize=(12, 1.55 * len(CONFIGS)), facecolor=SURFACE)
for ax, nsg in zip(axes, CONFIGS):
    draw(ax, nsg)
fig.suptitle(f"n = {N} elements; numbers under each 32-element (128-byte) line are the loop "
             f"iteration that loads it", x=0.01, y=0.99, ha="left", fontsize=10, color=INK2)
fig.tight_layout(rect=(0, 0, 1, 0.93))
fig.savefig(OUT / "ownership.svg", dpi=160, bbox_inches="tight", facecolor=SURFACE)
fix_fonts(OUT / "ownership.svg")
print("wrote", OUT / "ownership.svg")
