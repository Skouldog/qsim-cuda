"""Compare the float and double runs of the error benchmark.

    ./.venv/bin/python scripts/compare_error.py
    ./.venv/bin/python scripts/compare_error.py --show
    ./.venv/bin/python scripts/compare_error.py --float A.txt --double B.txt --out C.png

Reads the two files written by the `bench-error` target, one from the Debug
preset and one from Debug Float.  Both builds use the same seed, so line N of
both files comes from the same circuit after the same gates.  The double run
is the reference: its own rounding error (~1e-16) is about nine orders of
magnitude below float's (~1e-7).

For every gate it computes the absolute error |p_float - p_double| of the
measured probability, prints a summary and plots the error against the
number of gates applied.  Run it from the project root.
"""

import argparse
import sys

import matplotlib.pyplot as plt
import numpy as np

DEFAULT_DOUBLE = "benchmarks/results/probabilities-double.txt"
DEFAULT_FLOAT = "benchmarks/results/probabilities-float.txt"
DEFAULT_OUT = "benchmarks/results/error-float-vs-double.png"

# Distance from 1.0 to the next representable float (2^-23): the size of one
# rounding step for numbers around 1, drawn as a reference line.
FLOAT_EPS = np.finfo(np.float32).eps


def load(path):
    """Return (header, gate numbers, probabilities) of one output file."""
    with open(path) as f:
        header = f.readline().strip()
        gates = []
        probs = []
        for line in f:
            line = line.strip()
            if not line:
                continue
            # e.g. "Gate Number: 17;0.49999998211860657"
            label, value = line.split(";")
            gates.append(int(label.split(":")[1]))
            probs.append(float(value))
    return header, gates, np.array(probs)


def without_zeros(values):
    """A log axis cannot show 0: turn zeros into gaps in the line."""
    return np.where(values > 0, values, np.nan)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--double", default=DEFAULT_DOUBLE, help="reference run")
    parser.add_argument("--float", default=DEFAULT_FLOAT, help="measured run")
    parser.add_argument("--out", default=DEFAULT_OUT, help="where the plot goes")
    parser.add_argument("--show", action="store_true", help="open a window")
    opts = parser.parse_args()

    header_d, gates_d, p_double = load(opts.double)
    header_f, gates_f, p_float = load(opts.float)

    # Only lines from the same circuit may be compared.
    if header_d != header_f or gates_d != gates_f:
        sys.exit("the files are not from the same run: header or gate numbers differ")

    error = np.abs(p_float - p_double)
    # gateCount in error_bench.cpp is 0 after the first gate.
    applied = np.array(gates_d) + 1
    worst = int(np.argmax(error))

    print(header_d)
    print(f"gates compared:        {len(error)}")
    print(f"exactly equal:         {int(np.sum(error == 0))}")
    print(f"max |error|:           {error[worst]:.3e} (after {applied[worst]} gates)")
    print(f"median |error|:        {np.median(error):.3e}")
    print(f"error after last gate: {error[-1]:.3e}")
    print(f"float epsilon:         {FLOAT_EPS:.3e}")

    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.plot(applied, without_zeros(error), linewidth=0.5,
            label="|p_float - p_double|")
    ax.plot(applied, without_zeros(np.maximum.accumulate(error)),
            label="running maximum")
    ax.axhline(FLOAT_EPS, color="grey", linestyle="--", label="float epsilon")
    ax.set_yscale("log")
    ax.set_xlabel("gates applied")
    ax.set_ylabel("absolute error of P(target qubit = 1)")
    ax.set_title(header_d.replace(";", ", "))
    ax.legend()
    fig.tight_layout()
    fig.savefig(opts.out, dpi=150)
    print(f"plot:                  {opts.out}")

    if opts.show:
        plt.show()
    plt.close(fig)


if __name__ == "__main__":
    main()
