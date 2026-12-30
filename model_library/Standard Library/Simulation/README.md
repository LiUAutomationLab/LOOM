# Simulation

Classes for predicting how a design behaves under loads, heat, flow or motion: what is analysed, by which method, and how the result is checked. The Strength
and Thermal tabs of the Analysis workspace and the Motion tab of Simulation save their studies as instances of them. The other checks in Analysis use no class here.

This folder was called Analysis until 2026-12-23. A study saved before that still opens: its old class names are read as the ones here
(`mtstudio/language/mt_instances.py`).

The plan behind this structure is `docs/proposals/LIBRARY_ROOTS.md`.

## Folders

```text
01Interfaces/  AnalysisModel, AnalysisResult, Criterion, ResultQuantity
02Materials/  MaterialModel
03Idealisation/  Mesh
04Loads/  Load, LoadCase
05Supports/  Support
06Structural/  StaticAnalysis
07Dynamics/  MotionStudy
08Thermal/  SteadyThermal
09Fluids/  CFDAnalysis, FlightPerformance, FlowAnalysis
10Checks/  MarginOfSafety
```

Runs in the app today:
- Analysis > Strength > Frame check: beam theory on weldment members (`mtstudio/physics/beam.py`), with natural frequencies; agents run it as `structure.frame`.
- Analysis > Strength > Solid stress: linear finite elements, solver Fitted (the usual one) on a mesh of the exact solid, by Gmsh and CalculiX (`mtstudio/physics/fitted_fea.py`), or solver Quick on a mesh of cubes (`mtstudio/physics/solid_fea.py`); agents run it as `structure.solid`. The saved study names the solver.
- Simulation > Motion (`mtstudio/motion`) and Simulation > Motion > Flight, an optional tool that is off by default (`mtstudio/flight`).

Save as study writes each run as an instance of these classes (StaticAnalysis, MotionStudy, FlightPerformance, with ResultQuantity and MarginOfSafety parts). Load cases are kept per project in `harness/loadcases.json`. SteadyThermal is what Analysis > Thermal saves. FlowAnalysis and CFDAnalysis are declarations with nothing to run them yet (planned). FEMAnalysis was retired on 2026-12-22: a finite element study is StaticAnalysis with method "finite element".

## Rules

- `01Interfaces` holds the contracts. Classes depend on interfaces, never on each other's internals, and other categories use this one only through its interfaces.
- A new subfolder or class is added beside the others; existing classes are not edited to make room.
- The classes here are base classes. A more specific class is added as its own file when a need appears and names the class it specialises in its header: `MT NonlinearStaticAnalysis extends Simulation.Structural.StaticAnalysis {` (for Declarations and Interfaces; the catalogue checks it).
- These are declarations: they say what a thing is and what it connects to. They are not built or run, and a workspace that runs one saves its work as an instance (LIBRARY_ROOTS.md section 3.6, step 4).

## Earlier notes

Analysis classes define solver-independent inputs, boundary conditions, requested outputs, and applicability constraints. Solver execution belongs in an infrastructure adapter. Results are immutable artifacts associated with the exact approved design revision and parameter set used to create them.

In this MT-only runtime, these classes are request declarations. `implementation mock` records the intended operation and inputs; it does not run FEM or CFD or produce analysis artifacts. A solver adapter and an approved model/parameter snapshot are still required for execution.

The learning examples that used to be in `User Library/Examples/Analysis` were removed; they are kept only as test fixtures in `tests/fixtures/removed_models`.
