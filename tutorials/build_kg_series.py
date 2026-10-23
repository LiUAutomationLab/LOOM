"""Build the three KG companion notebooks from readable lesson sources."""

import json
from pathlib import Path
from textwrap import dedent


ROOT = Path(__file__).resolve().parent
DEST = ROOT / "notebooks"


def markdown(source):
    return {"cell_type": "markdown", "metadata": {}, "source": dedent(source).strip().splitlines(True)}


def code(source):
    return {
        "cell_type": "code", "metadata": {}, "execution_count": None,
        "outputs": [], "source": dedent(source).strip().splitlines(True),
    }


SETUP = '''
from pathlib import Path
import os
import sys

# These notebooks work when VS Code opens either tutorials/ or its parent repository.
starts = [Path.cwd(), *Path.cwd().parents]
COURSE = next((p for base in starts for p in (base, base / "tutorials")
               if (p / "core" / "knowledge.py").is_file()), None)
if COURSE is None:
    raise RuntimeError("Open this notebook from the MT teaching repository.")
os.chdir(COURSE)
if str(COURSE) not in sys.path:
    sys.path.insert(0, str(COURSE))
print("Course folder:", COURSE)
'''

INDEX = '''
from core.model_catalog import load_catalog
from core.knowledge import connect_index, index_library, graph_from_sql

catalog = load_catalog(COURSE / "examples")
db = connect_index(":memory:")
revisions = index_library(db, catalog)
revision = revisions["Lesson.FrameStructure"]
graph = graph_from_sql(db, revision)
print(f"FrameStructure: {len(graph['nodes'])} nodes, {len(graph['edges'])} bindings")
'''

GROUPING = '''
def group_of(node):
    label = node["label"]
    if label.startswith("configuration."):
        return "Configuration"
    if label.startswith("geometry.r") and label[10:11].isdigit():
        return "Ribs"
    if label.startswith("geometry.rail"):
        return "Rails"
    if label == "geometry.structure":
        return "Assembly"
    return "Interface"

nodes = [{**node, "group": group_of(node)} for node in graph["nodes"]]
groups = ["Configuration", "Ribs", "Rails", "Assembly", "Interface"]
print({group: sum(n["group"] == group for n in nodes) for group in groups})
'''


lesson_07 = [
    markdown('''
    # 07 · Knowledge graphs are evidence, not pictures

    **Goal:** derive a typed dependency graph from an MT file, query it in SQLite,
    and trace the inputs of a constructed object. Allow about 60–90 minutes.

    This continues [lesson 03](03_sqlite_and_knowledge_graphs.ipynb). The
    supplied `Lesson.FrameStructure` has three reusable rectangles, eight rails,
    and an assembly. All work is in memory; no project or library DB is changed.

    **You will be able to:** distinguish MT source, SQL rows, and graph views;
    explain edge direction; and use reverse traversal to show why an object exists.
    '''),
    markdown('''
    ## 1. Load the teaching package

    The MT files are the authored source. `core/knowledge.py` parses them into
    immutable revisions and stores typed elements and bindings in SQLite.
    Read the `FrameStructure.mt` file before running the next cells.
    '''),
    code(SETUP),
    code('''
    print((COURSE / "examples/Lesson/FrameStructure.mt").read_text(encoding="utf-8"))
    '''),
    code(INDEX),
    markdown('''
    ## 2. Inspect the relational evidence

    `mt_class` identifies a class, `mt_revision` fixes its source snapshot,
    `mt_element` stores parameters and modules, and `mt_binding` records an
    expression assigned to a target slot. A binding's `source_id` is null for
    literals; those rows are still valuable, but they are not dependency edges.
    '''),
    code('''
    rows = db.execute("""
        SELECT source.symbol AS provider, target.symbol AS consumer,
               b.slot, target.mt_type AS output_type
        FROM mt_binding AS b
        LEFT JOIN mt_element AS source
          ON source.revision_id=b.revision_id AND source.element_id=b.source_id
        JOIN mt_element AS target
          ON target.revision_id=b.revision_id AND target.element_id=b.target_id
        WHERE b.revision_id=?
        ORDER BY target.symbol, b.slot, source.symbol
    """, (revision,)).fetchall()
    for row in rows[:18]:
        print(dict(row))
    print("Total bindings:", len(rows))
    '''),
    markdown('''
    ## 3. Project the rows into a directed graph

    A graph node is an element in one revision. A graph edge goes **provider →
    consumer** and carries the target input-slot name. There can be several
    edges between two modules because they may connect through different ports.
    The graph is a *view* of SQL data, not a second source of truth.
    '''),
    code('''
    from collections import Counter

    by_id = {node["id"]: node for node in graph["nodes"]}
    print("Node kinds:", dict(Counter(node["kind"] for node in graph["nodes"])))
    for edge in graph["edges"][:15]:
        print(by_id[edge["source"]]["label"], "--", edge["slot"], "-->",
              by_id[edge["target"]]["label"])
    assert all(edge["source"] in by_id and edge["target"] in by_id for edge in graph["edges"])
    '''),
    markdown('''
    ## 4. Backward chain from an output

    To explain `geometry.structure`, follow edges in reverse. This reveals its
    direct members, then the points, configuration parameters, and other
    providers those members require. It does **not** prove that a replacement
    is geometrically equivalent; that also requires type, consumer, parameter,
    and runtime checks.
    '''),
    code('''
    from collections import defaultdict, deque

    incoming = defaultdict(list)
    for edge in graph["edges"]:
        incoming[edge["target"]].append(edge)

    def upstream(start_label, max_depth=3):
        start = next(node["id"] for node in graph["nodes"] if node["label"] == start_label)
        queue = deque([(start, 0)])
        visited = {start}
        result = []
        while queue:
            target, depth = queue.popleft()
            if depth >= max_depth:
                continue
            for edge in incoming[target]:
                source = edge["source"]
                result.append((depth + 1, by_id[source]["label"], edge["slot"],
                               by_id[target]["label"]))
                if source not in visited:
                    visited.add(source)
                    queue.append((source, depth + 1))
        return result

    evidence = upstream("geometry.structure")
    for depth, source, slot, target in evidence:
        print("  " * (depth - 1) + f"{source} --{slot}--> {target}")
    assert any(source == "geometry.rail0a" for _, source, _, _ in evidence)
    '''),
    markdown('''
    ## 5. Student task: an impact query

    Reverse chaining asks “what does this object need?” The opposite question
    asks “what would be affected if this parameter changed?” Starting at
    `configuration.spacing`, walk outgoing edges and collect reachable modules.
    Before running the solution, predict whether the two end rectangles and the
    rail constructions will appear.
    '''),
    code('''
    outgoing = defaultdict(list)
    for edge in graph["edges"]:
        outgoing[edge["source"]].append(edge["target"])

    def affected_by(start_label):
        start = next(node["id"] for node in graph["nodes"] if node["label"] == start_label)
        queue = deque([start])
        visited = {start}
        while queue:
            for target in outgoing[queue.popleft()]:
                if target not in visited:
                    visited.add(target)
                    queue.append(target)
        return sorted(by_id[node_id]["label"] for node_id in visited if node_id != start)

    affected = affected_by("configuration.spacing")
    print("Affected by spacing:", affected)
    assert "geometry.r1" in affected and "geometry.r2" in affected
    '''),
    markdown('''
    ## 6. What this index does and does not say

    The teaching index captures *authored* references within an MT revision.
    It does not expand a reusable rectangle into every internal point and line
    in this view, nor does it infer geometric equivalence from a type match.
    A production planning pipeline must preserve source revision, port identity,
    actual bindings, consumers, runtime support, and validation results.

    **Reflection:** Why would “two objects both produce `Line`” be insufficient
    evidence for replacing one with the other?
    '''),
]


lesson_08 = [
    markdown('''
    # 08 · Aggregate a knowledge graph without losing its links

    **Goal:** turn a crowded instance graph into a readable overview, then
    reveal several groups at once. Allow about 60–90 minutes.

    A visual cluster is a *display choice*, not a new MT object. Every visible
    bundled edge must still trace back to its original bindings. We use only
    standard-library Python and SVG, so the lesson works with the course kernel.
    '''),
    code(SETUP),
    code(INDEX),
    markdown('''
    ## 1. Classify nodes for this question

    The groups below are intentionally task-specific: configuration parameters,
    rectangle instances (“ribs”), connecting rails, the final assembly, and
    interface elements. The production viewer may choose other grouping keys
    for library classes or different user questions.
    '''),
    code(GROUPING),
    markdown('''
    ## 2. Project endpoints to what is visible

    If a group is closed, each member maps to its group node. If open, members
    remain individual nodes. Internal edges of a closed group are hidden from
    the overview, but cross-group edges remain and are counted. Two groups can
    stay open simultaneously.
    '''),
    code('''
    from collections import defaultdict

    def aggregate(nodes, edges, expanded=()):
        expanded = set(expanded)
        by_id = {node["id"]: node for node in nodes}
        def visible_id(node_id):
            node = by_id[node_id]
            return node_id if node["group"] in expanded else "group:" + node["group"]

        visible = {}
        for node in nodes:
            key = visible_id(node["id"])
            if key not in visible:
                visible[key] = {
                    "id": key,
                    "label": node["label"] if key == node["id"] else node["group"],
                    "group": node["group"], "members": [],
                }
            visible[key]["members"].append(node["id"])

        bundles = defaultdict(list)
        internal = []
        for edge in edges:
            source, target = visible_id(edge["source"]), visible_id(edge["target"])
            if source == target:
                internal.append(edge)
            else:
                bundles[(source, target)].append(edge)
        links = [{"source": source, "target": target, "count": len(records),
                  "records": records} for (source, target), records in bundles.items()]
        return list(visible.values()), links, internal

    overview, bundles, hidden = aggregate(nodes, graph["edges"])
    print(f"{len(nodes)} original nodes → {len(overview)} visible groups")
    print(f"{len(graph['edges'])} original edges → {len(bundles)} bundles; "
          f"{len(hidden)} internal edges hidden in closed groups")
    assert sum(link["count"] for link in bundles) + len(hidden) == len(graph["edges"])
    for link in bundles:
        print(next(n["label"] for n in overview if n["id"] == link["source"]),
              "→", next(n["label"] for n in overview if n["id"] == link["target"]),
              link["count"])
    '''),
    markdown('''
    ## 3. Open two groups without closing the first

    Notice that a rail can connect to a rib *and* to the assembly. Nesting it
    visually in “Rails” must not erase those external relationships.
    '''),
    code('''
    open_nodes, open_links, open_internal = aggregate(
        nodes, graph["edges"], expanded={"Ribs", "Rails"})
    print("Visible nodes:", len(open_nodes), "visible links:", len(open_links))
    print("Still aggregated:", [n["label"] for n in open_nodes if n["id"].startswith("group:")])
    assert any(n["label"] == "geometry.rail0a" for n in open_nodes)
    assert any(n["label"] == "geometry.r1" for n in open_nodes)
    assert sum(link["count"] for link in open_links) + len(open_internal) == len(graph["edges"])
    '''),
    markdown('''
    ## 4. Draw a task-oriented SVG

    Group columns give the eye a stable map. Within an expanded column,
    members spread vertically. Curved paths, width by bundle count, and a
    restrained color palette expose relationships without printing every slot
    label at overview scale. The original edge records remain inspectable.
    '''),
    code('''
    import html
    import math

    COLORS = {"Configuration": "#167f75", "Ribs": "#3275b8",
              "Rails": "#ba6c3a", "Assembly": "#8c5aa8", "Interface": "#64748b"}

    def graph_svg(visible_nodes, visible_links, width=1120, height=650):
        ordered = [group for group in groups if any(n["group"] == group for n in visible_nodes)]
        x_for = {group: 110 + i * 220 for i, group in enumerate(ordered)}
        by_group = {group: [n for n in visible_nodes if n["group"] == group]
                    for group in ordered}
        positions = {}
        for group, members in by_group.items():
            count = len(members)
            for i, node in enumerate(members):
                y = height / 2 if count == 1 else 90 + i * (height - 180) / (count - 1)
                positions[node["id"]] = (x_for[group], y)
        parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
                 'role="img" aria-label="Aggregated MT dependency graph" '
                 'style="font-family:system-ui,sans-serif;background:#f7faf9">']
        for group in ordered:
            parts.append(f'<text x="{x_for[group]}" y="35" text-anchor="middle" '
                         f'fill="#334155" font-size="14" font-weight="700">{html.escape(group)}</text>')
        for link in visible_links:
            x1, y1 = positions[link["source"]]
            x2, y2 = positions[link["target"]]
            bend = (x1 + x2) / 2
            stroke = COLORS[next(n["group"] for n in visible_nodes if n["id"] == link["source"])]
            path = f'M {x1} {y1} C {bend} {y1}, {bend} {y2}, {x2} {y2}'
            parts.append(f'<path d="{path}" fill="none" stroke="{stroke}" '
                         f'stroke-opacity=".35" stroke-width="{1 + math.log2(link["count"] + 1):.1f}"/>')
        for node in visible_nodes:
            x, y = positions[node["id"]]
            group_node = node["id"].startswith("group:")
            radius = 26 if group_node else 10
            color = COLORS[node["group"]]
            label = node["label"].removeprefix("geometry.").removeprefix("configuration.")
            parts.append(f'<circle cx="{x}" cy="{y}" r="{radius}" fill="{color}" stroke="white" stroke-width="3"/>')
            parts.append(f'<text x="{x}" y="{y + radius + 16}" text-anchor="middle" '
                         f'font-size="{12 if group_node else 10}" fill="#1f2937">{html.escape(label)}</text>')
            if group_node:
                parts.append(f'<text x="{x}" y="{y + 4}" text-anchor="middle" '
                             f'font-size="12" fill="white">{len(node["members"])}</text>')
        return "".join(parts) + "</svg>"

    svg = graph_svg(open_nodes, open_links)
    assert svg.startswith("<svg") and svg.count("<circle") == len(open_nodes)
    try:
        from IPython.display import SVG, display
        display(SVG(svg))
    except ImportError:
        print("SVG ready:", len(svg), "characters")
    '''),
    markdown('''
    ## 5. Student task: change the lens

    Close `Rails`, keep `Ribs` open, and compare the number of visible edges.
    Then print `records` for one bundle to prove its width is backed by source
    bindings. Why would counting only visible edges misrepresent the model?
    '''),
    code('''
    comparison_nodes, comparison_links, comparison_hidden = aggregate(
        nodes, graph["edges"], expanded={"Ribs"})
    print("Ribs only:", len(comparison_nodes), "nodes,", len(comparison_links), "bundles")
    example = max(comparison_links, key=lambda link: link["count"])
    print("Largest bundle count:", example["count"])
    print("First source binding:", example["records"][0])
    assert len(example["records"]) == example["count"]
    '''),
    markdown('''
    **Design check:** no aggregate is allowed to invent an MT dependency.
    Every visible link is a projection of one or more original bindings. In a
    real viewer, filters, search, and selection should work on both the visible
    node and its traceable underlying members.
    '''),
]


lesson_09 = [
    markdown('''
    # 09 · Build a progressive KG explorer

    **Goal:** export the same MT evidence into a self-contained browser graph
    that supports multi-open groups, zoom-dependent labels, highlighting, pan,
    and dragging. Allow about 75–100 minutes.

    The browser graph is an *interactive view* of the SQLite-backed KG. It is
    not the 3D geometry preview, and moving a graph node does not edit MT.
    This small explorer demonstrates interaction principles, not a replacement
    for production layout or validation engines.
    '''),
    code(SETUP),
    code(INDEX),
    code(GROUPING),
    markdown('''
    ## 1. Prepare a browser-safe data contract

    Export stable IDs, labels, groups, node kinds, and binding slots. Avoid
    sending SQL row objects or raw MT text to the browser. Notice that the
    edge direction stays provider → consumer.
    '''),
    code('''
    import json

    payload = {
        "nodes": [{"id": n["id"], "label": n["label"], "group": n["group"],
                   "kind": n["kind"]} for n in nodes],
        "edges": [{"source": e["source"], "target": e["target"],
                   "slot": e["slot"]} for e in graph["edges"]],
    }
    assert {e["source"] for e in payload["edges"]} <= {n["id"] for n in payload["nodes"]}
    print(json.dumps({"nodes": len(payload["nodes"]), "edges": len(payload["edges"])}, indent=2))
    '''),
    markdown('''
    ## 2. The interaction pipeline

    Open `core/kg_explorer.html` beside this notebook and find these functions:

    1. `project()` maps each original endpoint to its visible member or group.
    2. `layout()` allocates columns and spreads expanded members vertically.
    3. `render()` draws all projected links, nodes, and the current selection.
    4. `setZoom()` changes label detail without changing the underlying graph.

    The expanded groups are a **set**. Opening Rails does not close Ribs.
    Bundles retain `records`, so hovering a link can show the bindings behind it.
    '''),
    code('''
    template = (COURSE / "core/kg_explorer.html").read_text(encoding="utf-8")
    assert template.count("__GRAPH_DATA__") == 1
    page = template.replace("__GRAPH_DATA__", json.dumps(payload).replace("</", "<\\\\/"))
    output = COURSE / "generated/kg_series/frame_structure_explorer.html"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(page, encoding="utf-8")
    print("Open in your browser:", output.resolve())
    '''),
    markdown('''
    ## 3. Investigate the view

    Open the printed HTML file in a browser. Try this sequence:

    1. Expand **Ribs**, then **Rails**. Both should stay expanded.
    2. Hover a thick edge to inspect its binding count and slots.
    3. Zoom in. Individual labels appear; zoom out and labels recede.
    4. Click a rail to see its original ID and incident dependencies.
    5. Drag a rail. Its lines remain connected, but no MT file changes.

    Use the graph to answer: which rail depends on `r0`, and which assembly
    consumes that rail? Check your answer against the SQL rows from lesson 07.
    '''),
    code('''
    # A deterministic evidence check independent of the browser drawing.
    by_id = {node["id"]: node for node in payload["nodes"]}
    rail = next(node for node in payload["nodes"] if node["label"] == "geometry.rail0a")
    related = [(by_id[e["source"]]["label"], e["slot"], by_id[e["target"]]["label"])
               for e in payload["edges"] if rail["id"] in (e["source"], e["target"])]
    for row in related:
        print(row)
    assert any(row[0] == "geometry.r0" for row in related)
    assert any(row[2] == "geometry.structure" for row in related)
    '''),
    markdown('''
    ## 4. Student design exercise

    In `core/kg_explorer.html`, change the detailed-label threshold from
    `1.35` to `1.6` and rerun the export cell. Explain what changed visually,
    and verify that `payload["edges"]` did **not** change.

    For a bigger challenge, add a filter by `kind`. Apply it to visible nodes
    *and* edges, while keeping the original payload untouched. State clearly
    whether a missing line means “filtered out” or “not present in the MT”.

    **Production comparison:** MT Studio has standard-library, user-library,
    and current-MT views. Their data contracts differ; a visual filter should
    never be mistaken for an edit to the authored source.
    '''),
]


def write_notebook(name, cells):
    for index, cell in enumerate(cells):
        cell["id"] = f"{name[:2]}-{index:02d}"
    notebook = {
        "cells": cells,
        "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                     "language_info": {"name": "python"}},
        "nbformat": 4, "nbformat_minor": 5,
    }
    path = DEST / name
    path.write_text(json.dumps(notebook, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(path)


if __name__ == "__main__":
    write_notebook("07_kg_evidence_and_queries.ipynb", lesson_07)
    write_notebook("08_aggregate_and_visualize.ipynb", lesson_08)
    write_notebook("09_interactive_kg_explorer.ipynb", lesson_09)
