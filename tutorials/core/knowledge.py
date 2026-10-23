# %% A source-derived index with four familiar table roles
"""SQLite records are an inspectable index; MT files remain the authored source."""
import hashlib
import html
import json
import math
import sqlite3
from pathlib import Path

# Notebook 03 teaches and writes this SQL file before importing this module.
SCHEMA = Path(__file__).with_name("knowledge_schema.sql").read_text(encoding="utf-8")


def identity(*parts):
    return hashlib.sha256("\0".join(parts).encode()).hexdigest()


def connect_index(path):
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    connection.executescript(SCHEMA)
    return connection


# %% Extract elements and expression dependencies from the parsed source
def references(tree):
    if isinstance(tree, dict):
        if tree.get("kind") == "ref":
            yield tree["path"]
        for value in tree.values():
            yield from references(value)
    elif isinstance(tree, list):
        for value in tree:
            yield from references(value)


def extract_records(document, catalog):
    elements, assignments = [], []
    for parameter in document["parameters"]:
        elements.append({"symbol": "configuration."+parameter["name"], "kind": "Parameter",
                         "type": parameter["type"], "data": parameter})
    for direction in ("inputs", "values"):
        for port in document["signature"][direction]:
            elements.append({"symbol": "signature."+port["name"], "kind": "InputPort",
                             "type": port["type"], "data": port})
    output = document["signature"]["output"]
    if output:
        elements.append({"symbol": "signature."+output["name"], "kind": "OutputPort",
                         "type": output["type"], "data": output})
    for module in document["modules"]:
        signature = catalog[module["class"]]["document"]["signature"]
        elements.append({"symbol": "geometry."+module["name"], "kind": "Module",
                         "type": signature["output"]["type"], "data": module})
        assignments.extend(("geometry."+module["name"], port, tree)
                           for port, tree in module["arguments"].items())
    return elements, assignments


# %% Store immutable revisions; references stay within one source revision
def index_class(connection, name, record, catalog):
    class_id = identity(name)
    revision_id = identity(name, record["source_hash"])
    document = record["document"]
    elements, assignments = extract_records(document, catalog)
    ids = {row["symbol"]: identity(revision_id, row["symbol"]) for row in elements}
    with connection:
        connection.execute("INSERT OR IGNORE INTO mt_class VALUES (?,?,?,NULL)",
                           (class_id, name, record["source_path"]))
        connection.execute("INSERT OR IGNORE INTO mt_revision VALUES (?,?,?,?)",
                           (revision_id, class_id, record["source_hash"], record["source"]))
        for row in elements:
            connection.execute("INSERT OR IGNORE INTO mt_element VALUES (?,?,?,?,?,?)",
                (revision_id, ids[row["symbol"]], row["symbol"], row["kind"], row["type"], json.dumps(row["data"])))
        for target, slot, tree in assignments:
            paths = sorted(set(references(tree))) or [None]
            for path in paths:
                # An internal member r0.a belongs to the authored module r0.
                # Preserve the full member reference in expression_json.
                owner = path
                while owner and owner not in ids and "." in owner:
                    owner = owner.rsplit(".", 1)[0]
                if path is not None and owner not in ids:
                    raise ValueError(f"Unresolved source reference {path}")
                connection.execute("INSERT OR IGNORE INTO mt_binding VALUES (?,?,?,?,?,?)",
                    (identity(revision_id, target, slot, path or "literal"), revision_id,
                     ids.get(owner), ids[target], slot, json.dumps(tree)))
        connection.execute("UPDATE mt_class SET current_revision_id=? WHERE class_id=?", (revision_id, class_id))
    return revision_id


def index_library(connection, catalog):
    return {name: index_class(connection, name, record, catalog) for name, record in catalog.items()}


# %% A knowledge graph is a view of elements and bindings
def graph_from_sql(connection, revision_id):
    nodes = [dict(row) for row in connection.execute(
        "SELECT element_id AS id, symbol AS label, kind, mt_type FROM mt_element WHERE revision_id=?",
        (revision_id,))]
    edges = [dict(row) for row in connection.execute(
        "SELECT source_id AS source, target_id AS target, slot FROM mt_binding "
        "WHERE revision_id=? AND source_id IS NOT NULL", (revision_id,))]
    return {"nodes": nodes, "edges": edges}


def find_producers(connection, output_type):
    return [row[0] for row in connection.execute(
        "SELECT DISTINCT c.name FROM mt_class c JOIN mt_element e "
        "ON e.revision_id=c.current_revision_id WHERE e.kind='OutputPort' AND e.mt_type=? ORDER BY c.name",
        (output_type,))]


def graph_svg(graph):
    nodes, edges = graph["nodes"], graph["edges"]
    positions = {node["id"]: (340+210*math.cos(2*math.pi*i/max(len(nodes), 1)),
                                240+160*math.sin(2*math.pi*i/max(len(nodes), 1)))
                 for i, node in enumerate(nodes)}
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 720 490" role="img" aria-label="Model dependency graph" style="font-family:system-ui,sans-serif">',
             '<defs><marker id="arrow" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0 0L10 5L0 10" fill="#739b99"/></marker></defs>']
    for edge in edges:
        x1, y1 = positions[edge["source"]]; x2, y2 = positions[edge["target"]]
        dx, dy = x2-x1, y2-y1
        trim = min(86/abs(dx) if dx else math.inf, 18/abs(dy) if dy else math.inf)
        parts.append(f'<path d="M{x1+dx*trim} {y1+dy*trim} L{x2-dx*trim} {y2-dy*trim}" stroke="#739b99" marker-end="url(#arrow)"/>')
        parts.append(f'<text x="{(x1+x2)/2}" y="{(y1+y2)/2-5}" font-size="10">{html.escape(edge["slot"])}</text>')
    for node in nodes:
        x, y = positions[node["id"]]
        color = "#fff2ca" if node["kind"] == "Parameter" else "#dcf3eb"
        parts.append(f'<rect x="{x-85}" y="{y-17}" width="170" height="34" rx="8" fill="{color}" stroke="#447e74"/>')
        parts.append(f'<text x="{x}" y="{y+4}" text-anchor="middle" font-size="11">{html.escape(node["label"])}</text>')
    return "".join(parts) + "</svg>"


# %% Export the same graph for notebook, VS Code, and browser inspection
def export_graph(graph, folder, stem="line_example_graph"):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    if not stem or Path(stem).name != stem or "/" in stem or "\\" in stem:
        raise ValueError("Use a filename stem without path separators")
    paths = {extension: folder / f"{stem}.{extension}" for extension in ("svg", "json", "html", "md")}
    svg = graph_svg(graph)
    paths["svg"].write_text(svg, encoding="utf-8")
    paths["json"].write_text(json.dumps(graph, indent=2, ensure_ascii=False)+"\n", encoding="utf-8")
    labels = {node["id"]: node["label"] for node in graph["nodes"]}
    rows = "".join("<tr>" + "".join(f"<td>{html.escape(str(value))}</td>" for value in
                   (labels[edge["source"]], edge["slot"], labels[edge["target"]])) + "</tr>"
                   for edge in graph["edges"])
    page = ('<!doctype html><html lang="en"><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<title>MT dependency graph</title><style>'
            'body{font:15px system-ui,sans-serif;max-width:980px;margin:32px auto;padding:0 20px;color:#203d37}'
            'svg{width:100%;max-height:530px}table{border-collapse:collapse;width:100%}'
            'th,td{border:1px solid #cedbd6;padding:8px;text-align:left}th{background:#e6f2ec}'
            '</style><h1>MT dependency graph</h1>'
            '<p>Yellow: parameters. Green: constructed modules. Arrows point from a referenced element to its consumer.</p>'
            + svg + '<h2>Connections from the same SQL result</h2>'
            '<table><thead><tr><th>Source</th><th>Input slot</th><th>Consumer</th></tr></thead><tbody>'
            + rows + '</tbody></table></html>')
    paths["html"].write_text(page, encoding="utf-8")
    paths["md"].write_text(
        "# MT dependency graph\n\nYellow nodes are parameters; green nodes are modules. "
        "Arrows point from a referenced element to its consumer.\n\n"
        f"![Dependency graph]({stem}.svg)\n\n"
        f"[Inspect graph data]({stem}.json) · [Open standalone HTML]({stem}.html)\n",
        encoding="utf-8")
    return paths
