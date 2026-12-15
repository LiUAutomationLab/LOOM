"""The spool each piece of a pipe line is welded into, on the pieces of a build (audit TR-114, 2026-12-14): mesh['spool'] = 'CW-001-S2'
and mesh['spool_piece'], what the piece is. The Browser's Spools section reads them (ui/src/spools.js).

The numbers are worked out from the pieces (kernel/geometry_pipe_outputs.spools), the same as in the spool list, the PCF file and the isometric, so they are not kept
in the file: a flange put in a line makes two spools of one at the next build. Only a line of fitted pieces has them; a pipe bent in one piece is one piece."""
from __future__ import annotations

KEYS = ('spool', 'spool_piece')


def mark(wireframe) -> None:
    """Put the numbers on copies of the records: the kept build is shared. A number that no longer holds is taken off."""
    meshes = wireframe.get('meshes') if isinstance(wireframe, dict) else None
    if not meshes:
        return
    numbers = {}
    if any(isinstance(mesh.get('pipe_part'), dict) and mesh['pipe_part'].get('kind') == 'straight' for mesh in meshes):
        from mtstudio.kernel.geometry_pipe_outputs import components, spools
        try:
            rows = components(meshes)
            spools(rows)
            numbers = {row['index']: {'spool': row['spool'], 'spool_piece': row['description']} for row in rows if row['spool']}
        except (ValueError, KeyError, TypeError, IndexError, ZeroDivisionError):      # a half-made pipe is still drawn, without numbers; the spool list says what is wrong
            numbers = {}
    if not numbers and not any('spool' in mesh for mesh in meshes):
        return
    wireframe['meshes'] = [mesh if {key: mesh[key] for key in KEYS if key in mesh} == numbers.get(index, {})
                           else {**{key: value for key, value in mesh.items() if key not in KEYS}, **numbers.get(index, {})} for index, mesh in enumerate(meshes)]
