# S1 GPU software stack

The baseline environment recorded in `results/env.json` was Windows 11 on an
NVIDIA GeForce RTX 4060 Ti (8,188 MiB VRAM, compute capability 8.9). The stack
used NVIDIA driver 621.14, the CUDA 12.8 runtime supplied by the PyTorch wheel,
cuDNN 91900 as reported by PyTorch, PyTorch 2.11.0+cu128, torchvision
0.26.0+cu128, and Python 3.13.16.

```text
RTX 4060 Ti (sm_89) → NVIDIA driver → CUDA runtime / cuDNN → PyTorch → pipeline
```

The driver must support the CUDA runtime used by the wheel. If it is too old,
CUDA initialization can fail with an insufficient-driver error; the mismatch is
between the CUDA runtime and driver, before the model can use the GPU. A binary
containing only native `sm_90` GPU code cannot execute on this `sm_89` GPU; it
needs a compatible kernel image, or suitable PTX that the driver can compile.

This stack description was prepared with AI assistance from the recorded
environment; review it against the actual machine before submission.
