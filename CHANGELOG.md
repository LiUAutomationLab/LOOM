# Changelog

Versions are numbered 0.x while the MT language may still change. The version that the About window shows is the one in `ui/package.json`.

## 0.4.3

- **Install with one command** on Windows, macOS and Linux: `uvx` fetches Python and everything else. See Try it in the README.
- **Flow**: steady flow through a channel of one part, or slowly round one, in Simulation. It needs OpenFOAM, which you download yourself.
- **Impact**: the stress in a part that hits the floor, carried on from a Drop run. It needs Gmsh and OpenCourant, which you download yourself.
- **Solid stress opens on Fitted**, a mesh that follows the shape of the part, and says which peaks have no true value.
- **Optimise checks its winner with Fitted**: the search runs on Quick, then the start and the best designs are solved again, and both numbers are shown.
- **Topology optimisation gives one closed solid**, or says why the shape falls apart.
- **Mark a place and change only that**: click a spot or draw on it in the 3D view, and the Chat agent changes only the part you mean.
- **The agent knows what you are looking at**: the open file, what is selected, and what is hidden or cut away.
- **Checks that fit the open model**: Analysis lists them, and one that cannot run says why.
- **Sketches**: a wrong or open outline is named with the reason, and an unfinished sketch survives a reload.
- **New example models**: a road bike built from its real parts, and a controller stand. The dieless folding model and the Forming tool are no longer part of LOOM.
- **The interface in Swedish**, next to English.

## 0.4.2

- **Very large models no longer freeze the page after a few changes**: the page kept old versions of the whole model. The gas turbine can now be opened up and turned twice at 1.5 GB in the page (it froze at 4 GB), and a road bike takes 0.5 GB after four changes (it was 2.1 GB).
- **Heavy models no longer stop the app from answering**: their geometry is worked out beside it.
- **Stop** also ends the geometry work that an agent's run or a job had started.
- **Cleaner lofts**: outlines that match edge by edge give one true face for each line or arc.
- **About names the licence**, Apache License 2.0: it said that none was chosen.

## 0.4.1

- **New Start page**: it begins with asking the Chat to build a part.
- **Perspective angle beside the view button**: drag the number up or down, or click it to go flat and back, from 20 to 120 degrees. The model keeps its size.
- **The Library shows pictures and text documents** (`.jpg`, `.png`, `.md`) in a project's folders. Click one to look at it; the arrow keys go through the pictures.
- The editor no longer warns about inputs that are given in a step's brackets.

## 0.4.0

- **A gas turbine to open**: a study model of about 4,200 parts, with every compressor and turbine stage in detail.
- **Plainer words in MT files**: `about`, `outputs`, `parameters` and `steps` (were `naturalLanguage`, `methodSignature`, `configuration` and
  `algorithm`). Files with the old words still open and build.
- **Agents build whole assemblies** with one-step tools: attach, place, repeat, explode, group and fasten parts. A build ends with a check of how well the
  model is made.
- **Use your own agent**: OpenCode and Claude Agent in the Chat, or any MCP client from outside. Local models run through Ollama.
- **Chat builds live** in an unsaved draft: you see each step, can stop it, and one Undo takes it all back.
- **New skill** and **New plugin**: describe what agents should learn, or a button you want, then try it and save it.
- **Sketching**: blocks, derived sketches, ready shapes, start on any flat face with one click, and clean projected edges.
- **Picks stay on the face you clicked** when a part gets thicker or thinner, so holes and mates are not lost.
- **Assemblies**: mates tell overlaps more honestly, clashes can be checked over a joint's whole range, and the parts list counts screws, washers and nuts.
- **Strength by hand formulas** for welds, bolts, rivets and glue, and **Drape ply** for woven cloth. Hand calculations do not replace a check by an engineer.
- **DXF and DWG** into sketches. DWG needs LibreDWG, a separate free program you install yourself.
- **Simpler ribbon**, a redesigned Parameters window, and no processor use when the app is idle.
- **Linux**: setup now runs there. It is new and little tested.
- The Learn panel's Git page is for GitHub.
- Not in this repository any more: the practice-problem models and their benchmark.

## 0.3.0

The first version under the name LOOM: documents with tables written as functions, weld and sheet-metal checks, drawings with weld symbols, skills for
agents, and the code view.
