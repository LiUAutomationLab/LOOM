"""Which step made each face of one body (construction geometry part 3), asked for by the window when it first needs it (a face hovered or
picked, a Features row lit), not sent with every build: naming the 6,735 faces of the Bicycle takes about 7 s, one body a few milliseconds.

POST /api/library/face-makers {source_path, source, mesh_id} -> {mesh_id, steps: [{module, path, op, sketch?, entity?}], faces: [step index
or null per face of the body's preview mesh, in face_ends order]}. `module` is the model's own module the face belongs to (the first name of
the path below the model), `path` the call that made it, perhaps inside that module. The text is the draft on screen: the build of that text
the window already asked for is kept (studio_source_editing.authored_workspace), so this costs the naming only."""
from __future__ import annotations

from pathlib import Path
import threading

_seen_lock = threading.Lock()
_seen: dict = {}       # id(program trace) -> the trace, for the last few builds: its calls are registered once


def _registered(trace):
    """The calls of a kept build named as the makers of their solids (kernel.face_provenance.register_trace): a build answered from the
    reuse cache or the project's held results ran none of them in this process."""
    if not trace:
        return
    with _seen_lock:
        if _seen.get(id(trace)) is trace:
            return
        if len(_seen) >= 16:
            _seen.pop(next(iter(_seen)))
        _seen[id(trace)] = trace
    from mtstudio.kernel.face_provenance import register_trace
    register_trace(trace)


def face_makers(root: Path, payload: dict) -> dict:
    from mtstudio.kernel.face_provenance import face_sources
    from mtstudio.studio.studio_source_editing import authored_workspace
    relative, mesh_id = str(payload.get('source_path') or ''), str(payload.get('mesh_id') or '')
    if not relative or not mesh_id:
        raise ValueError('Give source_path and mesh_id')
    source = payload.get('source')
    workspace = authored_workspace(root, relative, None if source is None else str(source))
    if workspace.get('compilation_error'):
        raise ValueError(workspace['compilation_error'])
    wireframe = (workspace.get('geometry') or {}).get('wireframe') or workspace.get('wireframe') or {}
    mesh = next((row for row in wireframe.get('meshes') or [] if isinstance(row, dict) and row.get('id') == mesh_id), None)
    if mesh is None:
        raise ValueError(f'No body {mesh_id} in this build')
    _registered(wireframe.get('program_trace'))
    steps, index, faces = [], {}, []
    for row in face_sources(mesh):
        if row is None:
            faces.append(None)
            continue
        key = (row['path'], row.get('entity'))
        if key not in index:
            index[key] = len(steps)
            parts = row['path'].split('.')
            step = {'module': parts[1] if len(parts) > 1 else parts[0], 'path': row['path'], 'op': row.get('op')}
            for extra in ('sketch', 'entity'):
                if row.get(extra):
                    step[extra] = row[extra]
            steps.append(step)
        faces.append(index[key])
    return {'mesh_id': mesh_id, 'steps': steps, 'faces': faces}
