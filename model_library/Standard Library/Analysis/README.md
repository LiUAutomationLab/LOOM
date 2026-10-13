# Analysis MT Classes

Recommended structure:

```text
02FEM/
03CFD/
04Shared/
```

Learning examples live in `User Library/Examples/Analysis`.

Analysis classes define solver-independent inputs, boundary conditions, requested outputs, and applicability constraints. Solver execution belongs in an infrastructure adapter. Results are immutable artifacts associated with the exact approved design revision and parameter set used to create them.

In this MT-only runtime, these classes are request declarations. `implementation mock` records the intended operation and inputs; it does not run FEM or CFD or produce analysis artifacts. A solver adapter and an approved model/parameter snapshot are still required for execution.

