"""The agent harness's run lifecycle as an explicit state machine, and Mermaid drawings of it and of a model.

A run is one piece of agent work: a chat request that grew, a mission from the Agentic workspace, or a sub-agent a lead agent
started. Its state only changes through the transitions below, so the workspace, the chat and the server always agree on
what a run may do next. The same table draws the state chart, so the picture can never drift from the code.

Runs are not executed yet (the Missions tab is marked Soon); this module fixes the contract they will follow.
"""
from __future__ import annotations

import re

STATES = {
    'queued': 'Waiting for a model or a free slot',
    'running': 'Reading the model and calling tools on its own branch',
    'waiting': 'Paused until a person answers a question',
    'planned': 'Plan first: the plan is ready and waits for a person to build it (perhaps edited) or discard it',
    'checking': 'Compiling and running the checks on the proposed change',
    'proposed': 'A diff with evidence and check results, ready for review',
    'merged': 'A person merged the proposal into their branch',
    'rejected': 'A person declined the proposal; the branch is kept for reference',
    'failed': 'Stopped by an error or a failed check it could not fix',
    'cancelled': 'Stopped by a person or by its budget',
    'answered': 'A helper answered the agent that asked it: there is nothing to apply',
}
FINAL = {'merged', 'rejected', 'failed', 'cancelled', 'answered'}

# (from, event) -> to. Who may send each event is noted for the permission ladder: merge is a person's alone.
TRANSITIONS = {
    ('queued', 'start'): 'running',
    ('queued', 'cancel'): 'cancelled',
    ('running', 'ask'): 'waiting',
    ('running', 'propose'): 'checking',
    ('running', 'error'): 'failed',
    ('running', 'cancel'): 'cancelled',
    ('running', 'budget'): 'cancelled',
    ('running', 'report'): 'answered',
    ('running', 'plan'): 'planned',   # a plan-first run stops after its plan, before any edit
    ('planned', 'build'): 'queued',   # a person approves the plan (perhaps edited): the same run is queued again and builds with it
    ('planned', 'discard'): 'cancelled',
    ('waiting', 'answer'): 'running',
    ('waiting', 'cancel'): 'cancelled',
    ('checking', 'pass'): 'proposed',
    ('checking', 'fail'): 'running',
    ('checking', 'give_up'): 'failed',
    ('checking', 'cancel'): 'cancelled',   # Stop while it checks its result is a cancel, not a failure (HB-016)
    ('proposed', 'merge'): 'merged',
    ('proposed', 'reject'): 'rejected',
    ('proposed', 'revise'): 'running',
}
PEOPLE_ONLY = {'merge', 'reject', 'answer', 'build', 'discard'}
EVENT_LABELS = {'start': 'start', 'cancel': 'cancel', 'ask': 'asks a question', 'propose': 'proposes a change', 'error': 'error',
                'budget': 'out of budget', 'report': 'a helper answers', 'answer': 'person answers', 'pass': 'checks pass', 'fail': 'checks fail, retry',
                'give_up': 'retries used up', 'merge': 'person merges', 'reject': 'person rejects', 'revise': 'person asks for changes',
                'plan': 'plan ready', 'build': 'person builds the plan', 'discard': 'person discards the plan'}


def transition(state: str, event: str, *, by_person: bool = False) -> str:
    """The state a run moves to, or an error naming what is allowed from here."""
    if state not in STATES:
        raise ValueError(f'Unknown run state {state!r}.')
    if event in PEOPLE_ONLY and not by_person:
        raise ValueError(f'Only a person can {EVENT_LABELS.get(event, event)}.')
    target = TRANSITIONS.get((state, event))
    if target is None:
        allowed = sorted(name for (source, name) in TRANSITIONS if source == state)
        raise ValueError(f'A {state} run cannot {event}. Allowed: {", ".join(allowed) or "nothing (it has finished)"}.')
    return target


def lifecycle_mermaid() -> str:
    lines = ['stateDiagram-v2', '  direction LR']
    for state, note in STATES.items():
        lines.append(f'  {state}: {state.capitalize()}')
    lines.append('  [*] --> queued')
    for (source, event), target in TRANSITIONS.items():
        mark = ' (person)' if event in PEOPLE_ONLY else ''
        lines.append(f'  {source} --> {target}: {EVENT_LABELS.get(event, event)}{mark}')
    for state in sorted(FINAL):
        lines.append(f'  {state} --> [*]')
    return '\n'.join(lines)


def _id(symbol: str) -> str:
    return 'n_' + re.sub(r'[^A-Za-z0-9_]', '_', symbol)


def _label(text: str) -> str:
    return re.sub(r'["\[\]{}()<>|#;`]', ' ', str(text))[:48].strip() or ' '


def model_mermaid(root, relative: str, source: str, limit: int = 60) -> dict:
    """A model as a Mermaid flowchart: parameters and top-level objects, with an arrow wherever one feeds another."""
    from mtstudio.language.kg2_methods import parse_mt
    from mtstudio.language.mt_index_extract import extract, reference_paths
    record = parse_mt(root.resolve() / relative, root.resolve(), source=source)
    elements, bindings, _ = extract(source, record)
    top = {}
    for row in elements:
        path = row['symbol_path']
        if row['kind'] == 'ClassRoot' or path.startswith('methodSignature') or path.startswith('@'):
            continue
        parts = path.split('.')
        if len(parts) == 2 and row['kind'] not in {'Computation', 'Field', 'Port'}:   # every section's top-level objects: configuration, geometry, algorithm, components…
            top[path] = row
    keep = dict(list(top.items())[:limit])

    # `inputs.x` in a body is the method input x, which outputs wires to a parameter
    input_source = {row['target_path'].split('.', 1)[1]: row['rhs'] for row in bindings
                    if row['target_path'].startswith('methodSignature.') and row['target_slot'] == 'source'}

    internal = {'parameters': 'configuration', 'steps': 'algorithm'}   # the words a file writes, and the section names the index keeps

    def owner(reference: str, section: str = ''):
        parts = reference.split('.')
        parts[0] = internal.get(parts[0], parts[0])   # `parameters.length` in a steps file is configuration.length (2026-12-22: steps models had no arrows)
        if parts[0] == 'inputs' and len(parts) > 1 and parts[1] in input_source:
            parts = input_source[parts[1]].split('.')
        key = '.'.join(parts[:2])
        if key in keep:
            return key
        bare = f'{section}.{parts[0]}'   # inside a section an object may be named without its section: front.plane
        return bare if section and bare in keep else None

    edges = set()
    for row in bindings:
        target = owner(row['target_path'])
        if not target:
            continue
        for reference in reference_paths(row['rhs']):
            source_symbol = owner(reference, target.split('.', 1)[0])
            if source_symbol and source_symbol != target:
                edges.add((source_symbol, target))
    lines = ['flowchart LR']
    sections = list(dict.fromkeys(['configuration', *(path.split('.', 1)[0] for path in keep)]))
    for section in sections:
        rows = [(path, row) for path, row in keep.items() if path.startswith(section + '.')]
        if not rows:
            continue
        lines.append(f'  subgraph {section}')
        for path, row in rows:
            kind = row.get('construction_name') or row.get('mt_type') or row['kind']
            name = _label(path.split('.', 1)[1])
            shape = f'(["{name}"])' if section == 'configuration' else f'["{name}<br/><small>{_label(str(kind).rsplit(".", 1)[-1])}</small>"]'
            lines.append(f'    {_id(path)}{shape}')
        lines.append('  end')
    for source_symbol, target in sorted(edges):
        lines.append(f'  {_id(source_symbol)} --> {_id(target)}')
    return {'mermaid': '\n'.join(lines), 'nodes': len(keep), 'edges': len(edges), 'truncated': len(top) > len(keep)}
