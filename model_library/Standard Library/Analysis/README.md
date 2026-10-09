# Analysis MT Classes

Recommended structure:

```text
01Examples/01Aircraft/
01Examples/02Furniture/
02FEM/
03CFD/
04Shared/
```

Analysis classes define solver-independent inputs, boundary conditions, requested outputs, and applicability constraints. Solver execution belongs in an infrastructure adapter. Results are immutable artifacts associated with the exact approved design revision and parameter set used to create them.

