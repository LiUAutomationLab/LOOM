# Systems

Classes for the aspects of an object apart from its product structure: functions, system elements and the interfaces between them, locations, and the allocation of functions to elements.

The plan behind this structure is `docs/proposals/LIBRARY_ROOTS.md`.

## Folders

```text
01Interfaces/  AspectInterface
02Functions/  Function
03Elements/  SystemElement, SystemInterface
04Locations/  Location
05Allocation/  Allocation
```

These follow the aspects of IEC 81346 and the SPS2027 common model (function, product, location).

## Rules

- `01Interfaces` holds the contracts. Classes depend on interfaces, never on each other's internals, and other categories use this one only through its interfaces.
- A new subfolder or class is added beside the others; existing classes are not edited to make room.
- The classes here are base classes. A more specific class is added as its own file when a need appears and names the class it specialises in its header: `MT NonlinearStaticAnalysis extends Simulation.Structural.StaticAnalysis {` (for Declarations and Interfaces; the catalogue checks it).
- These are declarations: they say what a thing is and what it connects to. They are not built or run, and a workspace that runs one saves its work as an instance (LIBRARY_ROOTS.md section 3.6, step 4).
