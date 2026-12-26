# Mechatronics

Classes for sensors, actuators, motors, drives, signals, controllers and wiring harnesses.

The plan behind this structure is `docs/proposals/LIBRARY_ROOTS.md`.

## Folders

```text
01Interfaces/  PowerInterface, SignalInterface
02Sensors/  Sensor
03Actuators/  Actuator, Drive, Motor
04Signals/  Signal
05Control/  Controller
06Wiring/  WiringHarness
```

The routed geometry of a cable or harness stays in `Geometry/18Cables`; these classes say what it carries.

## Rules

- `01Interfaces` holds the contracts. Classes depend on interfaces, never on each other's internals, and other categories use this one only through its interfaces.
- A new subfolder or class is added beside the others; existing classes are not edited to make room.
- The classes here are base classes. A more specific class is added as its own file when a need appears and names the class it specialises in its header: `MT NonlinearStaticAnalysis extends Simulation.Structural.StaticAnalysis {` (for Declarations and Interfaces; the catalogue checks it).
- These are declarations: they say what a thing is and what it connects to. They are not built or run, and a workspace that runs one saves its work as an instance (LIBRARY_ROOTS.md section 3.6, step 4).
