# Benchmark Log

This log will document every benchmark run. It acts as a basis for further optimizations, showing areas worth improving and their effectiveness.

- [Setup](#setup)
  - [System Specs](#system-specs)
  - [Methodology](#methodology)
    - [Correctness](#correctness)
    - [Benchmarking](#benchmarking)
- [Hardware Rooflines](#hardware-rooflines)
  - [Theoretical Limits](#theoretical-limits)
  - [Practical Limits](#practical-limits)
    - [Multicore Limits](#multicore-limits)
    - [Single core Limits](#single-core-limits)
    - [Predicted vs measured cache transitions](#predicted-vs-measured-cache-transitions)
- [2026-07-28 - CPU baseline (naive)](#2026-07-28---cpu-baseline-naive)
  - [Limitations](#limitations)
  - [Results](#results)
    - [Headline Numbers](#headline-numbers)
    - [Single Qubit Gate](#single-qubit-gate)
    - [CNOT Gate](#cnot-gate)
    - [GHZ State](#ghz-state)
    - [One-off benchmarks](#one-off-benchmarks)
  - [Conclusion](#conclusion)
    - [Cost Model](#cost-model)
  - [Improvements](#improvements)
    - [Improving Performance](#improving-performance)
    - [Improving Methodology](#improving-methodology)
  - [Reproduction of this Benchmark](#reproduction-of-this-benchmark)
    - [What has to match for the numbers to be comparable](#what-has-to-match-for-the-numbers-to-be-comparable)
- [2026-10-23 - CPU OpenMP Sweep](#2026-10-23---cpu-openmp-sweep)
  - [Increasing number of performance cores](#increasing-number-of-performance-cores)
    - [Small states](#small-states)
  - [Eco cores](#eco-cores)
  - [Guard Clause](#guard-clause)
- [2026-10-28 - CPU OpenMP with guard clause](#2026-10-28---cpu-openmp-with-guard-clause)
- [2026-12-05 - Naive GPU Benchmark](#2026-12-05---naive-gpu-benchmark)
  - [Setup](#setup-1)
  - [CPU-GPU Crossover](#cpu-gpu-crossover)
  - [End-to-end speedup](#end-to-end-speedup)
  - [Where the GPU time goes (nsys, 28 qubits)](#where-the-gpu-time-goes-nsys-28-qubits)
  - [Kernels are memory bound](#kernels-are-memory-bound)
  - [Why GHZ gets 2.5x and random 28x](#why-ghz-gets-25x-and-random-28x)
  - [Future](#future)
- [2026-12-08 - Block Size Sweep GPU](#2026-12-08---block-size-sweep-gpu)
  - [TL;DR](#tldr)
  - [Hypothesis](#hypothesis)
  - [Change](#change)
  - [Setup](#setup-2)
  - [Results](#results-1)
  - [Interpretation](#interpretation)
  - [Decision](#decision)
  - [What's next](#whats-next)
- [2026-12-10 - Float vs Double GPU](#2026-12-10---float-vs-double-gpu)
  - [TL;DR](#tldr-1)
  - [Hypothesis](#hypothesis-1)
  - [Change](#change-1)
  - [Setup](#setup-3)
  - [Results](#results-2)
  - [Interpretation](#interpretation-1)
  - [Decision](#decision-1)
- [2026-12-15 - GPU Roofline](#2026-12-15---gpu-roofline)
  - [TL;DR](#tldr-2)
  - [Hypothesis](#hypothesis-2)
  - [Change](#change-2)
  - [Setup](#setup-4)
  - [Results](#results-3)
  - [Interpretation](#interpretation-2)
  - [Limitations](#limitations-1)
  - [Decision](#decision-2)
- [2026-12-28 - Pinned Memory](#2026-12-28---pinned-memory)
  - [TL;DR](#tldr-3)
  - [Hypothesis](#hypothesis-3)
  - [Change](#change-3)
  - [Setup](#setup-5)
  - [Results](#results-4)
  - [Interpretation](#interpretation-3)
  - [Decision](#decision-3)


## Setup 

### System Specs

All the CPU benchmarks are run on a laptop with the listed specs. 

- machine: "tom-Yoga-7-2-in-1-14ILL10"
- CPU: Intel(R) Core(TM) Ultra 7 258V, 8 Cores
    - "mhz_per_cpu": 4700
    - "cpu_scaling_enabled": true
    - Caches (on performance core):
        - L1d: 48K    
        - L1i: 64K   
        - L2: 2.5M     
        - L3: 12M     
- RAM: 32 GiB LPDDR5X-8533, 128-bit bus.
- compiler: g++ (Ubuntu 15.2.0-16ubuntu1) 15.2.0  
- build type: Release
- build flags: -O3 -DNDEBUG
- benchmark library: google/benchmark v1.9.2

### Methodology

#### Correctness

We use unit tests with the `googletest` harness to ensure correctness of single functions and the Qiskit library to cross-check our end-to-end calculations.
 

#### Benchmarking 

There are 5 benchmarking families, all exclude state and circuit construction – shifting the focus towards arithmetic and memory transfers.
The families are defined as follows:

 - Single qubit gate: Runs H gate on |0…0> state
 - CNOT qubit gate: Runs CNOT gate on |0…0> state
 - GHZ state: Runs H gate and then n-1 CNOT gates on |0…0> state
 - Get Pair Indices: Calculates pair indices from pair numbers
 - Single Qubit Gate Target Sweep: Applies H gate on different target qubits.

There is a sixth family, the roofline test, which we use to get a realistic hardware limit for the device the tests run on. 


Each family is run 5 times to get a more accurate result and rule out extreme outliers.

All families count 32 bytes of traffic for every amplitude a gate updates: 

16 bytes read + 16 bytes written, one `complex<double>` in each direction. 

The single-qubit gate updates all 2ⁿ amplitudes and is therefore charged 32·2ⁿ bytes per call.

The CNOT gate only updates the half of the state where the control bit is set, so the same rule gives it 32·2ⁿ⁻¹ = 16·2ⁿ. 

GHZ is charged one H gate plus n-1 CNOT gates: 32·2ⁿ + (n-1) · 32 · 2ⁿ⁻¹ = 16 · 2ⁿ · (n+1)


The rule is consistent, so GB/s measures useful throughput within a family. But it is not a speed comparison between families: 


`google/benchmark` does not measure bytes processed, we declare them, and CNOT is charged half the bytes of the H gate for the same number of loop iterations, so its GB/s understates it by 2x.

To compare across families we will use the time, per loop iteration, instead.

The exact numbers can be found in the [numbers.md](../benchmarks/results/2026-07-28-cpu-baseline-naive/numbers.md) of each respective benchmark.

## Hardware Rooflines


### Theoretical Limits

Source: Intel spec sheet for [Intel(R) Core(TM) Ultra 7 258V, 8 Cores](https://www.intel.com/content/www/us/en/products/sku/240957/intel-core-ultra-7-processor-258v-12m-cache-up-to-4-80-ghz/specifications.html)

As a reminder: 

> - Caches (on performance core):
>      - L1d: 48K    
>      - L1i: 64K   
>      - L2: 2.5M     
>      - L3: 12M 
> - maximum bandwidth = **136.528 GB/s**
> - Vector size: 2^n · 16 Bytes


maximum bandwidth = DRAM bandwidth * bus width / 8 / 1000

maximum bandwidth = 8533 MT/s * 128 bit bus width / 8 / 1000 = **136.528 GB/s**

Looking at our state representation – a vector of `complex<double>` – each amplitude requires 16 bytes, therefore our n-qubit state will grow to size 2^n · 16 bytes. 

Knowing this size we can now compute where our vector should fit in.

Hypothesis: 

L1 = 48KiB = 48 * 1024 = 49152 bytes

 Solve: 
 2^n * 16 = 49152 for n 

 -> n = 11.5 

 All states with 11 qubits or fewer should fit in our L1 cache.

 Likewise:

 L2 -> n = 17.3 

 L3 -> n = 19.6

DRAM (32GiB) -> n = 31

This is a theoretical number since the OS itself needs DRAM and would not be able to spend all resources to just hold the state.

### Practical Limits 

#### Multicore Limits

Using Intel's Memory Latency Checker (MLC) we get a practical limit for read-write operation (multi-core) of 
1:1 reads-writes : 97.67 GB/s

Still shy of our theoretical 136.528 GB/s, but nobody expects to hit the theoretical roofline.


#### Single core Limits

To have a roofline for this exact machine all benchmarks are also compared to a simple arithmetic function. 
We read the state, multiply by a double and write back to the amplitudes. This is one of the most rudimentary operations and should provide a good roofline for our hardware.

 ![Roofline Benchmark](../benchmarks/results/2026-07-28-cpu-baseline-naive/BM_roofline.png "Loop Iterating over a state with read and write")

Observation:

Our processed data per second is far from the theoretical bandwidth, strangely enough in both directions.

Explanation: 

**Overprocessing (qubits 2-14):**

The memory bandwidth limit is calculated for DRAM. Since the states are so small they can fit entirely into the L3 cache or lower, the theoretical DRAM limit does not apply.

**Heavy underprocessing (qubits 20+):**

One possible explanation is that we operate our function on one single core, which is not able to fill the whole memory bandwidth. 
This could be solved/improved with a multi-core implementation. (This will be the focus of the CUDA backend.)


Observation:

Another noteworthy anomaly is the irregular curve from qubit sizes 2 to 10. 

Explanation:

This is likely caused by the overhead from the loop and `google/benchmark` measuring methods. 




#### Predicted vs measured cache transitions

More interestingly, our predicted performance drops happen later than anticipated. 

| Cache Switch (from/to) | Predicted Drop | Actual Drop |
| ---------------------- | -------------- | ----------- |
| L1->L2                 | 11.5 (12)      | 14          |
| L2->L3                 | 17.3 (18)      | 18          |
| L3->DRAM               | 19.6 (20)      | 21          |

Possible Explanation: 

The original hypothesis assumed that as soon as the state does not fit in one cache the whole state gets transferred to the next higher level. The data suggests otherwise. 
The state partially fits in a cache level, which results in only partial cache misses. This creates a somewhat gradual performance decrease until the majority of the state lives in the next cache.

Keep in mind:

L2 and L3 are unified caches, so the instructions from our `google/benchmark` loop will also occupy space. 

More importantly, the L3 cache is shared among all 4 performance cores, meaning the OS and outside applications could occupy space as well, leaving less for the state. 







## 2026-07-28 - CPU baseline (naive)

The exact numbers can be found in the [numbers.md](../benchmarks/results/2026-07-28-cpu-baseline-naive/numbers.md).


>git sha: 16f529f
>
>date: 2026-07-28 10:08

This is the first naive CPU implementation without further optimization. It runs the simulator on a single performance core and uses `complex<double>` to store values.
The machine has `cpu_scaling` enabled, but each family is run 5 times with a median coefficient of variation of 0.41%, the max CV being 2.56%, showing the effect of the scaling is negligible noise. 

### Limitations

Before looking at our numbers we need to outline the limitations of this benchmark:
 - single laptop
 - `cpu_scaling` on
 - 4.7 GHz is nominal so cycle counts are approximate
 - one pinned core
 - single compiler
 - target 0 in the main tables, which the sweep shows is the slowest target in DRAM
 - H is the only single-qubit gate measured
 - input is |0…0> (does not matter since the loops are data-independent and do not rely on the previous loop)

 Because of this we will never have a true 1:1 reproducible run, but the averages are enough to show and recognize performance issues.

### Results

#### Headline Numbers


| family         | in-cache plateau (11 qubits)                          | DRAM (24 qubits)                                    |
| -------------- | ----------------------------------------------------- | --------------------------------------------------- |
| roofline       | 159.49 GB/s <br>0.20 ns/iter <br>0.94 cycles/iter     | 36.86 GB/s <br> 0.87 ns/iter<br> 4.08 cycles/iter   |
| single qubit H | 22.03 GB/s<br> 2.91 ns/iter<br> 13.66 cycles/iter     | 16.57 GB/s <br> 3.86 ns/iter <br> 18.16 cycles/iter |
| CNOT           | 57.88 GB/s  <br> 0.55 ns/iter <br>   2.60 cycles/iter | 17.34 GB/s <br> 1.85 ns/iter <br> 8.68 cycles/iter  |
| GHZ            | 44.04 GB/s  <br> 0.79 ns/iter  <br> 3.73 cycles/iter  | 22.53 GB/s <br> 1.48 ns/iter <br> 6.95 cycles/iter  |



#### Single Qubit Gate

![Single Qubit Gate](../benchmarks/results/2026-07-28-cpu-baseline-naive/BM_applySingleQubitGate.png "CPU Naive Single Qubit Gate Benchmarks")

Observation:

Throughout L1 to L3 cache the throughput seems stable, which suggests that the function is compute-bound rather than memory-bound. It is up to 7.2x slower than our roofline function.


Interestingly enough there is a steep drop between the 20 and 21 qubit mark, which is likely due to the relocation of the state to DRAM. 

 We can tell from the roofline plot that our memory bound is at roughly 36.86 GB/s and the compute bound for the single-qubit gate lies at roughly 22 GB/s. 
Why is the current throughput 16 GB/s instead of 22 GB/s, at high qubit counts?
<details><summary>Roofline plot</summary>

![Roofline](../benchmarks/results/2026-07-28-cpu-baseline-naive/BM_roofline.png)

</details> <br>


Explanation:

We are experiencing memory stalls. 
Our prefetching is not able to provide cache lines fast enough, causing stalls, and since the DRAM latency is too high it cannot be hidden: the memory is not fast enough to keep the core constantly fed with information. It is not purely memory-bound though, we also experience a compute bottleneck. Instead of having one specific bound we experience an interplay between compute and memory bounds, where the CPU keeps waiting for memory to finish the loading operations and the memory keeps waiting for the computations to finish.




#### CNOT Gate

![CNOT Qubit Gate](../benchmarks/results/2026-07-28-cpu-baseline-naive/BM_applyCnotGate.png "CPU Naive CNOT Qubit Gate Benchmarks")


Observation:
1. Again we are compute-bound in L1 and L2 cache. Here the performance degradation happens earlier, as the throughput already starts to decrease in the transition to L3 cache and onwards. 

2. One strange observation is the higher throughput of the CNOT gate compared to our single-qubit gate (2.6x higher in GB/s and 5.2x faster per pair, two numbers because of the different declared bytes). The seemingly more complex CNOT gate costs apparently less than our single-qubit gate. 
For a fair comparison we will look at the time it took for one pair to be calculated. <br>
At 24 qubits this advantage collapses to 2.1x. 


| qubits | H ns/pair | CNOT ns/pair | H / CNOT |
| ------ | --------- | ------------ | -------- |
| 8      | 2.94      | 0.61         | 4.8x     |
| 12     | 2.91      | 0.56         | 5.2x     |
| 16     | 2.92      | 0.57         | 5.1x     |
| 20     | 3.35      | 0.93         | 3.6x     |
| 24     | 3.86      | 1.85         | 2.1x     |

Explanation: 
1. The drop probably stems from the same cause as in our single-qubit gate. The high latencies cannot be hidden by our CPU anymore. Since our operational speed is a lot higher than with the single-qubit gate, this happens one memory stage earlier and is visible even with the L3 cache. We are not able to prefetch enough lines to hide our latencies. 

2. Looking closer at our functions, the speed difference is quite obvious. Being made up by branching logic, the CNOT gates eliminate half of the operations. The remaining operations are amplitude swaps without any computations – which are minimal compared to the heavy matrix arithmetic in our single-qubit gate. 
The drop in the performance advantage from 5.1x to 2.1x is probably caused by the fact that both functions experience heavy stalls and have to wait on the DRAM.
This performance difference might be worth looking at after the GPU optimization, since with the single-qubit gate we will be able to compute in parallel whereas the branch will become a mask. So my intuition would suggest that in the GPU version the single-qubit gate will surpass our CNOT gate in performance. 

#### GHZ State

![GHZ State](../benchmarks/results/2026-07-28-cpu-baseline-naive/BM_ghzState.png "CPU Naive GHZ State Benchmarks")

Observation: performance ramps up logarithmically to a peak of 46.15 GB/s at 16 qubits, starts to fall from 17 qubits and flattens at roughly 22 GB/s from 22 qubits. 
A GHZ circuit is one H gate followed by n-1 CNOT gates, so asymptotically it should behave like the CNOT benchmark. It does not: in cache it is 18% slower (46.15 GB/s vs. 56.19 GB/s at 16 qubits) and in DRAM it is actually faster than our raw CNOT gate operation (22.53 GB/s vs. 17.34 GB/s).



Hypothesis: 
The general performance drop – in the lower qubits – could stem from our circuit object overhead. It runs each gate as an `Operation` in a list, which could incur overhead that we did not have when we benchmarked the raw function. 

Test: 
Looking at our numbers we can compare the 18% and evaluate overhead vs. the single H gate slowing us down. 

|                       |                |
| --------------------- | -------------- |
| GHZ call at 16 qubits | 386237.7371 ns |
| CNOT gate             | 18663.4173 ns  |
| single H gate         | 95527.2835 ns  |
| Raw GHZ time          | 375478.543 ns  |
| Slowdown              | 10759.1941 ns  |

Raw GHZ time = H + CNOT * (n-1) <br>
Slowdown = GHZ call - raw GHZ time

So we have residuals (overhead, cache misses) slowing us down by 10759.2 ns or 3%. 
This is minimal and clarifies the 18% from earlier. The logarithmic ramp-up is not coming from our circuit overhead but it is the slow H gate showing a bigger impact when there are fewer CNOT gates.
The 3% is minimal and does not warrant further improvement for now.

Observation: 

By far the most interesting observation is the fact that our GHZ is faster than our CNOT function for high qubits. This is extremely unintuitive, since it is more complex and should be slower with all the overheads. 

Possible Explanation:
This speed-up could be related to target bits. With our CNOT gate we always took the same control and target bits, 0 and 1 respectively. Our GHZ state takes i, i+1 as control and target, increasing the distance between the indices in a pair. 



#### One-off benchmarks

There are two benchmarks which we introduce now but will not elaborate on in future benchmarks, for the sake of avoiding redundancy.

##### GetPairIndices

![Get Pair Indices](../benchmarks/results/2026-07-28-cpu-baseline-naive/BM_getPairIndices.png "CPU Naive Get Pair indices Benchmarks")

The function is, as expected, stable.
We operate directly through bit modifications and without branches. Thanks to the bit operations we do not see a performance degradation for pairs which are far apart (e.g., 1 and 2^n - 1).

Importantly, we cannot look at the speed since the function is seemingly harness-bound. 
Looking at numbers.md we can see that we hover at roughly 3.70 cycles/iter. (The small fluctuations stem from the `google/benchmark` overhead, timing and loop setup – the effect on the measurement becomes smaller with more iterations).
We now compare this data with the CNOT gate function:

| GetPairIndices   | CNOT gate (8 qubits) |
| ---------------- | -------------------- |
| 3.70 cycles/iter | 2.85 cycles/iter     |

This is a contradiction since CNOT calculates pair indices, reads the values of the amplitudes and writes back to them and should therefore take more cycles than our pure function.

Explanation: 
`getPairIndices` is a pure function which reads input, computes and just returns a value, without changing any variables of our code. 
Since we are doing an isolated test and the value never gets used, the compiler will treat the code as dead. To combat this we used the `DoNotOptimize` function, which explicitly forces the function to execute. This does not resemble our real workflow since the compiler would be able to optimize and inline the function, calling it while waiting for loads or stores. 

So the important insight is that `getPairIndices` is harness-bound at the moment, and we cannot measure future improvements. 


##### Apply Single Qubit Gate Target Sweep

![Apply Single Qubit Gate Target Sweep](../benchmarks/results/2026-07-28-cpu-baseline-naive/BM_applySingleQubitGateTargetSweep.png "CPU Naive Apply Single Qubit Gate Target Sweep Benchmarks")

Setup: This benchmark builds various states of different sizes and checks whether different target bits influence the operation speed. 

Original Hypothesis: <br>
Yes, there will be an influence.<br> 
> High target bit -> amplitudes further apart in memory -> two accesses -> to separate cache lines.<br>

Since the amplitudes do not lie next to each other in memory, we cannot access them with one cache line, needing two, which reduces our speed since we have to wait until both arrive.

Observation: <br>
The original hypothesis is inverted. The further apart in memory the amplitudes are, the faster the function goes. We can see that for a 24-qubit state with target bit 0 we get 16.57 GB/s. After we increase the target bit to 10 and higher this recovery plateaus at 20.7 GB/s vs. the 22.0 in-cache bound — 94%. We are approaching our in-cache compute bound.
This effect could already be seen in the GHZ state test. It performed faster than the raw CNOT test for the same reason: our bits become further apart with later CNOT gates.

Possible Explanation:<br>
The processor prefetches amplitudes to queue them to be processed. If the pairs are next to each other the processor will use one stream to prefetch cache lines. If we have two far-apart pairs the processor will use parallel memory access, using two streams for prefetching, essentially doubling our lines in flight and hiding the DRAM latency. 


### Conclusion

#### Cost Model 


| qubits       | BM_Roofline         | BM_applyCnotGate     | BM_applySingleQubitGate |
| ------------ | ------------------- | -------------------- | ----------------------- |
| 8 (in-cache) | 1.07 cycles per amp | 2.85 cycles per pair | 13.84 cycles per pair   |
| 24 (DRAM)    | 4.08 cycles per amp | 8.68 cycles per pair | 18.16 cycles per pair   |
| DRAM tax     | +3.01 per amp       | +5.83 per pair       | +4.32 per pair          |


- Roofline: touching an amplitude
- CNOT: index calculations, branch and swap. +1.78 cycles per pair.
  CNOT only touches pairs where the control bit is set to 1, half the amps of our state but then reads and writes so it will change half of the amps but does two operations on them, so the total is 1 amp on average which makes the comparison 1:1 per state with the roofline.
- H Gate: Same index same writing but matrix operation. +10.99 cycles per pair.


Roofline states the tax for moving from cache to DRAM is +3.01 cycles per amp. Looking at the CNOT gate we get 5.83 per pair. 
In both methods we pull the same number of cache lines, have the same traffic and pay the same total DRAM tax. The roofline spreads this tax over four iterations per line (one amplitude each), CNOT over two (one pair each, one of them skipped), so the per-iteration tax reads 2x.
Interestingly the single-qubit gate only increases by +4.32, the long calculations are able to hide the memory slowdown. The function keeps calculating while new pairs are slowly moved through memory. This is not a clear compute-bound but a mix of both, whereas the roofline and CNOT gate are purely memory bound at 24 qubits.



### Improvements

#### Improving Performance 

The most extreme performance gain would be achieved by enabling more cores. We are nowhere near our maximum memory bandwidth and should be able to at least double our performance here. 

Afterward, it would be worth seeing if we can remove arithmetic bottlenecks, since we tend to be compute-bound rather than memory-bound. 
Lastly, we should look closer into our prefetching and cache misses to hide DRAM latencies. 
Our focus should be the single-qubit operations, since the matrix calculations seem to slow us down the most. 


#### Improving Methodology 

The benchmark for the H gate is currently a bit of a black box, 
so for future benchmarks it is worth adding: 
- SingleQubitGate-Index Only: load both amplitudes, read and write back but without any math. With this we can calculate: Full H Gate - Index = arithmetic costs.

- SingleQubitGate-Sequential Index: use a loop to go through the indices and compute sequentially without the `getPairIndices` function. This will measure our `getPairIndices` cost in context.


### Reproduction of this Benchmark 

Prerequisites: Linux (the run is pinned with `taskset`, from util-linux), a C++20
compiler, CMake >= 3.25, Python 3, and network access on the first configure —
googletest, nlohmann/json and google/benchmark are all fetched by FetchContent at
pinned versions.

1. Python environment, needed only for the plots:

       python3 -m venv .venv
       .venv/bin/pip install -r requirements.txt

2. Configure Release once, with benchmarks enabled. Without `QSIM_BENCHMARK=ON` the
   `bench` target does not exist at all:

       cmake --preset benchmark

3. Build and run. Writes `benchmarks/results/latest.json`:

       cmake --build --preset benchmark --target bench

4. Plot, and keep the run under a label:

       .venv/bin/python scripts/plot_benchmarks.py --overlay --caches --save cpu-baseline-naive

   This creates `benchmarks/results/<date>-<label>/` holding a copy of the JSON, the `numbers.md`
   and every plot used in this document. The date comes from the JSON's own
   context block rather than from the clock, so re-plotting an old run still
   files it under the day it was measured.

`latest.json` and `latest/` are gitignored; only labeled runs are committed.

#### What has to match for the numbers to be comparable

The `bench` target pins to CPU 3 with `taskset -c 3`. On this machine CPUs 0-3
are P-cores (4.7 GHz, 2.5 MB private L2) and CPUs 4-7 are LPE-cores (3.7 GHz,
4 MB shared), so which core the scheduler picks changes both the clock and the
cache, and unpinned runs are not comparable. **On any other machine that
number means something different and must be changed.**

The rest of this run: 5 repetitions, aggregates only, Release (-O3 -DNDEBUG),
g++ 15.2.0, google/benchmark v1.9.2, and cpu_scaling_enabled was true (median CV
0.41%, which does not move the numbers materially). The `context` block inside
`results.json` next to the plots is the authoritative record — host, date, and cache sizes all come from there, not from this document.




## 2026-10-23 - CPU OpenMP Sweep

git sha: 1d9b80b9798afe3c52b3bb668eaf2f753161b099



The purpose of this benchmark is to see the performance gains by using a multicore approach. 
We use the OpenMP compiler directives to enable multi-threading. 
All benchmark results can be found in the [sweep folder](../benchmarks/results/2026-10-23-cpu-openmp-sweep-new) of each respective benchmark.

Since our setup has performance as well as eco cores we will test those constellations:

- one performance core
- two performance cores
- three performance cores
- four performance cores
- four eco cores
- two performance cores and two eco cores
- four performance cores and four eco cores


Notice: Our original sweep benchmark had faulty numbers. Google Benchmark measured our throughput with the help of `cpu_time`. This worked for our single-threaded runs but inflates our numbers for our multi-core runs. `cpu_time` measures only the active time of our main thread. As soon as the main thread finishes its parts of the arithmetic, the time measurement stops and neglects the other threads still working. 
In order to avoid this we have to use `real_time` which measures the whole time until the whole function gets finished. 

Faulty Run: git sha: fa8db91097f11d8dc25b4fac7d114ae88b5cd4fd





### Increasing number of performance cores

Theory: 
Using multiple cores should give us more performance. I do not think the increase will be linear, since there are more factors than raw compute power, but we should be able to see a clear increase in power which approaches a linear increase. 


**Apply SingleQubitGate**:


| Number of cores         | 8 qubit-state                   | 18 qubit-state                  | 24 qubit-state                  |
| ----------------------- | ------------------------------- | ------------------------------- | ------------------------------- |
| one performance core    | 14.6857 GB/s <br> 4.358 ns/iter | 19.7750 GB/s <br> 3.236 ns/iter | 15.4060 GB/s <br> 4.154 ns/iter |
| two performance cores   | 2.1119 GB/s <br> 30.304 ns/iter | 37.9854 GB/s <br> 1.685 ns/iter | 29.1361 GB/s <br> 2.197 ns/iter |
| three performance cores | 1.7704 GB/s <br> 36.149 ns/iter | 50.8766 GB/s <br> 1.258 ns/iter | 37.6911 GB/s <br> 1.698 ns/iter |
| four performance cores  | 1.6405 GB/s <br> 39.014 ns/iter | 64.8104 GB/s <br> 0.987 ns/iter | 46.3677 GB/s <br> 1.380 ns/iter |



Observation: 
In the smaller qubit state we see a decline in performance with increasing cores. Only once we reach bigger states can we see a performance increase. 
For our 18 qubit-state we see a **1.92x** performance boost going from one core to two cores. Respectively **2.57x** for three cores, **3.27x** for four cores. 
For our 24 qubit-state we see slightly worse performance gains, **1.89x, 2.45x, 3.01x.**
Doubling our cores does not provide us with a doubled performance gain, this is especially noteworthy for the jump from 2 cores to 4 cores, which only provides a 1.59x increase in performance (24 qubits).


Explanation: 
Although a perfectly linear increase was never expected those number increases seem underwhelming. 
Parts of it will stem from the fact that the CPU has to manage multiple threads, which in itself will draw on the performance. This would explain parts of the diminishing performance gains with increasing cores. The added complexity draws on the performance gains which we will have to investigate further. 
The numbers also hint at another explanation. We can see that with a bigger state our performance gains diminish even further. Our added threads provide us with more compute power but the bandwidth we can fill flattens. Increasing the cores provides us with more compute power but makes the memory bound more apparent, hence the slow-down in performance gain. Since the 24 qubit-state needs even more memory, this effect gets even worse.

Since the SingleQubitGate is very arithmetic bound we will now look at the CNOT Gate. Here we should see even worse performance gains, since the CNOT Gate is more memory demanding than compute demanding.



**Apply CNOT-Gate**

| Number of cores         | 8 qubit-state                   | 18 qubit-state                   | 24 qubit-state                  |
| ----------------------- | ------------------------------- | -------------------------------- | ------------------------------- |
| one performance core    | 18.6484 GB/s <br> 1.716 ns/iter | 37.1133 GB/s <br> 0.862 ns/iter  | 16.7326 GB/s <br> 1.912 ns/iter |
| two performance cores   | 1.0296 GB/s <br> 31.081 ns/iter | 81.6128 GB/s <br> 0.392 ns/iter  | 28.4534 GB/s <br> 1.125 ns/iter |
| three performance cores | 0.9394 GB/s <br> 34.063 ns/iter | 111.6678 GB/s <br> 0.287 ns/iter | 36.0049 GB/s <br> 0.889 ns/iter |
| four performance cores  | 0.7992 GB/s <br> 40.038 ns/iter | 131.8070 GB/s <br> 0.243 ns/iter | 41.3781 GB/s <br> 0.773 ns/iter |

Observation: 
As in the previous table the lower qubit-state performances are decreasing with multiple cores. 

The performance gains for the 18 qubit-state are as follows:
**2.2x, 3.0x, 3.55x**

The change from 1 to 2 cores is especially noteworthy since it's superlinear. 

While the 24 qubit-state gains are:
**1.7x, 2.15x, 2.47x**


Explanation: 
Let's first look at the 24 qubit-state since it conforms with our earlier theory. We can see a clear decrease in performance gains compared to the SingleQubitGates. 
The 18 qubit-state does not directly follow our theory, we actually see an increase in performance gains. 

If we remember our earlier section the big difference is the memory location for both vectors. The 18 qubit-state was mainly stored in our L3 Cache while the bigger 24 qubit-state was in DRAM. 

Each core has 2.5MiB L2 Cache, originally our 18 qubit-state which is 4MiB big was not able to fit in our L2 cache. Now the state can be split into two 2MiB blocks and fits into our L2 caches.
This would explain the superlinear increase in performance. We don't rely on L3 cache anymore.

Looking quickly at our single core performance for 17 and 18 qubit-states:

| one core         | 17 qubit-state (L2) | 18 qubit-state  (L3) | change     |
| ---------------- | ------------------- | -------------------- | ---------- |
| CNOT             | 0.695 ns/iter       | 0.862 ns/iter        | 24% slower |
| ApplySingleQubit | 3.212 ns/iter       | 3.236 ns/iter        | under 1%   |

CNOT got heavily penalized for having its state moved to L3 cache. It had to wait for data, this waiting has been resolved with the extra L2 Cache memory. 
Our arithmetic heavy SingleQubit operation, was always compute-bound in cache, so it did not benefit from our new memory location, it only benefited from the extra worker for the arithmetic.

#### Small states

Before we continue let's have a look at the graph for our SingleQubit Gate with four performance cores.



![Single Qubit, Four p_cores](../benchmarks/results/2026-10-23-cpu-openmp-sweep-new/2026-10-23-cpu-openmp-new-p4/BM_applySingleQubitGate.png)

We see extreme performance drops for small states. 
This does not have much to do with our L1, L2 Caches and where the state is being stored. This is more due to the steep call-cost of OpenMP and complexity of our multi threading.

To explain this let's look at the time per call for each of our two functions

ns/iter gives us the time for one iteration. Let's look at the total call time.


| 8 qubits         | one core                         | two cores                  | extra time |
| ---------------- | -------------------------------- | -------------------------- | ---------- |
| CNOT             | 1.716 ns/iter * 128 = 219.65 ns  | 31.081 *128 = 3978.37 ns   | 3758.72 ns |
| ApplySingleQubit | 4.358 ns/iter *128 =   557.82 ns | 30.304  *128 =  3878.91 ns | 3321.09 ns |


For one core the two operations have very different times 0.22 µs vs 0.56 µs. For two cores they nearly take the same time 3.98 µs and 3.88 µs. This suggests that the OpenMP fork/join overhead is causing the slowdown – suggesting a fixed cost per call.

For bigger states this fixed cost becomes negligible. So one educated guess for the non linear performance gain would be changed frequency. The runs do not record the frequency but since the benchmarks are done on a Laptop CPU the cores slow down their clock speed with increased number of cores. This slower clock speed taxes our execution speeds.



### Eco cores

Now we will briefly look at the ns/iter for the various constellations of performance cores and eco cores.

| config                 | SingleQubit 18q | SingleQubit 24q | CNOT 18q | CNOT 24q |
| ---------------------- | --------------- | --------------- | -------- | -------- |
| four performance cores | 0.987           | 1.380           | 0.243    | 0.773    |
| four eco cores         | 1.075           | 1.077           | 0.471    | 0.996    |
| two P + two E          | 1.194           | 1.236           | 0.428    | 0.808    |
| four P + four E        | 0.777           | 0.995           | 0.372    | 0.765    |


Observation: 

Four eco cores beat four performance cores for the SingleQubit operation with 24 qubits. This seems very unintuitive and my only guess would be that the CPU uses less power and generates less heat with the eco cores. It does not have to slow down its clock speeds. The four performance cores under full load might trigger thermal throttling / power limits which could compromise clock speeds. 

Mixing cores does not add up either. Four eco cores beat a mix of 2 eco and 2 performance cores for our SingleQubit function.

Four performance cores and four eco cores beat all tested constellations for the 24 qubit state. 

Conclusion: 
We will use the all core setup for later comparison against our GPU implementation. This seems fairest. The only thing we need to have a look is the low performance for small states.


### Guard Clause

We saw that the multi-core implementation is very beneficial for bigger states but struggles to keep up in smaller states. To combat this we will implement a guard clause which forces our program to use a single core for smaller states and only uses multi-threading once it pays off.

| qubits                            | SingleQubitGate (ns/iter)                                               | CNOT (ns/iter)                                                          |
| --------------------------------- | ----------------------------------------------------------------------- | ----------------------------------------------------------------------- |
| 12                                | 1 core: $\color{#6aa577}{3.276}$ <br> 8 cores: $\color{#c98282}{6.608}$ | 1 core: $\color{#6aa577}{0.704}$ <br> 8 cores: $\color{#c98282}{6.869}$ |
| 13                                | 1 core: $\color{#6aa577}{3.256}$ <br> 8 cores: $\color{#c98282}{3.731}$ | 1 core: $\color{#6aa577}{0.665}$ <br> 8 cores: $\color{#c98282}{3.844}$ |
| 14                                | 1 core: $\color{#c98282}{3.238}$ <br> 8 cores: $\color{#6aa577}{2.218}$ | 1 core: $\color{#6aa577}{0.653}$ <br> 8 cores: $\color{#c98282}{2.033}$ |
| 15                                | 1 core: $\color{#c98282}{3.265}$ <br> 8 cores: $\color{#6aa577}{1.337}$ | 1 core: $\color{#6aa577}{0.644}$ <br> 8 cores: $\color{#c98282}{1.072}$ |
| 16                                | 1 core: $\color{#c98282}{3.199}$ <br> 8 cores: $\color{#6aa577}{1.028}$ | 1 core: 0.633 <br> 8 cores: 0.633 (tie)                                 |
| 17                                | 1 core: $\color{#c98282}{3.212}$ <br> 8 cores: $\color{#6aa577}{0.863}$ | 1 core: $\color{#c98282}{0.695}$ <br> 8 cores: $\color{#6aa577}{0.468}$ |
| 18                                | 1 core: $\color{#c98282}{3.236}$ <br> 8 cores: $\color{#6aa577}{0.777}$ | 1 core: $\color{#c98282}{0.862}$ <br> 8 cores: $\color{#6aa577}{0.372}$ |
| **multi-threading pays off from** | **14 qubits**                                                           | **17 qubits**                                                           |


As we can see the multi-threading pays off from qubits 14 and 17 respectively. 
Since we are mainly interested in big states, the guard does not matter too much. And we will set it in the middle at 15 qubits, slightly favoring the more complex SingleQubit Function.



## 2026-10-28 - CPU OpenMP with guard clause

git sha: 1225ef15b5aebbcbb9b99c5afb125469e439b446

All numbers can be found in [numbers.md](../benchmarks/results/2026-10-28-cpu-openmp-guard/numbers.md).

This setup will be our baseline for our future CUDA implementation. 
We do not pin any CPU cores anymore, which gives us the same setup as our OpenMP (4p + 4e) benchmark with the addition of a guard clause for lower qubits. 

| qubits         | SingleQubitGate (ns/iter) | CNOT (ns/iter) |
| -------------- | ------------------------- | -------------- |
| 14 (1 thread)  | 2.940                     | 0.547          |
| 18 (8 threads) | 0.669                     | 0.223          |
| 24 (8 threads) | 0.896                     | 0.762          |

Notes: 
- We use multithreading from qubits 15 onwards. This makes our CNOT gate at 15 qubits slower than our single core implementation. We accept this tradeoff to have a clear threshold for all functions.
- Our multi-thread rows are noisier than the single-thread benchmarks, reaching up to 11% cv for our two gates. We suspect the laptop's power and thermal limits for this. 

## 2026-12-05 - Naive GPU Benchmark

git sha: 03ea9f84847b8ecc630e9e38fd3efe98b1b50bca

All numbers can be found in [numbers.md](../benchmarks/results/2026-12-05-t4-cpu-vs-gpu-naive/numbers.md).

### Setup

We run all our GPU code on Kaggle on an NVIDIA T4. To keep all tests on the same machine, we also use Kaggle's CPU for the crossover comparison.

CPU: 
- cpus: 4 @ 2000 MHz (nominal)
- cpu_scaling_enabled: False
- cache: L1 Data, 32.0 KiB, shared by 2
- cache: L1 Instruction, 32.0 KiB, shared by 2
- cache: L2 Unified, 1024.0 KiB, shared by 2
- cache: L3 Unified, 39424.0 KiB, shared by 4

GPU: 
- NVIDIA Tesla T4

The benchmarks run end-to-end, measuring allocations, copying and gate operations.
We also analyze the 28-qubit runs deeper with nsys. 
28 qubits = 2^28 * 16 Byte = 4 GiB, this fits well within the T4's 15 GiB memory.

Note: The nsys check was recorded on a separate run, with the same parameters, without any code changes on a 28-qubit state.

### CPU-GPU Crossover

As with our OpenMP-CPU implementation, we know that we get overhead from implementing multiple cores. Our GPU incurs overhead as well from reserving, copying memory and launching the kernels. This crossover seems to happen between 10 and 14 qubits for our GHZ state. For our 100-gate circuit the GPU is already faster at 10 qubits (the smallest size we have measured).

| function | qubits | time      |
| -------- | ------ | --------- |
| GHZ_CPU  | 10     | 37.42 µs  |
| GHZ_CPU  | 14     | 453.89 µs |
| GHZ_GPU  | 10     | 199.43 µs |
| GHZ_GPU  | 14     | 344.06 µs |

| function | qubits | time      |
| -------- | ------ | --------- |
| Rnd_CPU  | 10     | 1.40 ms   |
| Rnd_CPU  | 14     | 20.52 ms  |
| Rnd_GPU  | 10     | 634.62 µs |
| Rnd_GPU  | 14     | 787.28 µs |

### End-to-end speedup

![Random circuit, Speedup comparison](../benchmarks/results/2026-12-05-t4-cpu-vs-gpu-naive/BM_rndCircuit_cpu_vs_gpu.png)

With our 100-gate random circuit, the GPU backend clearly outperforms our CPU backend. Even with smaller states such as 10 qubits, we outperform the CPU version by 2.2x. This performance increase climbs up to 29x then goes back down to 28x where it plateaus. 

![GHZ state, Speedup comparison](../benchmarks/results/2026-12-05-t4-cpu-vs-gpu-naive/BM_ghzState_cpu_vs_gpu.png)

In stark contrast, the GHZ state does not seem to benefit as much from our CUDA implementation as our random gates. 
In our 10-qubit state, we are considerably slower (0.2x) and for bigger states we plateau at 2.5x speed. 
This is a considerable increase in performance but seems marginal compared to our random circuit performance gains. 

We will analyze this further in the [why section](#why-ghz-gets-25x-and-random-28x).

The random circuit as well as the GHZ state plateaus after an initial spike in performance. This suggests that every run has a fixed cost plus costs that grow with the state size.

| qubits | state growth | CPU time  | CPU growth | GPU time  | GPU growth | speedup |
| ------ | ------------ | --------- | ---------- | --------- | ---------- | ------- |
| 10     | -            | 1.40 ms   | -          | 634.62 µs | -          | 2.2x    |
| 14     | 16x          | 20.52 ms  | 14.7x      | 787.28 µs | 1.24x      | 26.1x   |
| 18     | 16x          | 162.53 ms | 7.9x       | 5.69 ms   | 7.2x       | 28.6x   |
| 22     | 16x          | 2.61 s    | 16.1x      | 90.24 ms  | 15.9x      | 28.9x   |
| 24     | 4x           | 10.50 s   | 4.02x      | 363.53 ms | 4.03x      | 28.9x   |
| 26     | 4x           | 41.88 s   | 3.99x      | 1.45 s    | 3.99x      | 28.9x   |
| 28     | 4x           | 167.92 s  | 4.01x      | 5.91 s    | 4.08x      | 28.4x   |

The fixed cost seems to stop mattering at 22 qubits. Each qubit doubles the size of our state, so 2 qubits make our state 4x bigger. This 4x growth shows up in our GPU and CPU time.
Once the fixed costs don't matter we see a performance gain of roughly 28x. This includes the copying.

### Where the GPU time goes (nsys, 28 qubits)

Using nsys we can look deeper at how our time was spent in our [ghz-gpu](../benchmarks/results/2026-12-05-t4-cpu-vs-gpu-naive/nsys-ghz28-stats.txt) run and [random-circuit-gpu](../benchmarks/results/2026-12-05-t4-cpu-vs-gpu-naive/nsys-rnd28-stats.txt) run.

Our copying cost is 1.02s (device to host) and 0.995s (host to device), making the total cost of our run:

| function            | time   |
| ------------------- | ------ |
| Copy Host to Device | 0.995s |
| H-gate              | 0.048s |
| (n-1) CNOT gates    | 0.540s |
| Copy Device to Host | 1.02s  |
|                     |        |
| Total               | 2.603s |

Our random circuit has a similar shape with more gates.

| function              | time   |
| --------------------- | ------ |
| Copy Host to Device   | 0.922s |
| 87 single-qubit gates | 3.801s |
| 13 CNOT gates         | 0.250s |
| Copy Device to Host   | 0.958s |
|                       |        |
| Total                 | 5.931s |

### Kernels are memory bound

Looking at the memory moved, we see numbers such as
Single qubit: 2^28 * 16B * 2 = 8 GiB in 42.38 ms
This is 188.77 GiB/s = 202.69 GB/s, roughly 63% of our maximum bandwidth (320 GB/s)

CNOT gate: 2^28 * 16B * 2 * 0.5 = 4 GiB in 18.81 ms
This is 212.65 GiB/s = 228.33 GB/s, roughly 71% of our maximum bandwidth (320 GB/s)

Our two kernels do different amounts of arithmetic, yet they reach similar bandwidth. The CNOT moves half the bytes in roughly half the time (2.25x). The time goes with the bytes, not with the compute intensity. This is a clear indicator that we are memory bound.

### Why GHZ gets 2.5x and random 28x

Note: The CPU times were calculated by looking at the total run times and solving the two equations for the variables (s = single-qubit gate, c = CNOT gate). These contain only average costs per gate; the setup was outside the measured loop.

```
1s + 27c = 6.15s
87s + 13c = 167.92s 
``` 

| gate         | bytes moved | CPU time | GPU time | speedup | CPU bandwidth | GPU bandwidth |
| ------------ | ----------- | -------- | -------- | ------- | ------------- | ------------- |
| single-qubit | 8.6 GB      | 1.907 s  | 42.38 ms | 45x     | 4.5 GB/s      | 203 GB/s      |
| CNOT         | 4.3 GB      | 0.157 s  | 18.81 ms | 8.4x    | 27 GB/s       | 228 GB/s      |
| ratio        | 2x          | 12x      | 2.3x     |         |               |               |

The single-qubit gate is arithmetic bound in our CPU backend, whereas the CNOT gate nearly runs at memory speed. 
The GPU gates are both memory bound. So the CNOT gate only profits from the bandwidth gains: 228 / 27 = 8.4x.

| circuit | single / CNOT | CPU time | GPU kernels | kernel speedup | GPU copies     | GPU total | speedup |
| ------- | ------------- | -------- | ----------- | -------------- | -------------- | --------- | ------- |
| GHZ     | 1 / 27        | 6.15 s   | 0.588 s     | 10.5x          | 2.015 s (77%)  | 2.46 s    | 2.5x    |
| Random  | 87 / 13       | 167.92 s | 4.051 s     | 41.5x          | 1.880 s (32%)  | 5.91 s    | 28.4x   |

One reason the GHZ state only gets a 2.5x increase is its composition. It mainly consists of CNOT gates which are 8.4x faster on the GPU compared to the 45x speedup of single-qubit gates. In addition, this 10.5x kernel speedup gets weighed down by the GPU copying which takes 77% of our total GHZ state time. 

### Future

This benchmark marks the finish of our naive GPU backend and serves as a basis for future optimizations. Having looked at the numbers, a few things stand out to optimize. 

1. The copying from host and device seems very costly and would be a good thing to optimize since it will benefit every future run. We copy the vector currently with 4.3 GB/s compared to the theoretical maximum of 15.75 GB/s (PCIe 3.0 x16) in one direction.
We should check how this speed compares once we pin our state in memory instead of having it in pageable memory.

2. Qubit indexing: We can check whether we can gain performance improvements by changing the access layouts for single-qubit gates. As we remember from our CPU H-gate test we saw a performance increase once we worked with indices which were far enough apart. 

3. Try different thread and block sizes. We started our naive run with 256 threads per block, we simply chose this as a default value without measuring it.

4. Float vs double. Currently we are working exclusively with double values, we should try to see whether floats will still give accurate results and a performance increase. Since it's half of the memory, this should provide a great boost but might muddle our states too much.



## 2026-12-08 - Block Size Sweep GPU

### TL;DR:
We tested the block sizes (32, 64, 128, 256, 512, 1024) and checked whether they influence performance.
Block sizes 512 and 1024 tended to suffer in performance for our random circuit, while all block sizes performed similarly in our GHZ state. 
For our random circuit the block sizes 32 and 64 excelled at small states. 
Block size 64 was able to perform similarly to our baseline 256 while providing the boost for small states (1.45x at 10 qubits).
We chose 64 over 32 because 32 only fills half the warp slots (16 blocks × 1 warp) and was about 1% slower at large states, where most of the run time is spent.
We will merge this branch into main and set block size 64 as our new default value.
This provides a 1.45x speed increase for 10 qubits the other qubits will have the same performance. 

### Hypothesis

The T4 comes with 7.5 compute capability.
Warp sizes are 32 with a maximum amount of 32 warps per streaming multiprocessor and a maximum of 16 blocks.

This means that block size 32 would hit the block limit of 16 but only provides us with 16 warps, this equals to 512 threads in our SM even though it can handle 1024 concurrent threads. 
Our kernels are memory bound, so speed depends on how much of memory transfer bandwidth we can fill. 
My prediction is because the SM is only half full we will see a performance decrease. The warps might not be able to fill the bandwidth, although if the 16 warps are enough to keep the SM busy and fill the full bandwidth there might not be a difference after all.

For our other block sizes (64 to 1024) we will always fill the whole SM. 
One thing here to keep in mind is that a block only gets swapped out once all of its warps and their threads finish. So my theory for the 1024 block size is that we will be slower as well. 
We will wait for the last warps to finish while not being able to schedule warps with memory loads. We will drain our resident warps to zero instead of having them lined up for processing. Based on my intuition I'd say this might affect 512 block size as well, especially in the beginning the blocks might finish at the same time, draining our resident warps to 0. This might get better once the two blocks drift apart and the blocks get swapped out at different times. 
For the other sizes 64, 128, 256 I think they will have similar performance to each other. 





### Change

With this run we want to analyse how different block sizes affect our run speed. For this we made the block size a CMake variable and test the block sizes 32, 64, 128, 512 and 1024 against our default value 256.
We benchmarked the GHZ state and our 100-gate random circuit.

### Setup
- Baseline: main @ 380c830; new: perf/block-size @ 102ed54, same Kaggle session
- GPU and host: nvidia-smi.txt and host `28648223e33c`
- Method as in the [2026-12-05 entry](#2026-12-05---naive-gpu-benchmark); deviations: we ran the control group (256 block size) one hour after the baseline, nsys only ran on 28 qubit stats with one iteration.
- Data: [benchmarks/results/2026-12-08-t4-block-size/](../benchmarks/results/2026-12-08-t4-block-size/)

### Results

Block size 256 (control test):
We ran this test to check whether the branch would have the same results as our main baseline.

GHZ state: 10 qubits run slightly faster with 1.02x increase, the other sizes ran at similar speeds. We can see a range of 3% from our original run which suggests a slight drift in runs. 

This noise drift persists in our random circuit and suggests that we consider a 3% drift as noise from our baseline.

The code is identical, yet 10 and 14 qubits seem slower and 28 qubits faster. Our confidence interval can only see noise within one run and not noise which stems from the runs being 1 hour apart. 

Block Size 32: 
GHZ state: no difference across all qubits.

Random circuit: For lower qubits we see an increase in performance especially 10 qubits (1.48x faster) and 14 qubits (1.05x faster).
The qubits 18 and 22 stay the same.
For big states – 24, 26, 28 – we see a performance decrease of 1%. This drop is well within our drift range and might be just due to noise.


Block Size 64:
GHZ state: no difference across all qubits.
Random circuit: 10 qubits is faster with a 1.45x increase, all other states report the same performance as our baseline (256 threads) within drift.


Block Size 128:
GHZ state: no difference across all qubits.

Random circuit: 10 qubits is faster with a 1.3x increase, the rest is the same speed. 
28 qubits is marginally faster (6.00 s vs. 5.98 s), this is within our drift. 


Block Size 512: 

GHZ state: All qubits are the same within drift.

Random circuit: At lower qubits we are slower. With an extreme performance drop at 10 qubits (0.68x original speed) which gradually levels to 0.99x at 22 qubits.
The high qubits are the same speed as our 256 thread blocks within drift.


Block Size 1024: 

GHZ state: All qubits are similar.

Random circuit: We are slower in every single state size. With the most extreme performance drop at 14 qubits (0.48x). The higher qubits have roughly a 0.96x slowdown with 28 qubits having a 0.97x slowdown, this sits within the drift band but we will have a closer look at the 28 qubits with nsys below.


Kernel medians from nsys, random circuit at 28 qubits:

| block size | single med | % of 320 | CNOT med | % of 320 |
| ---: | ---: | ---: | ---: | ---: |
| baseline | 44.03 ms | 60.96% | 18.78 ms | 71.48% |
| 256 (control) | 44.04 ms | 60.95% | 18.75 ms | 71.59% |
| 32 | 44.31 ms | 60.58% | 18.82 ms | 71.31% |
| 64 | 44.03 ms | 60.96% | 18.68 ms | 71.85% |
| 128 | 44.05 ms | 60.94% | 18.75 ms | 71.60% |
| 512 | 43.77 ms | 61.33% | 18.72 ms | 71.69% |
| 1024 | 46.90 ms | 57.24% | 18.66 ms | 71.94% |


nsys ran only one iteration and took the median from the 13 CNOT gates and 87 single gates which the 100-gate random circuit has generated. So this table does not provide a confidence interval. 

We can see that all block sizes are in similar ranges; the only outlier is the single qubit gate for our 1024 block size, which confirms our results from earlier and proves that the slower speed was not noise.



### Interpretation

Let's look over the original hypothesis with our numbers.

1. Big block sizes will be slower, namely 512 and 1024:

Firstly the block size 512 did not see any performance decrease for big states. The 1024 block size did experience a performance decrease but interestingly only for its single qubit operation. This suggests that the reason for the slowdown is not only the expected drain of resident warps. There must be another factor in our single qubit kernel which accounts for the slowdown. This might be tied to arithmetic and could lead us to the GPU's architecture. Since we store our states as doubles and every SM of the T4 only has 2 FP64 units (cores to do double calculations), this might be a cause.


2. Small block sizes will be slower, especially 32.

Here we have unexpected results. For big states we did not see a noticeable performance decrease and for small states we saw a massive performance gain. 
Looking again at the architecture it makes sense. The T4 has 40 SMs. For a 10 qubit state we launch 512 threads. 

| block size | blocks (10 qubits) | busiest SM (10 qubits) | blocks (14 qubits) | busiest SM (14 qubits) | blocks (18 qubits) | busiest SM (18 qubits) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 32 | 16 | 32 | 256 | 224 | 4096 | 3,296 |
| 64 | 8 | 64 | 128 | 256 | 2048 | 3,328 |
| 128 | 4 | 128 | 64 | 256 | 1024 | 3,328 |
| 256 | 2 | 256 | 32 | 256 | 512 | 3,328 |
| 512 | 1 | 512 | 16 | 512 | 256 | 3,584 |
| 1024 | 1 | 512 | 8 | 1,024 | 128 | 4,096 |

Busiest SM = blocks ÷ 40, rounded up, × block size.

Since our 32 block size produces 16 blocks, we are able to distribute those 16 blocks within our 40 SMs, allowing for parallel processing. 
In comparison the block sizes 512 and 1024 only get 1 SM which has to do all the double-precision math alone. This is why with bigger block sizes our performance gains shrink and why 512 and 1024 have the same speed (we only use 512 threads so the other half of our 1024 block runs idle).

For 14 qubits this performance gain starts to dwindle as our block sizes seem to even out with their thread count per busiest SM, 512 and 1024 put 512 and 1,024 threads on their busiest SM (2x and 4x as much as 256), which goes in the right direction of 0.74x and 0.48x. This decrease gets diluted by factors which don't depend on block size, such as copying the states.
Another reason why the big block sizes suffer in smaller states is that we need to wait until the busiest SM is finished. With the block size 1024 and an 18 qubit state we have 4096 threads to work through in our busiest SM. 
Our 256 block size only has 3,328 threads to work through. 
The kernel has to wait for them to finish. This is especially taxing for smaller states but the effects of the extra block diminish with bigger states, which is why we don't see a similar performance decrease for our 28 qubit state.


Notably the block size doesn't have any effect on our GHZ state. This is due to how the GHZ state is built. It mainly consists of CNOT gates and only one H gate. With CNOT gates we are not limited by having only two FP64 units. We simply execute memory swaps. The SM can schedule all loads and writes so it doesn't matter if we have 1 or 16 SMs scheduling those memory actions. The single H gate doesn't cause a performance drop, whereas we have 87 single gate operations in our random circuit.
[The T4 can produce 2 results for double-precision math per clock cycle per SM](https://docs.nvidia.com/cuda/cuda-c-best-practices-guide/index.html#arithmetic-instructions-throughput-native-arithmetic-instructions) so we need 16 cycles per FP64 instruction for one warp. With 10 qubits we have 16 warps.

```
new_first  = m0 · a + m1 · b
new_second = m2 · a + m3 · b
```

Looking at the kernel we have 4 complex multiplications and 2 complex additions. 
- one complex multiplication (a+bi)(c+di) = 4 real multiplications + 1 subtraction + 1 addition = 6
- one complex addition = 2 real additions

So we have 4 × 6 + 2 × 2 = 28 FP64 operations per thread for our matrix computation.

16 warps × 16 cycles per FP64 instruction per warp × 28 FP64 instructions per thread = ~7168 clock cycles
This is an estimate since we did not actually analyze clock numbers but just calculated a model.

Here the SM has to wait for the cycles to finish whereas with CNOT it can just do memory operations.









3. Medium block sizes will have similar performance.

This hypothesis held up: we don't see performance differences in the mid-range block sizes, with the only difference being small states, which we already covered.





### Decision

We will from now on set our default block size as 64 and use block size 64 as our new baseline, since we keep the same performance and in addition gain a small boost for small states. 
We will also merge this branch into main, since having the option to select different block sizes at build time will be helpful for future use. We won't have to change code for experimenting.


### What's next

In the next run we will briefly use Nsight Compute to analyze clock cycles in more depth and hopefully get more insights about run times. We will also look at the implementation of floats instead of doubles. The T4 has 64 FP32 units per SM compared to only two FP64 units per SM. Floats will also halve the data we need to move, hopefully helping where we are memory bound, but we have to evaluate if we lose precision and if our states are still correct.



## 2026-12-10 - Float vs Double GPU

### TL;DR:
We tested double and float as a way to store and manipulate our states, to see how this would impact performance and correctness.
At 28 qubits (nsys), float makes the single-qubit kernel 2.14x and the CNOT kernel 2.03x faster. End-to-end, the random circuit gains 2.08x–2.15x and the GHZ state 1.97x–2.05x from 22 qubits up. Small states (10 qubits) gain almost nothing, because the per-gate overhead dominates there.

Our memory copies are also about 2x faster (host-to-device 2.01x, device-to-host 2.05x at 28 qubits), since the state is half the size.

The important part was correctness. We compared float against double over 10,000 random gates and recorded P(qubit = 1) after every gate. Across 10 seeds and all 10 target qubits, the maximum error per run ranged from 3.44e-5 to 3.93e-5, and it does not grow with the state size (10, 15 and 20 qubits). Even the worst case, 3.93e-5, is about 25x below the 95% margin of error for 1 million shots (±9.8e-4), so the rounding error stays inside the sampling noise.

We merge this into main and make float the default precision; double stays available through the CMake option `QSIM_PRECISION=double`.

### Hypothesis

Single-qubit gate: We should see a 1.9x performance gain. Since we switched from doubles to floats we only have to carry half the bytes for each amplitude, which should help with queued-up memory loads.  
Another improvement could be the use of the 64 FP32 units. Before, each SM only had 2 FP64 units, now we have 64 FP32 units to do arithmetic. This should provide a performance boost; we won't see a 32x increase though since we were mainly memory bound in the first place. This should close our gap to the CNOT gate performance though. I think there are some byte-independent factors such as index math, which won't profit and dilute our pure 2x gains. Realistically, the increase won't be 2x, but I can't name the cause yet, and the measurement will show us which parts don't scale with bytes.

CNOT gate: Since we don't do arithmetic, the biggest gain here is that we only move half the bytes. I predict roughly a 1.8x increase in speed. The bus has to schedule and work through the queue of memory loads. Halving the bytes will halve that queue, which should nearly halve the kernel time.
I think indexing will dilute the gain even more, since it makes up a proportionally bigger part than in the single-qubit gate.


End-to-end speed: Here we should see a similar increase compared to the kernels. We halve the state, so the copying should be 2x as fast now. Our kernel times are roughly 1.9x, but I think due to overheads and operations which are independent of state size we will achieve 1.7x. 

GHZ state: I expect an increase in performance, especially since the copying takes up most of the time with the GHZ state. This will be close to 1.8x; it won't be fully 2x since there are parts unrelated to the byte size, such as overheads and our CNOT gate, which I predict to be closer to 1.8x. 

Random Circuit: I expect an increase of 1.7x. It will be slightly less than our GHZ since the GHZ gets dominated by the copying, which will be the closest to 2x out of all our functions. 



Error: 
The float variable gets roughly 7 significant digits and double has roughly 16. This will be fine for smaller circuits but will provide a challenge for big circuits.
We need to check whether our rounding errors affect the probability of states significantly or if they are within the standard deviation.

The GHZ state gives us P(qubit 0 = 1) = 0.5. Probability for qubit zero is 50%.

Looking now at our standard error of a proportion: 

SE = root((p(1-p))/N) 

So for N = 1,000 
root(0.25/1000) = 0.0158114

For N = 1,000,000 -> 0.0005

This means after 1000 tries the measured fraction of 1's typically lies in the interval [0.484, 0.516] and for N = 1,000,000 it's 0.5 ± 0.0005.

The float holds 7 significant digits, so the worst-case scenario is up to 1e-7 every gate. 

For 100 gates = 1e-5

This is well within both SEs, even with N = 1,000,000.

And for 10,000 gates = 1e-3
This differs: for 1000 runs we will be within our standard error of a proportion, and we couldn't differentiate between error and chance.
For 1 million runs this is different: our rounding error might sit outside the SE. Looking at it with a 95% CI (1.96 * 0.0005), we sit just outside of the border of being able to say whether it is an error or still chance. 

So I predict for our smaller circuits we won't run into any issues, but for very deep circuits (10,000+) with many shots (1 million) the error could become detectable.

Looking at realistic numbers: the current roadmap for IBM's quantum computer is to achieve [10,000 gates by 2027](https://www.ibm.com/roadmaps/quantum/2026/). This would just sit at our border case. More importantly, though, the current error rate per two-qubit gate in a real [quantum computer sits at 5e-4](https://www.quantum-expectations.com/records) (numbers from 11.12.2026), and even this is a record run. 
This is far above our 1e-7.




### Change

With this iteration we compare the variable type of our state. We compare how fast our kernels work when using double or float as the variable to save our states.

### Setup
- Baseline: perf/float-precision @ d1fa10c5; new: perf/float-precision @ d1fa10c5, same Kaggle session, QSIM_PRECISION=double for the baseline and QSIM_PRECISION=float for the new run.
- GPU and host: nvidia-smi.txt and results.json in the run folder
- Method as in "GPU methodology"; deviations: we ran double, float and double again as control
- Data: [benchmarks/results/2026-12-10-t4-float-vs-double/](../benchmarks/results/2026-12-10-t4-float-vs-double/)

### Results

#### Speed

Looking at our control group we can see drift between our rounds again. 
The GHZ state records drift of up to ±4%, while our random circuit has drift of ±2%.


GHZ state:
The results are very clear: we get performance increases for every function with every state except 10 qubits.
Our 10-qubit state is the same speed within drift, and we don't see a performance increase.
The performance increase starts with 14 qubits, where we see a 1.28x boost which ramps up and reaches 2.05x for 22 qubits. For our bigger states 24, 26 and 28 this settles down to a roughly 2x increase.

The random circuit gains are more extreme. Again we see a smaller increase for small states: 10 qubits and 14 qubits only gain 1.03x (barely outside the drift) and 1.43x. 
Here the ramp-up happens earlier, reaching 1.97x at 18 qubits already and peaking at 2.15x for 22 qubits. This is interesting since we reached a superlinear gain. We halved the byte count but were able to more than double our performance. 
This superlinear performance drops, and we settle at 2.08x gains for 26 and 28 qubits.


Nsys: Looking at our nsys files for our 28-qubit state we see a similar story:

| kernel/function | old | new | increase |
|---|---|---|---|
| single qubit | 44.24 ms | 20.70 ms | 2.14x |
| CNOT | 18.67 ms | 9.21 ms | 2.03x |
| memcpy Host-to-Device | 947.27 ms | 470.35 ms | 2.01x |
| memcpy Device-to-Host | 944.90 ms | 461.98 ms | 2.05x |

The memcpys are closer to 2x since the superlinear gain is due to drift. Looking at the control group (H2D 938.64 ms → 2.00x, D2H 944.37 ms → 2.04x) we have numbers closer to 2x for our copying functions.

Lastly, we achieve those new bandwidth numbers.

| kernel/function | bytes old / new | old | new | theoretical |
|---|---|---|---|---|
| single qubit | 8.59 GB / 4.29 GB | 194.2 GB/s (61%) | 207.5 GB/s (65%) | 320 GB/s |
| CNOT | 4.29 GB / 2.15 GB | 230.1 GB/s (72%) | 233.1 GB/s (73%) | 320 GB/s |
| Host-to-Device | 4.29 GB / 2.15 GB | 4.53 GB/s (29%) | 4.57 GB/s (29%) | 15.75 GB/s |
| Device-to-Host | 4.29 GB / 2.15 GB | 4.55 GB/s (29%) | 4.65 GB/s (30%) | 15.75 GB/s |

#### Error

The error benchmark was run on a different day.

Setup
- code: perf/float-precision @ 7625ba0, double and float builds in the same Kaggle session.
- We run the error benchmark on our CPU and GPU backend, with float and double precision, 10'000 gates, Seed 42, with P(qubit 7 = 1), 10-qubit state, where double precision acts as a reference build.
- Data: [benchmarks/results/2026-12-14-t4-float-error/](../benchmarks/results/2026-12-14-t4-float-error/)

```
CPU: Number of gates: 10000;Target Qubit: 7
gates compared:        10000
exactly equal:         23
max |error|:           3.742e-05 (after 9800 gates)
median |error|:        1.834e-05
error after last gate: 3.494e-05
float epsilon:         1.192e-07
plot:                  benchmarks/results/2026-12-14-t4-float-error/error-float-vs-double-cpu.png
```
```
GPU: Number of gates: 10000;Target Qubit: 7
gates compared:        10000
exactly equal:         23
max |error|:           3.742e-05 (after 9798 gates)
median |error|:        1.834e-05
error after last gate: 3.494e-05
float epsilon:         1.192e-07
plot:                  benchmarks/results/2026-12-14-t4-float-error/error-float-vs-double-gpu.png
```

Both error benchmarks, on the CPU and the GPU, produce similar numbers; there is a tiny difference for the double runs on CPU and GPU (at most 1.33e-15). The float runs are byte-identical. We will disregard this since it might just be the way computations are handled on each device, and it's not detrimental to our analysis. 

For our GPU run we have the biggest error at gate 9798, with an original probability of 0.52297877621155642 vs 0.5229413594761354 in float.







### Interpretation


#### Speed

Looking back at our original hypothesis. 

1. Our single-gate kernel will get a 1.9x increase: 
Here the hypothesis got proven wrong: I anticipated a sublinear increase, and we achieved a 2.14x speed increase at 28 qubits. 
This is interesting since we only halved the bytes, which can only account for a 2x increase; the rest of the performance increase might stem from the use of the 64 FP32 units. We got 32x more compute power; again, the gain is so minimal since we are still mainly memory bound. 

2. The CNOT-gate kernel proves the memory bound, since we don't have heavy arithmetic, just a simple swap. I anticipated the pair indexing to dilute our gains; this wasn't the case, as we can see a 2x increase in performance within drift. This shows how our kernel scales with the bytes. It also proves once more that the limiting factor of our kernels is bandwidth and not compute. 

3. Memcpy: 
Here our hypothesis is correct: we see a linear relation with the byte size. 

4. End-to-End: 
We predicted that the memcpy would be 2x and our end-to-end gain would get diluted by weaker kernel gains. The opposite is true, where our end-to-end time got either 2x gains (GHZ state) or even superlinear (random circuit) gains for our sizes of 22 qubits and larger. 


One result which we didn't anticipate was the minimal gains for smaller states. 10-qubit states are nearly identical in total time to our double precision, even though it's half the amount of bytes. 

To interpret this, let's find a rough estimate of our per-gate cost, minus the run-overhead. 
For this we take our random circuit run and subtract our GHZ run; this shows us the cost of our extra gates (those consist mostly of single-qubit gates, but for the explanation this will suffice).


| qubits | precision | random (100 gates) | GHZ (n gates) | extra gates | per gate |
|---:|---|---:|---:|---:|---:|
| 10 | double | 457.02 µs | 207.61 µs | 90 | 2.77 µs |
| 10 | float | 443.93 µs | 205.89 µs | 90 | 2.64 µs |
| 14 | double | 802.35 µs | 364.69 µs | 86 | 5.09 µs |
| 14 | float | 561.85 µs | 285.53 µs | 86 | 3.21 µs |


We can see that for 10 qubits we save 0.13 µs per gate. This is minor in the end-to-end cost and shows that most of our time comes from overhead. This per-gate overhead does not change with different byte sizes. 
This effect diminishes with bigger states but still gets diluted at 14 qubits and 18 qubits. 
Once the per-gate overhead times get minimal compared to our gate times, we can see the gains approaching our linear trajectory.

#### Error 

We will look at the GPU run with the worst error; this gives us the original probability of 0.52297877621155642. 

Calculating the SE with 1,000,000 shots gives us the value ±0.000499472. 
Looking at this result with the 95% CI we get the value ±0.0009789645. 

So we have [0.52199981, 0.52395774].

Looking at our float probabilities, we have the probability 0.52294136. This is well within our interval. 


We can see that the 95% half-width (1.96 · SE) is 9.8e-4 and our max error is 3.742e-5.
This is way better than our calculated worst case from the hypothesis: 3.742e-5 instead of 1e-3, about 27 times smaller. 

This is a good indicator that the error from rounding is well within the normal sampling noise. 

To make sure this was not a fortunate run, we also ran an error sweep benchmark. The folders don't contain the raw data to avoid cluttering the GitHub. All the summaries can be found in their respective folders.

Setup (sweeps)
- CPU: laptop, Intel(R) Core(TM) Ultra 7 258V, CPU backend only
- Seed sweep: perf/float-precision @ b490fc7, presets Debug and Debug Float
- Size sweep: perf/float-precision @ d40f630, presets Release and Release Float; `qubits` was set by hand to 15, then 20 (the commit holds 20). The 10-qubit rows are the seed-sweep files for seeds 42–44.
- Release and Debug produce byte-identical files (spot check: 20 qubits, seed 42, 500 gates)

We ran across seeds. Seeds 42 to 51 on a 10-qubit state with every qubit as a target. 
[10 qubit seed sweep](../benchmarks/results/2026-12-14-cpu-float-error-seeds/)

We can see that across all 100 seed × qubit pairs, the max error ranged from 3.44e-5 to 3.93e-5. 
This is within our 95% half-width and shows that different seeds don't have a major influence on our max error.
Neither does the target qubit.


And seeds 42 to 44 on a 10, 15 and 20 qubit state with 7 as a target qubit.
[10, 15, 20 qubit size sweep](../benchmarks/results/2026-12-14-cpu-float-error-sizes/)

This is to check whether big states behave differently. 

| qubits | pairs | smallest max | median max | largest max |
|---:|---:|---:|---:|---:|
| 10 | 3 | 3.496e-05 | 3.579e-05 | 3.742e-05 |
| 15 | 3 | 3.458e-05 | 3.562e-05 | 3.686e-05 |
| 20 | 3 | 3.436e-05 | 3.557e-05 | 3.669e-05 |


We can see that the median varies from 3.557e-05 to 3.579e-05; this is smaller than the seed spread and shows that the error does not grow with the state size.


### Decision

Seeing that the rounding errors are indistinguishable from noise and they provide us with a nearly 2x increase in performance, we will merge this branch into the main branch. We will use float as the new default to store our amplitudes, and keep double available through the CMake option `QSIM_PRECISION=double`.

## 2026-12-15 - GPU Roofline

### TL;DR

We measured a simple in-place scale kernel to have a measured practical ceiling. Our roofline achieves 250.75 GB/s, with our single-qubit kernel reaching 82.7% and CNOT reaching 93% of that ceiling (64.8% and 72.9% compared with the theoretical limit of 320 GB/s).
The measured ceiling only reaches 250.75 GB/s, most likely because ECC is turned on, which according to NVIDIA costs roughly 20% of the bandwidth.

### Hypothesis

For this test we did not come up with a hypothesis, as it's merely a reference point for our past and future runs.

### Change

This is the GPU equivalent of our CPU roofline benchmark. We read each amplitude, scale it in place and write it back.

### Setup

- Code: bench/gpu-roofline @ c3f9a54
- GPU and host: nvidia-smi.txt in the run folder
- Float, block size 64, Kaggle T4, same session for the roofline and the gates
- Roofline and gate kernel times both from [nsys at 28 qubits](../benchmarks/results/2026-12-15-t4-roofline/)

### Results

| kernel (28 qubits, float) | bytes moved | median kernel time | bandwidth   | % of measured ceiling | % of spec (320 GB/s) |
| ------------------------- | ----------- | ------------------ | ----------- | --------------------- | -------------------- |
| Roofline (in-place scale) | 4 GiB       | 17.13 ms           | 250.75 GB/s | 100%                  | 78.4%                |
| Single-qubit gate         | 4 GiB       | 20.70 ms           | 207.49 GB/s | 82.7%                 | 64.8%                |
| CNOT gate                 | 2 GiB       | 9.21 ms            | 233.14 GB/s | 93.0%                 | 72.9%                |


At 18 qubits we see a spike in bandwidth with 389.82 GB/s. After that we plateau from 22 to 28 qubits at 238–244 GB/s.
For fewer qubits, we are dominated by launch and synchronization overhead.

### Interpretation

At 18 qubits our state is 2^18 * 4 * 2 bytes = 2 MiB big. The L2 cache of the T4 is 4 MiB big. So our whole state fits, and we get numbers higher than our theoretical bandwidth, which applies to DRAM.

At higher qubit counts we see that our measured ceiling of 250.75 GB/s is substantially lower than our 320 GB/s theoretical limit.

Why the ceiling is below 320 GB/s: the Kaggle T4 runs with ECC enabled. nvidia-smi shows the ECC error counter, and 15360 MiB of memory, which is 16 GiB minus the 6.25% that NVIDIA reserves for ECC bits. According to NVIDIA, fetching the ECC bits on GDDR memory reduces the effective bandwidth by approximately 20% [(CUDA C++ Best Practices Guide, §9.2.1)](https://docs.nvidia.com/cuda/cuda-c-best-practices-guide/index.html#theoretical-bandwidth-calculation). 80% of 320 GB/s is 256 GB/s, close to our 250.75 GB/s.

Our CNOT gate reaches 93% of our measured ceiling while our single-qubit gate reaches 82.7%. The next step is to optimize our single-qubit gate to try to close that gap.

### Limitations
  - Only block size 64 was measured
  - The ECC state is deduced from nvidia-smi.txt, not measured


### Decision

We will merge this branch since we did not change core code and simply added an extra benchmark.
From now on we will also report against both bandwidth ceilings.


## 2026-12-28 - Pinned Memory

### TL;DR

We pinned the memory in host RAM and measured the difference in copying our states compared to non-pinned memory.
We saw a 0.55x speedup for 10 qubits and a 1.19x speedup for 28 qubits for our random circuit.
The GHZ state got a 0.34x speedup for 10 qubits and a 1.50x speedup for 28 qubits.
We also increased the memory bandwidth from 4.51 GB/s to 7.87 GB/s including pinning at 28 qubits, with raw copying at 12.24 GB/s.
This branch gets merged as it provides a substantial boost in performance and memory copying while only suffering a performance drop for small states. Since small states run in such short times anyway, it is negligible for the user.

### Hypothesis

Originally, we had the host memory pinned without reason, which is why it got dropped initially. We didn't have any justification for it. Now we will judge whether we should pin it or not.
At the moment, the host copies the state from pageable memory to pinned memory and only then to GPU memory.
If we pin the memory directly, we can copy directly from our pinned memory. This means we save ourselves one copying operation, namely the copying from pageable memory to pinned memory.
It's hard to estimate how much time this saves, as the copying happens within the CPU, which has different speeds than our Host-to-Device copying.
Kaggle machines typically run DDR4-2400 to DDR4-2933 RAM, which gives us peak transfer rates of 19.2 GB/s to 23.4 GB/s.
Since we read and write, we will not hit those one-way peaks and will be closer to roughly 10 GB/s. Seeing that our PCIe 3.0 x16 slot has a transfer rate of 15.75 GB/s, I predict that the pinned memory should more than halve our time needed for loading the state into DRAM.
One more thing which will probably diminish those time savings is the pinning itself.
The CPU has to pin 2 GiB of RAM for our 28-qubit state. I think this overhead will be noticeable for smaller states but will diminish for our bigger states (20+ qubits). Even though the pinning scales with memory, as we need to pin more pages, the kernel overhead will start to dominate.
Once the memory is pinned, we should see an increase in bandwidth, as the GPU is able to copy directly.
I don't think this will be our 15.75 GB/s. I think we will again see corruption protection and protocol overhead. This is different from NVIDIA's ECC, but I estimate it to be similarly around 20% of our max bandwidth, leaving us with 12.6 GB/s.

Our GHZ state should see a nice increase in performance, since it's massively dominated by the memory transfer cost. I think we will see slight performance drops for very small states. We already saw that changing their precision was heavily dominated by overhead, so I expect the same for pinning the memory. For bigger states, namely 28 qubits, I anticipate a 1.9x increase. Bigger states don't get diluted by overheads as much, but rather by the kernel execution.

Random circuit: For smaller states, I expect the performance to worsen, as the pinning overhead will outweigh the gain from our small memory transfer. For the bigger states, I predict we get a 1.24x performance increase. Here the longer kernel times dilute the gains again.

In our float run, we measured about 4.65 GB/s for our memory transfer; that's roughly 0.46 s per direction for a 28-qubit state (2.15 GB).
If we reach 12.6 GB/s with pinned memory, one direction takes about 0.17 s, which is 2.7x faster. Over both directions, we save about 0.58 s.
This should provide us with:

- Random circuit (100 gates): 2.96 s -> 2.38 s, a 1.24x performance increase.
- GHZ state: 1.22 s -> 0.64 s, a 1.9x performance increase.

This does not include the cost of pinning itself, so these numbers are an upper limit.
For the pinning itself, I don't have an estimate, since it's my first time working with pinned memory. Intuitively, I would say the cost will show for smaller states, since it induces overhead. For bigger states, this overhead will increase because we have more memory to pin, but I think the percentage of time spent on pinning will go near zero.

### Change

We will check how pinning our state in host memory will affect our copying times.

### Setup
- Baseline: main @ cd0932f; new: perf/pinned-memory @ aaf78b2, same Kaggle session, we run the benchmark once with pinned memory and once without
- GPU and host: nvidia-smi.txt and results.json in the run folder
- Method as in "GPU methodology"; deviations: we ran the pinned benchmark three times (this was a misclick in the Kaggle queue, but it will be good to see the deviation between runs; we will still use the first run for our results). After the pinned runs, we ran main @ cd0932f again as a control. Its GHZ and random circuit medians are within about 3% of the baseline, so the machine did not drift noticeably during the session.
- Data: benchmarks/results/2026-12-29-t4-pinned-memory/ (run 1), 2026-12-29-t4-pinned-memory-2/ (run 2), 2026-12-29-t4-pinned-memory-3/ (run 3), 2026-12-29-t4-pinned-memory-control/ (control)

### Results

Transfer function: This benchmark just copies the state from host to device and back without running any other code. The pinning is included in our pinned run.

| qubits | time old | time new | speedup |
| ---: | ---: | ---: | ---: |
| 10 | 184.00 µs | 590.38 µs | 0.31x |
| 14 | 262.54 µs | 627.82 µs | 0.42x |
| 18 | 1.23 ms | 1.25 ms | 0.99x |
| 22 | 14.39 ms | 11.96 ms | 1.20x |
| 24 | 60.33 ms | 47.26 ms | 1.28x |
| 26 | 244.16 ms | 153.70 ms | 1.59x |
| 28 | 952.89 ms | 545.92 ms | 1.75x |

We can see that for smaller states we take considerably longer (3.21x at 10 qubits, 2.39x at 14 qubits). The crossover point is at roughly 18 qubits. For every state after 18 qubits, we see faster copying times.
We can see that our GB/s peaks at 28 qubits with 7.87, compared to the original at 28 qubits with 4.51.

Our other runs share similar results, 7.73 and 7.85 GB/s, giving us a drift of up to −1.73%.

The state quadruples in size for every two qubits. The memory transfer function increases in time as follows:

| step | unpinned | pinned |
| --- | ---: | ---: |
| 22 → 24 | 4.19x | 3.95x |
| 24 → 26 | 4.05x | 3.25x |
| 26 → 28 | 3.90x | 3.55x |

Using nsys, we can derive this rough estimation of the pinning time at 28 qubits. (For the real nsys analysis, the register was the first call to CUDA, so its numbers got inflated by the CUDA start-up.)

| | ms |
| --- | ---: |
| BM_transferPinnedGpu median | 545.92 |
| − H2D copy (nsys) | 181.05 |
| − D2H copy (nsys) | 169.86 |
| = pin + unpin (incl. ~1.82 ms malloc/free) | 195.01 |

So the overhead for pinning is roughly 195 ms at 28 qubits.

We can cross-check this number.
First, we look at the register time from nsys (pinned, rnd28), which included the CUDA start-up.

| | ms | from |
| --- | ---: | --- |
| register, incl. start-up | 345.60 | pinned run |
| unregister | 42.58 | pinned run |
| malloc, no start-up | 0.34 | pinned run |
| malloc, incl. start-up | 195.72 | baseline run |

With those numbers we can see:

```text
start-up = 195.72 − 0.34 = 195.38 ms
register alone = 345.60 − 195.38 = 150.22 ms
pin + unpin = 150.22 + 42.58 = 192.80 ms
```

This is close to our earlier calculation of 195.01 ms.

Looking at our other runs, we see:

| run | benchmark median (ms) | − H2D copy (ms) | − D2H copy (ms) | = pin + unpin (ms) |
| --- | ---: | ---: | ---: | ---: |
| 1 | 545.92 | 181.05 | 169.86 | 195.01 |
| 2 | 547.17 | 190.85 | 179.19 | 177.14 |
| 3 | 555.56 | 178.39 | 167.07 | 210.10 |

| run | pin + unpin (ms) | vs run 1 |
| --- | ---: | ---: |
| 1 | 195.01 | – |
| 2 | 177.14 | −17.88 (−9.2%) |
| 3 | 210.10 | +15.09 (+7.7%) |

The two methods differ by 2.21 ms, while the drift is up to 17.88 ms.

#### BM_ghzStateGpu

| qubits | old | new | speedup | verdict |
| ---: | ---: | ---: | ---: | ---: |
| 10 | 217.68 µs | 648.75 µs | 0.34x | slower |
| 14 | 302.31 µs | 709.22 µs | 0.43x | slower |
| 18 | 1.31 ms | 1.36 ms | 0.96x | slower |
| 22 | 18.08 ms | 16.23 ms | 1.11x | faster |
| 24 | 76.74 ms | 63.36 ms | 1.21x | faster |
| 26 | 311.60 ms | 230.03 ms | 1.35x | faster |
| 28 | 1.27 s | 842.60 ms | 1.50x | faster |

The GHZ state is slower for smaller states: at 10 qubits we see a 0.34x speedup compared to before. We see the crossover between 18 and 22 qubits, with a 0.96x speedup at 18 qubits. This climbs up to a 1.5x speedup at 28 qubits.

#### BM_rndCircuitGpu

| numGates | seed | qubits | old | new | speedup | verdict |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 42 | 10 | 482.99 µs | 870.73 µs | 0.55x | slower |
| 100 | 42 | 14 | 573.66 µs | 899.98 µs | 0.64x | slower |
| 100 | 42 | 18 | 3.05 ms | 3.20 ms | 0.95x | slower |
| 100 | 42 | 22 | 43.92 ms | 42.78 ms | 1.03x | faster |
| 100 | 42 | 24 | 185.01 ms | 168.41 ms | 1.10x | faster |
| 100 | 42 | 26 | 745.46 ms | 661.15 ms | 1.13x | faster |
| 100 | 42 | 28 | 3.09 s | 2.60 s | 1.19x | faster |

Random circuit: Here the variation is less extreme in both directions. At 10 qubits we see a 0.55x speedup, with a crossover again between 18 and 22 qubits. The speedup climbs to 1.19x at 28 qubits.

### Interpretation

Looking back at our hypothesis:

1. Our copying rate should be around 12.6 GB/s.

At first it looks like we overestimated this number by a good margin: we only saw a memory transfer of 7.87 GB/s at 28 qubits. This number does include our pinning as well, though, which we estimate at roughly 195 ms.

Looking at our total time: roughly 546 ms − 195 ms (pinning) = 351 ms of raw copying time.

That gives us a raw copying speed of 12.24 GB/s, which is an actual match for the predicted rate.

One part of the hypothesis that was wrong is the distribution of time spent. We predicted that the share of pinning time would go near zero for bigger states. While it is true that we see an increase in bandwidth with bigger states, this bandwidth climbs nowhere near our raw copying speed. At 28 qubits, pinning still takes up 36% of our total memory transfer time.
Pinning is only a fixed cost for small states. For bigger states it grows with the number of pages, just like the copying grows with the number of bytes, so its share shrinks but should not go to zero.

The pinning requires more time as we need to pin more memory, but the more we have to transfer, the stronger we can see the gains of the pinned memory.

2. The GHZ state gets a 1.9x increase at 28 qubits while smaller states see a performance drop.

As anticipated, the smaller states did see a performance drop, mainly due to the pinning overhead. It seems to be a fixed cost there, adding roughly 0.4 ms at both 10 and 14 qubits.
Our anticipated 1.9x increase is also wrong, since we derived it from the ideal scenario of having 12.6 GB/s memory-transfer bandwidth without any pinning cost.

Our total GHZ time is 842.60 ms. Without the kernel runtime, it's 530.22 ms. This gives us 8.10 GB/s bandwidth, which is close to our measured 7.87 GB/s from the pure memory transfer benchmark.

Here the wrong hypothesis stems from leaving out the pinning cost.
If we subtract the 195 ms of pinning, the GHZ state takes 0.65 s and the random circuit 2.40 s. We predicted 0.64 s and 2.38 s, so the pinning explains almost the whole difference.

We see the same trend in the random circuit. We used the 12.6 GB/s as a base and estimated a 1.24x increase.
We see a 1.19x increase, which again lines up with the memory transfer function.
The reason why the increase is smaller than for GHZ, and why it's closer to our estimate, is that here the memory transfer makes up a smaller part of the total function. The kernels take longer, reducing the impact of the memory transfer and the missing pinning cost (23% of the GHZ time vs 7.5% of the random circuit time).

### Decision

| | GHZ | random circuit |
| --- | ---: | ---: |
| 28 qubits | saves 425 ms (1.50x) | saves 491 ms (1.19x) |
| 10 qubits | loses 0.43 ms (0.34x) | loses 0.39 ms (0.55x) |

We will merge this code change into main. We trade a performance drop in small states for a performance gain in bigger states: first, because the big states take the most time, and second, because the time saved on bigger states massively outweighs the time lost on smaller states.
