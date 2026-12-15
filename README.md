# qsim-cuda: A GPU-accelerated quantum state-vector simulator — GPU baseline stage

[![CI](https://github.com/Skouldog/qsim-cuda/actions/workflows/ci.yml/badge.svg)](https://github.com/Skouldog/qsim-cuda/actions/workflows/ci.yml)
[![codecov](https://codecov.io/github/Skouldog/qsim-cuda/graph/badge.svg?token=U1JBSK90C2)](https://codecov.io/github/Skouldog/qsim-cuda)


The goal is to build a quantum state-vector simulator and optimize speed by using the CUDA API. The current version is a naive GPU implementation (CUDA). We reach around 63-71% peak bandwidth for our single-qubit-gate and CNOT-gate kernels (320 GB/s).


---

## Status

Currently, we can create vector states and use basic single-qubit gates, CNOT gate and Circuits (consisting of said gates), to manipulate the states. We can sample measurement outcomes. 
This vector simulation is run on an NVIDIA T4 and cross-checked against the Qiskit library to ensure correctness. 
The next step is optimizing our GPU implementation to increase operation speed.


---


## Benchmarks



### [v0.3.0](https://github.com/Skouldog/qsim-cuda/tree/v0.3.0): CUDA-naive (current)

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





### [v0.1.0](https://github.com/Skouldog/qsim-cuda/tree/v0.1.0): single core (old)


| qubits | H ns/iter | CNOT ns/iter | H / CNOT |
| ------ | --------- | ------------ | -------- |
| 8      | 2.94      | 0.61         | 4.8x     |
| 12     | 2.91      | 0.56         | 5.2x     |
| 16     | 2.92      | 0.57         | 5.1x     |
| 20     | 3.35      | 0.93         | 3.6x     |
| 24     | 3.86      | 1.85         | 2.1x     |



*CNOT is faster because it only swaps two amplitudes, skipping pairs whose control bit is zero. The H gate does a 2x2 matrix multiply on every pair. The speed difference gets smaller with bigger states, since they both start to get limited by memory bandwidth.*



---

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

Builds `qsim_bench` with the GPU benchmarks and runs the CPU vs GPU comparison, writing `benchmarks/results/latest.json`.
This is the same file `bench` writes, so it overwrites those results.

```bash
cmake --preset benchmark-cuda
cmake --build --preset benchmark-cuda --target bench-gpu
``` 

---


## License

The license is MIT
