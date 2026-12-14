# Robotics

Classes for robots: kinematic chains, robot types, end effectors, motion, workcells and digital twins.

The plan behind this structure is `docs/proposals/LIBRARY_ROOTS.md`.

## Folders

```text
01Interfaces/  ControllerInterface, RobotInterface
02Kinematics/  KinematicChain
03Robots/  Robot
04EndEffectors/  EndEffector
05Motion/  Trajectory
06Cells/  Workcell
07Twins/  RobotTwin
```

Runs in the app today: the robot twin (`mtstudio/robotics/twin.py`). The UR10e, UR15 and YuMi models in `User Library/Robotics` are to become instances of these classes.

## Rules

- `01Interfaces` holds the contracts. Classes depend on interfaces, never on each other's internals, and other categories use this one only through its interfaces.
- A new subfolder or class is added beside the others; existing classes are not edited to make room.
- The classes here are base classes. A more specific class is added as its own file when a need appears and names the class it specialises in its header: `MT NonlinearStaticAnalysis extends Analysis.Structural.StaticAnalysis {` (for Declarations and Interfaces; the catalogue checks it).
- These are declarations: they say what a thing is and what it connects to. They are not built or run, and a workspace that runs one saves its work as an instance (LIBRARY_ROOTS.md section 3.6, step 4).
