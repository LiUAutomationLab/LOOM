"""The kinds of product knowledge, declared as data (docs/architecture/MT_KNOWLEDGE_OBJECTS.md section 4.2).

A kind says which typed fields an object of it has, where it may attach, what question categories it helps answer and whether an
instance may override it. The starter set is broad on purpose and is not tied to one case. A project or user library adds or replaces
kinds with `User Library/Specs/knowledge_kinds.json` (same pattern as the other Specs packs): an object keyed by kind name whose
value has the same keys as the entries below. A new kind needs no program change.
"""
from __future__ import annotations

import json
from pathlib import Path

SCOPES = ('model', 'element')   # a whole model or class, or something inside it named by `onto`
OVERRIDE = ('allowed', 'never')
FIELD_TYPES = ('text', 'number', 'length', 'enum')
REVIEW = ('extracted', 'reviewed', 'trusted', 'rejected')
STATUS = ('draft', 'active', 'superseded', 'withdrawn')
HOW = ('typed', 'spoken', 'proposed', 'imported')

# name -> declaration. `fields`: name -> {type, required, allowed}. `needs_onto`: an object of the kind must say what it is on.
STARTER = {
    'note': {'label': 'Note', 'about': 'Text that governs an element or a whole model: a standard note, a part note, a process note.',
             'fields': {'noteType': {'type': 'enum', 'allowed': ['standard', 'part', 'process', 'manufacturing']}},
             'scopes': ['model', 'element'], 'categories': [], 'override': 'allowed'},
    'flag': {'label': 'Flag', 'about': 'A note tied to a feature, face, edge or hole group.',
             'fields': {}, 'scopes': ['element'], 'needs_onto': True, 'categories': [], 'override': 'allowed'},
    'definition': {'label': 'Definition', 'about': 'A typed fact about a part: strength criticality, traceability, class. `= value` holds it; `allowed` lists the values it may take.',
                   'fields': {}, 'scopes': ['model', 'element'], 'needs_value': True, 'categories': [], 'override': 'allowed'},
    'rationale': {'label': 'Rationale', 'about': 'Why a choice was made; link it to the decision, assumption and requirement behind it with relatesTo.',
                  'fields': {}, 'scopes': ['model', 'element'], 'categories': ['why'], 'override': 'allowed'},
    'assumption': {'label': 'Assumption', 'about': 'What is taken as true.', 'fields': {}, 'scopes': ['model', 'element'], 'categories': ['why'], 'override': 'allowed'},
    'question': {'label': 'Open question', 'about': 'What is not yet known.', 'fields': {}, 'scopes': ['model', 'element'], 'categories': ['why'], 'override': 'allowed'},
    'warning': {'label': 'Warning', 'about': 'A hazard or caution that must reach the people who build, handle or use the part.',
                'fields': {'severity': {'type': 'enum', 'allowed': ['caution', 'warning', 'danger']}},
                'scopes': ['model', 'element'], 'categories': ['safety', 'assembly'], 'override': 'never'},
    'process': {'label': 'Process call-out', 'about': 'A process specification applied to a place: weld, sealant, coating, heat treatment, finish. The specification is the governedBy link.',
                'fields': {'process': {'type': 'text'}}, 'scopes': ['model', 'element'], 'categories': ['sealing', 'coating', 'welding', 'finish'], 'override': 'allowed'},
    'joint': {'label': 'Joint definition', 'about': 'A group of positions with a fastener designation, grip and joined materials.',
              'fields': {'standardPart': {'type': 'text', 'required': True}, 'thread': {'type': 'text'}, 'grip': {'type': 'number'}, 'thickness': {'type': 'length'}, 'materials': {'type': 'text'}},
              'scopes': ['model', 'element'], 'categories': ['installation', 'countersink'], 'override': 'allowed'},
    'characteristic': {'label': 'Characteristic', 'about': 'A measurable or inspected quantity with its tolerance and method.',
                       'fields': {'nominal': {'type': 'number'}, 'tolerance': {'type': 'text'}, 'method': {'type': 'text'}},
                       'scopes': ['model', 'element'], 'categories': ['inspection'], 'override': 'allowed'},
    'classification': {'label': 'Classification', 'about': 'Security, export control or regulatory class.',
                       'fields': {}, 'scopes': ['model'], 'needs_value': True, 'categories': [], 'override': 'never'},
    'variant': {'label': 'Variant note', 'about': 'A note that holds for some configurations only; the condition is its `applies when`.',
                'fields': {}, 'scopes': ['model', 'element'], 'categories': [], 'override': 'allowed'},
}

NOTESET = 'noteset'   # `notes "ID@rev";`: a reference to a shared note set that is a document; not a declared kind


def _clean(name: str, row: dict) -> dict:
    out = {'label': row.get('label') or name, 'about': row.get('about', ''), 'fields': {}, 'scopes': list(row.get('scopes') or SCOPES),
           'categories': [str(c) for c in row.get('categories') or []], 'override': row.get('override', 'allowed'),
           'needs_onto': bool(row.get('needs_onto')), 'needs_value': bool(row.get('needs_value'))}
    if out['override'] not in OVERRIDE:
        raise ValueError(f'Knowledge kind {name!r}: override is one of {", ".join(OVERRIDE)}.')
    bad = [scope for scope in out['scopes'] if scope not in SCOPES]
    if bad:
        raise ValueError(f'Knowledge kind {name!r}: a scope is one of {", ".join(SCOPES)}, not {bad[0]!r}.')
    for field, spec in (row.get('fields') or {}).items():
        kind = spec.get('type', 'text')
        if kind not in FIELD_TYPES:
            raise ValueError(f'Knowledge kind {name!r}, field {field!r}: type is one of {", ".join(FIELD_TYPES)}.')
        out['fields'][field] = {'type': kind, 'required': bool(spec.get('required')), 'allowed': list(spec.get('allowed') or [])}
    return out


def kinds(root: Path | str | None = None, project: str | None = None) -> dict:
    """Every declared kind: the starter set, then the Specs of the library and of the project (a later one replaces an earlier one)."""
    found = {name: _clean(name, row) for name, row in STARTER.items()}
    if root is not None:
        base = Path(root) / 'User Library'
        for path in [base / 'Specs' / 'knowledge_kinds.json', *([base / project / 'Specs' / 'knowledge_kinds.json'] if project else [])]:
            try:
                data = json.loads(path.read_text(encoding='utf-8'))
            except (OSError, ValueError):
                continue
            if isinstance(data, dict):
                for name, row in data.items():
                    if isinstance(row, dict) and name.isidentifier():
                        found[name] = _clean(name, row)
    return found
