# qsim-cuda: A GPU-accelerated quantum state-vector simulator

[![CI](https://github.com/Skouldog/qsim-cuda/actions/workflows/ci.yml/badge.svg)](https://github.com/Skouldog/qsim-cuda/actions/workflows/ci.yml)
[![codecov](https://codecov.io/github/Skouldog/qsim-cuda/graph/badge.svg?token=U1JBSK90C2)](https://codecov.io/github/Skouldog/qsim-cuda)


This is a quantum state-vector simulator written in C++ and CUDA, measured on Kaggle's NVIDIA T4 GPU.
It calculates what a quantum computer would do on ordinary hardware by storing the quantum state as a vector. Each additional qubit doubles the memory needed, so 28 qubits already need 268 million amplitudes (2 GiB). Applying a gate means a small calculation on pairs of amplitudes, which are all independent of each other, so a GPU can process many of them at once.



- Gate kernels at 83–93% of the measured memory-bandwidth ceiling.
- 28 qubits (2 GiB state), 100 gates in 2.96 s on a T4.
- 28x over the 4-thread Kaggle CPU version in v0.3.0, then a further 2x in v0.4.0 by switching from double to float (probability error at most 3.7e-05 over 10,000 gates on 10 qubits).
- Each GPU optimization documented as hypothesis, results, interpretation and decision in the [benchmark log](docs/benchmark_log.md).

![Run time of the 100-gate random circuit against qubit count for the CPU version, GPU v0.3.0 and GPU v0.4.0](docs/img/rnd_circuit_versions.png)

*Median run times on Kaggle. The CPU and GPU v0.3.0 curves are from one session (2026-12-05), the GPU v0.4.0 curve from another (2026-12-15).*

## Features

- **State vectors:** precision can be set via CMake option `QSIM_PRECISION=float`, float is default and double is available
- **Gates:** H, X, S, Z, T, Rz and CNOT
- **Circuits:** build a list of gates, run it on a state and sample measurement outcomes
- **Backends:** CPU with OpenMP, GPU with CUDA
- **Correctness:**  Qiskit cross-check, CPU tests in CI, GPU tests run on a T4 (CI only compiles the CUDA code)

## Roadmap

- **Gate fusion:** reduces the number of traversals of our state vector by fusing matrix operations
- **Multi GPU:** use two T4 GPUs to store and calculate bigger states.

## Usage 

```cpp
#include "qsim/circuit.hpp"

qsim::VectorState state(2);
qsim::Circuit circuit;

circuit.add(qsim::gates::h(), 0);
circuit.addCnot(0, 1);

circuit.runGpu(state); // uses GPU backend, needs cuda preset

std::size_t outcome = state.sample(); // 0 or 3, each with 50% probability (Bell state)
```


In order to use the CPU backend use `circuit.run(state)`.




## Benchmarks

### [v0.4.0](https://github.com/Skouldog/qsim-cuda/tree/v0.4.0): tuned block size, single precision (latest release)

Measured on Kaggle on an NVIDIA Tesla T4 (GPU), 4 x 2000MHz (CPU), Release build.

All numbers can be found in [the benchmark log](docs/benchmark_log.md#2026-12-15---gpu-roofline).

**Memory bandwidth at 28 qubits (measured with nsys):**

| operation                 | bandwidth   | % of measured ceiling (250.75 GB/s) | % of theoretical peak (320 GB/s) |
| ------------------------- | ----------- | ----------------------------------- | -------------------------------- |
| Roofline (in-place scale) | 250.75 GB/s | 100%                                | 78.4%                            |
| Single-qubit gate kernel  | 207.49 GB/s | 82.7%                               | 64.8%                            |
| CNOT gate kernel          | 233.14 GB/s | 93.0%                               | 72.9%                            |

Copying the state from host to device reaches 4.45 GB/s, which is 28% of the PCIe 3.0 x16 peak (15.75 GB/s).

**End-to-end times for a circuit with 100 random gates (h,z,x,t,rz,cnot,s):**

| qubits | v0.3.0 (GPU) | v0.4.0 (GPU) | speedup |
| ------ | ------------ | ------------ | ------- |
| 10     | 634.62 µs    | 424.19 µs    | 1.50x   |
| 14     | 787.28 µs    | 551.47 µs    | 1.43x   |
| 18     | 5.69 ms      | 2.98 ms      | 1.91x   |
| 22     | 90.24 ms     | 43.16 ms     | 2.09x   |
| 24     | 363.53 ms    | 177.16 ms    | 2.05x   |
| 26     | 1.45 s       | 712.48 ms    | 2.03x   |
| 28     | 5.91 s       | 2.96 s       | 2.00x   |


**End-to-end times for a GHZ state (1 H + n−1 CNOTs):**

| qubits | v0.3.0 (GPU) | v0.4.0 (GPU) | speedup |
| ------ | ------------ | ------------ | ------- |
| 10     | 199.43 µs    | 196.36 µs    | 1.02x   |
| 14     | 344.06 µs    | 272.95 µs    | 1.26x   |
| 18     | 1.94 ms      | 1.20 ms      | 1.63x   |
| 22     | 35.28 ms     | 18.04 ms     | 1.96x   |
| 24     | 147.37 ms    | 74.51 ms     | 1.98x   |
| 26     | 587.11 ms    | 303.43 ms    | 1.93x   |
| 28     | 2.46 s       | 1.22 s       | 2.02x   |

*v0.3.0: double precision, block size 256, 5 repetitions (2026-12-05). v0.4.0: float, block size 64, median of 20 repetitions (2026-12-15). The two runs are from different Kaggle sessions; the same-session comparison for each change is in the benchmark log.*


<details>
<summary>Unreleased, pinned host memory: 1.5x on the GHZ state and 1.19x on the random circuit at 28 qubits</summary>

### Unreleased: pinned host memory (on main)

Measured on Kaggle on an NVIDIA Tesla T4 (GPU), Release build, single precision, median of 20 repetitions.

All numbers can be found in [the benchmark log](docs/benchmark_log.md#2026-12-28---pinned-memory).

Pinning raises the copy speed between host and device at 28 qubits from 4.51 GB/s to 7.87 GB/s including the pinning itself (raw copy: about 12.24 GB/s). The gate kernels did not change.

**End-to-end times for a circuit with 100 random gates (h,z,x,t,rz,cnot,s):**

| qubits | unpinned  | pinned    | speedup |
| ------ | --------- | --------- | ------- |
| 10     | 482.99 µs | 870.73 µs | 0.55x   |
| 14     | 573.66 µs | 899.98 µs | 0.64x   |
| 18     | 3.05 ms   | 3.20 ms   | 0.95x   |
| 22     | 43.92 ms  | 42.78 ms  | 1.03x   |
| 24     | 185.01 ms | 168.41 ms | 1.10x   |
| 26     | 745.46 ms | 661.15 ms | 1.13x   |
| 28     | 3.09 s    | 2.60 s    | 1.19x   |

**End-to-end times for a GHZ state (1 H + n−1 CNOTs):**

| qubits | unpinned  | pinned    | speedup |
| ------ | --------- | --------- | ------- |
| 10     | 217.68 µs | 648.75 µs | 0.34x   |
| 14     | 302.31 µs | 709.22 µs | 0.43x   |
| 18     | 1.31 ms   | 1.36 ms   | 0.96x   |
| 22     | 18.08 ms  | 16.23 ms  | 1.11x   |
| 24     | 76.74 ms  | 63.36 ms  | 1.21x   |
| 26     | 311.60 ms | 230.03 ms | 1.35x   |
| 28     | 1.27 s    | 842.60 ms | 1.50x   |

Pinning pays off at 22 qubits and above; for smaller states its overhead is larger than the gain. Including the pinning, copying reaches 50% of the PCIe 3.0 x16 peak (15.75 GB/s), the raw copy alone 78%.

*Both runs are from the same Kaggle session (2026-12-29), so the unpinned times differ slightly from the v0.4.0 table.*

</details>


<details>
<summary>v0.3.0, first CUDA backend: 28x over the 4-thread CPU on the random circuit</summary>

### [v0.3.0](https://github.com/Skouldog/qsim-cuda/tree/v0.3.0): CUDA-naive (old)

Measured on Kaggle on an NVIDIA Tesla T4 (GPU), 4 x 2000MHz (CPU), Release build.

All numbers can be found in [the benchmark log](docs/benchmark_log.md#2026-12-05---naive-gpu-benchmark).

**The end-to-end times for a circuit with 100 random gates (h,z,x,t,rz,cnot,s):**

| qubits | CPU time  |  GPU time  | speedup |
| ------ | --------- |  --------- |  ------- |
| 10     | 1.40 ms   |  634.62 µs |  2.2x    |
| 14     | 20.52 ms  |  787.28 µs |  26.1x   |
| 18     | 162.53 ms |  5.69 ms   |  28.6x   |
| 22     | 2.61 s    |  90.24 ms  |  28.9x   |
| 24     | 10.50 s   |  363.53 ms |  28.9x   |
| 26     | 41.88 s   |  1.45 s    |  28.9x   |
| 28     | 167.92 s  |  5.91 s    |  28.4x   |


**A GHZ state (1 H + n−1 CNOTs) gains much less:**

| qubits | CPU time  | GPU time  | speedup |
| ------ | --------- | --------- | ------- |
| 10     | 37.42 µs  | 199.43 µs | 0.2x    |
| 14     | 453.89 µs | 344.06 µs | 1.3x    |
| 18     | 4.13 ms   | 1.94 ms   | 2.1x    |
| 22     | 79.42 ms  | 35.28 ms  | 2.3x    |
| 24     | 350.59 ms | 147.37 ms | 2.4x    |
| 26     | 1.47 s    | 587.11 ms | 2.5x    |
| 28     | 6.15 s    | 2.46 s    | 2.5x    |


This is because the GHZ state mainly consists of CNOT gates, which only experience an 8.4x speed increase and because copying the state to and from the GPU takes a long time compared to the gate operations (77% of the GPU time). More in [why GHZ gets 2.5x](docs/benchmark_log.md#why-ghz-gets-25x-and-random-28x).

**Memory bandwidth at 28 qubits (measured with nsys):**

| operation                | bandwidth   | peak                        | % of peak |
| ------------------------ | ----------- | --------------------------- | --------- |
| Single-qubit gate kernel | 202.69 GB/s | 320 GB/s (GPU memory)       | 63%       |
| CNOT gate kernel         | 228.33 GB/s | 320 GB/s (GPU memory)       | 71%       |
| Copy host → device       | 4.3 GB/s    | 15.75 GB/s (PCIe 3.0 x16)   | 27%       |

</details>


<details>
<summary>v0.2.0, OpenMP multithreading: up to 4.7x over v0.1.0 on the H gate</summary>


### [v0.2.0](https://github.com/Skouldog/qsim-cuda/tree/v0.2.0): multithreaded (old)

Measured on an Intel Core Ultra 7 258V laptop (4 P + 4 E cores), g++ 15.2, Release build.
All tables use **ns/iter** = time per amplitude pair, lower is better.
The exact hardware and numbers can be seen at [the benchmark log](docs/benchmark_log.md).

| qubits | H ns/iter | H speed-up | CNOT ns/iter | CNOT speed-up |
| ------ | --------- | ---------- | ------------ | ------------- |
| 16     | 0.95      | 3.1x       | 0.50         | 1.1x          |
| 20     | 0.71      | 4.7x       | 0.40         | 2.3x          |
| 24     | 0.90      | 4.3x       | 0.76         | 2.4x          |

*"speed-up" is relative to the v0.1.0 implementation (below). Small states under 15 qubits are run single-threaded, so they are not shown. OpenMP introduces a slow-down for our single-core path, which makes small states slower than v0.1.0. We ignore this, since our focus is on large states.*



Total call time for one operation on a 24-qubit state. 

| Gate          | Time (total) |
| ------------- | ------------ |
| CNOT gate     | 6.40 ms      |
| single H gate | 7.52 ms      |
| GHZ state     | 104.98 ms    |


</details>


<details>
<summary>v0.1.0, single-core baseline</summary>

### [v0.1.0](https://github.com/Skouldog/qsim-cuda/tree/v0.1.0): single core (old)


| qubits | H ns/iter | CNOT ns/iter | H / CNOT |
| ------ | --------- | ------------ | -------- |
| 8      | 2.94      | 0.61         | 4.8x     |
| 12     | 2.91      | 0.56         | 5.2x     |
| 16     | 2.92      | 0.57         | 5.1x     |
| 20     | 3.35      | 0.93         | 3.6x     |
| 24     | 3.86      | 1.85         | 2.1x     |



*CNOT is faster because it only swaps two amplitudes, skipping pairs whose control bit is zero. The H gate does a 2x2 matrix multiply on every pair. The speed difference gets smaller with bigger states, since they both start to get limited by memory bandwidth.*


</details>



## Build, test and reproducibility

Important: To build this library you need CMake >= 3.25 and C++20.
We also use GoogleTest, GoogleBenchmark and nlohmann/json, which get automatically fetched. This requires internet.
We also use OpenMP to manage our multi-threading, which defaults to single core if it is not found.
Amplitudes are stored as float by default. For double precision, use the `debug-double` / `release-double` presets, or configure with `-DQSIM_PRECISION=double`.


### Build and test

```bash
cmake --preset debug-float
cmake --build --preset debug-float
ctest --preset debug-float
```

### Release build

```bash
cmake --preset release-float
cmake --build --preset release-float
```


Run the demo, which prepares a 3-qubit GHZ state and samples it 10,000 times:

```bash
./build/release-float/qsim_cli
```

```
GHZ state on 3 qubits, 10000 samples
000: 5023
111: 4977
```

### Run benchmarks

Builds `qsim_bench` and runs it, writing `benchmarks/results/latest.json`.

```bash
cmake --preset benchmark
cmake --build --preset benchmark --target bench
```

### GPU build (CUDA)

The GPU backend is optional and turned off by default, so the builds above work without CUDA.
To build it, you need an NVIDIA GPU and the CUDA toolkit (`nvcc`). We run it on Kaggle's NVIDIA Tesla T4.

The CUDA presets compile for the T4 (`CMAKE_CUDA_ARCHITECTURES` = 75 in `CMakePresets.json`).
For a different GPU, change this to your card's compute capability without the dot (e.g. 8.6 → 86).

```bash
cmake --preset cuda
cmake --build --preset cuda
ctest --preset cuda
```

`ctest --preset cuda` runs both the CPU and the GPU tests.

### Run GPU benchmarks

Builds `qsim_bench` and runs only the GPU benchmarks, writing `benchmarks/results/latest.json`.
This is the same file `bench` writes, so it overwrites those results.

```bash
cmake --preset benchmark-cuda
cmake --build --preset benchmark-cuda --target bench-gpu
``` 



## License

Released under the [MIT License](LICENSE).
