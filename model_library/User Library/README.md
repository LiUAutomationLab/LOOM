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
| FirstPlate | A plate with a row of holes: the first model in the README |
| SimpleFuselage | The Learn tutorials' fuselage |
| ClassExamples | One generated usage example per Standard Library class |
| SurfaceDemo | Extruding an open sketch into a surface, then thickening it |
| HandBuilt | Hand-built parts: a bearing housing and a mounting bracket |

**Kernel and workspace demos**

| Project | What it shows |
| --- | --- |
| Table, KernelShowcase | The solid kernel |
| CadTools | Shell, hole, sheet metal, weldment |
| JointChainDemo | Typed joints |
| DielessFolding | Forming simulation |
| PaperPlane | Flight simulation |
| HumanArm | A seven-joint arm for Simulation > Motion |
| Robotics | UR10e, UR15, YuMi |

**Products**

| Project | What it shows |
| --- | --- |
| GasTurbine | A 50 MW gas turbine of about 4,200 parts: a study model, not a design to build |
| Bicycle | A parametric road/gravel bike from native cylinders, spheres and plates |
| RoadBike | A road bike as an assembly of real parts, with cables, joints and drawings |
| FoldingScooter | An e-scooter using every Design and Fabricate method |
| ToolBox | A cantilever tool box whose trays open on a linkage |
| ChessSet | A Staunton set on a veneered board; turned and SubD pieces |
| Smartphone, GamingSet, SoccerBall | Consumer product models |

The agent also makes `_SpecBuild` and `_StepBuild` here while it builds a part;
they are scratch folders and may be deleted.

## Drafts

A new MT file made without choosing a project is a draft: a folder of its own here, tagged `draft` in its `project.json` and listed under
**Drafts** in the app. Rename it, or move it to a project, to keep it.

## Held results

Each project's `.mt-held` folder caches slow kernel results so a model opens
quickly. It is not in git and is rebuilt on demand, so deleting it is safe, but
the next open of a large model (Bicycle, RoadBike) is slow.

## Your own work

Create a project of your own rather than editing the supplied
examples. Back up your MT files and project library before updating the app.
Shared methods live in `../Standard Library` and are referenced by qualified MT
class name. See the root [README](../../README.md) for setup and updates.
