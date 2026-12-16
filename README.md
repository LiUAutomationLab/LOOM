<h1 align="center">LOOM</h1>
<p align="center"><b>Parametric CAD where the model is a text file.</b><br>
Change the code, the node graph or the 3D view: all of them edit the same <code>.mt</code> file.</p>

<p align="center"><img src="docs/images/gas-turbine.jpg" alt="A gas turbine: its casing fades away over the compressor, the burners and the combustor" width="100%"><br>
<sub>A gas turbine written as text. <a href="model_library/User%20Library/GasTurbine/README.md">The model is here</a>, about 4,200 parts: a study model of our own design.</sub></p>

<p align="center">
<a href="https://liuautomationlab.github.io/LOOM/"><b>Turn a model in your browser</b></a> ·
<a href="#try-it">Try it</a> ·
<a href="#models-to-open">Models to open</a> ·
<a href="docs/USER_GUIDE.md">User guide</a> ·
<a href="docs/architecture/ARCHITECTURE_AND_MT_GUIDE.md">The MT language</a> ·
<a href="CONTRIBUTING.md">Contributing</a>
</p>

LOOM (Lab for Object-Oriented Modeling) runs on your own computer, in your browser. You do not need CAD experience, an account,
an API key or an AI subscription.

- **The text is the model.** A parameter is one line with a unit and a range. Diff it, review it, keep it in Git.
- **It works both ways.** Drag, sketch or pick a face in 3D, and LOOM writes the lines for you.
- **Real solids.** Open CASCADE does the geometry: booleans, fillets, sweeps, lofts, sheet metal, welds, assemblies and drawings.
  Export STEP, STL, DXF and a parts list.
- **It can simulate.** Motion, flight, statics and sheet forming, and optimisation over any parameter.
- **It teaches itself.** Tutorials inside the app, each with a file you can load if you get stuck.
- **Agents can use it, if you want.** The Chat, or your own Claude Code or OpenCode over MCP, can build and change models. Every step is
  rebuilt and measured, and nothing is saved until you save. It also runs with local models through Ollama.

**Change a word or a number in the code, and the 3D model follows:**

<p align="center"><img src="docs/images/turbine-film.gif" alt="In the code of the gas turbine, closed becomes open: the upper casing lifts off and shows the rotor with its blades" width="100%"><br>
<sub>The gas turbine in LOOM: <code>casing</code> goes from closed to open. The wait is cut out: on a model this big a change takes about a minute.</sub></p>

## Try it

**Windows, without installing anything:** [download LOOM 0.4.0](https://github.com/LiUAutomationLab/LOOM/releases/tag/v0.4.0) (272 MB), unpack the zip and double-click **Start LOOM.cmd**.
It is not signed, so Windows may warn you the first time, and a work or school PC may block it.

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

## Your first five minutes

1. Open **User Library → Table → SimpleTable**. Choose **Split** at the top to see the code beside the model.
2. Change a number in the code, or in the **Inspect** tab. The model follows.
3. Press **Ctrl+K** and type what you want to do.
4. Open the **Learn** panel (the graduation cap) for the guided tutorials.
5. Make your own with **New project**. Keep your work there, so an update never touches it.

## What a model looks like

```text
// the middle of FirstPlate.mt: a plate with a row of holes
  parameters {
    parameter Length width domain [40 mm, 400 mm] default 120 mm;
    parameter Length bore domain [2 mm, 20 mm] default 10 mm;
    parameter Integer count domain [1, 12] default 4;
  }
  steps {
    module Geometry.Points.PointXYZ corner;
    corner.x = 0 mm; corner.y = 0 mm; corner.z = 0 mm;

    module Geometry.Solids.Box plate;
    plate.corner = corner.point;
    plate.sizeX = inputs.width; plate.sizeY = 40 mm; plate.sizeZ = 8 mm;

    module Geometry.Operations.HoleSolid hole;
    hole.solid = plate.solid;
    hole.x = inputs.width / inputs.count / 2; hole.y = 20 mm; hole.z = 8 mm;
    hole.diameter = inputs.bore; hole.depth = 10 mm;

    module Geometry.Operations.LinearFeaturePattern holes;
    holes.feature = hole.solid;
    holes.count = inputs.count;
    holes.spacing = inputs.width / inputs.count;
  }
```

<table>
<tr>
<td width="50%"><img src="docs/images/loom-split.png" alt="The code of a model beside its 3D view"><br><sub><b>Code and 3D side by side.</b> Select a line and the 3D object lights up, and back.</sub></td>
<td width="50%"><img src="docs/images/loom-nodes.png" alt="The same model as a node graph"><br><sub><b>The same file as a node graph.</b> It is drawn from the text, not a second file.</sub></td>
</tr>
</table>

Open it yourself: **User Library → FirstPlate**. Change `count` from 4 to 6, and the holes space themselves.

**Change one number.** `foldAngle` goes from 0 to 45 to 80 degrees, and the scooter folds:

<p align="center"><img src="docs/images/scooter-film.gif" alt="The fold angle is typed in the code of the FoldingScooter and its column folds down to the rear wheel" width="100%"></p>

## Models to open

| Model | What it is |
|---|---|
| [GasTurbine](<model_library/User Library/GasTurbine/README.md>) | A 50 MW gas turbine, about 4,200 parts. Lift the casing off or turn the rotor. [Turn it on the web page](https://liuautomationlab.github.io/LOOM/#GasTurbine) first: in LOOM it is heavy. the first opening took 3 minutes and 8.5 GB of memory here, and a change up to 31 GB. |
| [Bicycle](<model_library/User Library/Bicycle/Bicycle.mt>) | A road bike with hollow tubes, cassette, chain, wheels and cables. Change the wheelbase and it all follows. |
| [ToolBox](<model_library/User Library/ToolBox/ToolBox.mt>) | A cantilever tool box with its tools. The trays open on a linkage. |
| [FoldingScooter](<model_library/User Library/FoldingScooter/FoldingScooter.mt>) | An e-scooter that folds. Drop it or sweep its joints in Simulation → Motion. |
| [ChessSet](<model_library/User Library/ChessSet/ChessSet.mt>) | A Staunton set with turned and sculpted pieces. |
| [PaperPlane](<model_library/User Library/PaperPlane/PaperPlane.mt>) | A paper dart folded from one A4 sheet, for Simulation → Flight. |
| [KernelShowcase](<model_library/User Library/KernelShowcase/KernelShowcase.mt>) | One example of every solid operation. |

More are in the [user guide](docs/USER_GUIDE.md#examples-to-explore).

## How it compares

- **OpenSCAD** also keeps the model as text. LOOM makes exact solids, and the 3D view writes back to the text.
- **CadQuery and build123d** are Python libraries on the same geometry kernel. LOOM has a language of its own and a full interface around it.
- **FreeCAD** is older, better tested and does more beyond design: finite element analysis, full CNC machining and buildings. In LOOM you describe a part, AI builds it, and the model stays text you can read and edit.

## Where it stands

This is a development release from a research group. The MT language may still change between versions, and large models can be slow to
build the first time. The [current scope](docs/USER_GUIDE.md#current-scope) says what is not done or not verified. Do not use it alone to check anything that
must be safe.

## Documentation

[User guide](docs/USER_GUIDE.md) · [The MT language](docs/architecture/ARCHITECTURE_AND_MT_GUIDE.md) · [Design harness for agents](docs/harness/README.md) ·
[Agent skills](skills/README.md) · [All pages](docs/README.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

## People and licence

LOOM comes out of research and teaching at Linköping University, Sweden: Mehdi Tarkian, Oscar Ikechukwu, Aref Aghaee Hakkak and Hamideh
Pourrasoul Ouzi. To cite it, use **Cite this repository** on the GitHub page.

[Apache License 2.0](LICENSE). Packages that LOOM installs keep their own licences; **File → About → Licence** lists them. Two optional ones are copyleft:
PyMuPDF (AGPL-3.0, reads PDF drawings) and eSpeak NG (GPL-3.0, the helper's voice). `-SkipModels` leaves both out.
