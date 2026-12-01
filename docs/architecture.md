# Architecture


```mermaid
classDiagram
    direction TB

    class Circuit {
        -circuitList : list of unique_ptr~Operation~
        +add(Matrix2 matrix, int qubit)
        +addCnot(int controlBit, int targetBit)
        +run(VectorState& state)
    }

    class Operation {
        <<abstract>>
        +apply(VectorState& state)*
    }

    class SingleQubitGate {
        -matrix : Matrix2
        -qubit : int
        +apply(VectorState& state)
    }

    class CnotGate {
        -controlBit : int
        -targetBit : int
        +apply(VectorState& state)
    }

    class GateAppliers {
        <<functions>>
        +applySingleQubitGate(VectorState& state, int qubit, Matrix2 matrix)
        +applyCnotGate(VectorState& state, int controlBit, int targetBit)
    }

    class detail {
        <<namespace>>
        +getPairIndices(size_t pairNumber, int qubit)
        +calculateAmplitudes(Matrix2 matrix, pair oldAmps)
    }

    class VectorState {
        -amplitudes : vector~complex~double~~
        +data()
        +getSize() size_t
        +getAmplitudeOfIndex(size_t index)
        +sample(unsigned seed) size_t
    }

    Circuit "1" *-- "*" Operation : owns
    Operation <|-- SingleQubitGate : inherits
    Operation <|-- CnotGate : inherits
    SingleQubitGate ..> GateAppliers : calls applySingleQubitGate
    CnotGate ..> GateAppliers : calls applyCnotGate
    GateAppliers ..> detail : uses
    GateAppliers ..> VectorState : reads and writes amplitudes via data
    Circuit ..> VectorState : run borrows it by reference
```



## Decisions:


In order to implement our GPU backend, we need to adjust some of our architecture.

In order to avoid long data copying, we will only copy the state vector once from the host to the device. This will happen at the beginning of our `circuit.run()`. We manipulate the state on the device and only copy the state back once we have completed the computations.

We do not have to change much of our current architecture, but since we initialize the device buffer in our circuit, we will have to pass it down through our functions so our kernel can manipulate our data.

### How do we pass the 2x2 matrix:

We pass the matrix as a parameter value. The reason why we don't save it in `__constant__` memory is to avoid extra CUDA calls: we would have to assign the matrix before every kernel launch. The CPU would also have to wait for previous gates to finish, since we can't overwrite the constant memory with a new matrix while the old one is still in use. The by-value matrix lies in constant memory anyway, so we won't lose any speed.

### How many threads per block:

For the naive GPU version, I chose 256 threads since it seems to be a standard number. We will fine-tune this in phase 3 (optimization).

### CNOT: half of the threads are idle:

At the moment, CNOT only works through pairs whose control bit is 1 – this leaves half of the threads idle. This is something we will look out for in phase 3.


### Limits of variables and hardware:

We work with unsigned ints for various CUDA variables (`threadIdx.x` etc.). Our `workerId` is a uInt and wraps around at n = 34. This is fine since our NVIDIA T4 GPU only has enough memory for states up to n = 29. We are hardware-limited and will not concern ourselves with the uInt wraps, since we would need 256 GB of DRAM to experience uInt overflows.
