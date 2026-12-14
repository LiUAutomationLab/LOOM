# User Library

Each direct subfolder is a project. MT files and project-specific reusable
classes live inside that folder, reusable parts in its `library` subfolder.
Project folders can be created from the GUI; the folder appears here
immediately, even before it contains an MT file.

## Projects

**Benchmarks**, the reference projects. Start with B2SimpleTruss.

| Project | What it shows |
| --- | --- |
| B2SimpleTruss | A simple truss; the place to start |
| B3SlopedRoof, B4DiagonalPanels, B5WovenCurves | The other reference benchmarks |
| GrasshopperBenchmarks | B1 (variable-thickness pipe: station lists, ruled loft) and two Map examples |

**Learning**

| Project | What it shows |
| --- | --- |
| SimpleFuselage | The Learn tutorials' fuselage |
| ClassExamples | One generated usage example per Standard Library class |
| SurfaceDemo | Extruding an open sketch into a surface, then thickening it |
| PracticeProblems | Graded practice parts by level, with held-out problems |
| HandBuilt | Hand-built parts: bearing housing, mounting bracket, pillow block |

**Kernel and workspace demos**

| Project | What it shows |
| --- | --- |
| Table, KernelShowcase | The solid kernel |
| CokeBottle | Planes and sketches |
| CadTools | Shell, hole, sheet metal, weldment |
| JointChainDemo | Typed joints |
| DielessFolding | Forming simulation |
| PaperPlane | Flight simulation |
| HumanArm | A seven-joint arm for Simulation > Motion |
| Robotics | UR10e, UR15, YuMi |

**Products**

| Project | What it shows |
| --- | --- |
| Bicycle | A parametric road/gravel bike from native cylinders, spheres and plates |
| RoadBike | A road bike as an assembly of real parts, with cables, joints and drawings |
| FoldingScooter | An e-scooter using every Design and Fabricate method |
| ToolBox | A cantilever tool box whose trays open on a linkage |
| ChessSet | A Staunton set on a veneered board; turned and SubD pieces |
| IPhone18Pro, GamingSet, SoccerBall | Consumer product models |

**STEP imports**

| Project | What it shows |
| --- | --- |
| WingBeam | A 43-part CATIA wing beam, its parts rebuilt as editable sketches |
| WingBeamStepOnly | The same assembly kept exact from STEP; convert parts one by one |

The agent also makes `_SpecBuild` and `_StepBuild` here while it builds a part;
they are scratch folders and may be deleted.

## Held results

Each project's `.mt-held` folder caches slow kernel results so a model opens
quickly. It is not in git and is rebuilt on demand, so deleting it is safe, but
the next open of a large model (Bicycle, RoadBike, WingBeam) is slow.

## Your own work

For coursework, create a uniquely named project rather than editing the supplied
examples. Back up your MT files and project library before updating the app.
Shared methods live in `../Standard Library` and are referenced by qualified MT
class name. See the root [student guide](../../README.md) for setup and updates.
