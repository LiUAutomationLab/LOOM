# Changelog

Releases for students are numbered 0.x. A `1.0.0` is for the release you declare major (the group repository, `mehta77/cadagent`, only then). The version the About dialog shows is the one in
`ui/package.json`, with the commit and its date beside it.

## 0.3.0 (student release, 2026-11-14)

Since `v0.2.0-experiment.2` (2026-11-08): 770 commits. The main changes, by area.

### Documents
- A document can hold tables written as functions: `table T "Title" (Material = Steel, Aluminium; Size = M5, M6) -> "Torque [Nm]" { Steel.* = 3.4; grid {...}; view across Size; read {...} }`. The short
  form is about a third of the text of a table of rows, and says how the table is read (what a question must name, what a symbol means, which footnote governs which column).
- Variables and formula cells (`Tol2 = 0.065 + 0.194 / dT`): a lookup takes the variables and returns the number with its derivation. Golden lookups (`check Steel.M5 expect 3.4;`) run on a table or on a newer revision.
- Tables are drawn on the paper with merged headings from their axes and view (`view across Condition, Type down Contact`); a clicked cell shows what it is made of. A reader can swap rows and columns.
- For agents: `doc.table_card` (a table in a few lines of MT), `doc.table_guide`, `doc.table_compact` and `doc.table_compact_apply`, `doc.table_arrange`, `doc.table_diff` (what changed between two revisions, and
  which cited values it touches), `doc.table_check`, `doc.tables`, `doc.table_graph`, and `doc.table_import` / `doc.table_import_apply` (a table from HTML, markdown or CSV, checked to round-trip, with facts to confirm).
- Tables are one node each on the knowledge map, linked to the models that use them.
- Documents in more than one language, table looks, conditions on requirements and signed baselines, a trial tool for your own files, hardware tables as reviewable documents.

### Fabricate
- Shop check (one row for each check that applies), weld capacity, mould check (wall, undercut, sink, rib, draft), plated holes and Excellon slots, inch fasteners (1/4 to 3/4 UNC), through depth, tool life.
- Tutorials 11 (welded post), 12 (bent bracket) and 13 (moulded tray).
- Sheet metal: slots, pockets and notches across a bend reach the flat pattern; welds at contact (flush seams, rings).
- Harness connectors, pins and signals: wire list, bill, KBL connector export and a VEC subset (housings, slots, cavities; wire-end links are not written yet).

### Drawings
- All nine basic weld symbols, contour and finish marks, weld tables, mate offsets on inclined axes, inclined-axis bosses, turned parts and sketches, ellipse and spline edges on inclined faces.

### Agents and the helper
- Model roles (a small helper, a large agent), resumable runs, automatic hand-over of a stuck run, stop discipline, variants with a Pareto comparison, safe moves, rejection lessons, proposal freshness.
- Helpers that ask each other, route how-to questions to the tutorial step that answers them, and answer from the library.

### Library, code view and interface
- Standard, Samples, Projects and References sections with locks on shipped content, favourites, project tags, "Make my copy", and insert a Standard class into the open model.
- Code view: colour by meaning, an Outline panel, sticky block headers, a margin dot and a result line for what each module built.
- New logo, the tab strip with arrows, the view button, Document Settings as a property list, a bug inbox for reporting a problem with almost no typing.

### Speed and running it
- A stable checkout the Studio can run from, caches by code text, knowledge scan after the port opens, faster parameter edits (a moved solid takes its mesh moved), an always-on request timing record.
- Demo models: bicycle (bent tubes, brake hoods, fork), ToolBox with real-looking tools, folding scooter.

### Known issues
Backend: 2663 tests, 5 fail (fillet message, bicycle solid count, two materials tests, one helper test). Frontend: 535 of 568 pass; the 33 are browser tests that need a running Studio and a removed project. Details in `docs/release/RELEASE_0.3_VERIFICATION.md`.
