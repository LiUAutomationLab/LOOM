"""The `parts` port an assembly class offers (Hands-on HA-07, option C, 2026-12-08).

An assembly file keeps one `output` line per part: inserting a part adds one, a mate takes it over, deleting the mate gives it back. That
works inside the file, but a class with many outputs could not be used as one thing: inserted into another assembly as a sub-assembly it
showed nothing, because insert exposes one output and gave up when there were several.

The rule, read wherever a class's interface is read: a class whose descriptor says `role Assembly` also offers a port `parts` of type
`List<Solid>`, which is every Solid and List<Solid> output of the class, in declaration order, flattened into one list. If the author
writes an `output ... parts` of their own, theirs wins and nothing is generated.

The port is offered to a class's users only (a module reading `sub.parts`, the studio's insert): the file's own build does not draw it,
so its parts are not shown twice. It lives in `method_signature['generated_outputs']`, apart from the authored `outputs`.
"""
from __future__ import annotations

import re

PARTS = 'parts'
MEMBER_TYPES = ('Solid', 'List<Solid>')
_ROLE = re.compile(r'\brole\s+Assembly\s*;')


def is_assembly(descriptor_block: str | None) -> bool:
    return bool(descriptor_block and _ROLE.search(descriptor_block))


def generated_outputs(descriptor_block: str | None, outputs: list[dict]) -> list[dict]:
    """The ports the rule adds to a class with these authored outputs: `[parts]` for an assembly without its own `parts`, else none."""
    if not is_assembly(descriptor_block) or any(port['name'] == PARTS for port in outputs):
        return []
    members = [port['name'] for port in outputs if port['type'] in MEMBER_TYPES]
    return [{'type': 'List<Solid>', 'name': PARTS, 'shape': 'list', 'element_type': 'Solid', 'ordered': True, 'matching': 'strict',
             'unit': None, 'generated': 'Assembly', 'members': members}]


def call_outputs(signature: dict) -> list[dict]:
    """The outputs a user of the class can read: the authored ones, then the generated ones."""
    return [*signature['outputs'], *signature.get('generated_outputs', ())]


def with_generated(signature: dict, results: dict) -> dict:
    """A called class's results (port name -> Datum) with its generated ports added. A new dict: the call's own (cached) results stay
    as they were. Each member is a solid or a list of them; the list is one level deep, in the order the outputs are declared."""
    generated = signature.get('generated_outputs')
    if not generated:
        return results
    from mtstudio.language.mt_compute import Datum
    results = dict(results)
    for port in generated:
        items = []
        for member in port['members']:
            value = results.get(member)
            if value is None:
                continue
            items.extend(value.value if isinstance(value.value, list) else [value])
        results[port['name']] = Datum(port['type'], items)
    return results
