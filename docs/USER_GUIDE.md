# LOOM user guide

The [README](../README.md) covers installation and the first exercise. This guide holds the rest: running and updating
Studios, the examples, a tour of the interface, files and libraries, the optional AI chat and voice, and troubleshooting.

## Running Studios

One script does everything after setup: `studio.ps1` on Windows, `./studio.sh` on macOS and Linux, followed by what you
want (`start`, `stop`, `update`, `list`, `help`). The macOS script takes the same words with `--` options
(`--port 3032`, `--background`, `--restart`, `--check`).

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\studio.ps1 start
```

The start window is the server itself: keep it open and visit **http://127.0.0.1:3031/**; **Ctrl+C** stops it.
To run without a window, add `-Background` (and `-Open` to open the page); stop it later with `studio.ps1 stop`.
The log of a background Studio is `output\studio-3031.log`.

**If a Studio is already running**, start says so and tells you where: its address, the checkout it belongs to, its
commit, when it started and whether its code is behind. A Studio of this checkout is opened for you instead of starting
a second one; one that belongs to another checkout leaves yours to start on the next free port (if you gave `-Port`,
nothing is started and it says why). `studio.ps1 list` shows every Studio on the computer.

Other start options: `-Port N`, `-Restart` (stop this checkout's Studio first, so the newest code loads), `-Build`
(rebuild the interface first), `-NoOpen`. `stop` takes `-Port N` too.

### Updating a running Studio

A Studio never updates itself: after a `git pull` or any edit, the server keeps the code it loaded when it started, and
the page keeps the interface it loaded. One command pulls, rebuilds the interface and restarts:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\studio.ps1 update              # every Studio of this checkout
powershell -NoProfile -ExecutionPolicy Bypass -File .\studio.ps1 update -Port 3031
powershell -NoProfile -ExecutionPolicy Bypass -File .\studio.ps1 update -Check       # only say what is out of date (-DryRun: say what it would do)
```

It also updates a checkout with commits of its own: origin is merged in (nothing is pushed; add `-NoMerge` to stop
instead). It never touches a Studio of another checkout, and it stops, changing nothing, when a file the pull would
change has uncommitted edits, or undoes a merge that conflicts. The restarted Studio runs without a window. The
"Update and restart" button in the status bar does the same update, on macOS too. After an update, reload the page
with Ctrl+F5.

`studio.ps1 stable -Port N` moves the Studio on that port into a second checkout nobody edits (`<this folder>-stable`,
following origin/main), so other people's half-finished edits never run in the Studio you keep open.

### Updating by hand

Stop the server and check you are on `main` (`git status`, `git branch --show-current`). Back up your own models first. If
Git reports changes to supplied files, keep them with a local commit or stash before pulling:

```powershell
git stash push --include-untracked -m "My work before LOOM update"
git pull --ff-only origin main
git stash pop
powershell -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1
```

If a pull or stash reports conflicts, stop; `git merge --abort` goes back. Avoid `reset --hard`, forced pulls and
deleting your work. Ignored local settings and runtime data are not included in the stash.

The application binds to localhost. After setup, modelling works without an internet connection.

## Your first five minutes

1. Open **User Library → Table → TableAssembly**. Choose **Split** at the top to see the code beside the model.
2. Change a number in the code, or in the **Inspect** tab. The model follows.
3. Press **Ctrl+K** and type what you want to do.
4. Open the **Learn** panel (the graduation cap) for the guided tutorials.
5. Make your own with **New project**. Keep your work there, so an update never touches it.

For coursework, give the project a unique name such as `Student_Alex`, add your files with **New MT file**, and back the project up before you update.

## Examples to explore

Start with **Table**.

| Project | What to explore |
|---|---|
| [Table](<../model_library/User Library/Table/TableAssembly.mt>) | A small assembly: a top, four legs, a box and a cup, each part in its own file, placed by joints. Recommended first example. |
| [RoadBike](<../model_library/User Library/RoadBike/RoadBike.mt>) | A road bike as an assembly of real parts placed on the frames they give, with lights, cables, joints and drawings: 364 solids, among them a chain of single links. |
| [ToolBox](<../model_library/User Library/ToolBox/ToolBox.mt>) | A cantilever tool box with its tools; the trays open on a linkage. |
| [FoldingScooter](<../model_library/User Library/FoldingScooter/FoldingScooter.mt>) | An e-scooter that folds, for **Simulation → Kinematics** and **Dynamics**. |
| [ChessSet](<../model_library/User Library/ChessSet/ChessSet.mt>) | A Staunton set: each turned or SubD piece is a component placed at its square. |
| [Smartphone](<../model_library/User Library/Smartphone/Smartphone.mt>) | A phone built from a published dimensional drawing, with material-tagged solids in 17 groups; set `bodyMaterial` / `glassMaterial` to switch colours. Internal layout, corner radius and plateau rise are estimates. |
| [CADToolsExample](<../model_library/User Library/CADToolsExample/CADToolsExample.mt>) | A small controller stand that uses each kind of part tool once: a welded frame, a folded sheet-metal tray and guides, a machined plate, and a moulded housing with a hinged lid and its injection mould. Each part is its own file in `Parts/Made`. |
| [GamingSet](<../model_library/User Library/GamingSet/GamingSetup.mt>) | A desk, chair and drawer unit placed as one scene; each piece is its own MT file. |
| [Robotics](<../model_library/User Library/Robotics/>) | a UR10e arm built from its DH table (drawn at its shoulder and elbow offsets, with a `toolPoint` output, the measured housings, caps and tool flange and the published link masses and joint speeds), a Robotiq Hand-E gripper with one opening input (0 to 50 mm), the Robotiq 2F-85 and 2F-140 grippers on hinged links (0 to 85 and 0 to 140 mm; Robotics does not drive hinged fingers yet), the UR10e with that gripper on its flange and a short pick and place, the two-armed ABB YuMi with its hands and control cabinet (7 joints per arm, measured from published data), a YuMi lab cell, and a workshop hall for floor maps and routes: open one, then the **Robotics** workspace. |
| [PaperPlane](<../model_library/User Library/PaperPlane/PaperPlane.mt>) | A paper dart folded from one A4 sheet, for **Simulation → Dynamics → Flight**. |

Export any model from **File → Export** or with `/api/library/export?path=...&format=step|stl|bom|svg|analysis`
(STEP assembly with colours, mesh, bill of materials, dimensioned drawing, mass/centre of gravity/interference report).

## Finding your way around the Studio

The model is always the MT text. The views at the top right (**Part**, **Assembly** or **Document**, named after
what the open file is and showing it in 3D, then **Code**, **Split**, **Nodes** and **Graph**) are different ways of reading and editing it, and every edit made in a view is written back as MT lines. The workspace menu
at the left of the ribbon chooses which tools the ribbon offers; the model and the views stay as they are.
The Design, Analysis and Review tabs have the same groups in the same order: Make, Change, Arrange, Reference, Check, then Output or
Set up. A group shows its usual tools; click its name for the rest. In a narrow window a group becomes one button that opens the
same list.

The workspace menu (the button at the left of the ribbon) lists Agentic first, then the workspaces in the order a product goes through them, then Learn.

| Workspace | What it is for |
|---|---|
| Agentic | **Ask** (questions to the assistant about the open model), the agents and what they work on: **Orchestrate** (Proposals, Agents, Skills, Models, Project memory, Automations, Plugins, Outside agents), the **Brief** and **Versions** ([design harness](harness/README.md)). |
| Design | Everything a part or assembly is modelled with: **Sketch** (lines, arcs, circles, splines, constraints, dimensions, trim, mirror and patterns that revolve, extrude or loft into solids), **Solid** (solids, holes, fillets and patterns), **Reference**, **Surface**, **Assemble** (mates, typed joints, exploded view) and **Insert**. The process tabs **Sheet** (flat pattern, DXF, bend table), **Weldments**, **Plastic**, **Threads**, **Drilling**, **Pipes** and **Cables** can be shown or hidden from the **+** beside the tabs. The material library is **Solid → Library**. |
| Analysis | The model measured and checked: is it right, will it hold, how warm does it get. The **Checks** tab of the Browser keeps what each check found while the Studio is open; a click shows the parts, and a check from before a change says so. **Not run yet** lists the checks that fit the open model; the ribbon has them all. **Measure** (sections, mass properties, stability, colour by value), **Check** (interference with accepted pairs kept in the project, hole alignment between parts, thickness, draft, 3D print and sheet checks, tolerance stack-up, symmetry) **Surface** (zebra, curvature, continuity), **Strength** (**Solid stress**, **Bending and yielding**, **Buckling**, **Frame check**, **Fatigue**) and **Thermal** (**Temperature**: steady temperatures in solid parts; **Heat over time**: how fast a part warms up or cools down; **Thermal stress**: the movement and stress they cause). |
| Review | **Model check** (the review checklist, build quality, watched values that warn you), the drawing check, **Make** (checks, flat patterns, cut lists, bills of materials), **Manage** (parameters, configurations, materials), **What if** (change parameters, sweep a range, compare configurations), **View** (named views, display, **Light**: looks, key light and fill, Render). |
| Simulation | What the model does over time, on two tabs, and how a fluid flows through or round it on a third, **Flow** (see [Flow](#flow)). **Kinematics** is how it moves, with no mass and no force. **By hand** takes the open model apart with one slider and moves its parts within their limits, without a rebuild or a change to the file; its controls are the **Motion** tab of the Browser, beside the tab of the assembly or part. **Over time** drives a joint out and back, or several on a timeline: **Graphs** gives the position, speed and acceleration of the joint, a picked point or a part's turn, with CSV; **Traced path** draws where a picked point goes; **Swept space** shows the room a part needs, its volume and what it runs into. **Interference** finds clashes across the motion. **Dynamics** is what mass and forces do. **Drop** shows whether the model stands or falls over; its peak floor force is a rough estimate that ignores how stiff the part and the floor are, so do not use it to judge strength. You give it a height and a start angle. **Impact** then finds the stress in the part while it hits the floor ([Impact](#impact)). **Joint forces** gives the force and torque every joint carries over time, with motors, loads on a picked point, springs, dampers and joint friction, and saves them as CSV; what you do not give is zero, and closed loops are kept closed. **Send to Solid stress** there finds the stress in one part at one moment of the run, held by nothing: it suggests the hole or pin that carries each joint force, asks where the shapes do not say, and refuses forces that do not balance within 1 %. The part is taken as rigid while it moves. Parts that move together are sent as one group, glued where they touch: overlaps and gaps are named and stop it, a part can be left out with its mass kept, and each part gets its own stress and safety factor. A large group gets finer elements only round the highest stresses, and peaks at glued boundaries, contact edges and sharp inside corners are marked as unreliable. Each pair of parts that touch can be **Glued** or **Contact**: in contact they press, come apart and slide with a friction value you type (0 slides freely), and the answer gives the pressure, the area that presses, the force and the slip or gap. Parts that nothing would hold are named and stop it. A part that is a bolt or screw can be **tightened** with a force you type, or with a torque, a thread diameter and a friction factor K (force = T / (K d)): it is tightened first, then its length is locked and the forces come on, and the answer gives the force, bending and safety factor of each bolt and the clamping force left in each pair. The thread is glued; thread stress, loosening, fatigue and stripping are not checked, and nor are welds. A screw drawn larger than its threaded hole is listed with the overlap: confirm that it is its thread, and for the calculation only the hole is cut to the screw. A head in a plate, or a screw beside its hole, is still stopped as an overlap. It also drops the model, sweeps a joint and shows the torque it needs, and drives a joint with a motor of a given speed and torque limit (**Motor**). **Flight** is an optional tool here: turn it on with the **+** after the tabs. |
| Optimise | Parameter optimisation: set variables and goals in the **Study** tab of the Browser, run the study, read the results in the strip under the 3D view. The 3D view shows the chosen design; **Apply to model** writes it into the model as an unsaved change. Drag the top edge of the strip to make it taller. |
| Robotics | A model set up as a robot: **Robot** (overview, tool point, joint limits, the scene, collision pairs, URDF/MJCF/SDF out, a robot brought in from URDF), **Kinematics** (jog joints, reach a point, poses, reach envelope), **Manipulation** (targets, paths around things, straight moves, pick and place, grasps), **Programs** (programs, timing, robot code in URScript, RAPID or KRL, base placement, safety distances), **Navigation** (floor map, floor routes, Nav2 map), **Control** (holding loads, tracking), **Sensing** (lidar, depth camera, IMU, the virtual camera, hand-eye calibration), **Digital twin** (the UR monitor, live link, ROS) and **Learning** (episode datasets, a Gymnasium training environment). |
| Production | Getting it made: shop and batch, cost and route, cut, machine and print files, packaging and decals. |
| Documents | Dimensioned drawings, Presentations and documents with tables written as functions. Import and export (STEP, IGES, STL, glTF, 3MF and more) are in the **File** menu (**File → Import…**, **File → Export…**) and in **Design → Insert**. |
| Learn | Tutorials and the knowledge graph. |

- **Browser** (top left of the 3D view). In Analysis, Simulation, Robotics and Optimise it has two tabs: the open model on the left, called **Part** or
  **Assembly**, and the workspace's own (**Checks**, **Motion**, **Robot cell**, **Study**) on the right. **Robot cell** lists each robot with its own arms, joints, tool and poses, then the cell they share: scene, targets, programs, sensors. A robot used by reference is one robot; arms drawn in the model's own steps count as one robot together. The model's tree holds **Document Settings** (units, decimals, default material, sheet-metal defaults),
  **Parameters**, **Named Views**, **Origin** (click a plane to select it, double-click to look at it, the **sketch**
  button starts a sketch on it), **Reference**, **Bodies** and **Features**. An assembly shows **Bodies**, **Parts list**,
  **Components**, **Mates** and **Features**, then one roll-back bar for all its steps, which stays under them, and last
  **Notes**, what is written about the assembly. Each component ends in a mark: an anchor is fixed, a green dot is mated and cannot move,
  a ring holds how many ways it can still move (its DOF; "?" when the mates do not tell), a pin is placed by coordinates,
  a ruler follows the layout, a chain link is made from another part, a bolt sits in its hole, and a broken link is not
  connected yet. Point at a mark to read it in words. To see it in the 3D view too, turn on **View options > How a part can move**: the
  selected part gets an arrow for each way it can still slide and a ring for each axis it can turn about. It is off at first, and shows by itself while you add or edit a mate. **Favorites**, **Knowledge**, **Attachments** and **Configurations** appear when the
  model has them.
- **Side panel** (right column): tabs **Chat**, **Inspect**, **Problems** and **History**; it opens on the Chat.
  **Inspect** has one line per parameter. Hover a box to see its allowed range; a value outside it is
  refused with the reason. The `ƒx` pill opens the MT expression behind a value.
- **Dialogs** group their fields in cards, can be dragged and resized, and remember where they were. With the Insert and
  Edit panel open, clicking an object in the 3D view or the Browser fills the field you are on.
- **Sketching**: the chip at the top left shows the degrees of freedom left; Enter finishes the sketch.
- **Typing MT by hand**: a mistyped section name, port, keyword or unit is answered with what it should have been.

### New files and drafts

**New MT file**, the plus button on the tabs and a build started from the Chat all open one blank file, **Untitled**, at once. It is a
**draft**: the library lists it under **Drafts**, its drawings, builds and chats stay with it, and git does not see it. While it is empty it
is used again; **Untitled 2** is made only when Untitled holds something, has edits you have not saved, is being built, or is open in another window.

Start building, or first say what it is: press **Part**, **Assembly**, **Skeleton** or **Document** on the bar over it, and give it a name and a
project (the one you had open is filled in). It is then a real file of that project, with everything that was in it. **Rename** does the same
under the name you type, and **Move to project** puts it in any project. When an agent builds in it, the agent says what it is and names it.
Models that use it are rewritten to the new name. A draft that holds a model cannot become a document, and a project cannot be called Untitled.

The Library shows a project's main assembly first, above its folders. LOOM takes the file with the project's name, or the only file marked as an
assembly at the top of the project. To choose another one, right-click an assembly at the top of the project and pick **Set as main assembly**. Assemblies and
parts have icons of their own.

### One library: a project and what it holds

A project can hold assemblies, parts, documents, drawings and pictures, in any mix, and the Library lists them together in their folders. The
search covers all of them. The list beside the search shows everything, only the models or only the documents. Standards that belong to no project
are under **References**.

New files go to a folder by what they are. A folder is made when its first file needs it:

| New file | Where |
|---|---|
| The first assembly | the top of the project |
| Other assemblies | `Assemblies` |
| Parts | `Parts/Made`, or `Parts/Bought` or `Parts/Fasteners` when you say so in **New MT file** |
| Drawings | `Documents/Drawings` |
| Other documents | `Documents` |

A project that has a `library` folder keeps it, and its new parts go there. To move a file, right-click it and choose **Move to folder**, or drag it
onto a folder of the same project. The models that use it are rewritten.

To see how a project is put together, open its main assembly and choose **Graph**. **Assembly tree** shows the main assembly, down to its parts,
with how many there are of each; for any other file, Graph opens on **Current MT**, and **Assembly tree** is beside it. Click a part to open it. An assembly whose parts are all welded together counts as one item, as in the parts list; unfold it to see its parts. The numbers are read from the code; those that the code does not give (a pattern, or a loop whose
length is worked out) are counted in the built model, and **× ?** means that they cannot be counted.

### Folders for projects

In the Library, the folder button beside **Projects** makes a folder (Samples, YouTube showcase). Drag projects onto it, or right-click one
and choose **Put in folder**. Drag a project back onto **Projects** to take it out. Only the list changes: the files stay where they are, so
models that use the project keep working. The list is `User Library/library-folders.json`.

**Ctrl+K** searches every command, **?** lists the keyboard shortcuts, and **File → About LOOM** shows the version.

### Pictures for slides and reports

**Review → View → Render** (or **Render shots** in **Documents → Presentations**) opens the Render panel over the 3D view. The render uses the light chosen in **Review → View → Light** (also the **Light** list in the panel), and a shot keeps its light. **Aim at face** (in Light › Key light) moves the key light to give a clicked face a highlight. **Turn environment** in the panel turns the HDR image or the room. **Turntable** (under Shots) turns the camera once round the model in 12, 24 or 36 shots and renders them into Presentations. An agent can set the light with the `view_light` tool.

- **Look**: **Realistic** (materials, environment light, soft shadows), **X-ray** (faint glass bodies with bright edges),
  **Highlight** (the bodies you select, then **Use selection**, in amber; the rest faded) or **Flat colour** (one tone:
  teal, steel, paper or the model's own colours).
- **Background**: **Transparent** saves a PNG with no background, so the picture sits on any slide colour.
- **Angle**: type an azimuth and an elevation in degrees and press **Turn**, so the same view can be made again.
- **Render & Save** downloads one picture at the chosen size (up to 4K) and number of samples.
- **Shots** keep a look and a camera together in the project (`Presentations/<model>.shots.json`). **Add shot** keeps
  what you see; **Render all** renders every shot again into `Presentations/<model>/`, for example after the model
  changed. Click a shot's picture to go back to its look and camera.

**Documents > Presentations** shows every shot list of the project with its pictures: **Copy** puts one on the clipboard
to paste on a slide, **Folder** opens the pictures, and **Render in 3D** opens the model with the Render panel.

## Preferences

Open Preferences with the gear at the top right, **Ctrl+,**, or by typing "Preferences" in **Ctrl+K**. Pages are listed
on the left. **Ctrl+F** (or the box at the top) searches every setting by name; a result shows which page it lives on,
and you can change it right there.

Changes wait until you press **Apply** or **OK**. **Cancel** or **Esc** throws them away. **Restore page defaults**
resets only the page you are on, and only after Apply or OK.

| Page | What it holds |
|---|---|
| General | Profiles (below); which view a model opens in, preview tabs, reopening last session's designs, recovery drafts. |
| Appearance | Theme (light, dark, warm dark or the operating system's), interface scale and font, imported colour themes; the **Code editor** card: code font, code theme, formatting, line wrap, minimap, code text size, and **Code an agent writes** (typed with a cursor, faster, or shown at once). |
| Layout | Ribbon colours, labels and key letters; where tool panels, notices and OK/Cancel sit; the Browser; the status bar; which ribbon tabs show; the view tools under the 3D view; **saved layouts**, which can be applied automatically when a workspace opens. |
| Graphics | Quality preset and curved-surface quality, anti-aliasing, visual style, projection and field of view, grid, shadows, and what is drawn at the origin (**Show in the view**). |
| Lighting | Lighting preset and tint, key light brightness and direction, sky and ground fill. |
| Design | Display units and decimals, what happens to the view after a feature or a sketch, sketch editing, drawing sheets, and which kinds of object a click selects. |
| Tools | Turning the view to isometric when Insert opens; the angle step of a joint slider. |
| Documents | The script font, text size and ruled paper of the Documents workspace. |
| Navigation | The mouse of another CAD program (Fusion, SolidWorks, Inventor, Creo, NX, Blender, touchpad), zoom and orbit behaviour, and a table to change single mouse gestures, with a pad to try them on. |
| Shortcuts | Every command's keys, grouped by area. Click **+** or a key and press the new keys; **Esc** cancels. A key that another command uses asks before moving. **Changed only** lists what you changed; **Reset all**, **Import** and **Export** work on the whole set. |
| Assistant | The **Chat model** (see [Optional AI chat](#optional-ai-chat)); how the Chat builds, what it may do with a change, whether it may open **Web pages**, and how its answers look; the models of the agents and the drawing reader; the helper, its model and voice. |
| Plugins | The plugins found beside the library: what each adds, its checks, and turning it on or off. |
| Outside agents | Whether programs such as Claude Code or Claude Desktop on this computer may reach this Studio over MCP (off, look only, or propose changes), and the commands to connect them. |

Three things save in their own way: the **Chat model** card on Assistant has its own **Save model settings** button, and **Plugins** and
**Outside agents** take effect as soon as you change them. These are kept by the Studio, not by the browser.

### Profiles

A profile is a named set of preferences: **Appearance, Layout, Design, Tools, Documents** and **Shortcuts** (pages
marked *In profile*). Graphics, files and the assistant stay with this computer. **General → Profiles** offers four
ready-made ones (**Default**, **SolidWorks keys**, **Teaching** for a projector, **Laptop** for a small screen). Type a
name and **Save as new** to keep your own; **Export current** writes it to a JSON file that **Import…** reads on another
computer. Applying a profile only changes the working copy: press OK to keep it.

Preferences are stored in this browser for this Studio address, so another browser or another port starts from the
defaults; a profile is the way to carry them over.

## Files, libraries and local data

```text
model_library/
  Standard Library/            Shared reusable MT definitions (Collections, Geometry, Engineering, Simulation, ...)
  User Library/
    Table/                     Supplied example project
    MyProject/                 Your project
      MyModel.mt
      Parts/Made/              The parts it is made of
      Assemblies/              Its sub-assemblies
      Documents/               Its drawings and documents
output/                        Generated indexes, history and runtime data
```

Numeric folder prefixes are omitted from MT class names: `Geometry/02Points/PointXYZ.mt` is referenced as
`Geometry.Points.PointXYZ`. Executable MTs declare their public ports in `outputs`, defaults in
`parameters`, and module calls and procedural code in one `steps` body.

`.venv`, `ui/node_modules`, `ui/dist`, `.env` and `output` are local and ignored by Git; each person runs setup.
SQLite knowledge indexes are rebuildable; chat history is local runtime data.

For the MT language itself, see the [Architecture and MT guide](architecture/ARCHITECTURE_AND_MT_GUIDE.md).

## Solid stress: Fitted and Quick

**Analysis → Strength → Solid stress** has two solvers and opens on Fitted. The supports, loads and materials are the same for both, and every result and saved study names the solver that made it. A study saved
earlier keeps its solver and its result.

| Solver | What it does | Use it for |
|---|---|---|
| Fitted mesh | Meshes the exact solid in curved ten-node tetrahedra, smaller at small radii (Gmsh), and solves it with CalculiX on two mesh sizes. Takes from about 20 seconds to a few minutes. | The usual one: a stress you want to rely on. |
| Quick | Fills the part with equal cubes. Takes seconds and needs nothing extra. Holes, fillets and curved faces become steps, so the peak stress there is rough: 16 % too low and 12 % too high in our tests. Walls thinner than two cubes come out much too stiff or too soft, and a held face can reach into them: the movement of a welded tube stand was more than four times too large, and that of a hinged lid five times too small. Quick warns when the walls are that thin. | A first look at a solid, blocky part. |

Before a Fitted run the panel says about how long it takes, and asks first when that is more than ten minutes. When a program is missing or the part cannot be meshed (more than 70,000 elements on the first mesh, often because of many tiny faces), it says why
and offers **Use Quick instead**; it never switches by itself.

- **Fatigue** takes its stress from the same solver, so from Fitted. A small error in the stress is a large error in the life, so the result carries a warning with Quick, and also when the peak has not settled or sits at a
  support or a sharp inside corner. In the last two cases it also gives the life at the highest stress away from such places.
- **Optimise** searches with Quick, because it solves every design, and then solves the start and the best 3 designs with Fitted. The winner is named from the Fitted answers only, against your limits. Both numbers are shown side by side, and
  every other design says **Quick only, not checked**. When a checked design breaks a limit, or none holds, the next ones are checked, up to 8; if still none holds, no winner is named. Change the numbers, solve every design with Fitted, or turn
  the check off under **Optimiser** in the study. Before a run it warns when the walls are too thin for the cubes, says how long the check takes, and asks first above ten minutes. **Stop** keeps what is done. **Check the best designs with Fitted** does the same for an older or stopped run.
- **Sweeps**, the **Gallery** and **Compare side by side** measure with Quick. **Check the best with Fitted** under the result does the same check there, against the limits of the Brief.
- Stress is compared away from supports and sharp inside corners, so the support or corner itself is not checked. A winner whose stress has not settled between the two meshes carries a warning.
- **Requirements, watched values and automations** saved before Fitted became the usual one keep Quick. New ones use Fitted, and both have the solver written down.
- **Topology optimisation** and **Temperatures** have solvers of their own and are not affected. The shape a topology optimisation gives is one closed solid of many small flat facets. Flat faces of the design space that stand square to X, Y and Z
  stay real flat faces where material is kept, so you can pick them as supports and loads and check the final shape with Fitted. Round and slanted faces become facets: a support or load there sits on one facet only, and the stress near it means little.
  When the shape falls apart, or a loaded face keeps no material, the build stops, says why and names a larger **fraction** that holds together if it finds one. Loose crumbs (up to 2 % of the material) are left out, and the warning says how many and how much.

A Fitted run shows how much the peak stress changed between the two meshes. Above 5 % it warns, and says which of these it is:

- **At a support or a sharp inside corner:** the true peak has no limit there and no mesh settles it. Read **Away from supports and corners**, the highest stress more than about one element from such places. Round a
  corner that matters in the model.
- **The mesh is too coarse there:** give a smaller **Element size**.

It also says so when the movement changed by more than 5 %, when parts of the model do not touch each other, and when parts overlap.

If the supports do not push back what is applied, within 0.1 %, the run stops with an error and shows no result.

What Fitted does not do: contact, yielding and large movement (see the next section for those two), shells, and joints other than bonded (parts that touch are one piece). A load on a hole is spread
evenly round the whole wall; a real bolt presses on one side of it. On a curved face Fitted holds or loads the whole face, and Quick only the strip near the point you clicked.

Fitted needs two free programs, which Studio does not include (both are GPL and run as separate programs):

1. Gmsh: `.venv\Scripts\python -m pip install gmsh==4.15.2`
2. CalculiX 2.24: on [dhondt.de](https://www.dhondt.de/), under "for a Windows executable", download the archive behind **files**. Put `ccx_i4_static.exe` in a folder `calculix-2.24` beside the
   project folder. A `ccx` on PATH, or a path in the environment variable `MT_CALCULIX`, works too.

`python tools/solid_stress_benchmarks.py` runs the known answers (a cantilever, a plate with a hole, NAFEMS LE10 and three parts with holes and fillets) on both solvers.

## Impact

**Simulation → Dynamics → Impact** finds the stress in one part, or in parts glued into one, from the moment it hits the floor until it leaves it again.

1. Run **Drop** with a height and a start angle. It hands over how the model lies and how fast it moves just before the first touch.
2. Open **Impact**. It says about how long the run takes, on the long side (stiff parts often need a third of it), and asks first when that is more than ten minutes. You can stop it at any time.
3. Read the most stress and where it is, the safety factor against yield, the force of the floor over time, the contact time and the highest acceleration of the whole part. The slow playback shows the
   part bending, drawn larger than it is.

What it takes for granted:

- The floor is perfectly stiff and has no friction. A real floor gives way, so the forces are usually lower.
- Elastic only. When the stress passes the yield strength of a part, away from where it hits the floor, the run stops and gives no stress.
- Where the part touches the floor, the peak depends on the mesh. It is given apart and marked as not reliable.
- Only the first landing. Weight is left out during it, so a landing too slow for that is refused.
- Parts are glued where they touch: no bolts, and no contact inside the group. A model with moving joints is refused, and so is a part without a material.

Each run is solved on two meshes, and the panel says when the stress still changes by more than 5 % between them. Every run also checks itself: energy within 2 %, momentum within 1 %, added mass and hourglass
energy under 1 %. When one fails, there is no result.

Impact needs Gmsh (see above) and OpenCourant, a free program under the AGPL that Studio does not include and runs as a separate program. Unpack the Windows release from
[opencourant.org](https://opencourant.org/) in a folder whose name starts with `opencourant` beside the project folder, or give its folder in the environment variable `MT_OPENCOURANT`. Nothing has to be installed or
set for the whole computer. `python tools/impact_benchmarks.py --solver opencourant` runs the known answers, and `--new` the ones the contact setting was checked on.

## Flow

**Simulation → Flow** solves steady flow with OpenFOAM, on one core.

**Flow inside** sends water, air or your own fluid through the channel of one part.

1. Pick the flat face round the inlet, close to the edge of the opening, and then the same for each outlet.
2. Choose the fluid and give the flow or the mean speed. Studio finds the inner volume and shows it. If a channel has an opening you did not pick, or is not closed, it says where.
3. It shows the Reynolds number, the kind of flow and about how long the run takes, and asks first when that is more than ten minutes. You can stop it at any time.
4. Read the pressure loss, the highest speed, how the flow divides over the outlets and the force on the walls. The view shows a speed map and streamlines, which you can play.

**Flow outside** gives the drag of one part in slow, calm flow, and a picture of the flow round it.

When it gives no number:

- Inside, between a Reynolds number of 2,300 and 4,000 the flow is neither calm nor fully turbulent, and no answer is reliable.
- Inside, turbulent flow in anything but a straight channel of one width with one outlet. Bends, branches and changes of width take laminar flow only: in our own test behind a sudden widening, too much of the wall
  was outside what the wall model is good for.
- Inside, turbulent flow in a channel so small or slow that the cells the wall model needs do not fit in it (up to about 17,000 in a round bore), or when more than 20 % of the wall ends up outside the range of the
  wall model (y+ 30 to 300).
- Outside, above a Reynolds number of about 90 for a compact part (at most 1.5 times as broad as it is wide across the flow) and 30 for a long one: beyond that the wake can turn lopsided or start to swing. Turbulent drag is not given: in our own test on a car body it was about 35 % wrong.
- Above Mach 0.3, where air compresses.
- When an opening is a ring round something that stands inside it.

What it takes for granted: smooth walls, one temperature, and nothing that moves. Rough walls and heat are not included. Air bubbles, cavitation and leaks are not checked.

Each run is solved on two meshes, and the panel says **Not settled** when the answer still changes by more than 5 % between them. What flows in must flow out within 0.1 %.

Flow needs OpenFOAM, a free program under the GPL that Studio does not include and runs as a separate program. Download `OpenFOAM-v2606-windows-mingw.exe` from the OpenFOAM project on SourceForge and unpack it in a
folder whose name starts with `openfoam` beside the project folder, or give its folder in the environment variable `MT_OPENFOAM`. It expects Microsoft MPI. To run it on one core without MPI, go to its `bin` folder
under `platforms`, rename `libPstream.dll` to `libPstream.dll-msmpi`, and copy `libPstream.dll-dummy` to `libPstream.dll`. Nothing has to be set for the whole computer. `python tools/flow_benchmarks.py` and
`python tools/flow_checks.py` run the known answers.

## Bending and yielding

**Analysis → Strength → Bending and yielding** takes one solid part past what Solid stress can say: the shape changes as it bends, and the metal yields. The load goes on in steps and comes off again.
It uses the same two programs as Fitted (Gmsh and CalculiX), and a run takes from about a minute to ten or more.

The result shows the movement against the load, at what share of the load yielding starts, the yielded region, and what movement stays when the load is off.

Where the yield data comes from:

- The material's stress-strain curve, if it has one: `stress_strain` in the material library, a list of `[strain, stress in MPa]` pairs from a tensile test, starting where yielding starts.
- Otherwise its yield strength, with no hardening. The metal then carries no more than that, so the real part is often somewhat stronger.
- With no yield strength, or for a material that does not yield as metals and plastics do, only large bending is worked out, and the result says so. No value is ever guessed.

If the solver cannot get past some share of the load, the result says where it stopped. That can be the most the part can carry, or only the solver giving up; the words say which it looks like.

What it does not do: more than one part, contact, tearing, buckling (see the next section), and loads that turn with the part (a load keeps its direction).

`python tools/large_bending_benchmarks.py` runs the known answers: a slender beam bent far at four loads, first yield and the most a beam can carry, and unloading.

## Buckling

**Analysis → Strength → Buckling** tells at how many times this load a slender or thin part suddenly folds, and shows the first shapes it folds to. It takes one solid part, with the same supports and loads as
Solid stress, and uses the same two programs as Fitted (Gmsh and CalculiX). For a frame of members, use **Frame check**, which has its own beam buckling.

How to read the result:

- **Folds at 2.3 x this load**: 2.3 times all the loads together, self-weight too. At 1 or less the part fails under this load.
- **Real parts fold below this load.** The number is for a perfect part. Real ones are never quite straight and never loaded quite in the middle. How far below is not known here, so keep a good margin.
- **What comes first**: the load at which the peak stress reaches the yield strength is given beside the factor. When the two are close, the part gives way below both. Without a yield strength in the material
  library this is not known, and the result says so.
- **Load turned round**: a negative factor. That buckling happens only if the load is reversed.
- The factor is worked out on two mesh sizes. If it changes by more than 5 %, the result warns.

What it does not do: more than one part, contact, and what happens after the part has folded.

`python tools/buckling_benchmarks.py` runs the known answers: three columns against Euler's formula, a flat bar, a stocky block and a pulled bar.

## Heat over time

**Analysis → Thermal → Heat over time** shows how one solid part warms up or cools down. It uses the same two programs as Fitted (Gmsh and CalculiX) and takes about a minute or two.

What you give:

- **Heat**, as in Temperature: faces held at a temperature, heat put in, cooling to the air. All of it is there from the first moment and stays the same.
- **Starts at**: the temperature of the whole part at the beginning, 20 °C unless you change it.
- **For how long**, in seconds, minutes or hours.
- **A point to follow**, if you want one: click it on the part.

How to read the result:

- **The curves**: the hottest point, the coldest point and the point you picked. Move the slider or press play to see the colours change on the part. The colours mean the same temperature at every moment.
- **How long until it reaches X °C?** Type a temperature. The answer is a time, "not within this time", or "never", when the part settles before it gets there.
- **How well the air cools (h) is your own estimate**, and the times depend on it directly.
- The run is made again with time steps half as long, and on a second mesh. The result warns above 2 % for the steps and above 5 % for the mesh.
- **Temperatures no part could have**: right after a sudden change the calculation can overshoot a little, for example a spot colder than anything around it. The result says so and by how much. Nothing is cut off. A smaller element size helps.
- The material needs a conductivity, a density and a **specific heat**. Without one the tool stops: it is never guessed. The library has a specific heat for about half of its materials, each with the place it was read.
  For the others, add `specific_heat_j_kgk` in the material library.

What it does not do: radiation, contact, stress over time, and parts of two materials. A saved study keeps the curves, not the coloured moments.

`python tools/heat_over_time_benchmarks.py` runs the known answers: a small body, a wall, a suddenly heated block, and a long time against Temperature.
For the small body, the exponential formula is compared with the **average** temperature (within 1 %). At the middle and the corner that formula is itself 1.5 % and 2.8 % off the exact
solution, because it takes the whole body to have one temperature. So those two points are compared with the exact solution instead, also within 1 %.

## Thermal stress

**Analysis → Thermal → Thermal stress** finds the steady temperatures of one solid part, then how much it moves and how much stress its expansion causes. **Temperature**, beside it (called Thermal before), finds
the temperatures only. Thermal stress uses the same two programs as Fitted (Gmsh and CalculiX).

What you give:

- **What holds the part**, and loads if you want, as in Solid stress. Hold only the directions the real fixing holds: a fully fixed face cannot expand at all.
- **Heat**, as in Temperature: faces held at a temperature, heat put in, cooling to the air.
- **Free of stress at**: the temperature at which the part has no stress, 20 °C unless you change it.

How to read the result:

- **Heat and loads apart**: the stress at the worst point from heat alone and from the loads alone. The two do not add up to the total, because von Mises stresses do not add.
- **A peak at a support** is too high: supports here are perfectly stiff. The result says so and also gives the most stress away from the supports.
- Everything is worked out on two mesh sizes. If the temperature, movement or stress changes by more than 5 %, the result warns.
- The expansion coefficient comes from the material library. Without one the tool stops: it is never guessed. It warns when the part gets hotter than the highest temperature the library gives for the material.

What it does not do: heating up over time (see Heat over time), radiation, contact, parts of two materials, and properties that change with temperature.

`python tools/thermal_stress_benchmarks.py` runs the known answers: a bar held at both ends, the same bar free, a hot cylinder, and a bar against Temperature.

## Optional AI chat

Modelling needs no model, account or key. The Chat does, and none is supplied. Pick one of these; the **model chip** under the message box
switches between them at any time:

| Who answers | What you need | Where it runs |
|---|---|---|
| **Studio assistant, Ollama** | [Ollama](https://ollama.com) and a model that can use tools (`ollama pull <model>`), then **Preferences → Assistant → Chat model** | This PC, or another computer whose address you give. Models whose name ends in `:cloud` run online. |
| **Studio assistant, Claude** | The Claude add-on (`setup.ps1 -Extras`, macOS `--extras`) and an Anthropic API key | Online, paid by use |
| **OpenCode** | The [OpenCode](https://opencode.ai) program on PATH; its models appear in the menu by themselves | Its local models on this PC, its online models online |
| **Claude Agent** | `npm install -g @agentclientprotocol/claude-agent-acp`, and an Anthropic API key saved under **Preferences → Assistant** (a claude.ai plan cannot be used) | Online, paid by use; the Chat shows what a conversation has cost |

An online model receives your messages, the pictures you attach and the model's code. **Preferences → Outside agents** can switch OpenCode
and the Claude Agent off, or limit OpenCode to models on this PC.

**They cannot change the app's own files from the Chat.** OpenCode and the Claude Agent get Studio's tools, which work on models and
documents of your projects. Their own tools for editing files and running commands are switched off, and any extra permission they ask for is
refused. OpenCode keeps read and search tools, limited to an empty folder of its own. This holds for the Chat only: the same programs started
in a terminal follow their own settings (what MCP does not limit).

The same choice can be made in a file: copy `.env.example` to `.env` (OpenAI and other compatible services are set there only) and refresh
the page. What you save in Preferences replaces the choice in `.env`; `MT_CHAT_…` environment variables override both. Never commit `.env`
or API keys. The model leads the conversation by default; `MT_CHAT_MODE=pipeline` uses the fixed pipeline instead.

### What the Chat does

- **Answers** about the open model, the MT language and the app, with links to where it read them.
- **Builds live.** A request for a change or a new part goes to the design agent, which works in your unsaved draft step by step; `/live
  <task>` starts the same build directly. You see each step in the model, the code and the chat. **Stop** keeps what is built, one **Undo**
  takes it all back, and nothing is saved until you save. It decides whether you asked for a part, an assembly or a document, and puts a new
  part in a new file when the open one already holds something. While it writes a file, your own edits of that file wait.
- **Knows what you look at and point at.** A few words at the end of each message say which file and workspace are open, what is selected, and
  what is hidden, cut away or rolled back. With the pen button you mark a place in the 3D view: click a spot, or draw a circle, a line or an
  arrow. The chip above your message names the face; pick the part there if the mark covers several. With **Change only** on, no other part
  may change. A step that would is refused, and you are told about any other body that moved or changed size.
- **Reads drawings.** Attach a PDF, PNG, JPEG or WebP and say "build this". It reads the sizes first, asks on a card about the ones it
  cannot read, and compares the finished part with the drawing. The model must be able to see pictures. A STEP file can be attached too.
- **Looks up real sizes.** When a design must fit something whose size you did not give, it looks in your documents and the standard parts,
  then online, and names the pages. This needs Chrome or Chromium; turn it off under **Preferences → Assistant → Web pages**.
- **Takes commands.** Type `/` for the list: `/check`, `/measure`, `/plan`, `/undo`, `/skills` and more, plus a project's
  own commands.

Small models do better with **Preferences → Assistant → How the Chat builds → One proposed change**. Every change is built and checked
first; **Changes the Chat proposes** says whether one that passes goes straight into the draft or waits for you.

### Skills, plugins, bugs and missing tools

- **Agentic → Skills** lists what the agents have been taught. With a project chosen, press **New skill** and say what one
  should teach. The model you pick asks what is missing and writes a draft. Try it on a task, change what is wrong, and save it: agents use it
  only from then on.
- **Agentic → Plugins → New plugin** does the same for a button or command of your own. The draft is tried on a copy of the library first, and a
  saved plugin stays off until you turn it on. A plugin runs no code, so it cannot read files or call other programs.
- In the Chat, type `/new-skill` or `/new-plugin`, or just ask: "make a skill for how we design cast housings".
- Say "I want to report a bug" in the Chat, or use the helper. It looks for a known report and shows a draft; nothing is kept until you press
  **Save report**.
- When no tool does what you need, say "note the missing tool". Saved notes are listed on the Skills page, where each can start a new skill.

## The helper's voice (optional)

The helper can read answers aloud (the speaker button on its panel, or Preferences → Assistant). Voices:

- **Phonon** (the default): Gradium's small speech model, run on the CPU by the `ptts` package on Windows, macOS and Linux. Setup installs
  it and its model (about 200 MB), or later `pip install ptts` and `python -m mtstudio.studio.studio_voice --install`. Each helper has a
  voice of their own; Preferences lists the 42 English voices, with a speaker button to hear each.
- **This computer**: the browser's own voice. Nothing to install. It also speaks when Phonon cannot, and the helper says why once.

`python -m mtstudio.studio.studio_voice --status` shows whether Phonon is ready.
Licences: `ptts` and Phonon's English model are Apache 2.0. Phonon's models for other languages (Swedish among them) are
non-commercial (CC BY-NC 4.0) and are not used.

## Speed

`GET /api/perf` on a running Studio (for example http://127.0.0.1:3031/api/perf) summarises how long every route the
server answers has taken.

## Troubleshooting

| Symptom | Action |
|---|---|
| `python` opens the Microsoft Store or is missing | Install Python 3.12, put it on PATH, and reopen PowerShell. |
| `npm.ps1 cannot be loaded` | Use the `powershell -ExecutionPolicy Bypass -File .\setup.ps1` command, or `npm.cmd` for manual npm commands. |
| Dependency download fails | Check internet/proxy access and the first failing setup step; rerun setup. |
| `No module named OCP` / native geometry unavailable | Rerun setup; start with the repository's `.venv`, not another Python. |
| Stale interface, or "Reload" does not show the new version | Run `studio.ps1 update` (macOS: `./studio.sh update`), then Ctrl+F5. `update -Check` says what is out of date. |
| Start says a Studio is already running | Open the address it names. `studio.ps1 list` shows every Studio, `start -Restart` loads newer code. |
| Port 3031 already in use | Start without `-Port` and it picks the next free port, or name one with `-Port 3033`. |
| A larger model takes time to update | Start with small division counts and increase them gradually. |

When reporting a problem, include `git rev-parse --short HEAD`, the model name, steps to reproduce and the terminal
error, with a minimal MT example if possible. Remove credentials and private data from attachments.

## Current scope

This is a development release, and not every check of the historical regression suite passes. Native geometry support
is operation-specific: a class listed in a library does not mean its geometry executes. Numerical Rhino/Grasshopper
equivalence of the B1–B5 benchmarks is still pending reference captures. General trimming and the complete UVA workshop
workflow are not implemented.
