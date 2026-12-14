"""Bend tables (audit SM-001, 2026-12-08): a shop's measured bend allowances or deductions by thickness, inside radius and angle, read from a CSV file.

A K-factor, or one 90 degree allowance scaled by the angle, is linear in the angle. A press brake is not quite: shops measure the flat length a bend
takes at a few angles, radii and thicknesses and use that table. A table is a CSV file with a header row and one row per measurement:

    thickness, radius, angle, allowance        (mm, mm, degrees, mm)
    2, 2, 30, 1.32
    2, 2, 90, 4.55
    ...

`deduction` may stand in place of `allowance` (the outside setback twice less the allowance, as SolidWorks gives it); a header may carry its unit
(`thickness_mm`, `angle (deg)`). Between the rows the value is interpolated: linearly in angle, then in radius, then in thickness, each between the two
nearest values the table has. Outside the table's range it is an error naming the range: shop data is not stretched past what was measured.

A table is named by its file name without .csv, looked up in User Library/Specs/bend_tables first (a shop's own) and then in Standard Library/Specs/
bend_tables, or given as a path to a .csv file. BaseFlange bendMethod "table" with bendTable sets it for the whole part; bendTable on an Edge flange,
Miter flange, Hem or Jog sets it for that feature's bends only.

Round 3 (2026-12-09): a table may also be an Excel file, .xlsx or .xls (SolidWorks ships its bend tables as .xls), with the same columns on its first
sheet (geometry_sheet_cells reads both with the standard library). A name without an extension finds name.csv, then name.xlsx, then name.xls.
Standard Library/Specs/bend_tables ships "Mild steel DIN 6935 example": the format to copy, worked out from the DIN 6935 factor, not shop data.
"""
from __future__ import annotations

import csv
import math
import re
from functools import lru_cache
from pathlib import Path

from mtstudio.kernel.geometry_specs import SPECS, USER_SPECS

FOLDER = 'bend_tables'
KINDS = ('.csv', '.xlsx', '.xls')   # the files a table may be, in the order a bare name looks for them
SAME = 1e-6        # two thicknesses, radii (mm) or angles (deg) closer than this are one table value


def table_path(name) -> Path:
    """The CSV file a table name or path names; an error listing the tables there are when there is none."""
    text = str(name or '').strip()
    if not text:
        raise ValueError('A bend table needs a name: bendTable is the name of a CSV or Excel file in Specs/bend_tables (or a path to one)')
    given = Path(text)
    if given.suffix.lower() in KINDS and given.is_file():
        return given
    for folder in (USER_SPECS / FOLDER, SPECS / FOLDER):
        names = [text] if Path(text).suffix.lower() in KINDS else [text + kind for kind in KINDS]
        for name in names:
            if (folder / name).is_file():
                return folder / name
    known = sorted({path.stem for folder in (USER_SPECS / FOLDER, SPECS / FOLDER) if folder.is_dir() for path in folder.iterdir()
                    if path.suffix.lower() in KINDS})
    raise ValueError(f"No bend table called {text!r}: put {text}.csv (or .xlsx, .xls) in User Library/Specs/{FOLDER}"
                     + (f" (tables there: {', '.join(known)})" if known else ''))


def _column(header):
    """thickness | radius | angle | allowance | deduction, from a header cell ('Thickness (mm)', 'angle_deg', 'BA')."""
    word = re.sub(r'[\s_]*(\(.*\)|mm|deg|degrees?)\s*$', '', str(header or '').strip().lower()).strip()
    return {'t': 'thickness', 'thickness': 'thickness', 'r': 'radius', 'radius': 'radius', 'bend radius': 'radius', 'inside radius': 'radius',
            'a': 'angle', 'angle': 'angle', 'bend angle': 'angle', 'ba': 'allowance', 'allowance': 'allowance', 'bend allowance': 'allowance',
            'bd': 'deduction', 'deduction': 'deduction', 'bend deduction': 'deduction'}.get(word)


def deduction_to_allowance(deduction, thickness, radius, angle_deg):
    """The allowance a bend deduction stands for: twice the outside setback, tan(angle / 2) x (radius + thickness), less the deduction (mm)."""
    return 2 * math.tan(math.radians(angle_deg) / 2) * (radius + thickness) - deduction


def _lines(path: str) -> list[list[str]]:
    """The table's rows as cell text: a CSV file read as it is, an Excel file's first sheet (round 3)."""
    if Path(path).suffix.lower() in ('.xlsx', '.xls'):
        from mtstudio.kernel.geometry_sheet_cells import sheet_rows
        return sheet_rows(path)
    with open(path, newline='', encoding='utf-8-sig') as handle:
        return list(csv.reader(handle))


@lru_cache(maxsize=64)
def _rows(path: str, stamp: int):
    lines = [row for row in _lines(path) if any(str(cell).strip() for cell in row) and not str(row[0]).lstrip().startswith('#')]
    if not lines:
        raise ValueError(f'The bend table {Path(path).name} is empty')
    columns = [_column(cell) for cell in lines[0]]
    missing = [name for name in ('thickness', 'radius', 'angle') if name not in columns]
    value = 'allowance' if 'allowance' in columns else 'deduction' if 'deduction' in columns else None
    if missing or not value:
        raise ValueError(f"The bend table {Path(path).name} needs the columns thickness, radius, angle and allowance (or deduction); "
                         f"its header is {', '.join(lines[0])}")
    rows = []
    for number, row in enumerate(lines[1:], start=2):
        try:
            cells = {name: float(row[index]) for index, name in enumerate(columns) if name and index < len(row) and row[index].strip()}
            t, r, a, v = cells['thickness'], cells['radius'], cells['angle'], cells[value]
        except (KeyError, ValueError):
            raise ValueError(f'The bend table {Path(path).name}, row {number}: every row needs a number in each column') from None
        if t <= 0 or r < 0 or not 0 < a <= 180:
            raise ValueError(f'The bend table {Path(path).name}, row {number}: thickness above 0, radius 0 or more and angle 0 to 180 degrees')
        rows.append((t, r, a, v if value == 'allowance' else deduction_to_allowance(v, t, r, a)))
    return tuple(rows)


def rows(name):
    """The table's rows as (thickness mm, radius mm, angle deg, allowance mm)."""
    path = table_path(name)
    return _rows(str(path), path.stat().st_mtime_ns)


def _between(rows_, axis, query, what, unit, table):
    """The rows' value at `query` along `axis` (0 thickness, 1 radius, 2 angle): the rows at the nearest table values on each side, interpolated."""
    values = sorted({row[axis] for row in rows_})
    exact = [value for value in values if abs(value - query) <= SAME]
    if exact:
        return [(1.0, [row for row in rows_ if abs(row[axis] - exact[0]) <= SAME])]
    if query < values[0] or query > values[-1]:
        span = f'{values[0]:g} {unit}' if len(values) == 1 else f'{values[0]:g} to {values[-1]:g} {unit}'
        raise ValueError(f'The bend table {table!r} has no {what} {query:g} {unit}: it covers {span}')
    low = max(value for value in values if value < query)
    high = min(value for value in values if value > query)
    share = (query - low) / (high - low)
    return [(1.0 - share, [row for row in rows_ if abs(row[axis] - low) <= SAME]), (share, [row for row in rows_ if abs(row[axis] - high) <= SAME])]


def allowance_mm(name, thickness_mm, radius_mm, angle_deg):
    """The table's bend allowance (mm) for one bend, interpolated (see the module docstring)."""
    table = str(name).strip()

    def at(rows_, axis):
        if axis == 3:
            return sum(row[3] for row in rows_) / len(rows_)
        query, what, unit = ((thickness_mm, 'thickness', 'mm'), (radius_mm, 'bend radius', 'mm'), (angle_deg, 'angle', 'deg'))[axis]
        return sum(weight * at(part, axis + 1) for weight, part in _between(rows_, axis, query, what, unit, table) if weight)
    return at(list(rows(table)), 0)


def allowance(name, thickness, radius, angle):
    """allowance_mm in kernel units: metres and radians in, metres out."""
    return allowance_mm(name, thickness * 1000.0, radius * 1000.0, math.degrees(angle)) / 1000.0
