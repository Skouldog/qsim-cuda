"""Draw the README figure: run time of the 100-gate random circuit per version.

    ./.venv/bin/python scripts/plot_readme_figure.py

Reads two saved runs and writes docs/img/rnd_circuit_versions.png.  The points
are medians, like every table in the README.  The v0.3.0 and v0.4.0 runs come
from different Kaggle sessions; the caption in the README has to say so.
"""

import os

import matplotlib.pyplot as plt

from plot_benchmarks import load, median_times

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(ROOT, "benchmarks", "results")
OUT = os.path.join(ROOT, "docs", "img", "rnd_circuit_versions.png")

OLD_RUN = "2026-12-05-t4-cpu-vs-gpu-naive"
NEW_RUN = "2026-12-15-t4-roofline"

# (legend label, run folder, benchmark family, line colour)
CURVES = [
    ("CPU, 4 threads, double", OLD_RUN, "BM_rndCircuitCpu", "#257de0"),
    ("GPU v0.3.0, double, block size 256", OLD_RUN, "BM_rndCircuitGpu", "#f47230"),
    ("GPU v0.4.0, float, block size 64", NEW_RUN, "BM_rndCircuitGpu", "#00b894"),
]

TEXT = "#191919"
TEXT_SECONDARY = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"


def format_seconds(seconds):
    """2.96 -> '2.96 s', 167.92 -> '168 s': three significant digits."""
    return "%.3g s" % seconds


def main():
    fig, ax = plt.subplots(figsize=(7.5, 4.4))
    qubits = []

    for label, run, family, colour in CURVES:
        _, families = load(os.path.join(RESULTS, run, "results.json"))
        times = median_times(families[family])  # {(numGates, seed, qubits): ns}
        qubits = [key[-1] for key in sorted(times)]
        seconds = [times[key] / 1e9 for key in sorted(times)]

        ax.plot(
            qubits,
            seconds,
            color=colour,
            linewidth=2,
            marker="o",
            markersize=6,
            markeredgecolor="white",
            markeredgewidth=1,
            label=label,
        )
        # The value at the largest state, written next to the end of the line.
        ax.annotate(
            format_seconds(seconds[-1]),
            (qubits[-1], seconds[-1]),
            xytext=(8, 0),
            textcoords="offset points",
            va="center",
            color=TEXT,
            fontsize=9,
        )

    ax.set_yscale("log")
    ax.yaxis.set_major_formatter("{x:g}")  # 0.001, 0.01, ... instead of 10^-3
    ax.set_xticks(qubits)
    ax.set_xlim(qubits[0] - 0.8, qubits[-1] + 2.6)  # room for the end labels
    ax.set_xlabel("qubits", color=TEXT_SECONDARY)
    ax.set_ylabel("time per run (s)", color=TEXT_SECONDARY)
    ax.set_title(
        "100-gate random circuit: run time per version",
        loc="left",
        color=TEXT,
        fontsize=11,
    )

    ax.grid(True, which="major", axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.minorticks_off()
    ax.tick_params(colors=TEXT_SECONDARY, length=0)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    ax.legend(frameon=False, fontsize=9, labelcolor=TEXT_SECONDARY, loc="upper left")

    fig.tight_layout()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    fig.savefig(OUT, dpi=150)
    print("wrote %s" % OUT)


if __name__ == "__main__":
    main()
