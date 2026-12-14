<h1 align="center">MT Studio</h1>
<p align="center"><b>Parametric CAD written as text.</b><br>
Edit the MT source, the node graph or the 3D model: every view writes back to the same <code>.mt</code> file.</p>

<p align="center"><img src="docs/images/toolbox-3d.png" alt="MT Studio in dark mode showing the parametric ToolBox: browser tree, 3D model and parameter inspector" width="100%"></p>

## Overview

MT Studio is a local modelling application with an MT source editor, node modeller, interactive 3D preview and
knowledge-graph viewer. **The `.mt` files are the durable model**; geometry and SQLite indexes are derived data.

- **One model, many views.** The text, the node graph, the 3D view and the knowledge graph read and edit the same source.
- **Real solids.** An Open CASCADE kernel builds booleans, fillets, sweeps, lofts, sheet metal, welds and assemblies, and exports STEP, STL, BOM, DXF and drawings.
- **Parametric by construction.** A parameter is a line in the file with a domain and a unit; change it and the model rebuilds.
- **Set up your way.** Preferences (the gear at the top right, or Ctrl+,) holds the look, layout, graphics, lighting, navigation, shortcuts, the assistant, plugins and outside agents. Save a setup as a profile and take it to another computer ([Preferences in the user guide](docs/USER_GUIDE.md#preferences)).
- **Teaches itself.** A Learn panel (the graduation-cap button) with guided tutorials, each with a checkpoint file you can load.
- **A Chat beside the model.** Ask about the open model, change it, or attach a drawing (PDF or picture) and say "build this". Every change comes back as a checked, measured proposal you apply or not. It runs on a local Ollama model (switch it from the model chip under the message box) or Claude, once you pick one in Preferences → Assistant.
- **Agents with a leash.** An optional helper and [design harness](docs/harness/README.md): an agent proposes, a tool verifies, a person decides.

You do not need CAD experience, an AI subscription or an API key to use the modelling application.

<table>
<tr>
<td width="50%"><img src="docs/images/truss-split.png" alt="Code and 3D side by side: B2SimpleTruss"><br><sub><b>The text is the model.</b> Select a line and the 3D object follows, and back.</sub></td>
<td width="50%"><img src="docs/images/truss-nodes.png" alt="Node modeller for B2SimpleTruss"><br><sub><b>The node canvas is a projection of the source</b>, not a second file.</sub></td>
</tr>
</table>

## Get started

You need **Git** (with access to this GitHub repository if it is private), **64-bit Python 3.12**, **Node.js 24** with `npm`
(macOS: 22.12 or newer) and a browser with WebGL.

**Windows**

```powershell
git clone --branch main https://github.com/LiUAutomationLab/LOOM.git
cd LOOM
powershell -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\studio.ps1 start
```

**macOS / Linux**

```bash
./setup-mac.sh
./studio.sh start
```

Setup creates a project-local `.venv`, installs the Python and geometry dependencies and the optional app features (Motion,
mesh tools, PDF drawings, Oscar's voice), and builds the interface. Add `-Extras` (macOS: `--extras`) for Claude as the chat
model and pytest; `-SkipModels` (`--skip-models`) leaves the optional features out. Then open
**http://127.0.0.1:3031/**. Keep the terminal open; **Ctrl+C** stops the Studio. Next time only the start command is needed.

To get the latest version: `studio.ps1 update` (macOS: `./studio.sh update`) pulls, rebuilds and restarts, then reload
the page with Ctrl+F5. The restarted Studio runs without a window; `studio.ps1 stop` stops it. More options, updating by hand and troubleshooting are in the [user guide](docs/USER_GUIDE.md).

## Your first modelling exercise

1. Open **User Library → B2SimpleTruss → B2SimpleTruss.mt** and look at the MT source, Node modeller and 3D result.
2. The side panel opens on the Chat; click the **Inspect** tab beside it, change a parameter such as height or run count,
   and watch the source and geometry update. (Or ask the Chat: "make the truss 0.5 m taller".)
3. Save to keep the change.
4. For coursework, use **New project** with a unique name such as `Student_Alex`, then **New MT file** in that project.
   Keep your own work there so updates to the supplied examples never overwrite it, and back it up before updating.

Other models to open: [Bicycle](<model_library/User Library/Bicycle/Bicycle.mt>),
[KernelShowcase](<model_library/User Library/KernelShowcase/KernelShowcase.mt>),
[CokeBottle](<model_library/User Library/CokeBottle/CokeBottle.mt>) and more in the
[user guide](docs/USER_GUIDE.md#examples-to-explore).

## Documentation

- [User guide](docs/USER_GUIDE.md): running and updating, examples, the interface, AI chat, troubleshooting
- [Documentation index](docs/README.md): architecture, kernel, benchmarks, harness, history
- [Architecture and MT guide](docs/architecture/ARCHITECTURE_AND_MT_GUIDE.md): the MT language
- [CONTRIBUTING](CONTRIBUTING.md): work on a branch, keep the MT files as the source of truth, run the tests

MT Studio comes out of research and teaching at Linköping University (Mehdi Tarkian, Oscar Ikechukwu, Aref Aghaee
Hakkak and Hamideh Pourrasoul Ouzi). This is a development release; see the
[current scope](docs/USER_GUIDE.md#current-scope) for what is not yet verified.
