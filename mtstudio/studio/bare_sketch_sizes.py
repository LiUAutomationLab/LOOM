"""A warning for a size in a sketch written without its unit (MT review Q8, 2026-12-13).

MT refuses a bare length, but inside a sketch's statements a bare number is metres: `circle h c 5` is a circle of 5 m, though 5 mm was
meant. Older sketches rely on the rule (`point a 0.0475 0.02`), so the build goes on and names the statement. Only numbers of 1 or more
are named (kernel/sketch_grammar.bare_lengths, which the agents' sketch tool refuses by): under 1 the writer meant metres. The check reads
the open file only, and only text written in the sketch: a size from a `#i` dimension has its unit in MT."""
from __future__ import annotations

from mtstudio.kernel.sketch import SketchError, _split
from mtstudio.kernel.sketch_grammar import bare_lengths
from mtstudio.language.mt_descriptor import parse_descriptor
from mtstudio.studio.forgotten_sizes import _modules


def _texts(node):
    if isinstance(node, dict):
        if node.get('kind') == 'string':
            yield node['value']
        else:
            for value in node.values():
                yield from _texts(value)
    elif isinstance(node, list):
        for value in node:
            yield from _texts(value)


def _bare(text) -> list[str]:
    try:
        words = _split(text)
        if words[:1] == ['block']:      # each statement of the block
            from mtstudio.kernel.sketch_blocks import inside
            return [word for row in inside(words) for word in bare_lengths(row)]
        return bare_lengths(words)
    except (SketchError, ValueError):      # the build says what is wrong with the statement
        return []


def bare_sketch_sizes(source: str) -> list[str]:
    """`s: "circle h c 5" has no unit, so 5 is 5 m. Write 5mm ...`, one row per sketch that has such a size."""
    if 'entities' not in source:
        return []
    try:
        rows = list(_modules(parse_descriptor(source).get('body')))
    except (ValueError, IndexError):
        return []
    found = []
    for row in rows:
        named = [(text, sizes) for text in _texts((row.get('bindings') or {}).get('entities')) for sizes in [_bare(text)] if sizes]
        if named:
            (text, sizes), more = named[0], len(named) - 1
            said = (f"{row['id']}: \"{text}\" has a size without a unit, and in a sketch {sizes[0]} is then {sizes[0]} m. "
                    f"Write {sizes[0]}mm, or {sizes[0]}m if metres are meant" + (f" ({more} more in this sketch)" if more else ''))
            if said not in found:
                found.append(said)
    return found
