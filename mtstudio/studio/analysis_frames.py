"""Analysis numbers read in a named coordinate system (audit PF-038). run_analysis lists the model's frames on every result and, when
`relativeTo` names one, rewrites the summary: points are given from the frame's origin along its axes, directions and dX/dY/dZ turned into
its axes, and Mass properties gains the inertia about the frame's origin along its axes. The 3D overlay stays in world coordinates."""
from __future__ import annotations

from mtstudio.kernel.frames import inertia_in, point_in, vector_in


def in_frame(result, record):
    name = record['name']
    summary = []
    for row in result.get('summary') or []:
        label, value, unit = (list(row) + ['', '', ''])[:3]
        if isinstance(value, (list, tuple)) and len(value) == 3 and all(isinstance(c, (int, float)) for c in value):
            if unit == 'point':
                value = point_in(record, value)
            elif unit in ('direction', 'vector'):
                value = vector_in(record, value)
        summary.append([label, value, unit])
    summary.insert(0, ['Relative to', name, ''])
    whole = (result.get('report') or {}).get('assembly') if isinstance(result.get('report'), dict) else None
    if whole and whole.get('inertia_kg_m2') and whole.get('centre_of_mass_m'):
        weight = whole['mass_kg'] if whole.get('mass_kg') is not None else whole.get('volume_m3')
        if weight is not None:
            matrix = inertia_in(record, whole['inertia_kg_m2'], weight, whole['centre_of_mass_m'])
            unit = result.get('matrix_unit') or 'kg m2'
            summary += [[f'I{"xyz"[r]}{"xyz"[c]} at {name}', matrix[r][c], unit] for r in range(3) for c in range(r, 3)]
            result['matrix_in_frame'] = matrix
    result['summary'] = summary
    result['relative_to'] = name
    return result
