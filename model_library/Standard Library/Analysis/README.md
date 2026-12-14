# Analysis

Classes for predicting how a design behaves: what is analysed, under which loads and supports, by which method, and how the result is checked.

The plan behind this structure is `docs/proposals/LIBRARY_ROOTS.md`.

## Folders

```text
01Interfaces/  AnalysisModel, AnalysisResult, Criterion, ResultQuantity
02Materials/  MaterialModel
03Idealisation/  Mesh
04Loads/  LoadCase
05Supports/  Support
06Structural/  FEMAnalysis, StaticAnalysis
07Dynamics/  MotionStudy
08Thermal/  SteadyThermal
09Fluids/  CFDAnalysis, FlowAnalysis
10Checks/  MarginOfSafety
```

Runs in the app today: the beam check (`mtstudio/physics/beam.py`), Simulation > Motion (`mtstudio/motion`) and Simulation > Flight (`mtstudio/flight`). They do not yet save their work as instances of these classes; that is step 4 of the build order.

## Rules

- `01Interfaces` holds the contracts. Classes depend on interfaces, never on each other's internals, and other categories use this one only through its interfaces.
- A new subfolder or class is added beside the others; existing classes are not edited to make room.
- The classes here are base classes. A more specific class is added as its own file when a need appears and names the class it specialises in its header: `MT NonlinearStaticAnalysis extends Analysis.Structural.StaticAnalysis {` (for Declarations and Interfaces; the catalogue checks it).
- These are declarations: they say what a thing is and what it connects to. They are not built or run, and a workspace that runs one saves its work as an instance (LIBRARY_ROOTS.md section 3.6, step 4).

## Earlier notes

Analysis classes define solver-independent inputs, boundary conditions, requested outputs, and applicability constraints. Solver execution belongs in an infrastructure adapter. Results are immutable artifacts associated with the exact approved design revision and parameter set used to create them.

In this MT-only runtime, these classes are request declarations. `implementation mock` records the intended operation and inputs; it does not run FEM or CFD or produce analysis artifacts. A solver adapter and an approved model/parameter snapshot are still required for execution.

The learning examples that used to be in `User Library/Examples/Analysis` were removed; they are kept only as test fixtures in `tests/fixtures/removed_models`.
