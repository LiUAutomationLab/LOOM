"""Parts that run into each other: the one search behind `geometry.interference` and the build quality card.

`judged` is the search with what is meant taken out of it: pairs a person allowed (harness/allowances.json), a screw in its thread, a chain
on its teeth, a weld bead on the parts it joins. `of` is that search for the card: each pair by the names of the steps that place the two
parts, the bodies of one pair put together, with a time limit, and an answer that says when it did not get to the end.
"""
from __future__ import annotations

import re

SECONDS = 15.0      # the longest the card may search: 33 chessmen take about 11 s, a bicycle of 900 bodies several minutes
GROWN = 1.05        # an overlap that was there before and is no more than this much bigger is the same one


def judged(context, parts, *, clearance: float = 0.0, seconds: float = 30.0) -> dict:
    """{'found' (the kernel's answer), 'real', 'allowed' (each with its reason), 'damaged' (the allowances file could not be read), 'permitted'}."""
    from mtstudio.harness import allowances
    from mtstudio.harness.physics_evaluators import _project_of
    from mtstudio.kernel.geometry_analysis import interference
    from mtstudio.kernel.mesh_origin import mark_parts
    marked = mark_parts([mesh for mesh, _ in parts], context.root)      # the bodies of one part are not a clash; parts of one sub-assembly are (AS-124)
    found = interference([(mesh, shape) for mesh, (_, shape) in zip(marked, parts)], clearance=max(float(clearance), 0.0), time_budget=seconds)
    project, damaged = _project_of(context.source_path), ''
    try:
        permitted = allowances.read(context.root, project) if project else []
    except ValueError as error:   # a damaged allowances file must not hide clashes or invent them: say so and count nothing as allowed
        permitted, damaged = [], str(error)
    real, allowed = allowances.split(found['interferences'], permitted)
    allowed += [{**row, 'reason': row['meant']} for row in real if row.get('meant')]      # threads, a chain on its teeth, a weld bead
    return {'found': found, 'real': [row for row in real if not row.get('meant')], 'allowed': allowed, 'damaged': damaged, 'permitted': permitted}


def _step(mesh) -> str:
    """The step of the model that put this body there: what a person sees in the tree and an agent writes in a command."""
    from mtstudio.kernel.mesh_origin import ITEM, chain_of, last_name, top_link
    link = top_link(mesh) or next(iter(chain_of(mesh)[:-1][-1:]), None)      # a body made by a library step, a frame member, has no part of its own
    if link is not None:
        return last_name(link['instance_path'])
    path = str(mesh.get('instance_path') or '')
    return ITEM.sub('', path.split('.')[0]) if path else str(mesh.get('output_port') or mesh.get('label') or 'body').split('[')[0]


def _inner(mesh, root) -> str:
    """The part's own name inside the step that brought it in."""
    from mtstudio.kernel.mesh_origin import Roles, last_name, part_link
    link = part_link(mesh, Roles(root))
    return last_name(link['instance_path']) if link is not None else str(mesh.get('label') or '')


def _pair(a, b, root) -> tuple[list, tuple, str]:
    """(the steps, what tells the pair from another, how it is said)."""
    steps = [_step(a), _step(b)]
    if steps[0] != steps[1]:
        return steps, tuple(sorted(steps)), f'{steps[0]} and {steps[1]}'
    inner = sorted((_inner(a, root), _inner(b, root)))
    if inner[0] != inner[1]:
        return steps[:1], (steps[0], *inner), f'{inner[0]} and {inner[1]} in {steps[0]}'
    return steps[:1], (steps[0], *inner), f'two bodies of {steps[0]}'


def _size(mm: float) -> str:
    return f'{mm:.0f}' if mm >= 10 else f'{mm:.2g}'


def of(context, *, seconds: float = SECONDS, used_up=(), steps=None) -> dict | None:
    """{'state': 'checked' | 'partly' | 'unchecked', 'why', 'checked', 'of', 'allowed', 'thin', 'unmeasured', 'pairs': [{'steps', 'key', 'said',
    'size_mm', 'mm3'}], the largest first}, or None when there are no two parts near each other to compare. `used_up`: (step, the step that uses
    it) pairs, which are one body shown twice and not two parts. `steps`: only the parts these steps place.

    A thin overlap (a press fit, a rounding) is counted and not listed: the rule a Mate warns by (geometry_mate_check.OVERLAP_SHARE)."""
    from mtstudio.kernel.geometry_analysis import part_properties
    from mtstudio.kernel.geometry_mate_check import OVERLAP_SHARE
    nothing = {'why': '', 'checked': 0, 'of': 0, 'allowed': 0, 'thin': 0, 'unmeasured': 0, 'pairs': []}
    try:
        parts = [row for row in context.parts()[0] if not row[0].get('reference_only')]
        if steps is not None:
            parts = [row for row in parts if _step(row[0]) in steps]
        if len(parts) < 2:
            return None
        told = judged(context, parts, seconds=seconds)
        found, pairs, thin, unmeasured = told['found'], {}, 0, 0
        if not found['candidate_pairs']:
            return None
        one_body = {frozenset(pair) for pair in used_up}
        for row in told['real']:
            first, second = (parts[index] for index in row['index'])
            names, key, said = _pair(first[0], second[0], context.root)
            if frozenset(names) in one_body:
                continue
            if row.get('unmeasured'):      # the meshes cross and the exact cut gave nothing: often only a bent tube resting on another
                unmeasured += 1
                continue
            if row['overlap_m3'] <= OVERLAP_SHARE * min(part_properties(first[1])[0], part_properties(second[1])[0]):
                thin += 1
                continue
            size = [(row['box_m'][i + 3] - row['box_m'][i]) * 1000 for i in range(3)]
            kept = pairs.setdefault(key, {'steps': names, 'key': list(key), 'said': said, 'size_mm': size, 'mm3': 0.0})      # the largest comes first: its size is the one told
            kept['mm3'] += row['overlap_m3'] * 1e9
        state = 'checked' if not found['truncated'] else 'partly' if found['pairs_checked'] else 'unchecked'
        return {'state': state, 'why': 'it ran out of time' if found['truncated'] else '', 'checked': found['pairs_checked'], 'of': found['candidate_pairs'],
                'allowed': len(told['allowed']), 'thin': thin, 'unmeasured': unmeasured, 'pairs': sorted(pairs.values(), key=lambda row: -row['mm3'])}
    except Exception as error:   # noqa: BLE001  (a search that fails must not cost the card, and must not pass for a clean one)
        return {**nothing, 'state': 'unchecked', 'why': f'{type(error).__name__}: {error}'[:160]}


def told(pairs: list[dict], most: int = 4) -> str:
    """The pairs in words: which two, and how big the space they share is."""
    rows = [f'{row["said"]} share a space of {" x ".join(_size(side) for side in row["size_mm"])} mm ({float(f"{row["mm3"]:.3g}"):,.0f} mm3)' for row in pairs[:most]]
    return '; '.join(rows) + (f'; and {len(pairs) - most} more pairs' if len(pairs) > most + 1 else '; and 1 more pair' if len(pairs) > most else '')


def before(root, source_path: str, base: str, pairs: list[dict], *, seconds: float = SECONDS) -> tuple[list[dict], bool]:
    """(the pairs that ran into each other in the text `base` already, whether that could be seen). Only the parts in question are searched."""
    from mtstudio.harness.evaluators import Context
    there = [row for row in pairs if all(re.search(rf'\b{re.escape(step)}\b', base) for step in row['steps'])]
    if not there:
        return [], True
    was = of(Context(root, source_path, source=base), seconds=seconds, steps={step for row in there for step in row['steps']})
    if was is None:
        return [], True
    then = {tuple(row['key']): row['mm3'] for row in was['pairs']}
    old = [row for row in there if row['mm3'] <= then.get(tuple(row['key']), 0.0) * GROWN]
    return old, was['state'] == 'checked' or len(old) == len(there)
