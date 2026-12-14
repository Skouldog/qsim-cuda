"""Explore Google Benchmark results.

    ./.venv/bin/python scripts/plot_benchmarks.py --list
    ./.venv/bin/python scripts/plot_benchmarks.py --table --no-plot
    ./.venv/bin/python scripts/plot_benchmarks.py
    ./.venv/bin/python scripts/plot_benchmarks.py BM_ghzStateGpu --show
    ./.venv/bin/python scripts/plot_benchmarks.py --compare OLD/results.json
    ./.venv/bin/python scripts/plot_benchmarks.py --save t4-label

    ./.venv/bin/python scripts/plot_benchmarks.py --no-plot --compare benchmarks/results/2026-12-05-t4-cpu-vs-gpu-naive/results.json

Reads the JSON written by the `bench-gpu` target (or `bench` for the CPU
families) and turns every benchmark family into a table and a plot,
whatever arguments it was registered with.

Every run also writes numbers.md next to the plots: all measured rows with
the median, its 95% confidence interval from the raw repetitions, and
derived ns-per-iteration where known, so the benchmark log never cites a
number this script cannot regenerate.

--compare OLD_JSON puts an older run next to this one: old and new median,
speedup old/new, and a verdict that only calls a change real when the two
95% confidence intervals do not overlap (rule 7 of Hoefler & Belli, SC15).
The same table goes into compare.md.

--overlay additionally draws every family that is measured against qubit
count onto one set of axes, so a ceiling family (see --reference) can be
read against the curves it bounds.

Without --save, plots land in a scratch directory and are overwritten every
run.  With --save LABEL the run is kept: a dated folder is created holding
the JSON and every plot and report generated from it.
"""

# --------------------------------------------------------------------------
# The GPU workflow, one optimisation per branch.  Run from the project root.
#
# Laptop: branch from main (e.g. perf/block-size), change, test, push.
#
# Kaggle (T4), everything in ONE session so old and new share the machine:
#
# 1. baseline = main
#    git checkout main && git pull
#    cmake --preset benchmark-cuda
#    cmake --build --preset benchmark-cuda --target bench-gpu
#    cmake --build --preset benchmark-cuda --target nsys-gpu
#    mkdir -p benchmarks/results/baseline
#    mv benchmarks/results/latest.json benchmarks/results/nsys-*.txt \
#       benchmarks/results/baseline/
#
# 2. new = your branch
#    git checkout perf/block-size && git pull
#    the same two cmake --build lines as in step 1
#    nvidia-smi > benchmarks/results/nvidia-smi.txt
#
# 3. verdicts + keep: prints old vs new and creates a dated folder with
#    results.json, the nsys and nvidia-smi files, baseline/, numbers.md,
#    compare.md and the plots
#    python scripts/plot_benchmarks.py --save t4-block-size \
#        --compare benchmarks/results/baseline/latest.json
#
# 4. one download: zip the folder, extract it inside benchmarks/results/
#    on the laptop, commit it
#    python -m zipfile -c /kaggle/working/run.zip \
#        benchmarks/results/*-t4-block-size
#
# Laptop, any time later:
#    ./.venv/bin/python scripts/plot_benchmarks.py --table --no-plot \
#        --results benchmarks/results/<run>/results.json
#
# Add --show to any of them to open a window instead of only writing files.
# --------------------------------------------------------------------------
import argparse
import json
import math
import os
import re
import shutil
from collections import OrderedDict

import matplotlib.pyplot as plt

DEFAULT_RESULTS = "benchmarks/results/latest.json"
DEFAULT_OUTDIR = "benchmarks/results/latest"
DEFAULT_SAVEDIR = "benchmarks/results"
# Bytes of one amplitude: std::complex<float> = 8, std::complex<double> = 16.
# Runs saved before the precision went into the JSON context were all double.
BYTES_PER_AMPLITUDE = {"float": 8, "double": 16}

# The family that measures the memory ceiling.  Curves in the overlay are
# expressed as a percentage of it when it is present.
DEFAULT_REFERENCE = "BM_roofline"

# Comparing families on shared axes only means something when their x axis
# means the same thing; every family in the overlay must end in this argument.
OVERLAY_X = "qubits"
OVERLAY_METRIC = "bytes_per_second"

# Per-run aggregates google/benchmark emits when --benchmark_repetitions > 1.
STAT_ROWS = ("mean", "median", "stddev", "cv")

AXIS_LABELS = {
    "real_time": ("time (ns)", 1.0),
    "bytes_per_second": ("GB/s", 1e9),
    "items_per_second": ("G items/s", 1e9),
}

# SetItemsProcessed() counts whatever the benchmark decided an "item" is, and
# that differs between families.  Name it per family so the plots say what the
# rate is a rate *of*; anything not listed falls back to DEFAULT_ITEM_LABEL.
DEFAULT_ITEM_LABEL = "G amplitudes/s"
ITEM_LABELS = {
    "BM_getPairIndices": "G index pairs/s",
}

# Innermost-loop iterations one benchmark call performs.  Time per iteration
# is the only rate that is comparable across families: bytes_per_second and
# items_per_second both follow per-family conventions (amplitudes touched,
# pairs, amplitudes updated).  Families without an entry get "-" in the
# derived columns rather than a guessed number.
ITERATIONS_PER_CALL = {
    "BM_applySingleQubitGate": lambda args: 2 ** (args["qubits"] - 1),
    "BM_applySingleQubitGateTargetSweep": lambda args: 2 ** (args["qubits"] - 1),
    "BM_applyCnotGate": lambda args: 2 ** (args["qubits"] - 1),
    "BM_ghzState": lambda args: args["qubits"] * 2 ** (args["qubits"] - 1),
    "BM_getPairIndices": lambda args: 2 ** (args["qubits"] - 1),
    "BM_roofline": lambda args: 2 ** args["qubits"],
}

# What a single iteration does and how many one call performs, printed into
# the report so the caveats and the arithmetic travel with the numbers
# instead of living in the log's prose.
ITERATION_NOTES = {
    "BM_applySingleQubitGate": "one pair: 2 loads, 2x2 complex mat-vec, "
    "2 stores; 2^(qubits-1) iterations per call",
    "BM_applySingleQubitGateTargetSweep": "one pair: same loop, varying "
    "target bit; 2^(qubits-1) iterations per call",
    "BM_applyCnotGate": "one pair: index calc and control test, swap on half "
    "of them; 2^(qubits-1) iterations per call",
    "BM_ghzState": "one pair inside one of the circuit's `qubits` gates; "
    "qubits * 2^(qubits-1) iterations per call",
    "BM_getPairIndices": "one index calculation; upper bound, dominated by "
    "the DoNotOptimize harness cost; 2^(qubits-1) iterations per call",
    "BM_roofline": "one amplitude (not a pair): load, scale by a double, "
    "store; 2^qubits iterations per call",
}


def label_for(family, col):
    """Column heading for one metric of one family."""
    if col == "items_per_second":
        return ITEM_LABELS.get(family, DEFAULT_ITEM_LABEL)
    return AXIS_LABELS[col][0]


# --------------------------------------------------------------------------
# parsing
# --------------------------------------------------------------------------

# Tags google/benchmark appends to a run name by itself when a benchmark is
# registered with UseRealTime(), MeasureProcessCPUTime() or UseManualTime().
# They say which clock was used, not which arguments, so the parser skips them.
TIME_TAGS = ("real_time", "process_time", "manual_time")


def parse_run_name(run_name):
    """'BM_foo/qubits:3/k:8/real_time' -> ('BM_foo', OrderedDict(qubits=3, k=8)).

    Argument labels come from ArgName()/ArgNames() on the C++ side, so they
    may contain spaces; only the final colon separates label from value.
    """
    family, *arg_parts = run_name.split("/")
    args = OrderedDict()
    for part in arg_parts:
        if part in TIME_TAGS:
            continue
        label, _, value = part.rpartition(":")
        if not label:  # benchmark had no ArgName()
            label, value = "arg%d" % len(args), part
        label = re.sub(r"\s+", " ", label).strip()
        try:
            args[label] = int(value)
        except ValueError:
            args[label] = value
    return family, args

def load(path):
    """Return (context, families)."""
    with open(path) as handle:
        data = json.load(handle)

    families = OrderedDict()
    bigo = {}
    raw = {}  # (family, args) -> real_time of every single repetition

    for row in data["benchmarks"]:
        family, args = parse_run_name(row["run_name"])
        aggregate = row.get("aggregate_name")

        if aggregate in ("BigO", "RMS"):
            entry = bigo.setdefault(family, {})
            if aggregate == "BigO":
                entry["big_o"] = row.get("big_o")
                entry["coefficient"] = row.get("real_coefficient")
                entry["time_unit"] = row.get("time_unit")
            else:
                entry["rms"] = row.get("rms")
            continue

        if aggregate not in STAT_ROWS:
            if row.get("run_type") == "iteration":
                key = (family, tuple(args.values()))
                raw.setdefault(key, []).append(row["real_time"])
            continue  # raw per-repetition row

        fam = families.setdefault(
            family, {"arg_names": list(args), "points": OrderedDict(), "bigo": None}
        )
        point = fam["points"].setdefault(tuple(args.values()), {"args": args})
        point[aggregate] = row

    for family, fam in families.items():
        fam["bigo"] = bigo.get(family)
        for key, point in fam["points"].items():
            point["runs"] = raw.get((family, key), [])
        fam["points"] = [fam["points"][k] for k in sorted(fam["points"])]

    return data["context"], families


def metric(point, stat, key):
    row = point.get(stat)
    return None if row is None else row.get(key)

# Confidence interval of the median from ranks (Le Boudec), as recommended by
# Hoefler & Belli, SC15, Sec. 3.1.3.  It does not assume a normal
# distribution, but it needs more than 5 repetitions.
CI_Z = 1.96  # 95 %


def median_ci(values, z=CI_Z):
    """(low, high) bounds of the median's 95% CI, or None if n <= 5."""
    n = len(values)
    if n <= 5:
        return None
    ordered = sorted(values)
    low = math.floor((n - z * math.sqrt(n)) / 2)
    high = math.ceil(1 + (n + z * math.sqrt(n)) / 2)
    # For n = 6 or 7 the formula overshoots; min..max still covers >= 95 %.
    low, high = max(low, 1), min(high, n)
    return ordered[low - 1], ordered[high - 1]  # ranks count from 1

def available_metrics(fam):
    """Which rate columns this family actually reported."""
    return [
        key
        for key in AXIS_LABELS
        if any(metric(p, "mean", key) is not None for p in fam["points"])
    ]


def format_fit(fam):
    big = fam["bigo"]
    if not big:
        return None
    return "fit O(%s)  coeff=%.4g %s  rms=%.1f%%" % (
        big.get("big_o"),
        big.get("coefficient", float("nan")),
        big.get("time_unit", ""),
        100 * big.get("rms", float("nan")),
    )


# --------------------------------------------------------------------------
# keeping a run
# --------------------------------------------------------------------------


def slugify(text):
    """'CPU Baseline!' -> 'cpu-baseline'."""
    slug = re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")
    return slug or "run"


def make_run_dir(savedir, label, context):
    """Create <savedir>/<date>-<label>/, uniquified if it already exists.

    The date comes from the benchmark JSON itself, not from the clock, so
    re-plotting an old run still files it under the day it was measured.
    The host lives inside results.json; put the machine in the label if you
    benchmark on more than one.
    """
    date = str(context.get("date", ""))[:10] or "undated"
    base = os.path.join(savedir, "%s-%s" % (date, slugify(label)))
    path, suffix = base, 2
    while os.path.exists(path):
        path = "%s-%d" % (base, suffix)
        suffix += 1
    os.makedirs(path)
    return path

def keep_run(results_path, outdir, notes=True):
    """Copy a run's JSON into outdir as results.json.

    With notes, also copy every .txt file lying next to the JSON: the
    nvidia-smi output and the nsys stats that the CMake targets write.
    """
    os.makedirs(outdir, exist_ok=True)
    shutil.copyfile(results_path, os.path.join(outdir, "results.json"))
    if not notes:
        return
    folder = os.path.dirname(os.path.abspath(results_path))
    for name in sorted(os.listdir(folder)):
        if name.endswith(".txt"):
            shutil.copyfile(os.path.join(folder, name), os.path.join(outdir, name))

# --------------------------------------------------------------------------
# text output
# --------------------------------------------------------------------------


def print_list(context, families):
    print("host   %s" % context.get("host_name"))
    print("date   %s" % context.get("date"))
    print("cpus   %s @ %s MHz" % (context.get("num_cpus"), context.get("mhz_per_cpu")))
    if context.get("cpu_scaling_enabled"):
        print("       cpu_scaling_enabled = true")
    for cache in context.get("caches", []):
        print(
            "cache  L%d %-11s %8.1f KiB  shared by %d"
            % (
                cache["level"],
                cache["type"],
                cache["size"] / 1024,
                cache["num_sharing"],
            )
        )
    print()
    for family, fam in families.items():
        print(
            "%-26s %3d runs   args: %s"
            % (family, len(fam["points"]), ", ".join(fam["arg_names"]) or "(none)")
        )
        fit = format_fit(fam)
        if fit:
            print("%-26s            %s" % ("", fit))

def format_time(ns):
    """1469156776.0 -> '1.47 s': pick the unit that keeps the number readable."""
    for unit, size in (("s", 1e9), ("ms", 1e6), ("µs", 1e3)):
        if ns >= size:
            return "%.2f %s" % (ns / size, unit)
    return "%.2f ns" % ns

def table_rows(family, fam, context):
    """Headers and formatted cells, shared by --table and the numbers report.

    Values are medians across repetitions; cv% is the spread.  ns/iter is
    real_time divided by the family's iteration count; cycles/iter uses the
    nominal mhz_per_cpu from the context and is therefore approximate.
    """
    cols = available_metrics(fam)
    iters = ITERATIONS_PER_CALL.get(family)
    mhz = context.get("mhz_per_cpu")

    headers = (
        list(fam["arg_names"])
        + [("time" if c == "real_time" else label_for(family, c)) for c in cols]
        + ["iters/call", "ns/iter", "cycles/iter", "cv%"]
        + ["reps", "95% CI", "ci±%"]
    )

    rows = []
    for point in fam["points"]:
        cells = [str(v) for v in point["args"].values()]
        for col in cols:
            value = metric(point, "median", col)
            if value is None:
                cells.append("-")
            elif col == "real_time":
                cells.append(format_time(value))
            else:
                cells.append("%.4f" % (value / AXIS_LABELS[col][1]))
        time = metric(point, "median", "real_time")
        if iters is None or time is None:
            cells += ["-", "-", "-"]
        else:
            count = iters(point["args"])
            ns_per_iter = time / count
            cells.append(str(count))
            cells.append("%.3f" % ns_per_iter)
            cells.append("-" if not mhz else "%.2f" % (ns_per_iter * mhz / 1000.0))

        cv = metric(point, "cv", "real_time")
        cells.append("-" if cv is None else "%.1f" % (100 * cv))

        reps = metric(point, "median", "repetitions")
        cells.append("-" if reps is None else str(reps))
        ci = median_ci(point["runs"])
        if ci is None or time is None:
            cells += ["-", "-"]
        else:
            low, high = ci
            cells.append("%s .. %s" % (format_time(low), format_time(high)))
            cells.append("%.1f" % (100 * max(time - low, high - time) / time))
        rows.append(cells)

    return headers, rows


def print_table(family, fam, context):
    headers, rows = table_rows(family, fam, context)
    widths = [
        max(len(headers[i]), max((len(r[i]) for r in rows), default=0))
        for i in range(len(headers))
    ]
    header_line = "  ".join(h.rjust(w) for h, w in zip(headers, widths))
    print("\n%s" % family)
    print(header_line)
    print("-" * len(header_line))
    for row in rows:
        print("  ".join(c.rjust(w) for c, w in zip(row, widths)))
    fit = format_fit(fam)
    if fit:
        print(fit)


def write_numbers_report(context, families, outdir):
    """numbers.md next to the plots: every measured row plus derived columns.

    The file exists so the benchmark log never cites a number the tooling
    cannot regenerate.
    """
    lines = [
        "# Benchmark numbers",
        "",
        "Generated by scripts/plot_benchmarks.py -- do not edit by hand.",
        "",
        "- host: %s" % context.get("host_name"),
        "- date: %s" % context.get("date"),
        "- cpus: %s @ %s MHz (nominal)"
        % (context.get("num_cpus"), context.get("mhz_per_cpu")),
        "- cpu_scaling_enabled: %s" % context.get("cpu_scaling_enabled"),
    ]
    for cache in context.get("caches", []):
        lines.append(
            "- cache: L%d %s, %.1f KiB, shared by %d"
            % (
                cache["level"],
                cache["type"],
                cache["size"] / 1024,
                cache["num_sharing"],
            )
        )
    lines += [
        "",
        "Values are medians across repetitions; cv% is the spread.",
        "`95% CI` is the confidence interval of the median time, from the",
        "ranks of the raw repetitions (Le Boudec; Hoefler & Belli, SC15).",
        "It assumes no distribution; `-` means no raw repetitions in the file",
        "or 5 or fewer of them.  `ci±%` is its larger side relative to the median.",
        "`ns/iter` is time per innermost-loop iteration, the only column that",
        "is comparable across families -- GB/s and items/s follow per-family",
        "conventions.  `cycles/iter` multiplies it by the nominal clock above;",
        "frequency scaling was enabled, so cycle counts are approximate.",
        "",
        "What one iteration does:",
        "",
    ]
    for family in families:
        note = ITERATION_NOTES.get(family)
        if note:
            lines.append("- `%s`: %s" % (family, note))
    lines.append("")

    for family, fam in families.items():
        headers, rows = table_rows(family, fam, context)
        if not rows:
            continue
        lines.append("## %s" % family)
        lines.append("")
        lines.append("| " + " | ".join(headers) + " |")
        lines.append("|" + "|".join(" ---: " for _ in headers) + "|")
        for row in rows:
            lines.append("| " + " | ".join(row) + " |")
        fit = format_fit(fam)
        if fit:
            lines.append("")
            lines.append(fit)
        lines.append("")

    path = os.path.join(outdir, "numbers.md")
    with open(path, "w") as handle:
        handle.write("\n".join(lines) + "\n")
    return path


# --------------------------------------------------------------------------
# comparing two runs (--compare)
# --------------------------------------------------------------------------


def describe_run(path, context):
    """One line saying which file, machine and commit a run came from."""
    return "%s (host %s, %s, %s)" % (
        path,
        context.get("host_name"),
        context.get("date"),
        context.get("library_version"),
    )


def compare_verdict(old_ci, new_ci):
    """Rule 7 of Hoefler & Belli: only non-overlapping CIs count as a change."""
    if old_ci is None or new_ci is None:
        return "no CI"
    if new_ci[1] < old_ci[0]:
        return "faster"
    if new_ci[0] > old_ci[1]:
        return "slower"
    return "same"


def compare_rows(old_fam, new_fam):
    """Headers and cells for every point measured in both runs."""
    headers = list(new_fam["arg_names"]) + ["old", "new", "speedup", "verdict"]
    old_points = {tuple(p["args"].items()): p for p in old_fam["points"]}

    rows = []
    for point in new_fam["points"]:
        old = old_points.get(tuple(point["args"].items()))
        if old is None:
            continue
        old_time = metric(old, "median", "real_time")
        new_time = metric(point, "median", "real_time")
        if old_time is None or new_time is None:
            continue
        verdict = compare_verdict(median_ci(old["runs"]), median_ci(point["runs"]))
        rows.append(
            [str(v) for v in point["args"].values()]
            + [
                format_time(old_time),
                format_time(new_time),
                "%.2fx" % (old_time / new_time),
                verdict,
            ]
        )
    return headers, rows


def compare_report(old_path, new_path, families, outdir):
    """Print old vs new per point and write the same into compare.md."""
    old_context, old_families = load(old_path)
    new_context = load(new_path)[0]
    lines = [
        "# Comparison",
        "",
        "Generated by scripts/plot_benchmarks.py -- do not edit by hand.",
        "",
        "- old: %s" % describe_run(old_path, old_context),
        "- new: %s" % describe_run(new_path, new_context),
        "",
        "`old` and `new` are median times.  `speedup` = old / new, so above 1x",
        "means the new run is faster.  `verdict` follows rule 7 of Hoefler &",
        "Belli (SC15): `faster` or `slower` only if the 95% CIs of the two",
        "medians do not overlap, `same` if they overlap, `no CI` if either run",
        "has 5 or fewer raw repetitions.",
        "",
    ]
    print("\nold: %s" % describe_run(old_path, old_context))
    print("new: %s" % describe_run(new_path, new_context))

    for family, new_fam in families.items():
        old_fam = old_families.get(family)
        if old_fam is None:
            continue
        headers, rows = compare_rows(old_fam, new_fam)
        if not rows:
            continue

        widths = [
            max(len(headers[i]), max(len(r[i]) for r in rows))
            for i in range(len(headers))
        ]
        header_line = "  ".join(h.rjust(w) for h, w in zip(headers, widths))
        print("\n%s" % family)
        print(header_line)
        print("-" * len(header_line))
        for row in rows:
            print("  ".join(c.rjust(w) for c, w in zip(row, widths)))

        lines.append("## %s" % family)
        lines.append("")
        lines.append("| " + " | ".join(headers) + " |")
        lines.append("|" + "|".join(" ---: " for _ in headers) + "|")
        for row in rows:
            lines.append("| " + " | ".join(row) + " |")
        lines.append("")

    path = os.path.join(outdir, "compare.md")
    with open(path, "w") as handle:
        handle.write("\n".join(lines) + "\n")
    return path


# --------------------------------------------------------------------------
# plotting
# --------------------------------------------------------------------------

def bytes_per_amplitude(context):
    """Bytes of one amplitude in the run that wrote this context."""
    return BYTES_PER_AMPLITUDE[context.get("precision", "double")]

def cache_edges(context):
    """Qubit count at which the statevector first exceeds each cache level."""
    return [
        ("L%d" % c["level"], math.log2(c["size"] / bytes_per_amplitude(context)))
        for c in context.get("caches", [])
        if c.get("type") in ("Data", "Unified")
    ]


def draw_cache_lines(ax, context):
    """Mark where the statevector outgrows each cache level.

    Only meaningful on axes whose x is a qubit count *and* whose family
    actually allocates a statevector -- BM_getPairIndices does neither.
    """
    for level, edge in cache_edges(context):
        ax.axvline(edge, color="grey", linestyle="--", alpha=0.5)
        ax.text(
            edge,
            ax.get_ylim()[1],
            level,
            ha="center",
            va="bottom",
            fontsize=8,
            color="grey",
        )


def series(fam):
    """One argument -> a single series. More -> last arg is x, the rest label."""
    names = fam["arg_names"]
    if len(names) <= 1:
        return [(None, fam["points"])]

    grouped = OrderedDict()
    for point in fam["points"]:
        values = list(point["args"].values())
        label = ", ".join("%s=%s" % (n, v) for n, v in zip(names[:-1], values[:-1]))
        grouped.setdefault(label, []).append(point)
    return list(grouped.items())


def plot_family(family, fam, context, outdir, show, caches):
    cols = available_metrics(fam)
    if not cols:
        return None

    x_name = fam["arg_names"][-1] if fam["arg_names"] else "run"
    groups = series(fam)

    fig, axes = plt.subplots(
        1, len(cols), figsize=(5.0 * len(cols), 4.0), squeeze=False
    )

    for ax, col in zip(axes[0], cols):
        label, scale = label_for(family, col), AXIS_LABELS[col][1]
        for name, points in groups:
            xs, ys, errs = [], [], []
            for point in points:
                value = metric(point, "mean", col)
                if value is None:
                    continue
                xs.append(list(point["args"].values())[-1])
                ys.append(value / scale)
                sd = metric(point, "stddev", col)
                errs.append(0.0 if sd is None else sd / scale)
            if xs:
                ax.errorbar(xs, ys, yerr=errs, marker="o", capsize=3, label=name)

        ax.set_xlabel(x_name)
        ax.set_ylabel(label)
        ax.set_title(label)
        ax.grid(True, which="both", alpha=0.3)
        if col == "real_time":
            ax.set_yscale("log")
        else:
            ax.set_ylim(bottom=0)
        if any(name for name, _ in groups):
            ax.legend(fontsize=8)
        if caches and x_name == "qubits":
            draw_cache_lines(ax, context)

    title = family
    fit = format_fit(fam)
    if fit:
        title += "   —   " + fit
    fig.suptitle("%s   (%s)" % (title, context.get("host_name", "")))
    fig.tight_layout()

    path = os.path.join(outdir, "%s.png" % family)
    fig.savefig(path, dpi=150)
    if show:
        plt.show()
    plt.close(fig)
    return path


# --------------------------------------------------------------------------
# overlay: several families on one set of axes
# --------------------------------------------------------------------------


def overlay_curves(families):
    """[(label, xs, ys)] in GB/s for every family measured against qubits.

    Families whose last argument is not a qubit count are skipped: putting
    them on shared axes would silently compare two different x meanings.
    Families that never called SetBytesProcessed() drop out too, because
    they produce no points.
    """
    scale = AXIS_LABELS[OVERLAY_METRIC][1]
    curves = []
    for family, fam in families.items():
        if not fam["arg_names"] or fam["arg_names"][-1] != OVERLAY_X:
            continue
        for name, points in series(fam):
            xs, ys = [], []
            for point in points:
                value = metric(point, "mean", OVERLAY_METRIC)
                if value is None:
                    continue
                xs.append(list(point["args"].values())[-1])
                ys.append(value / scale)
            if xs:
                label = family if not name else "%s  %s" % (family, name)
                curves.append((label, xs, ys))
    return curves


def plot_overlay(families, context, outdir, show, caches, reference):
    """Throughput of every qubit-indexed family on one axes.

    When the reference family is present a second panel expresses each curve
    as a percentage of it -- that ratio, not the absolute GB/s, is what says
    how much of the machine a kernel is actually using.

    Read the percentage panel only where the curves have flattened out: at
    very small qubit counts the reference loop is dominated by its own loop
    overhead rather than by memory, so it is not a real ceiling there.
    """
    curves = overlay_curves(families)
    if not curves:
        return None

    ceiling = None
    for label, xs, ys in curves:
        if label == reference:
            ceiling = dict(zip(xs, ys))
            break

    panels = 2 if ceiling else 1
    fig, axes = plt.subplots(1, panels, figsize=(5.5 * panels, 4.2), squeeze=False)

    ax = axes[0][0]
    for label, xs, ys in curves:
        is_reference = label == reference
        ax.plot(
            xs,
            ys,
            marker="o",
            markersize=4,
            linewidth=2.0 if is_reference else 1.5,
            linestyle="--" if is_reference else "-",
            color="black" if is_reference else None,
            label=label,
        )
    ax.set_xlabel(OVERLAY_X)
    ax.set_ylabel(AXIS_LABELS[OVERLAY_METRIC][0])
    ax.set_title("throughput")
    ax.set_ylim(bottom=0)
    ax.grid(True, which="both", alpha=0.3)
    ax.legend(fontsize=8)
    if caches:
        draw_cache_lines(ax, context)

    if ceiling:
        ax = axes[0][1]
        for label, xs, ys in curves:
            if label == reference:
                continue
            shared = [(x, y) for x, y in zip(xs, ys) if ceiling.get(x)]
            if not shared:
                continue
            ax.plot(
                [x for x, _ in shared],
                [100.0 * y / ceiling[x] for x, y in shared],
                marker="o",
                markersize=4,
                label=label,
            )
        ax.axhline(100.0, color="black", linestyle="--", linewidth=2.0)
        ax.set_xlabel(OVERLAY_X)
        ax.set_ylabel("%% of %s" % reference)
        ax.set_title("fraction of the ceiling")
        ax.set_ylim(bottom=0)
        ax.grid(True, which="both", alpha=0.3)
        ax.legend(fontsize=8)
        if caches:
            draw_cache_lines(ax, context)
    else:
        print(
            "overlay: no %s family in this run, plotting absolutes only" % reference
        )

    fig.suptitle("family comparison   (%s)" % context.get("host_name", ""))
    fig.tight_layout()

    path = os.path.join(outdir, "overlay.png")
    fig.savefig(path, dpi=150)
    if show:
        plt.show()
    plt.close(fig)
    return path


# --------------------------------------------------------------------------
# CPU vs GPU: one family measured on both backends
# --------------------------------------------------------------------------

# A family benchmarked on both backends is registered twice, once per suffix
# (BM_ghzStateCpu / BM_ghzStateGpu).  Every such pair gets one extra plot.
CPU_SUFFIX = "Cpu"
GPU_SUFFIX = "Gpu"


def backend_pairs(families):
    """[(stem, cpu_family, gpu_family)] for every stem measured on both."""
    pairs = []
    for family in families:
        if family.endswith(CPU_SUFFIX):
            stem = family[: -len(CPU_SUFFIX)]
            if stem + GPU_SUFFIX in families:
                pairs.append((stem, family, stem + GPU_SUFFIX))
    return pairs


def median_times(fam):
    """{argument values: median real_time in ns} for one family."""
    times = {}
    for point in fam["points"]:
        value = metric(point, "median", "real_time")
        if value is not None:
            times[tuple(point["args"].values())] = value
    return times


def plot_pair(stem, cpu_fam, gpu_fam, context, outdir, show):
    """Left: both backends' times.  Right: GPU speedup = CPU time / GPU time.

    Above 1 the GPU is faster; where the curve crosses 1 is the crossover.
    Medians, like the tables, so the plot and numbers.md agree.  The last
    argument is the x axis; any others are held fixed along one curve.
    """
    cpu_times = median_times(cpu_fam)
    gpu_times = median_times(gpu_fam)
    shared = sorted(set(cpu_times) & set(gpu_times))
    if not shared:
        return None

    names = cpu_fam["arg_names"][:-1]
    x_name = cpu_fam["arg_names"][-1]

    # One curve per combination of the fixed arguments (all but the last).
    curves = OrderedDict()
    for key in shared:
        curves.setdefault(key[:-1], []).append(key)

    fig, (ax_time, ax_speed) = plt.subplots(1, 2, figsize=(11.0, 4.2))
    xticks = sorted({key[-1] for key in shared})  # only sizes actually measured

    for fixed, keys in curves.items():
        fixed_label = ", ".join("%s=%s" % (n, v) for n, v in zip(names, fixed))
        xs = [key[-1] for key in keys]

        for backend, times in (("CPU", cpu_times), ("GPU", gpu_times)):
            ax_time.plot(
                xs,
                [times[key] / 1e9 for key in keys],
                marker="o",
                label=("%s  %s" % (backend, fixed_label)).strip(),
            )

        speedups = [cpu_times[key] / gpu_times[key] for key in keys]
        ax_speed.plot(xs, speedups, marker="o", label=fixed_label or None)
        for x, s in zip(xs, speedups):
            ax_speed.annotate(
                "%.1f×" % s,
                (x, s),
                textcoords="offset points",
                xytext=(0, 6),
                ha="center",
                fontsize=8,
            )

    ax_time.set_xticks(xticks)
    ax_time.set_xlabel(x_name)
    ax_time.set_ylabel("time (s)")
    ax_time.set_yscale("log")
    ax_time.set_title("time per run (median)")
    ax_time.grid(True, which="both", alpha=0.3)
    ax_time.legend(fontsize=8)

    ax_speed.axhline(1.0, color="black", linestyle="--", linewidth=1.0)
    ax_speed.set_ylim(0, ax_speed.get_ylim()[1] * 1.1)  # room for the labels
    ax_speed.set_xticks(xticks)
    ax_speed.set_xlabel(x_name)
    ax_speed.set_ylabel("CPU time / GPU time")
    ax_speed.set_title("GPU speedup (above 1 = GPU faster)")
    ax_speed.grid(True, which="both", alpha=0.3)
    if names:
        ax_speed.legend(fontsize=8)

    fig.suptitle("%s: CPU vs GPU   (%s)" % (stem, context.get("host_name", "")))
    fig.tight_layout()

    path = os.path.join(outdir, "%s_cpu_vs_gpu.png" % stem)
    fig.savefig(path, dpi=150)
    if show:
        plt.show()
    plt.close(fig)
    return path


# --------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("families", nargs="*", help="only these (default: all)")
    parser.add_argument("--results", default=DEFAULT_RESULTS)
    parser.add_argument("--outdir", default=DEFAULT_OUTDIR, help="scratch plot dir")
    parser.add_argument("--save", metavar="LABEL", help="keep this run under a label")
    parser.add_argument("--savedir", default=DEFAULT_SAVEDIR, help="where saved runs go")
    parser.add_argument("--list", action="store_true", help="summarise and exit")
    parser.add_argument("--table", action="store_true", help="print the numbers")
    parser.add_argument("--no-plot", action="store_true")
    parser.add_argument("--show", action="store_true", help="open a window")
    parser.add_argument("--caches", action="store_true", help="mark cache boundaries")
    parser.add_argument(
        "--overlay",
        action="store_true",
        help="also draw all qubit-indexed families on shared axes",
    )
    parser.add_argument(
        "--reference",
        default=DEFAULT_REFERENCE,
        help="family treated as the ceiling in the overlay",
    )
    parser.add_argument(
        "--compare",
        metavar="OLD_JSON",
        help="compare against an older run, e.g. a saved results.json",
    )
    opts = parser.parse_args()

    context, families = load(opts.results)

    if opts.families:
        missing = [f for f in opts.families if f not in families]
        if missing:
            parser.error(
                "no such family: %s (have: %s)"
                % (", ".join(missing), ", ".join(families))
            )
        families = OrderedDict((f, families[f]) for f in opts.families)

    if opts.list:
        print_list(context, families)
        return

    if opts.table:
        for family, fam in families.items():
            print_table(family, fam, context)

    if opts.save:
        outdir = make_run_dir(opts.savedir, opts.save, context)
        keep_run(opts.results, outdir)
        if opts.compare:
            # Only a baseline in its own folder has its own nsys files.
            new_folder = os.path.dirname(os.path.abspath(opts.results))
            old_folder = os.path.dirname(os.path.abspath(opts.compare))
            baseline = os.path.join(outdir, "baseline")
            keep_run(opts.compare, baseline, notes=old_folder != new_folder)
        print("keeping run in %s" % outdir)
    else:
        outdir = opts.outdir
        os.makedirs(outdir, exist_ok=True)

    report = write_numbers_report(context, families, outdir)
    print("wrote %s" % report)

    if opts.compare:
        path = compare_report(opts.compare, opts.results, families, outdir)
        print("wrote %s" % path)

    if not opts.no_plot:
        for family, fam in families.items():
            path = plot_family(family, fam, context, outdir, opts.show, opts.caches)
            if path:
                print("wrote %s" % path)
        if opts.overlay:
            path = plot_overlay(
                families, context, outdir, opts.show, opts.caches, opts.reference
            )
            if path:
                print("wrote %s" % path)

        for stem, cpu, gpu in backend_pairs(families):
            path = plot_pair(
                stem, families[cpu], families[gpu], context, outdir, opts.show
            )
            if path:
                print("wrote %s" % path)


if __name__ == "__main__":
    main()
