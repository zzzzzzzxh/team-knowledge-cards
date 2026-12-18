# Operator numerics

**Triggers**  tensor dump, dtype, precision, tolerance, GPU, NPU, kernel mismatch

## Use

1. Match input values, shapes, strides, masks, operator attributes and reference precision. If inputs already differ, move upstream before assigning blame to the kernel.
2. Check nonfinite values and their positions separately. For finite values use the agreed metric and tolerance. Near zero, report absolute error alongside relative error. Do not invent a passing threshold.
3. Locate the first measured deviation by comparing intermediate outputs for the same sample. If available, change one variable such as the implementation or accumulation precision while holding the input fixed. If no deviation exceeds tolerance, report the tested scope only.

## Distill

Keep the operator, input shape, device, dtype, reference, metric, tolerance and observed difference. Record the reproducing condition and a passing control when available. Omit raw tensors. A change in one kernel output alone cannot explain a downstream score drop.
