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

Stop the server and check you are on `main` (`git status`, `git branch --show-current`). Back up coursework first. If
Git reports changes to supplied files, keep them with a local commit or stash before pulling:

```powershell
git stash push --include-untracked -m "Student work before LOOM update"
git pull --ff-only origin main
git stash pop
powershell -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1
```

If a pull or stash reports conflicts, stop and ask your teacher for help. Avoid `reset --hard`, forced pulls and
deleting your work. Ignored local settings and runtime data are not included in the stash.

The application binds to localhost. After setup, modelling works without an internet connection.

## Examples to explore

The five reference benchmarks:

| Project / MT file | What to explore |
|---|---|
| [B2SimpleTruss](<../model_library/User Library/B2SimpleTruss/B2SimpleTruss.mt>) | Line division, alternating joints, beam polylines and native spheres. Recommended first example. |
| [B3SlopedRoof](<../model_library/User Library/B3SlopedRoof/B3SlopedRoof.mt>) | Repeated B2 trusses, parameter variation and ordered nested results. |
| [B4DiagonalPanels](<../model_library/User Library/B4DiagonalPanels/B4DiagonalPanels.mt>) | Grid topology and native planar faces. |
| [B5WovenCurves](<../model_library/User Library/B5WovenCurves/B5WovenCurves.mt>) | Surface sampling, normals and interpolated woven curves. |
| [B1VariableThicknessPipe](<../model_library/User Library/GrasshopperBenchmarks/B1VariableThicknessPipe.mt>) | Ordered circular stations and a native open ruled loft. |

What the solid-modelling kernel can do:

| Project | What to explore |
|---|---|
| [Table](<../model_library/User Library/Table/SimpleTable.mt>) | The smallest parametric solid model: a top and four legs. |
| [KernelShowcase](<../model_library/User Library/KernelShowcase/KernelShowcase.mt>) | One example of every native operation: booleans, fillets with edge selectors, sweeps along splines, revolves, sprockets, hollow tubes, mirrors, patterns and materials. |
| [Bicycle](<../model_library/User Library/Bicycle/Bicycle.mt>) | A road bike of about 930 solids: hollow frame, real-pitch cassette and chainrings, roller chain, wheels, disc brakes, cables. |
| [RoadBike](<../model_library/User Library/RoadBike/RoadBike.mt>) | A road bike as an assembly of real parts placed on the frames they give, with cables, joints and drawings. |
| [ToolBox](<../model_library/User Library/ToolBox/ToolBox.mt>) | A cantilever tool box with its tools; the trays open on a linkage. |
| [FoldingScooter](<../model_library/User Library/FoldingScooter/FoldingScooter.mt>) | An e-scooter that folds, for **Simulation → Motion**. |
| [ChessSet](<../model_library/User Library/ChessSet/ChessSet.mt>) | A Staunton set: each turned or SubD piece is a component placed at its square. |
| [Smartphone](<../model_library/User Library/Smartphone/Smartphone.mt>) | A phone built from a published dimensional drawing, with material-tagged solids in 17 groups; set `bodyMaterial` / `glassMaterial` to switch colours. Internal layout, corner radius and plateau rise are estimates. |
| Bottle | A contour bottle as an assembly of four parts (glass, cola, liner, crown) placed by joints. The glass is built only from planes and sketches: open `library/Glass.mt` and use **Edit sketch…** to see its lines, arcs and dimensions. |
| [CadTools](<../model_library/User Library/CadTools/>) | Small feature demos: a shelled tray, a sheet-metal bracket with a true bend, a welded tube frame. |
| [GamingSet](<../model_library/User Library/GamingSet/GamingSetup.mt>) | A desk, chair and drawer unit placed as one scene; each piece is its own MT file. |
| [Robotics](<../model_library/User Library/Robotics/>) | UR10e, UR15 and ABB YuMi arms built from their DH tables and URDF, for **Robotics → Digital twin**. |
| [DielessFolding](<../model_library/User Library/DielessFolding/DielessFolding.mt>) | A two-cone dieless sheet-folding set-up; **Simulation → Forming** plays the fold. |
| [JointChainDemo](<../model_library/User Library/JointChainDemo/JointChainDemo.mt>) | A three-link arm posed with `RotateJoint`, one statement per joint. |
| [PaperPlane](<../model_library/User Library/PaperPlane/PaperPlane.mt>) | A paper dart folded from one A4 sheet, for **Simulation → Flight**. |
| [SimpleFuselage](<../model_library/User Library/SimpleFuselage/SimpleFuselage.mt>) | A fuselage lofted through four round sections; the starting point of the Learn tutorials. |

Export any model from **File → Export** or with `/api/library/export?path=...&format=step|stl|bom|svg|analysis`
(STEP assembly with colours, mesh, bill of materials, dimensioned drawing, mass/centre of gravity/interference report).

## Finding your way around the Studio

The model is always the MT text. The views at the top right (**Part**, **Assembly** or **Document**, named after
what the open file is and showing it in 3D, then **Code**, **Split**, **Nodes** and **Graph**) are different ways of reading and editing it, and every edit made in a view is written back as MT lines. The workspace menu
at the left of the ribbon chooses which tools the ribbon offers; the model and the views stay as they are.
The Design and Review tabs have the same groups in the same order: Make, Change, Arrange, Reference, Check, then Output or
Set up. A group shows its usual tools; click its name for the rest. In a narrow window a group becomes one button that opens the
same list.

| Workspace | What it is for |
|---|---|
| Design | Everything a part or assembly is modelled with: **Sketch** (lines, arcs, circles, splines, constraints, dimensions, trim, mirror and patterns that revolve, extrude or loft into solids), **Solid** (solids, holes, fillets and patterns), **Reference**, **Surface**, **Assemble** (mates, typed joints, exploded view) and **Insert**. The process tabs **Sheet** (flat pattern, DXF, bend table), **Weldments**, **Plastic**, **Threads**, **Drilling**, **Pipes** and **Cables** can be shown or hidden from the **+** beside the tabs. The material library is **Solid → Library**. |
| Review | **Inspect** (sections, mass properties, interference with accepted pairs kept in the project, hole alignment between parts, tolerance stack-up, watched values that warn you, 3D print check, symmetry, colour by value), **Make** (checks, flat patterns, cut lists, bills of materials), **Manage** (parameters, configurations, materials), **View** (named views, Render) and the drawing check. |
| Explore | What-if work: change parameters, sweep a range, save configurations, drive joints. |
| Documents, Exchange | Dimensioned drawings, Presentations and documents with tables written as functions; import and export (STEP, STL and more). |
| Simulation, Production | Statics, flight, motion and forming studies; packaging, decals and life-cycle screening. |
| Robotics, Optimise | Joints, the robot digital twin and camera vision; parameter optimisation studies. |
| Learn, Lighting | Tutorials and the knowledge graph; scene lighting and Render. |
| Agentic | The agents and what they work on: **Orchestrate** (Proposals, Agents, Skills, Models, Project memory, Automations, Plugins, Outside agents), the **Brief** and **Versions** ([design harness](harness/README.md)). |

- **Browser** (top left of the 3D view): **Document Settings** (units, decimals, default material, sheet-metal defaults),
  **Parameters**, **Named Views**, **Origin** (click a plane to select it, double-click to look at it, the **sketch**
  button starts a sketch on it), **Reference**, **Bodies** and **Features**. An assembly also shows **Components**,
  **Mates** and **Parts list**. Each component ends in a mark: an anchor is fixed, a green dot is mated and cannot move,
  a ring holds how many ways it can still move (its DOF; "?" when the mates do not tell), a pin is placed by coordinates,
  a ruler follows the layout, a chain link is made from another part, a bolt sits in its hole, and a broken link is not
  connected yet. Point at a mark to read it in words. **Favorites**, **Knowledge**, **Attachments** and **Configurations** appear when the
  model has them.
- **Side panel** (right column): tabs **Chat**, **Inspect**, **Problems** and **History**; it opens on the Chat.
  **Inspect** has one line per parameter. Hover a box to see its allowed range; a value outside it is
  refused with the reason. The `ƒx` pill opens the MT expression behind a value.
- **Dialogs** group their fields in cards, can be dragged and resized, and remember where they were. With the Insert and
  Edit panel open, clicking an object in the 3D view or the Browser fills the field you are on.
- **Sketching**: the chip at the top left shows the degrees of freedom left; Enter finishes the sketch.
- **Typing MT by hand**: a mistyped section name, port, keyword or unit is answered with what it should have been.

### New files and drafts

A new MT file is a **part**, an **assembly** or a **document**; the bar above the code shows which. A file made without choosing a
project is a **draft**: the library lists it under **Drafts**, and its drawings, builds and chats stay with it. **Rename** gives it a name
of its own and makes it a project; **Move to project** puts it in one you have. Models that use it are rewritten to the new name.

**Ctrl+K** searches every command, **?** lists the keyboard shortcuts, and **File → About LOOM** shows the version.

### Pictures for slides and reports

**Review → View → Render** (also **Lighting → Scene → Render**, or **Render shots** in **Documents → Presentations**) opens the Render panel over the 3D view.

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
  Standard Library/            Shared reusable MT definitions (Collections, Geometry, Engineering, Analysis, ...)
  User Library/
    B2SimpleTruss/             Supplied example project
    Student_Alex/              Your project
      MyModel.mt
      library/                 Your reusable MT classes
output/                        Generated indexes, history and runtime data
```

Numeric folder prefixes are omitted from MT class names: `Geometry/02Points/PointXYZ.mt` is referenced as
`Geometry.Points.PointXYZ`. Executable MTs declare their public ports in `outputs`, defaults in
`parameters`, and module calls and procedural code in one `steps` body.

`.venv`, `ui/node_modules`, `ui/dist`, `.env` and `output` are local and ignored by Git; each person runs setup.
SQLite knowledge indexes are rebuildable; chat history is local runtime data.

For the MT language itself, see the [Architecture and MT guide](architecture/ARCHITECTURE_AND_MT_GUIDE.md).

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

- **Kokoro**: a small model that runs on the CPU, Windows included. Setup installs it (about 120 MB), or later
  `python -m mtstudio.studio.studio_voice --install-kokoro`.
- **Phonon**: runs in Ollama (`ollama pull phonon`); for now Apple Silicon only.
- **This computer**: the browser's own voice. Nothing to install.

**Automatic** uses the first that can speak. `python -m mtstudio.studio.studio_voice --status` shows what is ready.
Licences: Kokoro-82M is Apache 2.0 (the `kokoro-onnx` package is MIT, and it brings in Phonemizer and eSpeak NG, which are GPL-3.0); Phonon's English model is Apache 2.0, its other
languages are non-commercial. Neither speaks Swedish.

## Speed

`GET /api/perf` on a running Studio (for example http://127.0.0.1:3031/api/perf) summarises how long every route the
server answers has taken.

## Troubleshooting

| Symptom | Action |
|---|---|
| GitHub clone denied | Check project access and authenticate with your own account. |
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
