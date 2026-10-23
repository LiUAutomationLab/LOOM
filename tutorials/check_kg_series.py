"""Execute the KG companion lessons without requiring a Jupyter server."""

import contextlib
import io
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def check_notebook(path):
    namespace = {"__name__": "__main__"}
    notebook = json.loads(path.read_text(encoding="utf-8"))
    assert notebook["nbformat"] == 4
    with contextlib.redirect_stdout(io.StringIO()):
        for index, cell in enumerate(notebook["cells"]):
            if cell["cell_type"] != "code":
                continue
            source = "".join(cell["source"])
            exec(compile(source, f"{path.name}:cell-{index}", "exec"), namespace)
    print(f"PASS {path.name}: {sum(c['cell_type'] == 'code' for c in notebook['cells'])} code cells")


if __name__ == "__main__":
    for path in sorted((ROOT / "notebooks").glob("0[789]_*.ipynb")):
        check_notebook(path)
    page = ROOT / "generated/kg_series/frame_structure_explorer.html"
    assert page.is_file() and "__GRAPH_DATA__" not in page.read_text(encoding="utf-8")
    print(f"PASS browser export: {page}")
