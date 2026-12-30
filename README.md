<p align="center"><b>LOOM</b></p>
<h1 align="center">Give your AI agent a CAD workshop.</h1>
<p align="center">Build anything parametrically with AI agents, using your own local LLM.<br>
Say what you need. The agent writes the model as a text file, LOOM builds it as a real solid, and every size stays a number you can change.</p>

<p align="center"><img src="docs/images/loom-showcase.webp" alt="A 15-second film of models made in LOOM: a gas turbine, a folding scooter, a tool box, a chess set, a phone and a road bike taken apart, a drawing, a stress result, an optimised shape and two robots" width="100%"></p>

<p align="center"><img src="docs/images/gas-turbine.jpg" alt="A gas turbine: its casing fades away over the compressor, the burners and the combustor" width="100%"><br>
<sub>A gas turbine, about 4,200 parts, written as text by an AI agent under our direction: a study model of our own design. It took a large online model.
<a href="model_library/User%20Library/GasTurbine/README.md">Open the model</a>.</sub></p>

<p align="center">
<a href="#start-it-with-one-command"><b>Start it</b></a> ·
<a href="#build-with-a-local-llm"><b>Build with a local LLM</b></a> ·
<a href="https://liuautomationlab.github.io/LOOM/">Turn a model in your browser</a> ·
<a href="docs/USER_GUIDE.md">User guide</a>
</p>

[![M8ven Score](https://m8ven.ai/badge/mcp/liuautomationlab-loom-9tggme?v=65c221891d83d5faf686aae4488cdfdd)](https://m8ven.ai/mcp/liuautomationlab-loom-9tggme?s=readme)
[![Tests](https://github.com/LiUAutomationLab/LOOM/actions/workflows/check.yml/badge.svg?branch=main)](https://github.com/LiUAutomationLab/LOOM/actions/workflows/check.yml)
[![License: Apache 2.0](https://img.shields.io/badge/license-Apache%202.0-blue)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/python-3.12-blue)](https://www.python.org/downloads/)
[![Latest release](https://img.shields.io/github/v/release/LiUAutomationLab/LOOM?label=release)](https://github.com/LiUAutomationLab/LOOM/releases/latest)

## Start it with one command

No Git, Python or Node.js needed. The first line installs [uv](https://docs.astral.sh/uv/), a small free tool that fetches the rest. The second starts LOOM and opens it in your browser.

[![Windows](https://img.shields.io/badge/Windows-0078D4)](#start-it-with-one-command) in PowerShell:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
& "$HOME\.local\bin\uvx.exe" --python 3.12 --from https://github.com/LiUAutomationLab/LOOM/releases/download/v0.4.3/loom_cad-0.4.3-py3-none-any.whl loom-cad
```

[![macOS](https://img.shields.io/badge/macOS-333333?logo=apple&logoColor=white)](#start-it-with-one-command) [![Linux](https://img.shields.io/badge/Linux-FCC624?logo=linux&logoColor=black)](#start-it-with-one-command) in a terminal:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
~/.local/bin/uvx --python 3.12 --from https://github.com/LiUAutomationLab/LOOM/releases/download/v0.4.3/loom_cad-0.4.3-py3-none-any.whl loom-cad
```

**A work or school computer may block this command.** On Windows, try pip (below) or the [zip](#try-it) there instead.

The first start downloads about 250 MB and uses about 1.5 GB of disk. Next time only the last line is needed. **Ctrl+C** stops it. The app and your models are in the folder `LOOM` in your home folder; a newer version keeps the models you changed.
For motion simulation and the other optional packages, write `"loom-cad[full] @ ADDRESS"` after `--from`, quotes included, with the address above. On a bare Ubuntu or Debian, first run `sudo apt-get install libgl1 libegl1`.

**Rather use pip?** You need Python 3.12, no other version. On Windows:

```powershell
py -3.12 -m venv loom-env
loom-env\Scripts\pip install https://github.com/LiUAutomationLab/LOOM/releases/download/v0.4.3/loom_cad-0.4.3-py3-none-any.whl
loom-env\Scripts\loom-cad
```

On macOS and Linux:

```bash
python3.12 -m venv loom-env
loom-env/bin/pip install https://github.com/LiUAutomationLab/LOOM/releases/download/v0.4.3/loom_cad-0.4.3-py3-none-any.whl
loom-env/bin/loom-cad
```

pip may warn about a "yanked version" of `cadquery-ocp`. That is expected: LOOM is tested with that version.

## See what it does

<table>
<tr>
<td width="33%"><a href="docs/images/bike-in-loom.jpg"><img src="docs/images/demo-code.jpg" alt="The code of a road bike beside its 3D view"></a><br><sub><b>Code to 3D.</b> The text is the model.</sub></td>
<td width="33%"><a href="docs/images/explode-film.gif"><img src="docs/images/demo-explode.jpg" alt="The road bike taken apart, each part in its own colour"></a><br><sub><b>Explode.</b> Take 363 bodies apart with one slider.</sub></td>
<td width="33%"><a href="docs/images/yumi-film.gif"><img src="docs/images/demo-motion.gif" alt="A two-armed robot moves its arms over a table"></a><br><sub><b>Motion.</b> A robot posed by its joint angles.</sub></td>
</tr>
<tr>
<td width="33%"><a href="docs/images/scooter-film.gif"><img src="docs/images/demo-fold.jpg" alt="A folded electric scooter"></a><br><sub><b>One number.</b> Type an angle and the scooter folds.</sub></td>
<td width="33%"><a href="docs/images/chair-in-loom.jpg"><img src="docs/images/demo-parts.jpg" alt="An office chair from below, coloured by part"></a><br><sub><b>Colour by part.</b> See how a chair* fits together.</sub></td>
<td width="33%"><a href="docs/images/bike-drivetrain.jpg"><img src="docs/images/demo-render.jpg" alt="A render of the bike's chain and gears"></a><br><sub><b>Render.</b> Studio pictures from the same file.</sub></td>
</tr>
<tr>
<td width="33%"><a href="docs/images/drawing.jpg"><img src="docs/images/demo-drawing.jpg" alt="A drawing sheet of the road bike with balloons and a parts list"></a><br><sub><b>Drawing.</b> A sheet with views, balloons and a parts list.</sub></td>
<td width="33%"><a href="docs/images/nodes.jpg"><img src="docs/images/demo-nodes.jpg" alt="The bike bottle as a node graph"></a><br><sub><b>Node graph.</b> The same file, drawn as nodes.</sub></td>
<td width="33%"><a href="docs/images/phone.jpg"><img src="docs/images/demo-phone.jpg" alt="A smartphone taken apart, each part in its own colour"></a><br><sub><b>Inside a phone.</b> Every part has its own name.</sub></td>
</tr>
<tr>
<td width="33%"><a href="docs/images/robot-arm.jpg"><img src="docs/images/demo-robot-arm.jpg" alt="A render of a robot arm with a gripper"></a><br><sub><b>Robot arm.</b> A UR10e with a gripper.</sub></td>
<td width="33%"><a href="docs/images/toolbox.jpg"><img src="docs/images/demo-toolbox.jpg" alt="A render of an open red tool box"></a><br><sub><b>Tool box.</b> The trays open on a linkage.</sub></td>
<td width="33%"><a href="docs/images/chess.jpg"><img src="docs/images/demo-chess.jpg" alt="A chess set on its board"></a><br><sub><b>Chess set.</b> Turned and sculpted pieces.</sub></td>
</tr>
</table>

<sub>Click a picture to see it large. *The chair was made with LOOM and is not among the included examples.</sub>

## Why text

Language models are good at text, so in LOOM the model **is** text:

- **An agent can write it.** It adds one step at a time, and LOOM builds and measures each one.
- **You can check it.** Every step and every size is a line you can read, diff and keep in Git.
- **It stays parametric.** Change a number and the part follows. Or drag, sketch and pick faces in 3D: LOOM writes the lines for you.
- **You stay in charge.** The agent works in an unsaved draft. Stop it when you like, and nothing is saved until you save.
- **It is real geometry.** Exact solids from Open CASCADE: fillets, sweeps, lofts, sheet metal, welds, assemblies and drawings. Export STEP, STL, DXF and a parts list.
- **It can simulate.** Motion, flight and statics, and optimisation over any parameter.

LOOM (Lab for Object-Oriented Modeling) runs on your own computer, in your browser. With a local model, your request and your design stay there too.
**No AI?** Every model can also be made by hand, without an account or a key, and tutorials inside the app show you how.

**Change a word or a number in the code, and the 3D model follows:**

<p align="center"><img src="docs/images/turbine-film.gif" alt="In the code of the gas turbine, closed becomes open: the upper casing lifts off and shows the rotor with its blades" width="100%"><br>
<sub>The gas turbine in LOOM: <code>casing</code> goes from closed to open. The wait is cut out: on a model this big a change takes a minute or two.</sub></p>

## Try it

The quickest way is [one command](#start-it-with-one-command). These are the other ways.

**Windows, without installing anything:** [download LOOM 0.4.3](https://github.com/LiUAutomationLab/LOOM/releases/tag/v0.4.3) (294 MB), unpack the zip and double-click **Start LOOM.cmd**.
It is not signed, so Windows may warn you the first time, and a work or school PC may block it too.

**Windows, from the source,** needs Git. Setup finds Python 3.12 and Node.js, or installs them for your user only.

```powershell
git clone --depth 1 https://github.com/LiUAutomationLab/LOOM.git
cd LOOM
powershell -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\studio.ps1 start
```

**macOS and Linux** need Git, Python 3.12 and Node.js 22.12 or newer. On a bare Ubuntu or Debian, also `sudo apt-get install libgl1 libegl1`.

```bash
git clone --depth 1 https://github.com/LiUAutomationLab/LOOM.git
cd LOOM
./setup-mac.sh
./studio.sh start
```

Then open **http://127.0.0.1:3031/**. Setup downloads the geometry kernel and the other packages: it took under 4 minutes here with some packages already downloaded, so allow longer the first time, and about 2 GB of disk.
Add `-SkipModels` (`--skip-models`) for a smaller install without motion simulation, PDF drawings and the helper's voice. Next time only the last line is needed. **Ctrl+C** stops it.

**Just want a look?** [Six models to turn, the gas turbine among them](https://liuautomationlab.github.io/LOOM/), each with a slider and its text, nothing to install. To make that page yourself: `cd ui`, `npm ci` and `npm run build:page` write it to
`ui/dist-page`, plain files for any web host. `tools/build_windows_download.py` makes the Windows download.

Development happens on Windows. macOS is used less, and Linux is new here: please [tell us](https://github.com/LiUAutomationLab/LOOM/issues) what breaks.

## Build with a local LLM

[![Ollama](https://img.shields.io/badge/Ollama-local%20models-333333?logo=ollama&logoColor=white)](https://ollama.com)

1. Install [Ollama](https://ollama.com) and get a model that can use tools: `ollama pull <model>`.
2. In LOOM, choose it under **Preferences → Assistant → Chat model**.
3. Open the **Chat** and say what you want, with the sizes:

> A 60 mm round flange, 15 mm thick, with a 25 mm centre bore and six 6 mm holes on a 44 mm bolt circle.

**Want more power?** The same Chat works with [OpenCode](https://opencode.ai) (local or online models) and with an Anthropic API key. Online models receive your request,
the pictures you attach and the model's code. You can also connect your own coding agent over MCP; what it builds waits for your yes.

## Your first five minutes

1. Open **User Library → Table → TableAssembly**. Choose **Split** at the top to see the code beside the model.
2. Change a number in the code, or in the **Inspect** tab. The model follows.
3. Press **Ctrl+K** and type what you want to do.
4. Open the **Learn** panel (the graduation cap) for the guided tutorials.
5. Make your own with **New project**. Keep your work there, so an update never touches it.

## What a model looks like

```text
// from TableAssembly.mt: the legs are joined to the top, so they follow it
  parameters {
    parameter Length tableLength domain [0.1 m,10 m] default 1.6 m;
    parameter Length tableWidth domain [0.1 m,10 m] default 0.9 m;
    parameter Length legHeight domain [0.1 m,3 m] default 0.72 m;
    parameter Length legRadius domain [0.005 m,0.3 m] default 0.04 m;
    parameter Length inset domain [0 m,1 m] default 0.08 m;
  }
  steps {
    module Table.Parts.Made.OakTableTop topPart;   // each part has its own file
    topPart.length = inputs.tableLength;
    topPart.inset = inputs.inset;
    module Table.Parts.Made.TableLeg legPart;
    legPart.height = inputs.legHeight;

    module Geometry.Joints.RigidJoint leg2Under;   // the second leg, fixed to its place under the top
    leg2Under.solid = legPart.solid; leg2Under.parent = topOnLegs.solid;
    leg2Under.fromPoint = legPart.top; leg2Under.toPoint = topPart.leg2; leg2Under.toFrame = "parent";
  }
```

**Code and 3D side by side.** Select a line and its part lights up in 3D, and back. Here is the road bike, taken apart with **Live explode**:

<p align="center"><a href="docs/images/bike-in-loom.jpg"><img src="docs/images/bike-in-loom.jpg" alt="LOOM with the code of the road bike on the left and the bike in 3D, taken apart, with a colour for each part" width="100%"></a></p>

And an office chair from below, with a colour for each part:

<p align="center"><a href="docs/images/chair-in-loom.jpg"><img src="docs/images/chair-in-loom.jpg" alt="LOOM with the code of an office chair on the left and the chair in 3D, seen from below" width="100%"></a><br>
<sub>The chair was made with LOOM. It is not among the included examples.</sub></p>

**Take it apart** with one slider, and put it back:

<p align="center"><img src="docs/images/explode-film.gif" alt="The road bike comes apart into its parts and goes back together" width="100%"></p>

<table>
<tr>
<td width="50%"><img src="docs/images/bike-render.jpg" alt="A render of the road bike"><br><sub><b>The road bike</b>, rendered in LOOM. <a href="model_library/User%20Library/RoadBike/RoadBike.mt">Open the model</a>.</sub></td>
<td width="50%"><img src="docs/images/chair-render.jpg" alt="A render of an office chair"><br><sub><b>An office chair</b> made with LOOM. It is not among the included examples.</sub></td>
</tr>
</table>

Try the table above yourself: **User Library → Table → TableAssembly**. Change `tableLength` from 1.6 to 2.4 m, and the legs move with the top.

**Change one number.** `foldAngle` goes from 0 to 45 to 80 degrees, and the scooter folds:

<p align="center"><img src="docs/images/scooter-film.gif" alt="The fold angle is typed in the code of the FoldingScooter and its column folds down to the rear wheel" width="100%"></p>

## Models to open

| Model | What it is |
|---|---|
| [GasTurbine](<model_library/User Library/GasTurbine/README.md>) | A 50 MW gas turbine, about 4,200 parts. Lift the casing off or turn the rotor. [Turn it on the web page](https://liuautomationlab.github.io/LOOM/#GasTurbine) first: in LOOM it is heavy. The first opening took 3 minutes and 8.5 GB of memory here, and changes up to 34 GB. |
| [Road bike](<model_library/User Library/RoadBike/RoadBike.mt>) | A road bike built from its real parts: welded frame, wheels, gears, brakes, lights and cables. Change the stem length and the handlebar, hoses and cables follow. |
| [ToolBox](<model_library/User Library/ToolBox/ToolBox.mt>) | A cantilever tool box with its tools. The trays open on a linkage. |
| [FoldingScooter](<model_library/User Library/FoldingScooter/FoldingScooter.mt>) | An e-scooter that folds. Drop it or sweep its joints in Simulation → Motion. |
| [ChessSet](<model_library/User Library/ChessSet/ChessSet.mt>) | A Staunton set with turned and sculpted pieces. |
| [PaperPlane](<model_library/User Library/PaperPlane/PaperPlane.mt>) | A paper dart folded from one A4 sheet, for Simulation → Flight. |

More are in the [user guide](docs/USER_GUIDE.md#examples-to-explore).

## Where it stands

This is a development release from a research group. The MT language may still change between versions, and large models can be slow to
build the first time. The [current scope](docs/USER_GUIDE.md#current-scope) says what is not done or not verified. Do not use it alone to check anything that
must be safe.

## Documentation

[User guide](docs/USER_GUIDE.md) · [The MT language](docs/architecture/ARCHITECTURE_AND_MT_GUIDE.md) · [Design harness for agents](docs/harness/README.md) ·
[Agent skills](skills/README.md) · [All pages](docs/README.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

## People and licence

LOOM comes out of research and teaching at Linköping University, Sweden:
[Mehdi Tarkian](https://www.linkedin.com/in/mehdi-tarkian-b9a13b5a/) and [Oscar Ikechukwu](https://www.linkedin.com/in/ikechuquoscar/).
To cite it, use [**Cite this repository**](CITATION.cff) on the GitHub page.

[Apache License 2.0](LICENSE). Packages that LOOM installs keep their own licences; **File → About → Licence** lists them. Two optional ones are copyleft:
PyMuPDF (AGPL-3.0, reads PDF drawings) and eSpeak NG (GPL-3.0, the helper's voice). `-SkipModels` leaves both out.
