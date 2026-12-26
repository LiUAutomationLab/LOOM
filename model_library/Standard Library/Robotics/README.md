# Robotics

Classes for robots: kinematic chains, robot types, end effectors and grasps, motion and programs, workcells and stations, digital twins
and live links, sensors, navigation for mobile robots, and data for robot learning.

The plan behind this structure is `docs/proposals/LIBRARY_ROOTS.md`.

## Folders

```text
01Interfaces/  ControllerInterface, RobotInterface
02Kinematics/  KinematicChain
03Robots/  Robot
04EndEffectors/  EndEffector, Grasp
05Motion/  RobotProgram, Trajectory
06Cells/  RobotStation, Workcell
07Twins/  LiveLink, RobotTwin
08Sensing/  RobotSensor
09Navigation/  MobileRoute, OccupancyMap
10Learning/  EpisodeDataset, TrainingEnvironment
```

Runs in the app today: the Robotics workspace (`mtstudio/robotics/`, `/api/robotics/<tool>`, agent tools `robot.*`). Its ribbon opens one
panel with a page per button, on any model whose joints make a chain (an arm) and on models with no joints (a hall to drive in):
- Robot: overview, tool point, joint limits, scene, collision pairs, robot description (URDF, MJCF, SDF, ROS 2 package), Import robot;
- Kinematics and Manipulation: jog, reach a point, poses, reach envelope and surface, targets, path around, straight move, pick and place, grasps;
- Programs: program run offline, timing, robot code (URScript, RAPID, KRL, CSV, JSON), base placement, safety distance;
- Navigation, Control, Sensing: floor map, route and Nav2 files; holding loads and tracking; laser scan, depth picture, inertial unit, hand-eye;
- Digital twin and Learning: Live link and ROS 2 bridge (read only), the UR monitor (`mtstudio/robotics/twin.py`); recorded episodes and a Gymnasium environment.

What a model is set up with is its station (RobotStation), kept in the Stations folder beside the model. Save as study on the UR monitor
writes a RobotTwin instance. The UR10e and YuMi models in `User Library/Robotics` are robots by their joints; WorkshopHall is a place
to drive in.

## Rules

- `01Interfaces` holds the contracts. Classes depend on interfaces, never on each other's internals, and other categories use this one only through its interfaces.
- A new subfolder or class is added beside the others; existing classes are not edited to make room.
- The classes here are base classes. A more specific class is added as its own file when a need appears and names the class it specialises in its header: `MT NonlinearStaticAnalysis extends Simulation.Structural.StaticAnalysis {` (for Declarations and Interfaces; the catalogue checks it).
- These are declarations: they say what a thing is and what it connects to. They are not built or run, and a workspace that runs one saves its work as an instance (LIBRARY_ROOTS.md section 3.6, step 4).
