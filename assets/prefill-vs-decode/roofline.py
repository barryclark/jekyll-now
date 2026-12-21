"""Measured roofline for one transformer linear layer (Y = X W, D = F = 4096, fp16)
on an Apple M5 Max (40-core GPU).

    python3 roofline.py ../../images/prefill-vs-decode/

The numbers below come from measure.swift (swift -O measure.swift):
  - BW: best of 20 runs of a streaming-read kernel over a 1 GiB buffer;
  - PEAK: best fp16 MPSMatrixMultiplication over a sweep of large shapes;
  - points: fp16 MPSMatrixMultiplication of (T x 4096) @ (4096 x 4096), cycling over
    32 distinct weight matrices (1 GiB) so the weights come from DRAM, as in a real model.
Intensity is the ideal one, I = T*D*F / (T*D + D*F + T*F) FLOPs/byte (2 bytes/element).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "gpu-latency-hiding"))
from svgfonts import fix_fonts  # noqa: E402

import matplotlib  # noqa: E402

matplotlib.use("Agg")
matplotlib.rcParams["svg.fonttype"] = "none"
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
OUT.mkdir(parents=True, exist_ok=True)

SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK2 = "#52514e"
GRID = "#e6e5e1"
ROOF = "#2a78d6"   # categorical slot 1
POINT = "#eb6834"  # categorical slot 2 (validated pair)

# measured on an M5 Max (see measure.swift)
PEAK = 64.1e12    # FLOP/s, fp16 matmul
BW = 581e9        # bytes/s, streaming read
RIDGE = PEAK / BW
D = F = 4096
MEASURED = [      # (label, T, achieved FLOP/s)
    ("decode, T = 1", 1, 0.50e12),
    ("batched decode, T = 64", 64, 31.7e12),
    ("prefill, T = 2048", 2048, 63.6e12),
]


def intensity(t):
    return t * D * F / (t * D + D * F + t * F)


def attainable(i):
    return np.minimum(PEAK, BW * i)


fig, ax = plt.subplots(figsize=(9, 5.2), facecolor=SURFACE)
ax.set_facecolor(SURFACE)

xs = np.logspace(np.log10(0.3), np.log10(1e4), 400)
ax.plot(xs, attainable(xs) / 1e12, color=ROOF, linewidth=2, solid_capstyle="round", zorder=2)

ax.axvline(RIDGE, color=INK2, linewidth=1, linestyle=(0, (3, 3)), zorder=1)
ax.text(RIDGE * 1.08, 0.16, f"machine balance\n≈ {RIDGE:.0f} FLOPs/byte", color=INK2,
        fontsize=9, va="bottom", ha="left")

ax.text(0.4, 12, f"memory bound\nattainable = {BW / 1e9:.0f} GB/s × intensity", color=INK2,
        fontsize=9, ha="left", va="bottom")
ax.text(RIDGE * 1.08, PEAK / 1e12 * 1.3, f"compute bound\nattainable = {PEAK / 1e12:.0f} TFLOP/s",
        color=INK2, fontsize=9, ha="left", va="bottom")

for label, t, achieved in MEASURED:
    i = intensity(t)
    y = achieved / 1e12
    roof = attainable(i)
    ax.scatter([i], [y], s=64, color=POINT, edgecolors=SURFACE, linewidths=2, zorder=3)
    text = f"{label}\nI ≈ {i:.0f}: {y:.2g} TFLOP/s ({100 * achieved / roof:.0f}% of roof)"
    ax.annotate(text, (i, y), xytext=(10, -6), textcoords="offset points",
                ha="left", va="top", fontsize=9, color=INK,
                bbox=dict(boxstyle="square,pad=0.15", facecolor=SURFACE, edgecolor="none"), zorder=4)

ax.set_xscale("log")
ax.set_yscale("log")
ax.set_xlim(0.3, 1e4)
ax.set_ylim(0.1, 300)
ax.set_xlabel("arithmetic intensity (FLOPs / byte)", color=INK2)
ax.set_ylabel("TFLOP/s", color=INK2)
ax.set_title("Measured roofline for one linear layer (D = F = 4096, fp16) on an M5 Max",
             loc="left", fontsize=11, color=INK, fontweight="bold")
ax.grid(True, which="major", color=GRID, linewidth=0.8)
for side in ["top", "right"]:
    ax.spines[side].set_visible(False)
for side in ["left", "bottom"]:
    ax.spines[side].set_color(INK2)
ax.tick_params(colors=INK2, which="both")
ax.set_axisbelow(True)

fig.tight_layout()
fig.savefig(OUT / "roofline.svg", dpi=160, bbox_inches="tight", facecolor=SURFACE)
fix_fonts(OUT / "roofline.svg")
print("wrote", OUT / "roofline.svg")
