"""Compare the float and double runs of an error-benchmark sweep.

    ./.venv/bin/python scripts/compare_error_sweep.py --dir benchmarks/results/<folder>
    ./.venv/bin/python scripts/compare_error_sweep.py --dir <folder> --backend gpu
    ./.venv/bin/python scripts/compare_error_sweep.py --dir <folder> --out <other folder>

Reads every file pair written by the `bench-error` target in sweep mode:
probabilities-<precision>-<backend>-seed<S>-q<Q>-n<N>.txt, one file per
seed S, target qubit Q and state size N.  The double file of a pair is the
reference, the float file with the same seed, qubit and size is measured
against it, line by line, exactly like scripts/compare_error.py does for a
single pair.

For every pair it computes the absolute error |p_float - p_double| after
each gate.  Pairs are grouped by state size.  For each size it prints and
saves:
  - one row per pair: largest error, after how many gates, median, last
  - a summary over all pairs: smallest / median / largest of the per-pair
    maxima, and the worst pair with both probabilities at its worst gate
  - a plot: the running maximum of every pair, the worst pair highlighted,
    plus a seed x qubit map of the per-pair maxima when there are several
    seeds and several qubits
With more than one size it also prints a table across sizes and draws all
running maxima in one plot, coloured by size.

Everything goes into --out (default: the --dir folder):
error-sweep-<backend>-summary.md and error-sweep-<backend>-n<N>.png
(+ error-sweep-<backend>-sizes.png).  Run it from the project root.
"""

import argparse
import re
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

# Same folder as this script, so the import works from the project root.
from compare_error import FLOAT_EPS, load, without_zeros

NAME = re.compile(r"probabilities-double-(cpu|gpu)-seed(\d+)-q(\d+)-n(\d+)\.txt")


def find_pairs(folder, backend):
    """Return [(seed, qubit, size, double_path, float_path)], sorted."""
    pairs = []
    missing = []
    for double_path in sorted(Path(folder).glob(f"probabilities-double-{backend}-*.txt")):
        match = NAME.fullmatch(double_path.name)
        if not match:
            continue
        seed, qubit, size = (int(match.group(i)) for i in (2, 3, 4))
        float_path = double_path.with_name(double_path.name.replace("-double-", "-float-"))
        if not float_path.exists():
            missing.append(float_path.name)
            continue
        pairs.append((seed, qubit, size, double_path, float_path))
    if missing:
        sys.exit("no float twin for: " + ", ".join(missing))
    if not pairs:
        sys.exit(f"no probabilities-double-{backend}-seed*-q*-n*.txt files in {folder}")
    return sorted(pairs, key=lambda p: (p[2], p[0], p[1]))


def compare_pair(seed, qubit, size, double_path, float_path):
    """Error of one float run against its double reference."""
    header_d, gates_d, p_double = load(double_path)
    header_f, gates_f, p_float = load(float_path)
    # Only lines from the same circuit may be compared.
    if header_d != header_f or gates_d != gates_f:
        sys.exit(f"{double_path.name} and {float_path.name} are not from the same run")

    error = np.abs(p_float - p_double)
    worst = int(np.argmax(error))
    return {
        "seed": seed,
        "qubit": qubit,
        "size": size,
        "error": error,
        # gateCount in error_bench.cpp is 0 after the first gate.
        "applied": np.array(gates_d) + 1,
        "max": error[worst],
        "max_after": int(gates_d[worst]) + 1,
        "median": float(np.median(error)),
        "last": error[-1],
        "p_double": p_double[worst],
        "p_float": p_float[worst],
    }


def size_report(size, results):
    """Markdown lines for one state size: summary first, then every pair."""
    maxima = np.array([r["max"] for r in results])
    worst = max(results, key=lambda r: r["max"])
    lines = [
        f"## {size} qubits",
        "",
        # Fenced, so GitHub keeps one value per line.
        "```",
        f"pairs compared:          {len(results)}",
        f"smallest max |error|:    {maxima.min():.3e}",
        f"median of max |error|:   {np.median(maxima):.3e}",
        f"largest max |error|:     {maxima.max():.3e}",
        f"worst pair:              seed {worst['seed']}, qubit {worst['qubit']}, "
        f"after {worst['max_after']} gates",
        f"  p_double / p_float:    {worst['p_double']:.17g} / {worst['p_float']:.17g}",
        f"float epsilon:           {FLOAT_EPS:.3e}",
        "```",
        "",
        "| seed | qubit | max error | after gates | median error | last error |",
        "|---:|---:|---:|---:|---:|---:|",
    ]
    for r in sorted(results, key=lambda r: r["max"], reverse=True):
        lines.append(f"| {r['seed']} | {r['qubit']} | {r['max']:.3e} | {r['max_after']} "
                     f"| {r['median']:.3e} | {r['last']:.3e} |")
    lines.append("")
    return lines


def sizes_report(by_size):
    """Markdown table across state sizes (only used with more than one size)."""
    lines = [
        "## Across sizes",
        "",
        "| qubits | pairs | smallest max | median max | largest max |",
        "|---:|---:|---:|---:|---:|",
    ]
    for size, results in by_size.items():
        maxima = np.array([r["max"] for r in results])
        lines.append(f"| {size} | {len(results)} | {maxima.min():.3e} "
                     f"| {np.median(maxima):.3e} | {maxima.max():.3e} |")
    lines.append("")
    return lines


def plot_size(size, results, backend, out_path):
    """Running maxima of all pairs (+ seed x qubit map when it makes sense)."""
    seeds = sorted({r["seed"] for r in results})
    qubits = sorted({r["qubit"] for r in results})
    with_map = len(seeds) > 1 and len(qubits) > 1

    fig, axes = plt.subplots(1, 2 if with_map else 1,
                             figsize=(13 if with_map else 8, 4.5), squeeze=False)
    ax = axes[0][0]
    worst = max(results, key=lambda r: r["max"])
    for r in results:
        if r is not worst:
            ax.plot(r["applied"], without_zeros(np.maximum.accumulate(r["error"])),
                    color="grey", alpha=0.3, linewidth=0.7)
    ax.plot(worst["applied"], without_zeros(np.maximum.accumulate(worst["error"])),
            color="tab:red", linewidth=1.2,
            label=f"worst: seed {worst['seed']}, qubit {worst['qubit']}")
    ax.axhline(FLOAT_EPS, color="grey", linestyle="--", label="float epsilon")
    ax.set_yscale("log")
    ax.set_xlabel("gates applied")
    ax.set_ylabel("running max of |p_float - p_double|")
    ax.set_title(f"{backend.upper()}, {size} qubits: {len(results)} pairs (grey)")
    ax.legend()

    if with_map:
        grid = np.full((len(seeds), len(qubits)), np.nan)
        for r in results:
            grid[seeds.index(r["seed"]), qubits.index(r["qubit"])] = r["max"]
        # The colour range is fitted to the data, so even small differences
        # look big: the number in every cell keeps the real size visible.
        unit = 10.0 ** np.floor(np.log10(np.nanmax(grid)))
        ax = axes[0][1]
        image = ax.imshow(grid / unit, cmap="viridis", aspect="auto")
        for row in range(len(seeds)):
            for col in range(len(qubits)):
                if not np.isnan(grid[row, col]):
                    ax.text(col, row, f"{grid[row, col] / unit:.2f}",
                            ha="center", va="center", fontsize=7, color="white")
        ax.set_xticks(range(len(qubits)), qubits)
        ax.set_yticks(range(len(seeds)), seeds)
        ax.set_xlabel("target qubit")
        ax.set_ylabel("seed")
        ax.set_title(f"max |error| per pair, in units of {unit:.0e}")
        fig.colorbar(image, ax=ax, label=f"max |error| / {unit:.0e}")

    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def plot_sizes(by_size, backend, out_path):
    """All running maxima in one plot, one colour per state size."""
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for index, (size, results) in enumerate(by_size.items()):
        color = f"C{index}"
        for number, r in enumerate(results):
            ax.plot(r["applied"], without_zeros(np.maximum.accumulate(r["error"])),
                    color=color, alpha=0.6, linewidth=0.8,
                    label=f"{size} qubits" if number == 0 else None)
    ax.axhline(FLOAT_EPS, color="grey", linestyle="--", label="float epsilon")
    ax.set_yscale("log")
    ax.set_xlabel("gates applied")
    ax.set_ylabel("running max of |p_float - p_double|")
    ax.set_title(f"{backend.upper()}: running max error by state size")
    ax.legend()
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dir", required=True, help="folder with the sweep files")
    parser.add_argument("--backend", choices=["cpu", "gpu"], default="cpu",
                        help="which runs to compare")
    parser.add_argument("--out", help="where summary and plots go (default: --dir)")
    opts = parser.parse_args()

    out_dir = Path(opts.out or opts.dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    by_size = {}
    for pair in find_pairs(opts.dir, opts.backend):
        result = compare_pair(*pair)
        by_size.setdefault(result["size"], []).append(result)

    lines = [f"# Error sweep, {opts.backend.upper()}: float vs double", "",
             f"Files: {opts.dir}", ""]
    for size, results in by_size.items():
        lines += size_report(size, results)
        png = out_dir / f"error-sweep-{opts.backend}-n{size}.png"
        plot_size(size, results, opts.backend, png)
        lines += [f"plot: {png}", ""]
    if len(by_size) > 1:
        lines += sizes_report(by_size)
        png = out_dir / f"error-sweep-{opts.backend}-sizes.png"
        plot_sizes(by_size, opts.backend, png)
        lines += [f"plot: {png}", ""]

    summary = out_dir / f"error-sweep-{opts.backend}-summary.md"
    summary.write_text("\n".join(lines))
    print("\n".join(lines))
    print(f"summary: {summary}")


if __name__ == "__main__":
    main()
