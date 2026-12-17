"""Timeline diagram for the blocked vector-add example: n = 512 elements split
over 1, 2 or 4 simdgroups (chunk = 512, 256, 128, i.e. 16, 8, 4 loop
iterations each), all sharing one core's instruction issue, run to completion.

    python3 timeline.py ../../images/gpu-latency-hiding/

Toy model (time in "issue slots"):
  - the core issues one instruction per slot, from one ready simdgroup
    (oldest-ready first);
  - a simdgroup starts by issuing its first two loads; after each round trip
    it issues add (ALU) and store (load/store), then the next iteration's two
    loads, except after its last iteration, when it just finishes;
  - after issuing loads a simdgroup waits LAT slots for the data.
"""

import sys
from pathlib import Path

from svgfonts import fix_fonts

import matplotlib

matplotlib.use("Agg")
matplotlib.rcParams["svg.fonttype"] = "none"
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
OUT.mkdir(parents=True, exist_ok=True)

SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK2 = "#52514e"
WAIT = "#e6e5e1"
SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100"]  # validated, fixed order

N, LANES, LAT = 512, 32, 12
LD = [("ld a", "lsu"), ("ld b", "lsu")]
USE = [("add", "alu"), ("st c", "lsu")]


def bursts(iters):
    """Instruction bursts for one simdgroup; a round trip follows each burst
    that ends in loads."""
    return [LD] + [USE + LD] * (iters - 1) + [USE]


def simulate(nsg):
    """Run to completion. Returns per-simdgroup segments (start, length, kind),
    the per-slot issue trace as (simdgroup, instruction, unit) or None, and the
    finish time."""
    iters = N // nsg // LANES
    todo = [[list(b) for b in bursts(iters)] for _ in range(nsg)]
    ready_at = [0] * nsg
    rows = [[] for _ in range(nsg)]
    trace = []
    t = 0
    while any(todo):
        cands = [s for s in range(nsg) if todo[s] and ready_at[s] <= t]
        if not cands:
            trace.append(None)
            t += 1
            continue
        s = min(cands, key=lambda s: (ready_at[s], s))
        name, unit = todo[s][0].pop(0)
        trace.append((s, name, unit))
        rows[s].append((t, 1, "work"))
        if not todo[s][0]:
            todo[s].pop(0)
            if todo[s]:  # loads were just issued: wait for them
                rows[s].append((t + 1, LAT, "wait"))
                ready_at[s] = t + 1 + LAT
        t += 1
    return rows, trace, t


def merge(segs):
    out = []
    for st, ln, k in segs:
        if out and out[-1][2] == k and out[-1][0] + out[-1][1] == st:
            out[-1] = (out[-1][0], out[-1][1] + ln, k)
        else:
            out.append((st, ln, k))
    return out


configs = [1, 2, 4]
runs = {n: simulate(n) for n in configs}
T = max(r[2] for r in runs.values())
fig, axes = plt.subplots(len(configs), 1, figsize=(12, 1.0 + 0.42 * sum(n + 2 for n in configs)),
                         gridspec_kw={"height_ratios": [n + 2 for n in configs]},
                         sharex=True, facecolor=SURFACE)
for ax, nsg in zip(axes, configs):
    rows, trace, end = runs[nsg]
    labels = [f"SG{s}" for s in range(nsg)] + ["ALU", "load/store"]
    ys = list(range(len(labels)))[::-1]
    for s in range(nsg):
        for st, ln, k in merge(rows[s]):
            color = SERIES[s] if k == "work" else WAIT
            ax.broken_barh([(st, ln)], (ys[s] - 0.35, 0.7), facecolors=color, linewidth=0)
    unit_y = {"alu": ys[-2], "lsu": ys[-1]}
    for t, ev in enumerate(trace):
        if ev is not None:
            s, _, unit = ev
            ax.broken_barh([(t, 1)], (unit_y[unit] - 0.35, 0.7), facecolors=SERIES[s], linewidth=0)
    ax.axvline(end, color=INK2, linewidth=1, linestyle=(0, (3, 3)))
    ax.text(end + 2, ys[0], f"done at {end}", va="center", ha="left", fontsize=9, color=INK2)
    pct = lambda f: 100 * sum(1 for ev in trace if ev is not None and f(ev)) / end
    issued, alu, lsu = pct(lambda e: True), pct(lambda e: e[2] == "alu"), pct(lambda e: e[2] == "lsu")
    ax.set_yticks(ys)
    ax.set_yticklabels(labels)
    ax.set_xlim(0, T * 1.12)
    ax.set_ylim(-0.6, len(labels) - 0.4)
    for side in ["top", "right", "left"]:
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(INK2)
    ax.tick_params(axis="y", length=0, colors=INK)
    ax.tick_params(axis="x", colors=INK2)
    ax.set_facecolor(SURFACE)
    ax.set_title(f"{nsg} simdgroup{'s' if nsg > 1 else ''}, chunk = {N // nsg} ({N // nsg // LANES} iterations each): "
                 f"issuing {issued:.0f}% of slots (ALU {alu:.0f}%, load/store {lsu:.0f}%)",
                 loc="left", fontsize=10, color=INK)

axes[-1].set_xlabel("time (issue slots)", color=INK2)
axes[0].legend(handles=[Patch(facecolor=SERIES[0], label="issuing an instruction (color = simdgroup)"),
                        Patch(facecolor=WAIT, label="stalled on loads")],
               loc="upper right", bbox_to_anchor=(1, 1.45), ncol=2, frameon=False, fontsize=9)
fig.tight_layout()
fig.savefig(OUT / "timeline.svg", dpi=160, bbox_inches="tight", facecolor=SURFACE)
fix_fonts(OUT / "timeline.svg")
print("wrote", OUT / "timeline.svg")
