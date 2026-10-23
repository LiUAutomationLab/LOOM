# Build a small MT modelling application — student notebooks

This folder is a **standalone teaching package**. You can copy it to another
location and work through it without the production application's Python files,
model library, databases, UI build, or AI dependencies.

Students implement a small, recognizable subset of MT Studio's pipeline:

```text
MT files → parsed declarations → method catalog and recipe → geometry → Three.js
                         ↘ SQLite index → knowledge graph and queries
```

SQLite and the graph support inspection. The recipe and evaluator produce the
geometry. The graph visualization and the 3D geometry visualization have different
purposes, which the lessons explain explicitly.

## The six MT lessons

| Notebook | What students build | Shared implementation |
|---|---|---|
| [01 · Describe models with MT](notebooks/01_describe_models_with_mt.ipynb) | Write method definitions and a parameterized line as actual MT files. | `examples/` |
| [02 · Parse MT and build recipes](notebooks/02_parse_mt_and_build_recipes.ipynb) | Tokenize, parse expressions/declarations, resolve classes, and check typed connections. | `core/mt_reader.py`, `core/model_catalog.py` |
| [03 · SQLite and knowledge graphs](notebooks/03_sqlite_and_knowledge_graphs.ipynb) | Create tables and insert records by hand, build the indexer, query relationships, and export graphs for VS Code. | `core/knowledge_schema.sql`, `core/knowledge.py` |
| [04 · Evaluate geometry](notebooks/04_evaluate_geometry.ipynb) | Implement units, arithmetic, bounds, dependency ordering, points, offsets, and lines. | `core/geometry.py` |
| [05 · Reusable parametric structures](notebooks/05_reusable_parametric_structures.ipynb) | Expand a reusable rectangle and construct three connected frames. | `core/composites.py`, new MT examples |
| [06 · Interactive 3D visualization](notebooks/06_interactive_3d_visualization.ipynb) | Build Three.js buffers, camera controls, picking, animation, cleanup, and local JSON delivery. | `core/viewer.js`, `core/viewer.py` |

## Knowledge graph and visualization companion series

These three notebooks deepen lesson 03. They use the same supplied MT files and
SQLite index, so students can run them after lesson 03 or independently. They
do not read or modify production databases. No additional Python packages are
required beyond this course's notebook kernel.

| Notebook | Student outcome |
|---|---|
| [07 · KG evidence and queries](notebooks/07_kg_evidence_and_queries.ipynb) | Trace authored bindings through SQL, follow provider-to-consumer edges, and backward-chain from an assembly. |
| [08 · Aggregate and visualize](notebooks/08_aggregate_and_visualize.ipynb) | Build multi-open group projections, preserve cross-group links, and render a readable SVG view. |
| [09 · Interactive KG explorer](notebooks/09_interactive_kg_explorer.ipynb) | Export source-backed graph data to a local interactive browser view with expansion, zoom-dependent labels, inspection, pan, and drag. |

Suggested teaching order: 07 (graph evidence), 08 (visual abstraction), 09
(interaction). The interactive viewer is a deliberately bounded teaching
example; layout position and visual selection do not edit an MT file. Notebook
09 writes `generated/kg_series/frame_structure_explorer.html`, which opens as
a local file in a browser while or after the kernel runs.

Assume basic Python strings, lists, dictionaries, and functions. SQL is introduced
within lesson 03. Lessons 02, 03, and 06 are suitable for two classroom sessions each;
the other lessons take roughly 35–90 minutes, depending on exercises.

## 1. Open this folder in Visual Studio Code

These instructions use **Windows, desktop VS Code, and a local Python kernel**.
Install Python 3.10 or newer and Node.js if they are not already available.

1. Choose **File > Open Folder** and select **this `tutorials` folder**, containing
   `core`, `examples`, `notebooks`, and `package.json`.
2. Open Extensions with **Ctrl+Shift+X** and install Microsoft's **Python**
   (`ms-python.python`) and **Jupyter** (`ms-toolsai.jupyter`) extensions.
3. Review and trust the teaching folder when prompted, so notebook cells and rich
   outputs can run. See Microsoft's [notebook guide](https://code.visualstudio.com/docs/datascience/jupyter-notebooks).

Opening the parent repository also works: each notebook locates this teaching
folder automatically. Keeping the complete folder together is what matters.

## 2. Prepare the Python kernel once

Choose **Terminal > New Terminal** and use PowerShell. Run commands from this
teaching folder, where `requirements.txt` and `package.json` are visible with `dir`.
If the terminal starts in the parent repository, first run `Set-Location .\tutorials`.

```powershell
if (-not (Test-Path .\.venv\Scripts\python.exe)) {
    py -3 -m venv .venv
}
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -c "import sys, IPython, ipykernel; print(sys.executable); print(sys.version)"
```

If the `py` launcher is unavailable, create the environment with
`python -m venv .venv` using your Python 3.10+ installation. Calling its executable
directly avoids needing to activate the environment or change execution policy.
The teaching Python code otherwise uses the standard library, including `sqlite3`.

## 3. Install Three.js once

From the same teaching-folder terminal:

```powershell
npm.cmd ci
```

This installs the course's own pinned Three.js dependency under `node_modules`.
It does not use the production application's `ui/node_modules` folder.
`npm.cmd` avoids PowerShell's `npm.ps1` execution-policy issue.
Package installation requires internet access; the notebooks' viewers use local
assets and make no CDN requests. No build command or application server is needed.

## 4. Select the interpreter and notebook kernel

1. Press **Ctrl+Shift+P**, run **Python: Select Interpreter**, and choose this
   folder's `.venv\Scripts\python.exe`. Use **Enter interpreter path** if needed.
2. Open `notebooks/01_describe_models_with_mt.ipynb` in Explorer.
3. Click **Select Kernel** at the notebook's upper right. If necessary choose
   **Select Another Kernel > Python Environments**, then select the same `.venv`.

In a temporary code cell, `import sys; print(sys.executable)` should show that
environment. The terminal interpreter and notebook kernel can differ, so check
the notebook's selection. VS Code launches the kernel; a separate `jupyter notebook`
terminal command is unnecessary. See Microsoft's [kernel guide](https://code.visualstudio.com/docs/datascience/jupyter-kernel-management).

## 5. Work through the implementations

Use the cell play buttons or **Shift+Enter**, in order. Every notebook starts
with setup that finds this folder and sets it as the current working directory.

Cells beginning with **`%%writefile`** contain the implementation being taught.
The first cell replaces the named teaching module, and subsequent `-a` cells append
its next section. Run all sections before the following import/reload cell.
Later notebooks import these already-taught functions from `core/`.

Complete shared modules and example MT files are supplied, so each notebook can
also start in a fresh kernel without executing all earlier lessons. Dependencies
are visible and local; there are no production-code imports behind the examples.

When experimenting, save changes in the notebook cells as well as any exported
files. Rerunning the original export cells replaces the shared files with the
code shown in those cells. If an earlier exercise changed an example, restore
its original source cell or adjust later expected-value checks accordingly.

Lesson 06 supplies an embedded viewer and an **Open the 3D model in a browser**
link. Keep its kernel running. The viewer's menu switches between two wireframes
already evaluated in Python, preserving the camera; it does not invoke Python
from JavaScript. To try another parameter value, reevaluate in a notebook cell.

Click **Stop viewer** to release GPU resources. The final cell's `CLOSE_SERVER`
flag defaults to False, so **Run All** leaves the viewer available. Set it to True
and run that cell when finished. After restarting the kernel, rerun setup and
the display cell to create a fresh URL.

## What is intentionally smaller than MT Studio

The teaching implementation supports one explicit identity frame, Length/Real/Angle
parameters, numeric arithmetic, typed method ports, point/offset/line/group operations,
and reusable classes with value inputs and one output. Root parameter bounds are
checked; full nested constraint propagation is outside the subset.

It rejects unsupported syntax rather than approximating it. It omits general frame
transforms, splines, surfaces, solids, CPACS, source-preserving editing, multiple
projects, chat, and the production UI. The SQLite schema keeps the application's
four main table roles with fewer fields. The graph records authored dependencies;
the evaluator uses the expanded recipe.

Each notebook identifies the corresponding production modules for comparison.
Those filenames are explanatory references, not dependencies.

## Inspect lesson 03 outside the notebook

Run lesson 03 to create `generated/03_sqlite/`. It saves two `.db` files, the
schema and inspection queries as `.sql`, and the graph as SVG, JSON, HTML, and Markdown.
The downloadable teaching ZIP includes a sample of these files for immediate inspection.

- Open `line_example_graph.md` and press **Ctrl+Shift+V** to display the graph in VS Code.
- Open `line_example_graph.html` in a browser for the graph and its connection table.
- Use the [SQLite extension](https://marketplace.visualstudio.com/items?itemName=alexcvzz.vscode-sqlite)
  to inspect a `.db` file with **SQLite: Open Database**. Bind the saved
  `inspect_knowledge.sql` with **SQLite: Use Database**, then **SQLite: Run Query**.

Notebook 03 explains these steps in sections 6 and 10. The files remain usable
after the kernel stops. Rerun the export to update a graph snapshot after changing a model.
The supplied `queries/03_inspect_knowledge.sql` also contains the inspection queries.

## Troubleshooting

| Symptom | What to check |
|---|---|
| Notebook opens as JSON | Enable Microsoft's Jupyter extension; use **Reopen Editor With > Jupyter Notebook** if available. |
| Kernel missing or IPython import fails | Repeat step 2 and select the teaching `.venv` in the notebook. Reload the VS Code window if needed. |
| `No module named core` | Run the notebook's setup cell; keep `core/` and `notebooks/` together. |
| `%%writefile` is rejected | Use the selected Python notebook kernel, not `python notebook.ipynb` or a plain Python script. |
| A shared module is incomplete | Rerun all its writefile cells, then its import/reload cell. |
| Three.js is missing or npm is not recognized | Install Node.js, restart VS Code, and run `npm.cmd ci` from this teaching folder. |
| Blank iframe | Open the browser link while the kernel is running. Check the page's error text and that WebGL is enabled. |
| Old viewer link is refused | Rerun the viewer cell after restarting or closing the Python server. |

Use a local kernel and local VS Code window for the provided loopback transport.
SSH, containers, WSL, and hosted notebooks require different networking setup.

## Optional verification and generated files

Run the supplied checks from this folder:

```powershell
.\.venv\Scripts\python.exe -B check_course.py
.\.venv\Scripts\python.exe -B check_kg_series.py
```

`generated/` contains the SQLite index, exported wireframes, and viewer assets.
These are rebuildable classroom outputs and are ignored by Git. The supplied
notebooks have clear outputs and execution counts because saved viewer URLs would
belong to an old kernel session. No lesson edits the production application's files.
