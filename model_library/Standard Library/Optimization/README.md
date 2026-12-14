# Optimization

Classes for choosing a design: the problem (variables, objectives, constraints), how points are sampled, the optimizer, surrogates, studies and the decision.

The plan behind this structure is `docs/proposals/LIBRARY_ROOTS.md`.

## Folders

```text
01Interfaces/  Evaluator, StudyResult
02Problem/  Constraint, DesignVariable, Objective, OptimizationProblem
03DOE/  DOEGenerator, SamplingPlan
04Optimizers/  Optimizer
05Surrogates/  Surrogate
06Studies/  ParameterSweep
07Decision/  ParetoFront
08Visualization/  Visualization
```

Runs in the app today: the Optimise workspace (`mtstudio/optimization`), with the sampling methods and the algorithms `nsga2`, `random_search`, `simplex`, `surrogate` and `none`. `Optimizer.method` lists exactly those.

## Rules

- `01Interfaces` holds the contracts. Classes depend on interfaces, never on each other's internals, and other categories use this one only through its interfaces.
- A new subfolder or class is added beside the others; existing classes are not edited to make room.
- The classes here are base classes. A more specific class is added as its own file when a need appears and names the class it specialises in its header: `MT NonlinearStaticAnalysis extends Analysis.Structural.StaticAnalysis {` (for Declarations and Interfaces; the catalogue checks it).
- These are declarations: they say what a thing is and what it connects to. They are not built or run, and a workspace that runs one saves its work as an instance (LIBRARY_ROOTS.md section 3.6, step 4).

## Earlier notes

Classes describe design variables, objective/constraint references, experiment generation, optimizer strategy, and result presentation. They reference Engineering or Analysis outputs through typed interfaces; they do not contain optimizer algorithms in MT source. Python implementations belong in backend adapters selected by an implementation mapping.

In this MT-only runtime, `implementation mock` and `implementation web` are declarations of intended operations. DOE generation, optimization, and optimization visualization are not executed by the point/line evaluator. Referenced objectives, analysis results, and implementation adapters must be supplied before running a study.

The learning examples that used to be in `User Library/Examples/Optimization` were removed; they are kept only as test fixtures in `tests/fixtures/removed_models`.
