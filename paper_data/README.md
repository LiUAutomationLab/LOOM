# Scripts and data for the knowledge-graph analyses of the paper

This folder holds the scripts and results behind the knowledge-graph analyses and the fault injection in
*Modelling Templates: an open, object-oriented modelling language for engineers and agents* (Tarkian).
Section numbers refer to the journal version; in the extended arXiv version (arXiv:2612.29043) they are one higher
(5.3 is 6.3, 5.4 is 6.4).

The case models themselves are in `model_library/` of this branch. Nothing in this folder changes them.

## Setup

All scripts run with the Python environment of LOOM on this branch (see the main README).
`paths.py` sets the locations; override them with environment variables if needed:

| Variable | Default | Meaning |
|---|---|---|
| `LOOM_ROOT` | the folder above `paper_data` | the LOOM checkout |
| `MT_MODELS` | `LOOM_ROOT/model_library` | the model library that is indexed and evaluated |
| `MT_INDEX` | `paper_data/index` | where the knowledge-graph index is written and read |

First build the index of the model library (about 40 s):

    python paper_data/build_index.py

## knowledge_graph/ (Section 5.3, Table 10)

| File | What it does |
|---|---|
| `static.py` | Static impact analysis on the index: propagates a single-parameter change through the dependency and binding edges and predicts the affected classes and outputs. Imported by `cmp.py`. |
| `dyn2.py`, `dyn3.py` | Evaluate a case model before and after each single-parameter change and record which outputs and classes changed (`dyn3.py` takes the changes as a JSON list). |
| `cmp.py` | Compares the static prediction with the evaluated changes: `python cmp.py results/dyn_floor.json <project id>` writes `results/dyn_floor_cmp.json`. |
| `closure.py` | Counts classes, lines, elements, bindings, checks, interfaces and slots of each case, split into case classes and the library classes they reach (the library contribution in Section 5.3). |
| `idxsave.py` | Times an index update after saving one class of each case. |
| `results/dyn_*.json` | Evaluated changes for the aircraft configurator (8 changes), the floor fixture (8) and the modular robot (6). |
| `results/dyn_*_cmp.json` | Predicted versus evaluated classes and outputs per change (full graph and library classes masked). |
| `results/body_rename/` | The same comparison after renaming the 14 module instances named `body` in a copy of the library (the indexer defect reported in Section 5.3). |
| `results/E_results.json` | Library contribution per case. |
| `results/figA.json` | Graph excerpt and per-change results used for the impact-analysis summary. |

Project ids: aircraft configurator `db88f73f37654c5ba838d2482c55e2a1`, welding fixtures `e6b7020f955a4ebc88f0ebd3831c0492`,
modular robot `c9a5cef82b644747ae86e2087869134b`.

## pressure_hull/ (Section 5.3, Figure 13)

| File | What it does |
|---|---|
| `SubmarineHull__SubmarineHull/` | The LOOM project of the conceptual pressure hull: `SubmarineHull.mt` (frames by Plan A, FuselageFrames), `SubmarineHullFramesB.mt` (Plan B, slice and inner solid) and `SubmarineHullFramesC.mt` (Plan C, slice and circular hole), with the station law and the hull class in `library/`. Copy the folder to `model_library/User Library/` to open or evaluate it. |
| `routes.py`, `routes.json` | The queries on the index (built without the hull project) that find reusable classes: interfaces, slots, consumers, inheritance, port types, concepts and summaries. |
| `evaluate_frame_plans.py`, `frame_plans.json` | Evaluates the three plans and compares their frames (Plans A and B identical; Plan C within 0.4 % per frame). |

## fault_injection/ (Section 5.4)

| File | What it does |
|---|---|
| `fault.py` | Sets one input at a time to zero, a negative value, a value outside its declared range or a class of the wrong role, evaluates the model and classifies where the fault was caught. Usage: `python fault.py FloorFixture out.json`. |
| `fault_injection_results.json` | Results for the floor fixture, the rail fixture and the modular robot (42 faults plus the extreme values). |
| `ScaledActuator.mt` | A hypothetical test actuator (the FHA-25C envelope scaled by 1.25) used to test interface eligibility; not a catalogue product and not part of the case models. |

Evaluation times depend on the machine. All other numbers in the results files are those reported in the paper.
