# MT Studio documentation

Start with the [project README](../README.md) for installation and the first exercise, the
[user guide](USER_GUIDE.md) for running, updating, the examples and troubleshooting, and
[CONTRIBUTING](../CONTRIBUTING.md) before you change the code or the library.

Only three files sit at this level: this index, the [user guide](USER_GUIDE.md) and the
feature improvement list (the live to-do list; the feature registry reads it). Everything else
is in a topic folder:

| Folder | Read it when you want to... |
|---|---|
| [architecture/](architecture/) | understand how the language, library and pipeline fit together. Begin with [ARCHITECTURE_AND_MT_GUIDE](architecture/ARCHITECTURE_AND_MT_GUIDE.md); see REPO_LAYOUT and MODULE_MAP for the code. The `MT_*.md` files are the language and workspace references (grammar, sketches, documents, drawings, hardware, pipes and cables, ...). PLUGINS says how to add classes, ribbon buttons, commands and agent skills as a no-code plugin (example: [plugins/brackets](../plugins/brackets/README.md)). |
| [harness/](harness/) | understand the design harness around the Agentic workspace and the Chat: the brief, evaluators, evidence, runs and proposals, the benchmarks of local models, and the numbered pages of work (01-27). Begin with [harness/README](harness/README.md). |
| kernel/ | model solids: the operations, materials, STEP/STL/BOM export, drawings, and what is not built yet (KERNEL_ROADMAP); what Open CASCADE offers that is not used yet (KERNEL_UTILISATION_REVIEW); getting a CATIA product in as one STEP file per part (CATIA_STEP_EXPORT). |
| sketching/ | see how the sketcher compares with SolidWorks and AutoCAD, and what is still open (SKETCH_OPEN_ITEMS). |
| feature-gaps/ | see MT Studio compared feature by feature with other CAD programs: the gap workbooks, the ribbon cross-check, the work packages and the CAD tool sweep (written by `tools/feature_gaps/`). |
| feature_registry/ | read the generated record of everything a person can use in the app (`features.json` and its maps). Code reads these files; rebuild them with `tools/build_feature_registry.py`, do not edit by hand. |
| benchmarks/ | see how the reference models (B1-B5) were built and checked, and the measured speed rounds (start-up, first edit, frame times, assembly bundles). |
| implementation-notes/ | read how a specific feature was implemented (collections, typed maps, direct modules, motion and flight simulation, optimisation, skills, ...), how picks survive a resize (STABLE_PICKS), and what was learned from SolidCraft (SOLIDCRAFT_STUDY). The Rust port notes (RUST_PORT_NOTES, RUST_PORT_LIST) describe work that now continues in a separate repository, `mtstudio-core-rust`, split from this one on 2026-11-11. |
| proposals/ | read designs that were proposed before they were built (LIBRARY_ROOTS, ...). proposals/ui/ holds the HTML pages of screen options that were compared (origin, grid, panel spacing, panel design, inspector, documents workspace); open them in a browser. The chosen option is what the app does now. |
| audits/ | read audits of the app as it stands: the tool-guide audit and the hands-on passes not tried. |
| bug-reports/ | see the log of bugs other sessions reported and how each was handled (README, LOG). |
| release/ | check what was verified for the student release. |
| presentation/ | find the slide decks and the tools that render their pictures. |
| [images/](images/) | find the pictures the READMEs show (and the scooter views). |
| history/ | look back at superseded plans, finished audits, one-off test and browser passes, write-ups of retired models (saddle roof, straight wall, rib frame) and hand-off notes. Current MT files and the guides above win where they differ. |

Where to put a new document: a reference for the language or a workspace goes in `architecture/`; how something was built in
`implementation-notes/`; a measured result in `benchmarks/`; a design not yet built in `proposals/`; a dated one-off result
(a test pass, a review of a finished round) in `history/`. Do not leave files at this level.
