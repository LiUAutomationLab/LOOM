"""The two eliminations of the sketch solver on full matrices (gap audit SK-132): the sparse ones in sketch.py cost about the entries that are there, which
is right for a chain of lines, but a sketch where many lines are related to one (equal to it, parallel to it) fills up as it is reduced: 400 such lines took
11 s for one step of a drag. The sparse ones stop after LIMIT steps and these take over, with the same rules for the pivots and the same answer."""
from __future__ import annotations

LIMIT = 300_000      # entries changed, about a tenth of a second


def solved(matrix, right) -> list[float]:
    """matrix . out = right, for rows of {column: value}. sketch._step keeps the matrix from being singular."""
    import numpy as np
    full = np.zeros((len(right), len(right)))
    for r, row in enumerate(matrix):
        full[r, list(row.keys())] = list(row.values())
    return np.linalg.solve(full, np.asarray(right, dtype=float)).tolist()


def step(rows, by_unknown, weights, size) -> list[float]:
    """sketch._step: the smallest weighted change of the unknowns that zeroes the linearised residuals."""
    import numpy as np
    columns = {unknown: i for i, unknown in enumerate(by_unknown)}
    jacobian = np.zeros((len(rows), len(columns)))
    for unknown, entries in by_unknown.items():
        for r, derivative in entries:
            jacobian[r, columns[unknown]] += derivative
    w = np.array([weights.get(unknown, 1.0) for unknown in columns])
    matrix = (jacobian * w) @ jacobian.T
    matrix[np.diag_indices_from(matrix)] += 1e-11 * (matrix.trace() / max(len(rows), 1) or 1.0)      # redundant constraints leave the matrix singular
    moved = -w * (jacobian.T @ np.linalg.solve(matrix, np.array([row[0] for row in rows], dtype=float)))
    out = [0.0] * size
    for unknown, i in columns.items():
        out[unknown] = float(moved[i])
    return out


def freedom(rows, size, moves=None) -> tuple[int, set[int]]:
    """sketch._freedom: how many unknowns the equations leave free, and the unknowns that can still change."""
    import numpy as np
    table = np.zeros((len(rows), size))
    for r, (_, terms, _) in enumerate(rows):
        for unknown, derivative in terms:
            table[r, unknown] += derivative
    unused, pivots = np.ones(len(rows), dtype=bool), {}
    for col in range(size):
        column = np.where(unused, np.abs(table[:, col]), -1.0)
        best = int(column.argmax()) if len(rows) else -1
        if best < 0 or column[best] < 1e-9:
            continue
        table[best] /= table[best, col]
        factors = table[:, col].copy()
        factors[best] = 0.0
        touched, across = np.nonzero(factors)[0], np.nonzero(table[best])[0]
        if len(touched):
            table[np.ix_(touched, across)] -= np.outer(factors[touched], table[best, across])
            table[touched, col] = 0.0
        pivots[col] = best
        unused[best] = False
    free = [col for col in range(size) if col not in pivots]
    loose = set(free)
    if free:
        loose.update(col for col, row in pivots.items() if np.abs(table[row, free]).max() > 1e-9)
    if moves is not None:
        moves.update({col: {col: 1.0} for col in free})
        moves.update({col: {c: -float(table[row, c]) for c in free if abs(table[row, c]) > 1e-9} for col, row in pivots.items() if col in loose})
    return len(free), loose
