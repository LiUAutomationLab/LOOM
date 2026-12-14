# LOOM

![LOOM — Lab for Object-Oriented Modeling](ui/public/loom-logo.svg)

LOOM (**Lab for Object-Oriented Modeling**) is a local modelling application with an MT source editor, Node
modeller, interactive 3D preview and knowledge-graph viewer. **The `.mt` files
are the durable model**: node edits and parameter changes update the MT draft;
Save writes that source to disk. Geometry and SQLite indexes are derived data.

**MT still means Modelling Template, and the file extension remains `.mt`.**
LOOM is the new application name; existing MT models and library references
keep their names and format.

## Versions and branches

Experimental development continues on `TMKU01-Experiment-Branch`.
Main releases use plain versions such as `0.1.0`; experimental snapshots use
versions such as `0.2.0-experiment.1`. Read [VERSION](VERSION) for this checkout's
exact version; the header shows the running version.
See [the versioning workflow](VERSIONING.md) and [changelog](CHANGELOG.md).

This is a teaching and development tool. You do not need Rhino, Grasshopper,
an AI subscription or an API key to use the modelling application.

Student learning material now uses the bundled MT projects and the
[first modelling exercise](#your-first-modelling-exercise) below. The former
standalone tutorial notebooks and Word tutorial are no longer included.

The **BIWFixtures** project demonstrates shared, configurable fixtures around a
floor, body-side inner and longitudinal rail. See its
[test instructions and scope](model_library/User%20Library/BIWFixtures__e6b7020f955a4ebc88f0ebd3831c0492/README.md)
and the [reusable fixture library](model_library/Standard%20Library/Geometry/Fixtures/README.md).

## Student quick start (Windows)

### 1. Install prerequisites

- **Git**, with access to this GitLab project. If cloning is denied, ask your
  teacher for project access; use your own university/GitLab credentials.
- **64-bit Python 3.12**, available as `python` in PowerShell.
- **Node.js 24**, including `npm`, available in PowerShell.
- A current browser with WebGL support, such as Edge, Chrome or Firefox.

Python 3.12 and Node.js 24 are the versions used for local release verification.
Installation needs internet access and enough space for the native geometry
kernel and JavaScript dependencies. Restart PowerShell after installing tools.

Check that the commands are available:

```powershell
git --version
python --version
node --version
npm --version
```

### 2. Clone the main branch and install

Run these commands in the folder where you want to keep the application:

```powershell
git clone --branch main https://gitlab.liu.se/mehta77/cadagent.git
cd cadagent
powershell -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1
```

`setup.ps1` creates a project-local `.venv`, installs the pinned Python chat
and Open CASCADE geometry dependencies, runs `npm ci` in `ui`, and builds the
frontend. It stops and reports an error if a step fails. The execution-policy
setting above applies only to that PowerShell process.

Setup also prepares local AI chat: it reuses an installed Ollama, or downloads
the official Windows standalone runtime into your local application-data folder.
It starts Ollama, downloads `qwen3:8b` if missing, creates the
`cadagent-qwen3:8b` alias with a 32K context window, and tests an actual model
response before saving the connection in `.env`. The runtime archive checksum
is verified. Allow several GB of disk space and time for the first download;
model speed and memory requirements depend on your hardware.

For a smaller model, pass `-OllamaModel cadagent-qwen3:4b` (16K context).
Use `-SkipLocalAI` to skip AI installation. Existing cloud/provider and remote
Ollama settings are retained; pass `-UseLocalAI` to explicitly switch to local
Ollama. The alternative script `".\setup2 2.ps1"` forwards to this same setup
and accepts the same options.

### 3. Start LOOM

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\start-studio.ps1
```

Keep this terminal open and visit **http://127.0.0.1:3031/** in your browser.
Press **Ctrl+C** in the terminal to stop the server. For later sessions, only
the start command is needed; setup is for installation and updates.
On Windows, the start script also starts the installed Ollama runtime when
local chat is configured. It does not download software or models at launch;
if local AI cannot start, modelling still opens with a warning.

The application runs on your computer and binds to localhost by default.
After dependencies are installed, modelling works without an internet connection.
An optional external AI provider requires its own connection and credentials.

## Your first modelling exercise

The [wing tutorials](tutorials/loom-wing/index.html) teach MT composition, KG evidence and the
LangGraph chat workflow through four lessons (0–3), with downloadable project checkpoints.
With LOOM running, open [the local wing handouts](http://127.0.0.1:3031/tutorials/loom-wing/).
Agent activity now reports actual model invocations, routing, tool arguments and evidence;
the solid-construction workflow records preview, draft application and confirmed Save separately.

1. Open **User Library → B2SimpleTruss → B2SimpleTruss.mt**.
2. Inspect the MT source, Node modeller and 3D result. Open a module's MT
   definition to see the reusable implementation behind it.
3. In **Configure**, change a parameter such as height or run count. Apply
   the change to the MT draft, then inspect the source and regenerated geometry.
4. Save if you want to persist the change. Unsaved draft edits are not a saved
   project; undo/redo belongs to the current editor session.
5. For coursework, use **New project** with a unique name such as
   `Student_Alex`, then **New MT file** and select that project as its
   destination. Keep reusable classes in the project's `library` folder.

Use your own project for coursework so updates to the supplied examples do not
overwrite or conflict with your experiments. Back up your project folder before
updating the application. A model can depend on other MT files: include its
project library and any explicitly referenced user projects in a backup.

### Examples to explore

| Project / MT file | What to explore |
|---|---|
| [FoldingDoorConfigurator](<model_library/User Library/IndustrialDoor__c178fd2fd2b0427d90ae592caa871ca8/FoldingDoorConfigurator.mt>) | Nine folding-door layouts, finite-thickness poses, glazing/wicket cuts, frame profiles and grouped Configure controls. [Reference comparison, tests and limits](INDUSTRIAL_DOOR_CONFIGURATOR.md). |
| [UniversalRobot](<model_library/User Library/ModularIndustrialRobot__c9a5cef82b644747ae86e2087869134b/UniversalRobot.mt>) | Five UR Series nominal DH presets, independent joint settings and adaptive round links. [Data, approximations and checks](<model_library/User Library/ModularIndustrialRobot__c9a5cef82b644747ae86e2087869134b/UR_SERIES.md>). |
| [ModularIndustrialRobot](<model_library/User Library/ModularIndustrialRobot__c9a5cef82b644747ae86e2087869134b/ModularIndustrialRobot.mt>) | 4–7 axes, per-joint actuator/link choices, supplier-driven receiving housings and explicit MT forward kinematics. [Controls and limits](<model_library/User Library/ModularIndustrialRobot__c9a5cef82b644747ae86e2087869134b/README.md>). |
| [B2SimpleTruss](<model_library/User Library/B2SimpleTruss__B2SimpleTruss/B2SimpleTruss.mt>) | Line division, alternating joints, beam polylines and native spheres. Recommended first example. |
| [B3SlopedRoof](<model_library/User Library/B3SlopedRoof__B3SlopedRoof/B3SlopedRoof.mt>) | Repeated B2 trusses, parameter variation and ordered nested results. |
| [B4DiagonalPanels](<model_library/User Library/B4DiagonalPanels__B4DiagonalPanels/B4DiagonalPanels.mt>) | Grid topology and native planar faces. |
| [B5WovenCurves](<model_library/User Library/B5WovenCurves__B5WovenCurves/B5WovenCurves.mt>) | Surface sampling, normals and interpolated woven curves. |
| [B1VariableThicknessPipe](<model_library/User Library/GrasshopperBenchmarks__GrasshopperBenchmarks/B1VariableThicknessPipe.mt>) | Ordered circular stations and a native open ruled loft. |
| [SplineWing](<model_library/User Library/SplineWing__SplineWing/SplineWing.mt>) | Left swept half-wing with root/tip chord and spline tangency controls, explicit caps, and a native ClosedSurfaceSolid volume. [Controls and limits](<model_library/User Library/SplineWing__SplineWing/README.md>). |
| [WingWithRib](<model_library/User Library/SplineWing__SplineWing/WingWithRib.mt>) | Solid rib cut from the saved wing between two MT-authored planes; station/thickness controls and source-persisted 3D visibility. |
| [WingWithRibs](<model_library/User Library/SplineWing__SplineWing/WingWithRibs.mt>) | One shared wing, ordered interior stations and `Collections.Loop` instantiating solid ribs. Configure rib count, thickness and the wing controls. |
| [WingWithRibsScripted](<model_library/User Library/SplineWing__SplineWing/WingWithRibsScripted.mt>) | The same ribbed wing with station placement, direct Rib instances and result collection scripted in an MT `for each` algorithm. |
| [SaddleRoof](<model_library/User Library/SaddleRoof__SaddleRoof/SaddleRoof.mt>) / [SaddleDiagrid](<model_library/User Library/SaddleRoof__SaddleRoof/SaddleDiagrid.mt>) | MT-authored space-frame/diagrid connectivity, native surfaces and solid members. |

B1–B5 are the five active reference benchmarks. SaddleRoof is an additional
demonstration. Aircraft configurators are also included as more advanced
development examples; start with the smaller examples above. Archived projects
are under `User Library/old` and are not the current teaching reference set.

## Updating an existing installation

Stop the server with Ctrl+C. In the repository folder:

```powershell
git status
git branch --show-current
```

The student installation should be on `main`. Back up coursework first. If Git
reports changes to supplied files, preserve them with a local commit or stash
before pulling. Do not discard them just to make an update work.

For a clean checkout on `main`:

```powershell
git pull --ff-only origin main
powershell -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\start-studio.ps1
```

If you need to temporarily set aside uncommitted work, including new files:

```powershell
git stash push --include-untracked -m "Student work before LOOM update"
git pull --ff-only origin main
git stash pop
```

Then run setup and start as above. If a pull or stash reports conflicts, stop
and ask your teacher for help. Avoid `reset --hard`, forced pulls and deleting
your work. Ignored local settings and runtime data are not included in the stash.

## Files, libraries and local data

```text
model_library/
  Standard Library/             Shared reusable MT definitions
    Collections/               Lists, math, logic, inputs and outputs
    Geometry/                  Points, curves, profiles, surfaces and solids
    Engineering/               Domain definitions
    Analysis/                  Domain definitions (not all executable)
    Optimization/
    Production/
  User Library/
    B2SimpleTruss__B2SimpleTruss/ Supplied project (its existing ID is a legacy name)
    Student_Alex__<projectID>/  Your project, with a generated ID
      MyModel.mt
      library/                 Your reusable MT classes
    old/                       Archived examples
output/                        Generated indexes, history and runtime data
```

Numeric folder prefixes are omitted from MT class names: for example,
`Geometry/02Points/PointXYZ.mt` is referenced as `Geometry.Points.PointXYZ`.
User project folders use `<namespace>__<projectID>`. `.loom-project.json` stores
the project ID, display name and logical namespace separately. Thus
`Student_Alex__<projectID>/MyModel.mt` is still referenced as
`Student_Alex.MyModel`; no ID is added to MT filenames or module declarations.
Duplicate display names are allowed; new projects receive distinct namespaces
and IDs. Renaming a display label preserves the namespace and storage path.

On launch, older active project folders are migrated once, with backups in
`output/storage-migrations/`. Existing project/class IDs, MT source bytes and
filenames are preserved; `old/` is excluded. Older name-based project IDs remain
name-based, which explains repeated names such as `B2SimpleTruss__B2SimpleTruss`.
To inspect the migration before launching, run
`python mt_project_storage.py --library-root model_library`; `--apply` applies it
while LOOM is stopped. Recorded old paths remain usable through the application.

Current executable MTs declare their public ports in `methodSignature`, defaults
in `configuration`, and direct module calls/bindings/procedural code in one
`algorithm` body. The node canvas is a projection of MT source, not a second
model file. Diagram annotations may be saved in that source.

`.venv`, `ui/node_modules`, `ui/dist`, `.env` and `output` are local and ignored
by Git. Another student must run setup; these folders are not distributed with
the repository. SQLite knowledge indexes are rebuildable; chat history is local
runtime data, so retain it separately if you want to keep it.

## Optional AI chat

Windows setup configures local Ollama chat automatically, without an API key.
Weights are downloaded during setup, not included in the repository. To repair
only the local model connection without reinstalling Python or rebuilding the UI:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\setup-ollama.ps1
```

This reuses installed models, restores a missing model alias, and checks model
inference before updating `.env`. It preserves unrelated settings and makes
a local `.env.before-ollama` backup before the first configuration change.
For installation details see the [official Ollama Windows documentation](https://docs.ollama.com/windows).

Use the **Model** picker at the top of the Assistant to switch between installed
Ollama models, configured cloud models, and **Library tools (no model)**.
**Refresh models** updates the list. Your selection takes effect on the next
message in the same conversation.

For a cloud model, open **Model settings** beside **+**. Choose Google Gemini,
Groq, or OpenAI (ChatGPT), paste a provider API key, and enter the exact API model ID
for a model that supports tool calling. **Add model** saves the model ID and
sets the session key in one step. Close the settings and select the model
in the picker. OpenAI requires an API key from the OpenAI platform.

LOOM saves model IDs in your user preferences. Keys entered in the dialog stay in
server memory until LOOM restarts. You can also set `GEMINI_API_KEY`,
`GROQ_API_KEY`, or `OPENAI_API_KEY` in the server's launch environment.
A cloud provider receives the chat and the MT and knowledge graph context used
by the assistant. For existing custom endpoints, see `.env.example`.

## Troubleshooting

| Symptom | Action |
|---|---|
| GitLab clone denied | Check project access and authenticate with your own account. |
| `python` opens the Microsoft Store or is missing | Install Python 3.12, make it available on PATH, and reopen PowerShell. |
| `npm.ps1 cannot be loaded` | Use the documented `powershell -ExecutionPolicy Bypass -File .\setup.ps1` command, or use `npm.cmd` for manual npm commands. |
| Dependency download fails | Check internet/proxy access and the first failing setup step; rerun setup after resolving it. |
| `No module named OCP` / native geometry unavailable | Rerun setup; start with the repository's `.venv`, not a different Python installation. |
| UI build missing or stale interface | Rerun setup, restart Studio and refresh the browser. |
| Ollama not responding / configured model missing | On Windows run `powershell -ExecutionPolicy Bypass -File .\setup-ollama.ps1`, then refresh the page. Check `output/ollama-server.stderr.log` for startup failures. |
| Port 3031 already in use | Stop your earlier server or run `powershell -ExecutionPolicy Bypass -File .\start-studio.ps1 -Port 3033` and open `http://127.0.0.1:3033/`. |
| A larger model takes time to update | Start with small division counts and increase them gradually; native geometry evaluation costs grow with the number of objects. |

When reporting a problem, include `git rev-parse --short HEAD`, the model name,
steps to reproduce and the relevant terminal error. Include a minimal MT example
if possible, and remove credentials or private data from attachments.

## Current scope and further reading

This is a development release. The complete historical regression suite is not
green; see the [student release verification record](STUDENT_RELEASE_VERIFICATION.md)
for the verified setup/examples and unresolved checks.

Native geometry support is operation-specific. A class being listed in a
library does not establish that its geometry executes. Numerical Rhino/GH
equivalence is still pending actual reference captures; local checks do not
constitute Grasshopper acceptance. General trimming, fused structural joints
and the complete UVA workshop workflow are not implemented.

- [B2 reference acceptance and pending Rhino capture](B2_REFERENCE_ACCEPTANCE.md)
- [B3–B5 implementation and limitations](B3_B5_IMPLEMENTATION.md)
- [Saddle roof demonstration and test guide](SADDLE_ROOF_IMPLEMENTATION.md)
- [Canonical MT structure](MT_LIBRARY_STRUCTURE_CONTRACT.md)
- [Unified algorithm implementation](MT_UNIFIED_ALGORITHM.md)
- [Architecture and MT guide](ARCHITECTURE_AND_MT_GUIDE.md)

Older audit/proposal documents record development history; use current MT files
and implementation reports when they differ from an earlier proposal.
