# Optimization MT Classes

Recommended structure:

```text
02DOE/
03Optimizers/
04Visualization/
```

Learning examples live in `User Library/Examples/Optimization`.

Classes describe design variables, objective/constraint references, experiment generation, optimizer strategy, and result presentation. They reference Engineering or Analysis outputs through typed interfaces; they do not contain optimizer algorithms in MT source. Python implementations belong in backend adapters selected by an implementation mapping.

In this MT-only runtime, `implementation mock` and `implementation web` are declarations of intended operations. DOE generation, optimization, and optimization visualization are not executed by the point/line evaluator. Referenced objectives, analysis results, and implementation adapters must be supplied before running a study.

