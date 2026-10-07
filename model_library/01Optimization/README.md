# Optimization MT Classes

Recommended structure:

```text
01Examples/01Aircraft/
01Examples/02Furniture/
02DOE/
03Optimizers/
04Visualization/
```

Classes describe design variables, objective/constraint references, experiment generation, optimizer strategy, and result presentation. They reference Engineering or Analysis outputs through typed interfaces; they do not contain optimizer algorithms in MT source. Python implementations belong in backend adapters selected by an implementation mapping.

