"""What a sketch's linked edges were, written into a file nobody opened in the sketch editor (audit SK-078, 2026-12-13).

`face r 0` brings a solid's edges in as r.e1, r.e2 ... by number. The editor writes beside it what each number stood for (`was ...`,
kernel/sketch_links.py), so a change of the solid does not put another edge under the name. A sketch typed as text or made by an agent has
no such words. Here they are written from a build of the file as it stands, which is when its names say what the writer meant: at every
edit command (studio_commands.run_command: from before the edit for what was there, after it for what it wrote), and for a file typed as text with the fix in the Problems list (`sketch.keep_edges`).

Only a statement the rest of its sketch speaks of by name, with no `was` yet, in a sketch that was built, is given them; everything else in the
file stays as it is, letter by letter."""
from __future__ import annotations

import re
from pathlib import Path

MOST_EDGES = 200      # more are not written unasked: the words would fill the file


def _rows(workspace: dict, path: str) -> list[dict]:
    wireframe = (workspace.get('geometry') or {}).get('wireframe') or workspace.get('wireframe') or {}
    trace = wireframe.get('program_trace')
    return [row for row in trace if isinstance(row, dict) and row.get('operation') in ('referenceSketch', 'createSketch') and isinstance(row.get('outputs'), dict)
            and str(row.get('instance_path') or '').count('.') == 1 and (row.get('declared_at') or {}).get('source_path') == path] if isinstance(trace, list) else []


def linked_value(workspace: dict, expression: str, source: str = ''):
    """What `module.output` or `module.output[2]` of the open file gave in its build: a sketch's plane, a curve, an axis or a point for a sketch to link to."""
    found = re.fullmatch(r'([A-Za-z_]\w*)\.([A-Za-z_]\w*)(?:\[(\d+)\])?', expression)
    if found and found[1] == 'inputs' and found[3]:      # a corner brought in from another part of the assembly (in_place.py): the place the file keeps
        from mtstudio.studio.assembly_levels import _sc
        from mtstudio.studio.in_place_links import kept_points
        kept = kept_points(next((row.get('default') for row in _sc()._config_rows(source) if row['name'] == found[2]), ''))
        if not kept or int(found[3]) >= len(kept):
            raise ValueError(f'{expression} has no place in this file')
        return {'coordinates': kept[int(found[3])]}
    if not found:
        raise ValueError('Give it as module.output, as in sketch_1.path')
    wireframe = (workspace.get('geometry') or {}).get('wireframe') or workspace.get('wireframe') or {}
    for row in wireframe.get('program_trace') or []:
        if isinstance(row, dict) and isinstance(row.get('outputs'), dict) and str(row.get('instance_path') or '').split('.')[1:] == [found[1]] and found[2] in row['outputs']:
            value = row['outputs'][found[2]]
            if found[3] is not None and not (isinstance(value, list) and int(found[3]) < len(value)):
                raise ValueError(f'{found[1]}.{found[2]} has no entry {found[3]}')
            return value[int(found[3])] if found[3] is not None else value
    raise ValueError(f'{expression} gave nothing in this model. Check the name, and that the feature builds')


def _statements(inputs: dict, most: int | None) -> dict[str, str]:
    """{a linking statement as written: the same with `was ...`} for the ones named by the sketch and without it."""
    from mtstudio.kernel.ops.sketch import LISTED, REFERENCE_WORDS, reference_statements
    from mtstudio.kernel.sketch import framed
    from mtstudio.kernel.sketch_sizes import spread
    written = [str(text) for text in inputs.get('entities') or []]
    inputs, sized = spread(inputs)      # named sizes as numbered entries, for the solver
    entities = [str(text) for text in inputs.get('entities') or []]
    sizes = tuple(list(inputs.get(key) or []) for key in ('dimensions', 'angles', 'counts'))
    out = {}
    for said, text in zip(written, entities):
        if said != text:      # a linking statement reads no size: a name in it is an edge's
            continue
        words = text.split()
        if not words or words[0] not in REFERENCE_WORDS or len(words) < 3 or 'was' in words:
            continue
        names = [word for other in entities if other != text for word in other.split()[1:]]
        if not any(word.startswith(words[1] + '.') for word in names):
            continue
        links: list[str] = []
        reference_statements([text], list(inputs.get('references') or []), framed(inputs['plane'], inputs.get('origin'), inputs.get('horizontal'), inputs.get('offset')), links=links, names=names, sketch=entities, sizes=sizes,
                             others={key: inputs.get(key) for key in LISTED})
        if len(links) == 1 and (most is None or sum(1 for word in links[0].split() if word[:1] == 'e' and ':' in word) <= most):
            out[text] = links[0]
    return out


def _missing(source: str) -> bool:
    """Some linking statement in the text has no `was`."""
    from mtstudio.kernel.ops.sketch import REFERENCE_WORDS
    return any(' was ' not in text for text in re.findall(rf'"((?:{"|".join(sorted(REFERENCE_WORDS))})\s[^"\n]*)"', source))


def keep_before(root: Path, path: str, source: str) -> str:
    """The text an edit is about to change, with the words written from its build as it stands. Unchanged when it does not build."""
    if not _missing(source):
        return source
    try:
        return keep_edges(root, path, source)[0]
    except Exception:      # noqa: BLE001  (a help only: the edit goes on, and the sketch keeps its warning)
        return source


def keep_edges(root: Path, path: str, source: str, workspace: dict | None = None, most: int | None = MOST_EDGES,
               before: str = '') -> tuple[str, list[str]]:
    """(the file's text with the words written, the sketches that were given them). `workspace`: the build of `source`, when there is one. `before`:
    the text before the edit that made `source`. A statement that stood there already is left alone: the edit may have changed the solid, and
    what its names stood for can only be told from before it (keep_before)."""
    if not _missing(source):
        return source, []
    from mtstudio.studio.studio_commands import _rows as modules_of
    if workspace is None:
        from mtstudio.studio.studio_source_editing import authored_workspace
        workspace = authored_workspace(Path(root), path, source)
    modules, changes, told = modules_of(source), [], []
    for row in _rows(workspace, path):
        name = row['instance_path'].split('.')[1]
        span = (modules.get(name) or {}).get('binding_spans', {}).get('entities')
        if not span:
            continue
        try:
            found = _statements(row.get('inputs') or {}, most)
        except (ValueError, KeyError, IndexError, TypeError):      # a help only: the sketch stands without it
            continue
        for old, new in found.items():
            text = source[span[0]:span[1]]
            if text.count(f'"{old}"') == 1 and f'"{old}"' not in before:      # written out in this file, once
                at = span[0] + text.index(f'"{old}"') + 1
                changes.append((at, at + len(old), new))
                told += [name] if name not in told else []
    for start, end, new in sorted(changes, reverse=True):
        source = source[:start] + new + source[end:]
    return source, told


def keep_edges_command(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    changed, told = keep_edges(root, str(params.get('source_path') or ''), source, most=None)
    if not told:
        raise ValueError('No sketch here needs it: each linked edge that is used is kept by its place already, or its sketch does not build yet')
    return changed, f'Linked edges kept by their place in {", ".join(told)}', {}
