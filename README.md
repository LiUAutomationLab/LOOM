# MT Studio: MT-Only Copy

This is an independent, file-backed application for the existing MT library.

It keeps User classes / MT classes, Node / Configure / Source views, 3D point/line
wireframes, typed connections, composite expansion, reusable class extraction,
source validation, file saves with backups, shared undo/redo, layout annotations,
and full-instance hover/click highlighting.

Node edits are available when the geometry sections can be regenerated without
discarding authored declarations or comments. Other MT files remain editable in
the Source view; the node view shows why graph editing is unavailable.

There are no LLM clients, AI models, chat, agents, approval workflows, SQLite
databases, RDF/SHACL tools, CPACS/XML importers or external-JSON importers.
Pure MT compiler/evaluator dictionaries and validators remain necessary; some
retain their original `kg1_` / `kg2_` module names for compatibility.

All 92 copied MT files retain their original bytes, paths and references.
Saved diagram positions in MT annotations are preserved. Old database-only
layouts and revision history remain in the full copy and the original project.
Unsupported methods remain visible as declarations/unresolved inputs, not fake 3D.

## Run

Python 3.10+ and Node.js are needed. The Python backend requires no pip packages.

```powershell
Push-Location .\ui
npm ci
npm run build
Pop-Location
.\start-studio.ps1
```

Open http://127.0.0.1:3031/.

New MT files default to `model_library/UserClasses/`. Choose a standard-library
path to create a class there. Extracted groups are always saved beside their
originating MT file. Class extraction saves the new class and its caller together;
save again after moving nodes to persist the updated layout.
Source edits and graph edits share the current in-memory undo/redo session.
Reloading begins a new session; saved MT files and backups remain on disk.
