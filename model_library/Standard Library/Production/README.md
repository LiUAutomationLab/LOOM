# Production

Classes for making the product: resources, material handling, operations and process steps, process plans, stations and lines, quality control and line simulation.

The plan behind this structure is `docs/proposals/LIBRARY_ROOTS.md`.

## Folders

```text
01Interfaces/  MaterialFlowPort, ProductInterface, ResourceInterface
02Resources/  Resource
03MaterialHandling/  Conveyor
04Processes/  Operation, ProcessStep
05Planning/  ProcessPlan
06Systems/  Station
07Quality/  ControlCharacteristic
08Simulation/  LineSimulation
```

Robots moved to `Robotics`; a Station uses one through `Robotics.Interfaces.RobotInterface`. Process classes are to read the rule tables in `Specs` (machining, tools, weld, sheet and plastic rules).

## Rules

- `01Interfaces` holds the contracts. Classes depend on interfaces, never on each other's internals, and other categories use this one only through its interfaces.
- A new subfolder or class is added beside the others; existing classes are not edited to make room.
- The classes here are base classes. A more specific class is added as its own file when a need appears and names the class it specialises in its header: `MT NonlinearStaticAnalysis extends Simulation.Structural.StaticAnalysis {` (for Declarations and Interfaces; the catalogue checks it).
- These are declarations: they say what a thing is and what it connects to. They are not built or run, and a workspace that runs one saves its work as an instance (LIBRARY_ROOTS.md section 3.6, step 4).

## Earlier notes

Production classes describe resources, stations, operations, material flow, capability limits, and production interfaces. They may consume approved product geometry or engineering properties but do not modify the product model implicitly. Any manufacturing-driven design change is proposed as a normal design revision.

In this MT-only runtime, equipment classes and `implementation mock` examples are descriptive definitions. No robot controller, conveyor simulation, or manufacturing adapter is executed. Resource counts and other request parameters are forwarded explicitly in the example declarations.

The learning examples that used to be in `User Library/Examples/Production` were removed; they are kept only as test fixtures in `tests/fixtures/removed_models`.
