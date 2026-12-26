"""Formula cells: a table over axes and continuous variables (docs/architecture/MT_DOCUMENT_GRAMMAR.md, Tables).

A table is a function. Its inputs are axes (a list of members) and, when a value depends on a measurement, variables with a unit:

    table T-2 "Tolerance" (Measure = Tol1, Tol2, Tol3; "Load [%]"; "dT [K]") -> "Tol [mm]" {
      Tol1 = 0.105 - 0.07 * Load;       a cell may be an MT expression over the variables
      Tol2 = 0.065 + 0.194 / dT;
      Tol3 = 0.5 * Tol2;                a member's name is that member's cell (Axis.Member when the name is in two axes)
    }

A formula cell is typed `{'kind': 'formula', ...}` with the variables it needs and the cells it is computed from. The expression is arithmetic (+ - * /, parentheses, unary minus) and the
functions min, max, abs and sqrt. A number in it is in the unit of the column; there is no dimensional analysis, and a number written with another unit is converted to the column's. A lookup
gives the variables (`Load: "50 %"`) and gets the number and its derivation back; a variable that is missing is asked for by name. Cells that refer to each other in a circle are refused when the document
is read.
"""
from __future__ import annotations

import math
import re

from mtstudio.harness import units

IDENT = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*$')
FUNCTIONS = {'min': min, 'max': max, 'abs': abs, 'sqrt': math.sqrt}
OPERATORS = {'+', '-', '*', '/'}


class FormulaError(ValueError):
    pass


def _walk(node: dict, variables: dict, members: dict, axes: dict, fail, found: dict):
    kind = node.get('kind')
    if kind == 'number':
        return
    if kind == 'ref':
        path = node['path']
        if len(path) == 1:
            name = path[0]
            if name in variables:
                found['variables'].add(name)
            elif name in members:
                if len(members[name]) > 1:
                    fail(f"{name!r} is a member of more than one axis ({', '.join(members[name])}): write Axis.Member")
                found['refs'].add((members[name][0], name))
            else:
                fail(f"{name!r} in a formula is neither an input variable nor a member of an axis; variables: {', '.join(variables) or 'none'}; members: {', '.join(sorted(members)) or 'none'}")
        elif len(path) == 2:
            axis, member = path
            if axis not in axes or member not in axes[axis]:
                fail(f"{axis}.{member} in a formula is not a member of an axis of the table")
            found['refs'].add((axis, member))
        else:
            fail(f"{'.'.join(path)} in a formula is not a variable or a member")
    elif kind == 'unary':
        if node.get('operator') != '-':
            fail(f"A formula has unary minus only, not {node.get('operator')!r}")
        _walk(node['operand'], variables, members, axes, fail, found)
    elif kind == 'binary':
        if node.get('operator') not in OPERATORS:
            fail(f"A formula has + - * / only, not {node.get('operator')!r}")
        _walk(node['left'], variables, members, axes, fail, found)
        _walk(node['right'], variables, members, axes, fail, found)
    elif kind == 'call':
        if node.get('name') not in FUNCTIONS:
            fail(f"A formula has the functions {', '.join(FUNCTIONS)}, not {node.get('name')!r}")
        for argument in node['arguments']:
            _walk(argument, variables, members, axes, fail, found)
    else:
        fail(f"A formula is arithmetic on numbers, variables and members of the table, not {kind or 'this'}")


def resolve(table: dict, fail) -> None:
    """Mark the value cells of a table with variables or member references as formulas, check them, and find the cells they are computed from. Done in place, after the cells are typed."""
    axes_list = table.get('axes') or []
    if not axes_list:
        return
    n = len(axes_list)
    variables = {v['name']: v for v in table.get('variables') or []}
    axes = {axis['name']: axis['members'] for axis in axes_list}
    members: dict = {}
    for axis in axes_list:
        for member in axis['members']:
            members.setdefault(member, []).append(axis['name'])
    rows = table['rows']
    labels = [tuple((cell.get('text') or '').strip() for cell in row['cells'][:n]) for row in rows]
    where: dict = {}
    for r, key in enumerate(labels):
        where.setdefault(key, []).append(r)
    column_units = (table.get('column_units') or [])[n:]
    formulas: dict = {}
    for r, row in enumerate(rows):
        for k, cell in enumerate(row['cells'][n:]):
            ast = cell.get('ast')
            text = (cell.get('text') or '').strip()
            if ast is None and not cell.get('quoted') and (text in variables or (variables and len(members.get(text, [])) == 1)):   # in a table with variables a bare word that is a variable or a member is that, not a label; a quoted one stays text
                ast = {'kind': 'ref', 'path': [text]}
            if ast is None:
                continue
            found = {'variables': set(), 'refs': set()}
            _walk(ast, variables, members, axes, fail, found)
            if not found['variables'] and not found['refs']:
                continue   # arithmetic on numbers only: the number rules read it
            refs = []
            for axis, member in sorted(found['refs']):
                target = tuple(member if axes_list[i]['name'] == axis else labels[r][i] for i in range(n))
                hits = where.get(target, [])
                if len(hits) != 1:
                    fail(f"{text!r} refers to {axis}.{member}, which the table {'states more than once (each holds in its own situation)' if hits else 'does not state'} for this position")
                refs.append({'axis': axis, 'member': member, 'row': hits[0], 'column': n + k})
            unit = column_units[k] if k < len(column_units) else None
            cell['ast'] = ast
            cell['typed'] = {'kind': 'formula', 'expression': text, 'unit': unit or '', 'variables': sorted(found['variables']), 'refs': refs, 'column': n + k}
            formulas[(r, n + k)] = [(ref['row'], ref['column']) for ref in refs]
    for start in formulas:   # a formula that depends on itself, however far round, cannot be evaluated
        stack, seen = [(start, [start])], set()
        while stack:
            node, path = stack.pop()
            for nxt in formulas.get(node, []):
                if nxt == start:
                    names = ' -> '.join('.'.join(labels[r]) + f' ({table["columns"][c]})' for r, c in path + [start])
                    fail(f'Formula cycle: {names}')
                if nxt not in seen and nxt in formulas:
                    seen.add(nxt)
                    stack.append((nxt, path + [nxt]))


def required(table: dict, r: int, column: int, _seen=None) -> list[str]:
    """The variables the value of one cell needs, through every cell it is computed from."""
    seen = _seen if _seen is not None else set()
    if (r, column) in seen:
        return []
    seen.add((r, column))
    typed = table['rows'][r]['cells'][column].get('typed') or {}
    if typed.get('kind') != 'formula':
        return []
    names = list(typed['variables'])
    for ref in typed['refs']:
        names += [name for name in required(table, ref['row'], ref['column'], seen) if name not in names]
    return list(dict.fromkeys(names))


def evaluate(table: dict, r: int, column: int, env: dict) -> tuple[float, list[dict]]:
    """The number a cell stands for, with the cells it was computed from. `env` maps a variable name to its value in the unit the table declares for it."""
    used: list[dict] = []
    value = _cell(table, r, column, env, used, ())
    return value, used


def _cell(table: dict, r: int, column: int, env: dict, used: list, stack: tuple) -> float:
    cell = table['rows'][r]['cells'][column]
    typed = cell.get('typed') or {}
    n = len(table.get('axes') or [])
    path = '.'.join((c.get('text') or '').strip() for c in table['rows'][r]['cells'][:n])
    if typed.get('kind') == 'formula':
        if (r, column) in stack:
            raise FormulaError(f'{path} depends on itself')
        used.append({'cell': path, 'column': table['columns'][column], 'expression': typed['expression']})
        return _eval(cell['ast'], table, r, column, env, used, stack + ((r, column),), typed.get('unit') or '')
    if typed.get('kind') == 'quantity':
        return typed['value']
    raise FormulaError(f"{path} ({table['columns'][column]}) is {(cell.get('text') or '').strip()!r}, not a single number, so a formula cannot use it")


def _eval(node: dict, table: dict, r: int, column: int, env: dict, used: list, stack: tuple, unit: str) -> float:
    kind = node['kind']
    if kind == 'number':
        if node.get('unit') and unit and units.known(node['unit']) and units.known(unit):
            return units.convert(node['value'], node['unit'], unit)
        if node.get('unit') and not (unit and units.known(node['unit']) and units.known(unit)):
            raise FormulaError(f"{node['value']:g} {node['unit']} cannot be put in the unit of the column ({unit or 'none'})")
        return float(node['value'])
    if kind == 'ref':
        path = node['path']
        if len(path) == 1 and path[0] in env:
            return float(env[path[0]])
        if len(path) == 1 and path[0] in {v['name'] for v in table.get('variables') or []}:
            raise FormulaError(f'The variable {path[0]} was not given')
        typed = table['rows'][r]['cells'][column]['typed']
        ref = next(item for item in typed['refs'] if item['member'] == path[-1] and (len(path) == 1 or item['axis'] == path[0]))
        return _cell(table, ref['row'], ref['column'], env, used, stack)
    if kind == 'unary':
        return -_eval(node['operand'], table, r, column, env, used, stack, unit)
    if kind == 'binary':
        left = _eval(node['left'], table, r, column, env, used, stack, unit)
        right = _eval(node['right'], table, r, column, env, used, stack, unit)
        if node['operator'] == '+':
            return left + right
        if node['operator'] == '-':
            return left - right
        if node['operator'] == '*':
            return left * right
        if right == 0:
            raise FormulaError('A formula divides by zero for these values')
        return left / right
    arguments = [_eval(argument, table, r, column, env, used, stack, unit) for argument in node['arguments']]
    try:
        return float(FUNCTIONS[node['name']](*arguments))
    except (ValueError, TypeError) as error:
        raise FormulaError(f"{node['name']} cannot take these values: {error}") from error
