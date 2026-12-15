# Error sweep, CPU: float vs double

Files: benchmarks/results/2026-12-14-cpu-float-error-sizes

## 10 qubits

```
pairs compared:          3
smallest max |error|:    3.496e-05
median of max |error|:   3.579e-05
largest max |error|:     3.742e-05
worst pair:              seed 42, qubit 7, after 9798 gates
  p_double / p_float:    0.52297877621155631 / 0.5229413594761354
float epsilon:           1.192e-07
```

| seed | qubit | max error | after gates | median error | last error |
|---:|---:|---:|---:|---:|---:|
| 42 | 7 | 3.742e-05 | 9798 | 1.834e-05 | 3.494e-05 |
| 44 | 7 | 3.579e-05 | 9850 | 1.719e-05 | 3.516e-05 |
| 43 | 7 | 3.496e-05 | 9889 | 1.730e-05 | 3.368e-05 |

plot: benchmarks/results/2026-12-14-cpu-float-error-sizes/error-sweep-cpu-n10.png

## 15 qubits

```
pairs compared:          3
smallest max |error|:    3.458e-05
median of max |error|:   3.562e-05
largest max |error|:     3.686e-05
worst pair:              seed 42, qubit 7, after 9973 gates
  p_double / p_float:    0.50352271387567138 / 0.50348585629890907
float epsilon:           1.192e-07
```

| seed | qubit | max error | after gates | median error | last error |
|---:|---:|---:|---:|---:|---:|
| 42 | 7 | 3.686e-05 | 9973 | 1.831e-05 | 3.685e-05 |
| 44 | 7 | 3.562e-05 | 9973 | 1.722e-05 | 3.557e-05 |
| 43 | 7 | 3.458e-05 | 9983 | 1.764e-05 | 3.415e-05 |

plot: benchmarks/results/2026-12-14-cpu-float-error-sizes/error-sweep-cpu-n15.png

## 20 qubits

```
pairs compared:          3
smallest max |error|:    3.436e-05
median of max |error|:   3.557e-05
largest max |error|:     3.669e-05
worst pair:              seed 42, qubit 7, after 9999 gates
  p_double / p_float:    0.49964217837313557 / 0.49960549051973097
float epsilon:           1.192e-07
```

| seed | qubit | max error | after gates | median error | last error |
|---:|---:|---:|---:|---:|---:|
| 42 | 7 | 3.669e-05 | 9999 | 1.813e-05 | 3.669e-05 |
| 44 | 7 | 3.557e-05 | 9999 | 1.724e-05 | 3.557e-05 |
| 43 | 7 | 3.436e-05 | 9966 | 1.765e-05 | 3.434e-05 |

plot: benchmarks/results/2026-12-14-cpu-float-error-sizes/error-sweep-cpu-n20.png

## Across sizes

| qubits | pairs | smallest max | median max | largest max |
|---:|---:|---:|---:|---:|
| 10 | 3 | 3.496e-05 | 3.579e-05 | 3.742e-05 |
| 15 | 3 | 3.458e-05 | 3.562e-05 | 3.686e-05 |
| 20 | 3 | 3.436e-05 | 3.557e-05 | 3.669e-05 |

plot: benchmarks/results/2026-12-14-cpu-float-error-sizes/error-sweep-cpu-sizes.png
