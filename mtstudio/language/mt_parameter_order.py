"""The order parameters are worked out in (audit DM-068, 2026-12-13). A parameter may read any other one, above or below it in the file: they are sorted by
what reads what, and the file keeps the order a person gave it. Parameters that read each other in a ring are refused with the ring named (DM-069)."""


def reads(node) -> list[str]:
    """The parameters an expression tree reads, in the order they are written."""
    found = []
    if isinstance(node, dict):
        path = node.get('path')
        if node.get('kind') == 'ref' and path and path[0] == 'configuration' and len(path) > 1:
            found.append(path[1])
        for value in node.values():
            found += reads(value)
    elif isinstance(node, (list, tuple)):
        for value in node:
            found += reads(value)
    return found


def ring_words(ring: list[str]) -> str:
    """w, h -> 'w reads h, and h reads w'."""
    steps = [f'{name} reads {ring[(at + 1) % len(ring)]}' for at, name in enumerate(ring)]
    if len(steps) == 1:
        return f'{ring[0]} reads itself'
    return ', '.join(steps[:-1]) + f', and {steps[-1]}'


def in_reading_order(rows, name='id', expression='default', strict=True):
    """`rows` so that each comes after the ones it reads; the written order is kept where nothing asks for another. With `strict` a ring raises
    ValueError naming it; without, the rows of a ring keep their place."""
    by_name, done, out, trail = {row[name]: row for row in rows}, set(), [], []

    def visit(row):
        own = row[name]
        if own in done:
            return
        if own in trail:
            if strict:
                raise ValueError(f'These parameters go round in a circle: {ring_words(trail[trail.index(own):])}. Give one of them a size of its own.')
            return
        trail.append(own)
        for other in reads(row.get(expression)):
            if other in by_name:
                visit(by_name[other])
        trail.pop()
        done.add(own)
        out.append(row)
    for row in rows:
        visit(row)
    return out
