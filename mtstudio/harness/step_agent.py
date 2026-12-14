"""Build a part the way a coding agent writes code: a plan, then one class call per step, each built and checked at once
(docs/harness/17, phase 3: experiment A).

    plan  ── the model writes 2 to 12 steps in words, each with what the part must be after it (schema-forced JSON)
    step  ── fits(): the classes for the step's words (words, the library's usage and, when an embedding model answers, meaning)
          ── the model answers ONE call that must fit class_schema.choice_schema (references only to names that exist)
          ── the harness writes the MT, builds it, measures it and checks the class's effects and the plan's expectation
          ── a step that fails is tried again once with what was wrong; then the run stops and asks (it never loops)

The model never writes MT syntax: every module, binding, output and standard plane is written by the harness from the calls, so the
record is plain MT. Every model call has a timeout (the client's) and the run can be stopped between calls (`stop`, a threading.Event).
Every step is measured: model, tokens, seconds, tries, pass or fail and why.
"""
from __future__ import annotations

import copy
import json
import math
import re
import threading
import time
from pathlib import Path

from mtstudio.harness import class_schema as cs
from mtstudio.harness import placing, relations, vocabulary

MAX_STEPS = 30         # a complex part is long: the stringer and the ribbed bracket take 15 to 20
RETRIES = 1                # a failed step is tried again once, then the rest of the plan is written again
REPLANS = 2                # plans written again in one run after a step failed twice; then the person is asked
MAX_CHANGES = 2            # earlier steps one step may change before its own tries count again
REVIEWS = 1                # the finished part checked against the description: once
REVIEW_STEPS = 6           # steps one review may add
REVIEW_KEEP = 0.5          # the share of its volume the part must keep through the review's steps
MOVE_CLASS = 'Geometry.Operations.TranslateSolid'   # moved by nothing: a step that takes a solid as it is
CANDIDATES = 5             # classes offered for one step
SIZE_TOLERANCE = 1.0       # mm: the part's size against the plan's expectation
GAP_MM = 0.5               # a join's piece this close to its target (along one axis) is moved across by the harness (page 18, item 4)
GAP_OVERLAP_MM = 0.01      # ... to overlap it by this much
PLACE_MM = 5.0             # a join's piece up to this far from the others (closest points, any direction) is moved by the harness (page 21)
CUTS = re.compile(r'Difference|Subtract', re.I)   # the classes whose tool is a cutter (an earlier cut that took material, page 21)
PLACE_OVERLAP_MM = 0.2    # ... into them by this much (a real overlap: a near-tangent union of curved faces fails)
SYNONYMS = {   # words people use for an operation -> words the classes use; a small, fixed table, not a second language
    'drill': 'hole', 'bore': 'hole', 'join': 'union', 'merge': 'union', 'combine': 'union', 'weld': 'union', 'fuse': 'union',
    'subtract': 'difference', 'remove': 'difference', 'cut': 'difference', 'round': 'fillet', 'radius': 'fillet', 'bevel': 'chamfer',
    'bend': 'flange', 'fold': 'flange', 'sheet': 'sheetmetal', 'plate': 'box', 'block': 'box', 'cuboid': 'box', 'rod': 'cylinder',
    'tube': 'cylinder', 'shaft': 'cylinder', 'copy': 'pattern', 'repeat': 'pattern', 'array': 'pattern', 'move': 'translate',
    'step': 'jog', 'joggle': 'jog', 'lightening': 'hole', 'rib': 'rib', 'triangle': 'polygon', 'outline': 'profile',
}
FAMILIES = [   # a part of one kind starts from its family's first class; a solid block cannot be bent later (first runs: 2.2 began with a Box)
    {'words': ('sheet', 'sheetmetal', 'gauge', 'hem', 'joggle'),    # not flange or bend alone: a cast flange, a bent link (tasks 1.4, 1.17)
     'hint': 'This is a sheet-metal part: start from BaseFlange (a closed outline profile of the flat sheet, then BaseFlange with its '
             'thickness) and add EdgeFlange, Hem, Jog and the other sheet-metal classes to it; cut holes in the sheet afterwards. '
             'A Box cannot be bent into flanges.',
     # Second round: the hint was given on 2.2 and the model still began with a Box. So the plain solids are not offered at all (in the
     # catalogue, and for the steps) until the sheet exists.
     'hide': 'Geometry.Solids.', 'until': 'Geometry.SheetMetal.'},
]
# Page 22, phase 1: the part is implicit. Every step answer says its role, and the harness joins a piece into the part, or cuts it from
# the part, itself. The model no longer names "the part now": the Boolean steps were 835 of 3 606 answers and 310 of 932 refusals on the
# page-20 bench, and a piece built and never joined was in 46 of 93 precise misses (5 of 47 passes).
ROLES = vocabulary.words('role')            # the lists live in vocabulary.py: schemas, cards and checks come from there
ROLE_SCHEMA = vocabulary.enum_schema('role')
ROLE_WORDS = ('Each step has a role. ' + vocabulary.card('role') + ' Do not write join, union, subtract or glue steps: the harness '
              'makes them from the roles.')
BOOLEANS = ('Geometry.Boolean.BooleanUnion', 'Geometry.Boolean.BooleanDifference', 'Geometry.Operations.GlueSolids',
            'Geometry.Assembly.GlueParts')
JOIN_CLASS = {'add': 'Geometry.Boolean.BooleanUnion', 'cut': 'Geometry.Boolean.BooleanDifference'}
OPERATION_ROLE = {'join': 'add', 'cut': 'cut'}     # a solid maker's own operation input, said as a role
MIN_HOLE_DEPTH_MM = 0.5                            # a HoleAtPoints depth below this (but not 0, which drills through) is refused


def with_role(schema: dict) -> dict:
    """A call schema with the required role beside class, name and inputs (required: page 22's probes, an optional field is dropped)."""
    if 'anyOf' in schema:
        return {**schema, 'anyOf': [with_role(option) for option in schema['anyOf']]}
    return {**schema, 'required': [*schema['required'], 'role'], 'properties': {**schema['properties'], 'role': ROLE_SCHEMA}}


STOP_WORDS = set('a an the of to and or with in on at by for from into onto is are be it its this that as each one two three four mm deg x'.split())


class Stopped(Exception):
    pass


# ---- finding the classes for a step ------------------------------------------------------------------------------------------
def _words(text: str) -> list[str]:
    split = re.sub(r'([a-z])([A-Z])', r'\1 \2', text or '')
    out = []
    for word in re.findall(r'[a-z]+', split.lower()):
        if word in STOP_WORDS or len(word) < 2:
            continue
        out.append(word[:-1] if word.endswith('s') and len(word) > 3 and not word.endswith('ss') else word)
    return out


_POOL: dict = {}
SKIPPED: dict = {}   # classes left out of the pool because their file does not read: name -> why


def callable_classes(root) -> list[dict]:
    """Every class one call can use, with the words it is found by and how often the library uses it. Kept until a class file is added,
    removed or changed (the same key as class_schema's file index, which holds the newest file time)."""
    cs.class_files(root)
    key = cs._index.get('key')
    if _POOL.get('key') == key:
        return _POOL['rows']
    from mtstudio.studio import feature_registry
    uses = {row['name']: ((row.get('detail') or {}).get('uses') or 0) for row in feature_registry.load()['features'] if row['kind'] == 'class'}
    out = []
    for name in cs.class_files(root):
        try:
            contract = cs.contract(name, root)
        except Exception as error:   # noqa: BLE001  (one class that does not read must not stop a build: it is left out, with why)
            SKIPPED[name] = f'{type(error).__name__}: {error}'[:200]
            continue
        if not contract['expressible'] or not name.startswith('Geometry.'):
            continue
        if not _runs(cs.class_files(root)[name]):
            SKIPPED[name] = 'a primitive whose kernel operation does not exist'
            continue
        short = name.rsplit('.', 1)[-1]
        words = _words(short) * 3 + _words(name.split('.')[1]) + _words(contract['use_when']) + _words(contract['summary'][:400]) + _words(' '.join(contract.get('aliases') or [])) * 2
        out.append({'class': name, 'contract': contract, 'words': words, 'uses': uses.get(name, 0)})
    _POOL.update(key=key, rows=out)
    return out


def _runs(path) -> bool:
    """A primitive class runs only when the kernel has each operation it names (third 23-part runs: ExtrudedProfile, RectangleProfile and
    ClosedProfile were offered and every call to them failed "Unavailable typed MT callable"; 14 Standard Library primitives are such)."""
    from mtstudio.language.mt_collection_components import _executable_operations
    text = Path(path).read_text(encoding='utf-8-sig')
    if 'implementation Primitive' not in text:
        return True
    return all(operation in _executable_operations() for operation in re.findall(r'^\s*operation (\w+);', text, re.M))


def fits(text: str, root, names: dict | None = None, *, limit: int = CANDIDATES, embed=None, prefer: list | None = None,
         hide: tuple = (), core: bool = False) -> list[dict]:
    """The classes that fit a step's words, best first, that can be called now (every required reference has something to point at).
    `embed(texts) -> vectors` adds meaning when an embedding model answers; `prefer` puts named classes first (the plan's choice).
    `core` adds the core kit (class_finder.CORE_KIT) after the `limit` found by words, those that can be called now and are not hidden."""
    found = _fits(text, root, names, limit=limit, embed=embed, prefer=prefer, hide=hide)
    if not core:
        return found
    from mtstudio.harness.class_finder import CORE_KIT
    have = {contract['class'] for contract in found}
    pool = {row['class']: row for row in callable_classes(root)}
    for name in CORE_KIT:
        if name in have or name not in pool or (hide and name.startswith(hide)):
            continue
        try:
            cs.schema(pool[name]['contract'], names)
        except cs.SchemaError:
            continue
        found.append(pool[name]['contract'])
    return found


def _fits(text: str, root, names: dict | None = None, *, limit: int = CANDIDATES, embed=None, prefer: list | None = None,
          hide: tuple = ()) -> list[dict]:
    wanted = set()
    for word in _words(text):
        wanted.add(word)
        if word in SYNONYMS:
            wanted.update(_words(SYNONYMS[word]))
    pool = callable_classes(root)
    scores = []
    meaning = _meaning(text, pool, embed) if embed else {}
    for row in pool:
        if hide and row['class'].startswith(hide):
            continue
        have = set(row['words'])
        hits = len(wanted & have)
        title = len(wanted & set(_words(row['class'].rsplit('.', 1)[-1])))
        score = hits + 2.0 * title + 0.15 * math.log1p(row['uses']) + 3.0 * meaning.get(row['class'], 0.0)
        if prefer and row['class'] in prefer:
            score += 100.0
        if hits or title or row['class'] in (prefer or []) or meaning.get(row['class'], 0) > 0.6:
            scores.append((score, row))
    scores.sort(key=lambda item: -item[0])
    out = []
    for _, row in scores:
        try:
            cs.schema(row['contract'], names)
        except cs.SchemaError:
            continue          # it needs something that does not exist yet
        out.append(row['contract'])
        if len(out) >= limit:
            break
    return out


_VECTORS: dict = {}


def _meaning(text: str, pool: list, embed) -> dict:
    try:
        import numpy as np
        missing = [row for row in pool if (row['class'], row['contract']['hash']) not in _VECTORS]
        if missing:
            vectors = embed([f"search_document: {row['class'].rsplit('.', 1)[-1]}. {row['contract']['use_when']} {row['contract']['summary'][:300]}" for row in missing])
            for row, vector in zip(missing, vectors):
                _VECTORS[(row['class'], row['contract']['hash'])] = np.asarray(vector, dtype='float32') / (np.linalg.norm(vector) or 1.0)
        query = np.asarray(embed([f'search_query: {text}'])[0], dtype='float32')
        query /= np.linalg.norm(query) or 1.0
        return {row['class']: float(_VECTORS[(row['class'], row['contract']['hash'])] @ query) for row in pool}
    except Exception:   # no embedding model, or it failed: words alone
        return {}


def ollama_embedder(base_url: str = 'http://127.0.0.1:11434', model: str = 'nomic-embed-text', timeout: int = 30):
    import urllib.request

    def embed(texts):
        out = []
        for start in range(0, len(texts), 32):
            body = json.dumps({'model': model, 'input': texts[start:start + 32]}).encode('utf-8')
            request = urllib.request.Request(base_url.rstrip('/') + '/api/embed', data=body, headers={'Content-Type': 'application/json'})
            with urllib.request.urlopen(request, timeout=timeout) as response:   # this PC's Ollama
                out.extend(json.load(response)['embeddings'])
        return out
    return embed


def families(text: str) -> list[dict]:
    words = set(_words(text))
    return [family for family in FAMILIES if words & set(family['words'])]


def family_hints(text: str) -> list[str]:
    return [family['hint'] for family in families(text)]


def hidden(text: str, calls: list | None = None) -> tuple:
    """The class name starts a part of this family is not offered: the plain solids, until a call of the family's own classes exists."""
    return tuple(family['hide'] for family in families(text)
                 if not any(str(call.get('class', '')).startswith(family['until']) for call in calls or []))


def catalogue(root, count: int = 60, hide: tuple = ()) -> str:
    """The classes the library uses most, one line each: what a planner names a step's class from (the rest are found by search)."""
    rows = sorted((row for row in callable_classes(root) if not (hide and row['class'].startswith(hide))), key=lambda row: -row['uses'])[:count]
    return '\n'.join(f"- {row['class'].rsplit('.', 1)[-1]}: {(row['contract']['use_when'] or row['contract']['summary'])[:110]}" for row in rows)


def is_simple(contract: dict) -> bool:
    """A call a small model can be trusted with: a few required inputs, no sketch entities or lists of lists (page 17: the small model
    for simple calls under the schema, the big one for sketched profiles and patterns)."""
    required = [entry for entry in contract['inputs'] if entry['required']]
    hard = [entry for entry in contract['inputs'] if entry['type'] in ('List<String>',) or entry['type'].startswith('List<List')]
    return len(required) <= 4 and not hard


# Inputs that are an edge of the sheet given as a point on it. The kernel needs the point on one outer edge, on the face the flange bends
# toward; the third runs' 2.3 stopped on it in both wordings (the point was on the face, not the edge). A named edge always lands.
EDGE_INPUTS = {('Geometry.SheetMetal.EdgeFlange', 'at'), ('Geometry.SheetMetal.Hem', 'at'), ('Geometry.SheetMetal.MiterFlange', 'at')}
SNAP_MM = 3.0      # a point this near a named edge is taken as that edge


def card(contract: dict, hide: tuple = ()) -> str:
    """A class as the model reads it: what it is for and its inputs, in mm and degrees. `hide`: inputs the harness writes (page 22:
    a piece's point, a hole's points, a sketch's plane); they, and the rules and facts that name them, are left out, with one line that
    says what the answer gives instead."""
    # the summary as well as the use-when line (phase 1, page 18: HoleSolid's use-when said "at x, y, z" and its summary, never shown,
    # said "straight down (-Z) only"), then the class's facts: which way it works, what it returns, what it is not for
    said = ' '.join(dict.fromkeys(text for text in (contract['summary'][:320], contract['use_when'][:200]) if text))
    lines = [f"{contract['class']}: {said}"]
    for entry in contract['inputs'][:16]:
        if entry['name'] in hide:
            continue
        special = cs.STRUCTURED.get((contract['class'], entry['name']))
        if special:
            lines.append(f"  - {entry['name']}: {'required, ' if entry['required'] else ''}a list of {special['card']}")
            continue
        bits = [entry['type'] + (f" ({entry['unit']})" if entry.get('unit') else '')]
        if entry['required']:
            bits.append('required')
        elif 'default' in entry:
            bits.append(f"default {entry['default']}")
        if entry.get('range'):
            bits.append(f"{entry['range'][0]:g} to {entry['range'][1]:g}")
        if entry.get('choices'):
            bits.append('one of ' + ', '.join(entry['choices'][:6]))
        if entry.get('about'):
            bits.insert(0, entry['about'])
        if entry.get('words'):
            bits.append('one of ' + entry['words'][:300])
        if (contract['class'], entry['name']) in EDGE_INPUTS:
            bits.append('each an edge of the sheet BY NAME, e.g. base.edge(top, front): the flange goes up from the top face along the front '
                        'edge (a point must lie on the edge itself, so give the name)')
        lines.append(f"  - {entry['name']}: " + ', '.join(bits))
    for rule in contract.get('requires') or []:
        lines.append(f"  rule: {rule['why']}")
    from mtstudio.harness import class_facts
    lines += class_facts.card_lines(contract)
    if hide:
        named = re.compile(r'\b(' + '|'.join(map(re.escape, hide)) + r')\b')
        lines = [lines[0], *(line for line in lines[1:] if not (line.startswith(('  rule:', '  works:', '  not for:')) and named.search(line)))]
        instead = placing.instead_of(contract['class'], hide)
        if instead:
            lines.append('  - ' + instead)
    return '\n'.join(lines)


# ---- the part being built ----------------------------------------------------------------------------------------------------
class Part:
    """The calls so far, written as MT, and every name a later step may use. A complex part is made of sub-parts, like code of functions
    (docs/harness/17, section 6): `subs` holds the current solid of each sub-part, in the order they were started; a step that uses the
    solids of several sub-parts (a join) leaves one. The part is the first sub-part; the others are not joined to it yet."""

    def __init__(self, class_name: str = 'Part'):
        self.class_name, self.calls, self.lines, self.planes = class_name, [], [], {}
        self.names: dict = {}        # MT type -> [names]
        self.refs: dict = {}         # name -> 'module.port'
        self.kinds: dict = {}        # name -> MT type
        self.subs: dict = {}         # sub-part -> the name of its current solid

    @property
    def part(self):
        """The sub-part with the most steps behind it; the first started on a tie. Not simply the first started (third 23-part runs:
        a cutter made before the block was the part on 6 of them, and the finished part was graded as the cutter)."""
        if len(self.subs) < 2:
            return next(iter(self.subs.values()), None)
        return max(self.subs.values(), key=lambda name: (self.behind(name), -list(self.subs.values()).index(name)))

    @property
    def pieces(self):
        part = self.part
        return [name for name in self.subs.values() if name != part]

    def behind(self, name: str) -> int:
        """How many steps a solid is made from: it and every step whose output it uses, through and through."""
        return len(self.history(name))

    def history(self, name: str, through_planes: bool = True) -> set:
        """The steps a solid is made from: it and every step whose output it uses, through and through. through_planes=False stops at a
        plane taken from a face: a sketch on a face of the block is not made from the block's material (page 22, phase 4)."""
        made = {call['name']: call for call in self.calls}
        seen, todo = set(), [name.split('.')[0]]
        while todo:
            step = todo.pop()
            if step in seen or step not in made:
                continue
            seen.add(step)
            if not through_planes and made[step]['class'] == placing.FACE_PLANE:
                continue
            todo += [value.split('.')[0] for value in _flat(made[step]['inputs']) if isinstance(value, str)]
        return seen

    def sub_of(self, solid: str) -> str | None:
        return next((sub for sub, current in self.subs.items() if current == solid), None)

    def add(self, call: dict, contract: dict, extra_refs: dict | None = None, sub: str = 'main') -> list[str]:
        """`extra_refs`: names that are not outputs (a named face or edge) and the MT each stands for (a Pick). `sub`: the sub-part the
        plan says this step builds."""
        refs = {**(extra_refs or {}), **self.refs}
        for value in _flat(call['inputs']):
            if isinstance(value, str) and value in cs.STANDARD_PLANES and value not in refs:
                refs[value] = self._plane(value)
        lines = cs.to_mt(call, contract, refs)
        self.lines.extend(lines)
        self.calls.append({**call, 'part': sub})
        used = {value for value in _flat(call['inputs']) if isinstance(value, str)}
        for output in contract['outputs']:   # one output: the step's name; several (a sketch's profile, plane, path...): name.port
            name = call['name'] if len(contract['outputs']) == 1 else f"{call['name']}.{output['name']}"
            self.refs[name], self.kinds[name] = f"{call['name']}.{output['name']}", output['type']
            self.names.setdefault(output['type'], []).append(name)
        solids = [row for row in contract['outputs'] if row['type'] == 'Solid']
        if solids:
            made = call['name'] if len(contract['outputs']) == 1 else f"{call['name']}.{solids[0]['name']}"
            joined = [owner for owner, current in self.subs.items() if current in used]   # the sub-parts whose solids this step uses
            keep = sub if sub in joined else (joined[0] if joined else sub)
            if not joined and keep in self.subs:     # a second solid started inside one sub-part: a sub-part of its own until joined
                keep = next(f'{sub}{number}' for number in range(2, 999) if f'{sub}{number}' not in self.subs)
            for owner in joined:
                if owner != keep:
                    del self.subs[owner]
            self.subs[keep] = made
        return lines

    def taken(self) -> set:
        """Every name in use: the outputs' names and every module's own name (a sketch's module is `sk`, its outputs `sk.profile`...;
        the planes and axis lines the harness wrote). A new step's name must be none of them (second-round smoke run: a re-planned
        sketch reused its old module name and the file did not build)."""
        modules = re.findall(r'^module \S+ (\w+);', '\n'.join(self.lines), re.M)
        return {*self.refs, *modules, *(call['name'] for call in self.calls)}

    def outline(self) -> list[dict]:
        """The part as sub-parts and their steps in building order: each step's name, class and the sub-part it ended in (page 17's
        outline query, for the report and the chat's plan card)."""
        owners: dict = {}
        for call in self.calls:
            used = [value for value in _flat(call['inputs']) if isinstance(value, str)]   # in the call's order: a join's target first
            label = call.get('part')
            owner = label if label and label != 'main' else (next((owners[name] for name in used if name in owners), None) or 'main')
            owners[call['name']] = owner
        return [{'step': call['name'], 'class': call['class'], 'sub': owners[call['name']]} for call in self.calls]

    def snapshot(self):
        import copy
        return copy.deepcopy({key: getattr(self, key) for key in ('calls', 'lines', 'planes', 'names', 'refs', 'kinds', 'subs')})

    def restore(self, saved):
        for key, value in saved.items():
            setattr(self, key, value)

    def _plane(self, which: str) -> str:
        if which not in self.planes:
            module = f'plane{which}'
            self.planes[which] = module
            self.lines[:0] = [f'module Geometry.Planes.StandardPlane {module};', f'{module}.orientation = "{which}";']
        return f'{self.planes[which]}.plane'

    def source(self, outputs: list | None = None) -> str:
        outputs = outputs if outputs is not None else [name for name in [self.part, *self.pieces] if name]
        ports = ''.join(f'    output {self.kinds.get(name, "Solid")} {("part" if index == 0 else f"piece{index}")} source algorithm.{self.refs[name]};\n'
                        for index, name in enumerate(outputs))
        body = ''.join(f'    {line}\n' for line in self.lines)
        return (f'MT {self.class_name} {{\n  descriptor {{ usage Template; }}\n  methodSignature {{\n{ports}  }}\n  configuration {{ }}\n'
                f'  algorithm {{\n{body}  }}\n}}\n')

    def report(self, measured: dict | None) -> str:
        if not self.calls:
            return 'Nothing is built yet.'
        lines = ['What exists (names a step may use):']
        for name, kind in self.kinds.items():
            lines.append(f'- {name}: {kind}')
        if len(self.subs) > 1:
            lines.append('Sub-parts so far (each one solid; join them into the part in a later step): ' + ', '.join(f'{sub} = {name}' for sub, name in self.subs.items()) + '.')
        lines.append(f'The part so far is {self.part}.')
        if measured and measured.get('builds'):
            box = measured['box_mm']
            lines.append(f"It is {box[3] - box[0]:g} x {box[4] - box[1]:g} x {box[5] - box[2]:g} mm (x {box[0]:g} to {box[3]:g}, y {box[1]:g} to {box[4]:g}, "
                         f"z {box[2]:g} to {box[5]:g}), {measured['volume_mm3']:g} mm3, {measured['bodies']} solid, {len(measured['holes'])} round holes.")
        return '\n'.join(lines)


def _view_direction(azimuth: float, elevation: float) -> tuple:
    """From the target towards the eye: azimuth in degrees from the front (-Y) towards the right (+X), elevation above the XY plane."""
    a, e = math.radians(azimuth), math.radians(elevation)
    return (math.cos(e) * math.sin(a), -math.cos(e) * math.cos(a), math.sin(e))


def _newest_picture_only(messages: list) -> None:
    """Only the newest picture is sent again: older ones would fill the model's context with views of parts that are gone."""
    seen = False
    for index in range(len(messages) - 1, -1, -1):
        if messages[index].get('images'):
            if seen:
                messages[index] = {key: value for key, value in messages[index].items() if key != 'images'}
            seen = True


def _flat(value):
    if isinstance(value, dict):
        for item in value.values():
            yield from _flat(item)
    elif isinstance(value, list):
        for item in value:
            yield from _flat(item)
    else:
        yield value


# ---- the loop ----------------------------------------------------------------------------------------------------------------
PLAN_SCHEMA = {'type': 'object', 'additionalProperties': False, 'required': ['steps'], 'properties': {
    'steps': {'type': 'array', 'minItems': 1, 'maxItems': MAX_STEPS, 'items': {'type': 'object', 'additionalProperties': False, 'required': ['do'], 'properties': {
        'do': {'type': 'string', 'description': 'one operation in words, with its sizes and where it goes'},
        'use': {'type': 'string', 'description': 'the class this step calls, from the catalogue, when you know it'},
        'part': {'type': 'string', 'pattern': '^[a-z][A-Za-z0-9]{0,30}$', 'description': 'the sub-part this step builds (main when the part is one piece)'},
        'role': ROLE_SCHEMA,
        'size_mm': {'type': 'array', 'items': {'type': 'number'}, 'minItems': 3, 'maxItems': 3, 'description': 'the whole part along x, y, z after this step'},
        'holes': {'type': 'integer', 'description': 'round holes in the part after this step'}}}},
    'questions': {'type': 'array', 'items': {'type': 'string'}}}}

REVIEW_SCHEMA = {'type': 'object', 'additionalProperties': False, 'required': ['steps'], 'properties': {
    'steps': {'type': 'array', 'maxItems': REVIEW_STEPS, 'items': PLAN_SCHEMA['properties']['steps']['items']}}}


def plan_with_role(schema: dict) -> dict:
    """The plan (or review) schema sent to the model when the part is implicit: each step's role required. Answers are checked against
    the plain schema, so a plan written without roles (a script, an older log) still reads."""
    steps = schema['properties']['steps']
    items = {**steps['items'], 'required': [*steps['items']['required'], 'role']}
    return {**schema, 'properties': {**schema['properties'], 'steps': {**steps, 'items': items}}}

# The description as a list of features, read once before the plan (docs/harness/18, phase 3): reading, which the model does well. The
# harness then checks the built part against it, feature by feature, and the review is told only what differs.
FEATURE_KINDS = ['hole', 'slot', 'pocket', 'boss', 'rib', 'lug', 'flange', 'cut', 'fillet', 'chamfer', 'other']
FEATURES_SCHEMA = {'type': 'object', 'additionalProperties': False, 'required': ['features'], 'properties': {
    'size_mm': {'type': 'array', 'items': {'type': 'number'}, 'minItems': 3, 'maxItems': 3, 'description': 'the whole part along x, y, z, when the description gives it'},
    'features': {'type': 'array', 'maxItems': 16, 'items': {'type': 'object', 'additionalProperties': False, 'required': ['kind', 'count'], 'properties': {
        'kind': {'type': 'string', 'enum': FEATURE_KINDS},
        'count': {'type': 'integer', 'minimum': 1, 'maximum': 64},
        'diameter_mm': {'type': 'number', 'description': 'a round hole or boss: its diameter'},
        'axis': {'type': 'string', 'enum': ['x', 'y', 'z', 'unknown'], 'description': 'the direction a hole goes in (z: down from the top)'},
        'what': {'type': 'string', 'description': 'the feature in a few words, with where it is'}}}}}}
HOLE_MM = 0.3          # a measured hole matches a described one within this much diameter
SIZE_MM = 1.0          # the part's size matches the description's within this much
PLAN_CHECKS = 1        # times the plan is written again because it differs from the description's stated size or hole count (page 20)


def stated_size(features: dict | None, description: str) -> list | None:
    """The feature list's whole size when the description states it: each of its three numbers is written in the description (page 20,
    step 2.4). A size the model worked out or guessed is not compared: in the loose form a guessed size sent the review the wrong way."""
    size = (features or {}).get('size_mm')
    if not size or len(size) != 3 or any(not isinstance(value, (int, float)) or value <= 0 for value in size):
        return None
    written = {float(number) for number in re.findall(r'(?<![\w.])\d+(?:\.\d+)?', description or '')}
    return list(size) if all(any(abs(value - number) < 1e-6 for number in written) for value in size) else None


def larger_than(got: list, size: list) -> list[str]:
    """How a box is larger than the stated finished size, its sides compared smallest to smallest (a part may lie along any axis); empty
    when it is not. The part is never larger than the finished part."""
    return [f'{a:g} mm where the finished part is at most {b:g} mm' for a, b in zip(sorted(got), sorted(size)) if a > b + SIZE_MM]


def _apart(name: str, box, target: str, other) -> str:
    """How far body `name` is from body `target`, along each axis where their boxes do not overlap; '' when they overlap."""
    gaps = []
    for number, axis in enumerate('xyz'):
        low, high = box[number], box[number + 3]
        low2, high2 = other[number], other[number + 3]
        if high <= low2 + 1e-6:
            gaps.append(f'{low2 - high:g} mm short of it in {axis} (it ends at {axis} {high:g}, {target} starts at {low2:g})')
        elif low >= high2 - 1e-6:
            gaps.append(f'{low - high2:g} mm past it in {axis} (it starts at {axis} {low:g}, {target} ends at {high2:g})')
    if not gaps:
        return ''
    return (f'{name} does not reach {target}: ' + '; '.join(gaps) + f'. Move {name} into {target} (change the step that made it, '
            f'or place it from a face of {target}).')


ROUND_END_HINT = ('An outline with round ends drawn as lines and arcs: if it is a slot (two round ends), use ONE slot item; if it is a lug '
                  'or tab with one round end, use ONE lug item. The harness works out the tangents.')


def _round_end_hint(call) -> str:
    """The hint for a hand-drawn arc outline that did not build, when it has no slot or lug item (fourth round: 1.13 and 1.15 drew
    their lug ends by hand and stopped on them, with the lug item offered)."""
    kinds = [item.get('kind') for item in _items(call)]
    return ROUND_END_HINT if 'arc' in kinds and not {'slot', 'lug'} & set(kinds) else ''


def _items(value):
    if isinstance(value, dict):
        if 'kind' in value:
            yield value
        for item in value.values():
            yield from _items(item)
    elif isinstance(value, list):
        for item in value:
            yield from _items(item)


def _axis_letter(direction) -> str:
    """x, y or z: the axis a direction is nearest."""
    return 'xyz'[max(range(3), key=lambda number: abs(float(direction[number])))]


def _axis_word(direction) -> str:
    return next((axis for axis, way in zip('xyz', direction) if abs(way) > 0.99), 'slanted')


RULES = ('You build a 3D part in MT Studio one step at a time, like writing code one function call at a time. '
         'World axes: x to the right, y to the back, z up; so front is -y, back +y, left -x, right +x, top +z. Lengths are millimetres, angles degrees. '
         'Once the part exists its faces and edges have names (base.top, base.edge(top, front)): point at them by name, or place a point on a face in words. '
         'A point is {"x": .., "y": .., "z": ..} in mm. A reference (a solid, a plane, a profile) is the name of something that exists; '
         'a plane may also be XY, XZ or YZ. Split a complex part into sub-parts, like code into functions: each step says which sub-part '
         'it builds, each sub-part is built and checked alone, and later steps join them into one solid. Answer with JSON only.')


class StepAgent:
    def __init__(self, root, client, *, class_name: str = 'Part', source_path: str = '', embed=None, stop: threading.Event | None = None, on_event=None,
                 small_client=None, best_of: int = 1, log_path=None, features: bool = False, pictures: bool = False):
        """`client` is the big model: the plan and the hard steps. `small_client` (optional) answers the simple steps; its failed step is
        tried again by the big model. `best_of`: answers asked for each try, the first that passes its tests is kept. `log_path`: a JSON
        lines file every passing step is added to (the verified examples of page 17's "Learning from what works")."""
        self.root, self.client, self.embed, self.stop = Path(root), client, embed, stop or threading.Event()
        self.small_client, self.best_of, self.log_path = small_client, max(1, int(best_of)), Path(log_path) if log_path else None
        self.use_features = features                    # read the description as a feature list first and check the part against it
        self.features: dict | None = None
        self.source_path = source_path or f'User Library/_StepBuild/{class_name}.mt'
        self.part = Part(class_name)
        self.telemetry: list[dict] = []
        self.on_event = on_event or (lambda event: None)
        self.named: dict = {'faces': [], 'edges': []}   # the part's faces and edges by name (part_names), after the last step that passed
        self.written: list[dict] = []                   # the calls as the model wrote them (names and placements): what replay uses
        self.use_names = True                           # False: experiment A (coordinates only)
        self.core = True                                # offer the core kit with every step (class_finder.CORE_KIT; docs/harness/21); False: words alone
        self.notes: list[str] = []                      # warnings from steps that passed (the plan's numbers not met): shown to the next steps
        self._pending: list[str] = []                   # the warnings of the answer being tested
        self.dropped: list[str] = []                    # pieces nothing used, left out of the finished part
        self._changed: str | None = None                # the earlier step the answer being tested changed
        self.implicit = True                            # page 22 phase 1: roles, and the harness joins and cuts; False: the model does
        self.pictures = pictures                        # docs/harness/24: the part drawn for the model (a model that reads images)
        self.relations = False                          # page 22 phases 2-4: pieces, holes and sketches placed by relation (placing.py)
        self.placements: list[dict] = []               # the relation record of each step placed by relation (kept beside the MT)
        self._place_refs: dict = {'refs': {}, 'bodies': [], 'real': [], 'part_box': None}   # the references of the step being asked
        self._plane_facts: dict = {}                   # a sketch or profile placed `on` a face -> {axis, way, at} of its plane
        self._extra_calls: list[dict] = []             # calls the harness writes before the answer's own (a sketch's plane)
        self._placing: dict | None = None              # the relation record and comment of the answer being tried
        self._options: dict = {}                       # the placement sentences offered for this step -> their place
        self._retry_words = ''
        self._try_picture: str | None = None            # the failed try drawn, its piece in orange: sent with the retry

    # names a step may use: the outputs so far, and the part's named faces and edges
    def _names(self) -> dict | None:
        names = {key: list(value) for key, value in self.part.names.items()}
        if self.use_names and self.named['faces']:
            faces = [row['name'] for row in self.named['faces']]
            names['Point'] = [*names.get('Point', []), *faces, *[row['name'] for row in self.named['edges']]]
            names['Placement'] = faces
        return names               # an empty dict, not None: at the first step no reference may name anything

    def _resolve(self, call: dict) -> tuple[dict, dict]:
        """A call with its placements turned into points and its face and edge names into the Picks they stand for."""
        from mtstudio.harness import part_names
        extra = {}
        edges = [key for owner, key in EDGE_INPUTS if owner == call['class'] and key in call['inputs']]
        if edges and self.named['edges']:
            call = {**call, 'inputs': {**call['inputs'], **{key: self._snap(call['inputs'][key]) for key in edges}}}

        def walk(value):
            if isinstance(value, dict) and set(value) == {'from', 'to'}:   # a line given as two points: the harness writes the line
                helper = next(f'{call["name"]}Line{number}' for number in range(1, 99) if f'{call["name"]}Line{number}' not in self.part.refs and f'{call["name"]}Line{number}' not in extra)
                ends = [walk(value['from']), walk(value['to'])]
                self.part.lines += [f'module Geometry.Curves.TwoPointLine {helper};',
                                    *[f'{helper}.{port} = Pick({end["x"]:g} mm, {end["y"]:g} mm, {end["z"]:g} mm);' for port, end in zip(('startPoint', 'endPoint'), ends)]]
                extra[helper] = f'{helper}.line'
                return helper
            if isinstance(value, dict) and 'on' in value:
                return part_names.place(value, self.named)
            if isinstance(value, dict):
                return {key: walk(item) for key, item in value.items()}
            if isinstance(value, list):
                return [walk(item) for item in value]
            if isinstance(value, str) and value not in self.part.refs:
                pick = part_names.pick_of(value, self.named)
                if pick:
                    extra[value] = pick
            return value
        return {**call, 'inputs': walk(call['inputs'])}, extra

    def _snap(self, value):
        """A point given for an edge, taken as the named edge it lies on (within SNAP_MM): its Pick is on the edge, away from its ends."""
        if isinstance(value, list):
            return [self._snap(item) for item in value]
        if not (isinstance(value, dict) and set(value) == {'x', 'y', 'z'}):
            return value
        point = [float(value[axis]) for axis in 'xyz']

        def distance(edge):
            half = edge['length_mm'] / 2
            offset = [p - m for p, m in zip(point, edge['point'])]
            along = max(-half, min(half, sum(o * d for o, d in zip(offset, edge['direction']))))
            return math.dist(point, [m + along * d for m, d in zip(edge['point'], edge['direction'])])
        near = min(self.named['edges'], key=distance, default=None)
        return near['name'] if near is not None and distance(near) <= SNAP_MM else value

    def _rename(self):
        from mtstudio.harness import part_names
        if not self.use_names or not self.part.part:
            return
        source = self.part.source([self.part.part])
        target = self.root / self.source_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(source, encoding='utf-8', newline='\n')   # the library builds only files that are there
        self.named = part_names.describe(self.root, self.source_path, source)

    # one model answer that must fit a schema
    def _ask(self, messages: list, schema: dict, what: str, client=None, variant: int = 0) -> tuple[dict | None, dict]:
        if self.stop.is_set():
            raise Stopped()
        client = client or self.client
        started = time.monotonic()
        reply = client.answer(messages, schema, variant=variant) if variant else client.answer(messages, schema)
        seconds = round(time.monotonic() - started, 2)
        usage = {'model': getattr(client, 'model', 'model'), 'what': what, 'seconds': seconds,
                 'tokens_in': reply.get('tokens_in'), 'tokens_out': reply.get('tokens_out')}
        text = (reply.get('content') or '').strip()
        try:
            value = json.loads(text[text.index('{'):text.rindex('}') + 1])
        except ValueError:
            return None, {**usage, 'error': 'The answer holds no JSON object.'}
        return value, usage

    PICTURE_NOTE = ('The picture shows the part from the front-right, above (left half) and from straight above (right half: X to the right, '
                    'Y up the picture); the X, Y, Z arrows in each corner say which way is which (X red, Y green, Z blue).')

    def _picture(self, outputs: list | None = None, highlight: tuple = ()) -> str | None:
        """A PNG (base64) of the part, or of these outputs, from two sides side by side; None when it does not build or cannot be drawn.
        Outputs are bodies named part, piece1, piece2 ... in the order given; `highlight` names those drawn in orange."""
        if not self.pictures:
            return None
        try:
            import base64
            import io
            from PIL import Image
            from mtstudio.harness import view_render
            from mtstudio.studio.studio_library_workspace import evaluate_library_workspace
            source = self.part.source(outputs)
            built = evaluate_library_workspace(self.root, {'source_path': self.source_path, 'source': source})
            scene = view_render.scene_of(built.get('wireframe') or {})
            scene['paths'] = []
            box = view_render.box_of(scene)
            if not scene['bodies'] or not box:
                return None
            halves = []
            for camera in (view_render.Camera(direction=_view_direction(35, 28), up=(0.0, 0.0, 1.0)).fit_box(box),   # a view in depth
                           view_render.Camera.from_view('top', box)):                                                    # the layout
                png, _, _ = view_render.render(scene, camera, width=448, height=336, highlight=highlight, paths=False)
                halves.append(Image.open(io.BytesIO(png)))
            both = Image.new('RGB', (sum(half.width for half in halves) + 8, halves[0].height), (200, 204, 210))
            both.paste(halves[0], (0, 0))
            both.paste(halves[1], (halves[0].width + 8, 0))
            buffer = io.BytesIO()
            both.save(buffer, format='PNG', optimize=True)
            return base64.b64encode(buffer.getvalue()).decode('ascii')
        except Exception:      # noqa: BLE001  (no picture is no reason to stop a step)
            return None

    def _measure(self, outputs: list | None = None) -> dict:
        from mtstudio.harness import part_grade
        target = self.root / self.source_path
        target.parent.mkdir(parents=True, exist_ok=True)
        source = self.part.source(outputs)
        known = self.__dict__.setdefault('_measured', {})     # the same source measures the same: built once (page 19's checks ask often)
        target.write_text(source, encoding='utf-8', newline='\n')        # the file always holds the source last asked about
        if source not in known:
            known[source] = part_grade.measure(self.root, self.source_path, source)
            if len(known) > 200:
                known.pop(next(iter(known)))
        return dict(known[source])

    def plan(self, description: str) -> dict:
        messages = self._plan_messages(description)
        plan = self._plan(messages, 'plan')
        for _ in range(PLAN_CHECKS):
            differs = self.plan_differences(plan, description)
            if not differs:
                break
            # the plan is checked before any step runs (page 20, step 2.1): a plan whose finished size or hole count is not the
            # description's goes back once, with the reason. A plan that still differs after that is kept: the steps' own checks follow.
            again = messages + [{'role': 'assistant', 'content': json.dumps(plan)},
                                {'role': 'user', 'content': 'That plan differs from the description (facts from its numbers):\n- ' + '\n- '.join(differs)
                                 + '\nWrite the whole plan again with this put right. Answer {"steps": [...]} as before.'}]
            try:
                plan = self._plan(again, 'plan checked')
            except ValueError:
                break
        return plan

    def plan_differences(self, plan: dict, description: str) -> list[str]:
        """Where the plan differs from what the description states: the part's size at the plan's end (the last step that gives one), and
        the round holes it means to make against the feature list's. Only what the description states is compared."""
        out = []
        size = stated_size(self.features, description)
        last = next((step['size_mm'] for step in reversed(plan['steps']) if step.get('size_mm')), None)
        if size and last and any(abs(a - b) > SIZE_MM for a, b in zip(sorted(last), sorted(size))):
            out.append(f'the plan ends with the part {" x ".join(f"{v:g}" for v in last)} mm; the description says '
                       f'{" x ".join(f"{v:g}" for v in size)} mm')
        wanted = sum(item['count'] for item in (self.features or {}).get('features') or [] if item['kind'] == 'hole' and item.get('diameter_mm'))
        planned = max((step['holes'] for step in plan['steps'] if isinstance(step.get('holes'), int)), default=None)
        if wanted and planned is not None and planned < wanted:
            out.append(f'the plan makes {planned} round holes; the description has {wanted}: each needs a step')
        return out

    def _plan_messages(self, description: str) -> list:
        return [{'role': 'system', 'content': RULES},
                    {'role': 'user', 'content': f'The part:\n{description}\n\nWrite the plan: the steps in building order, each ONE operation (a base solid, '
                                                + ('a piece, a cutter, a hole, a flange...). ' if self.implicit else 'a hole, a flange, a join...). ') +
                                                'Say where each piece, cut or hole goes from a face of what is built before it, '
                                                'as a drawing dimensions it ("on the top face of the base, 10 mm from its left side"). '
                                                + (f'Every piece, cutter and hole the part needs is a step of its own. {ROLE_WORDS} ' if self.implicit else
                                                   'Every cut, hole and join the part needs is a step of its own. ') +
                                                'Give the part\'s whole size after a step where you know it, and the number of '
                                                'round holes, and the class you mean when you know it (from the catalogue). '
                                                + ('Answer {"steps": [{"do": "...", "role": "add", "use": "Class", "size_mm": [x, y, z], "holes": n}]}.\n\n' if self.implicit else
                                                   'Answer {"steps": [{"do": "...", "use": "Class", "size_mm": [x, y, z], "holes": n}]}.\n\n')
                                                + ''.join(f'{hint}\n\n' for hint in family_hints(description))
                                                + (f'The features it must have (each needs a step):\n{self._feature_list()}\n\n' if self.features else '') +
                                                f'The catalogue (the classes the library uses most):\n{catalogue(self.root, hide=hidden(description))}'}]

    def _plan(self, messages: list, what: str) -> dict:
        value, usage = self._ask(messages, plan_with_role(PLAN_SCHEMA) if self.implicit else PLAN_SCHEMA, what)
        errors = ['The answer holds no JSON object.'] if value is None else cs.validate(value, PLAN_SCHEMA, 'the plan')
        self.telemetry.append({**usage, 'pass': not errors, 'problems': errors[:4]})
        if errors:
            raise ValueError('The plan does not fit: ' + '; '.join(errors[:3]))
        return value

    def replan(self, description: str, plan: dict, index: int, problems: list) -> list[dict]:
        """The rest of the plan written again after step `index` failed twice: what exists now, the steps done, the step that failed and
        why. A coding agent whose function call keeps failing changes the approach instead of stopping (second round, page 17)."""
        shown = self._measure([self.part.part]) if self.part.part else None
        done = '\n'.join(f'{number}. {step["do"]} (done)' for number, step in enumerate(plan['steps'][:index], 1)) or '(nothing yet)'
        messages = [{'role': 'system', 'content': RULES},
                    {'role': 'user', 'content': f'The part:\n{description}\n\nThe steps done so far:\n{done}\n\n{self.part.report(shown)}\n\n'
                                                f'The next step was: {plan["steps"][index]["do"]}\nIt failed twice:\n- ' + '\n- '.join(problems[:4]) +
                                                '\n\nWrite the REST of the plan again, from here to the finished part, another way: a different class or '
                                                'a different order where that step failed. Do not repeat the steps done. '
                                                + (f'{ROLE_WORDS} Answer {{"steps": [{{"do": "...", "role": "add", "use": "Class", "size_mm": [x, y, z], "holes": n}}]}}.\n\n'
                                                   if self.implicit else 'Answer {"steps": [{"do": "...", "use": "Class", "size_mm": [x, y, z], "holes": n}]}.\n\n')
                                                + ''.join(f'{hint}\n\n' for hint in family_hints(description)) +
                                                f'The catalogue (the classes the library uses most):\n{catalogue(self.root, hide=hidden(description, self.part.calls))}'}]
        return self._plan(messages, f'replan at step {index + 1}')['steps']

    def step(self, description: str, plan: dict, index: int) -> dict:
        row = plan['steps'][index]
        sub = row.get('part') or 'main'
        mine = self.part.subs.get(sub) or self.part.part           # shown in the report: the step's sub-part, else the part
        shown = self._measure([mine]) if mine else None
        prefer = [self._qualified(row['use'])] if row.get('use') else None
        joins_open = len(self.part.subs) > 1            # sub-parts still apart: a join of them is the model's step
        implicit = self.implicit and row.get('role') in ROLES   # a plan written with roles (a script without them keeps the old way)
        if implicit and prefer and prefer[0] in BOOLEANS and not joins_open and self.part.part:
            # the plan still asks for a join or a cut of a piece the harness has joined or cut already (page 22, phase 1)
            note = f'Step {index + 1} ({row["do"]}) was left out: the harness joins and cuts each piece by its role, and the part is one solid.'
            self.notes.append(note)
            self.telemetry.append({'what': f'skipped {index + 1}', 'pass': True, 'problems': [], 'why': 'a join or cut the roles made already'})
            return {'ok': True, 'call': None, 'measured': None, 'tries': 0, 'warnings': [note]}
        if implicit and prefer and prefer[0] in BOOLEANS:
            prefer = None if not joins_open else prefer
        names = self._names()
        candidates = fits(row['do'], self.root, names, embed=self.embed, prefer=prefer, hide=hidden(description, self.part.calls), core=self.core)
        if implicit and not joins_open:
            candidates = [contract for contract in candidates if contract['class'] not in BOOLEANS]
        if self.relations:
            candidates = self._hole_classes(candidates)
        if not candidates:
            return {'ok': False, 'problems': [f'No class fits "{row["do"]}" with what exists now.'], 'tries': 0}
        schema = cs.choice_schema(candidates, names)
        plain = schema                                   # before relations take the positions out: the retry is built from it
        from mtstudio.harness import part_names
        faces = part_names.report(self.named) if self.use_names and self.named['faces'] else ''
        placed_words = ''
        if self.relations:
            schema, placed_words = self._relation_schema(schema, shown, candidates, row['do'], row.get('role'))
            faces = ''
        done = '\n'.join(f'{number}. {step["do"]}' + (' (done)' if number <= index else ' (now)' if number == index + 1 else '')
                         for number, step in enumerate(plan['steps'], 1))
        notes = ''.join(f'- {note}\n' for note in self.notes[-3:])
        prompt = (f'The part:\n{description}\n\nThe plan:\n{done}\n\n{self.part.report(shown)}\n'
                  + (f'Warnings from earlier steps (the part differs from the plan; put it right if a later step should):\n{notes}' if notes else '')
                  + (f'Its faces and edges, by name (a point may be one of these names, or a point placed on a face). Place a new piece, a cutter '
                     f'or a hole from a face, as a drawing dimensions it: {{"on": "base.top", "from_left": 10, "from_front": 7.5}} (in from the '
                     f'face\'s sides) or {{"on": "base.top", "back": 10}} (from its middle). Work out coordinates only where no face fits: '
                     f'a cutter placed by worked-out coordinates beside the body is the most common mistake.\n{faces}\n' if faces else '')
                  + placed_words
                  + f'\nNow step {index + 1}: {row["do"]}\n\n'
                  'Classes for this step:\n' + '\n\n'.join(card(contract, placing.hidden_inputs(contract) if self.relations else ())
                                                             for contract in candidates)
                  + (f'\n\n{ROLE_WORDS}' + (f' The plan gives this step the role {row["role"]}.' if row.get('role') in ROLES else '') if implicit else '')
                  + ('\n\nAnswer with ONE call: {"class": "...", "name": "...", "role": "add", "inputs": {...}}' if implicit else
                     '\n\nAnswer with ONE call: {"class": "...", "name": "...", "inputs": {...}}')
                  + ', with a short name of your own that says what the piece is (such as baseSlab or topBall). Give every required input.')
        messages = [{'role': 'system', 'content': RULES}, {'role': 'user', 'content': prompt}]
        drawn = self._picture() if self.part.part else None
        if drawn:
            messages[-1] = {**messages[-1], 'content': messages[-1]['content'] + '\n\nThe part so far. ' + self.PICTURE_NOTE, 'images': [drawn]}
        problems: list[str] = []
        call = None
        self._try_picture = None
        simple = self.small_client is not None and is_simple(candidates[0] if not prefer else next((c for c in candidates if c['class'] in prefer), candidates[0]))
        # A retry may change an earlier step instead (third round: after "the solids only touch" the model's second try was to make the
        # earlier piece again, moved, and the name check refused it). The earlier steps' classes are offered with the retry.
        earlier = self._earlier(candidates)
        retry_schema = cs.choice_schema(candidates + earlier, names) if earlier else plain
        if self.relations:      # a retry may say the place itself (after "none of these", or a placement that did not fit)
            retry_schema, self._retry_words = self._relation_schema(retry_schema, shown, candidates + earlier, row['do'], row.get('role'), full=True)
        attempt, replaced = 0, 0
        while attempt <= RETRIES:
            if problems:
                retry = {'role': 'user', 'content': 'That step is wrong:\n- ' + '\n- '.join(problems[:5]) + '\nAnswer the corrected call.'
                         + (self._change_note() if earlier or self.written else '')
                         + (f'\n{placing.PLACE_WORDS}' if self.relations and self._options else '')}
                if self._try_picture:
                    retry = {**retry, 'content': retry['content'] + '\n\nThe picture shows what that try made, its piece in orange. ' + self.PICTURE_NOTE,
                             'images': [self._try_picture]}
                    self._try_picture = None
                messages += [{'role': 'assistant', 'content': json.dumps(call)}, retry]
                _newest_picture_only(messages)
            client = self.small_client if simple and attempt == 0 else self.client   # a small model's failed step goes to the big one
            first, changed, answer = None, None, None
            offered = retry_schema if attempt or replaced or (self.relations and problems) else schema
            self._attempt = attempt
            for variant in range(self.best_of):
                answer, usage = self._ask(messages, with_role(offered) if implicit else offered, f'step {index + 1}', client, variant)
                problems, measured = self._try(answer, usage, offered, candidates + (earlier if offered is retry_schema else []), row, sub,
                                               may_change=bool(attempt or replaced))
                changed = self._changed
                # the inputs as the model wrote them (the recorded calls hold them resolved: fourth round, placement from a face's sides
                # could not be counted)
                self.telemetry.append({**usage, 'class': (answer or {}).get('class'), 'name': (answer or {}).get('name'),
                                       'inputs': (answer or {}).get('inputs'), **vocabulary.columns(answer), 'try': attempt + 1, 'variant': variant + 1,
                                       'pass': not problems, 'problems': problems[:4], **({'changes': changed} if changed else {})})
                self.on_event({'type': 'step', 'index': index, 'try': attempt + 1, 'variant': variant + 1, 'call': answer, 'problems': problems,
                               'measured': measured, **({'changes': changed} if changed else {})})
                if changed and not problems:
                    break
                if not problems:
                    self._log(row, answer, usage, measured, attempt + 1)
                    warned = list(self._pending)
                    self.notes.extend(f'Step {index + 1}: {note}' for note in warned)
                    return {'ok': True, 'call': answer, 'measured': measured, 'tries': attempt + 1, 'warnings': warned}
                if first is None:
                    first = (answer, problems)
            if changed and not problems:
                # The earlier step is changed and every step after it built again; this step is asked again, with the part as it is now.
                # A step may change MAX_CHANGES earlier steps before its tries count again: the run still never loops.
                replaced += 1
                if replaced > MAX_CHANGES:
                    call, problems = answer, [f'{changed} was changed {MAX_CHANGES} times for this step: answer this step itself now']
                    attempt += 1
                    continue
                mine =self.part.subs.get(sub) or self.part.part
                messages += [{'role': 'assistant', 'content': json.dumps(answer)},
                             {'role': 'user', 'content': f'Done: {changed} is changed and every step after it is built again.\n'
                                                         f'{self.part.report(self._measure([mine]) if mine else None)}\n'
                                                         f'Now step {index + 1} again: {row["do"]}\nAnswer with ONE call for this step.'}]
                problems, call = [], None
                continue
            call, problems = first           # the first answer's problems go back with the retry
            attempt += 1
        return {'ok': False, 'call': call, 'problems': problems, 'tries': RETRIES + 1}

    def _earlier(self, candidates: list) -> list[dict]:
        """The classes of the steps done so far that are not offered for this step already: a retry may call one of them to change it."""
        have, out = {contract['class'] for contract in candidates}, []
        for written in self.written:
            if written['class'] in have:
                continue
            have.add(written['class'])
            try:
                out.append(cs.contract(written['class'], self.root))
            except cs.SchemaError:
                continue
        return out[-4:]

    def _change_note(self) -> str:
        lines = '\n'.join(json.dumps({key: written[key] for key in ('class', 'name', 'inputs')}, separators=(',', ':'))[:400]
                          for written in self.written[-8:])
        return ('\nOr, when an earlier step is what is wrong (a piece in the wrong place, too small to overlap), change that step: '
                'answer its class with ITS name and the inputs it should have had. It is built again with every step after it, and then '
                f'this step is asked again. The steps so far:\n{lines}')

    def _try(self, call, usage, schema, candidates, row, sub, may_change: bool = False) -> tuple[list[str], dict | None]:
        """One answer: check it against the schema, add it, build it, test it; undone if anything is wrong. An answer with the name of an
        earlier step changes that step (`_change`), on a retry only: a first answer that reuses a name is told the name is taken."""
        self._pending, self._changed = [], None
        refused = []
        role = None
        if isinstance(call, dict) and 'role' in call:      # the role is the harness's, not an input of the class
            role = call['role'] if call['role'] in ROLES else None
            call = {key: value for key, value in call.items() if key != 'role'}
        if call is not None and isinstance(call.get('inputs'), dict):
            call, refused = self._fill(call)
        problems = [usage['error']] if call is None else (refused or cs.validate(call, schema))
        contract = next((item for item in candidates if item['class'] == (call or {}).get('class')), None)
        self._extra_calls, self._placing = [], None
        if not problems and contract is not None and self.relations and any(key in call for key in ('placement', 'place', 'hole', 'on', 'extent')):
            call, problems = self._place(call, contract, role, sub)     # page 22 phases 2-4: relations become the class's inputs
        if may_change and call is not None and not problems and any(written['name'] == call['name'] for written in self.written):
            return self._change(call, contract)
        if call is not None and not problems and call['name'] in self.part.taken():
            problems = [f'The name {call["name"]} is taken; give this step a new name.']
        if not problems and contract is not None and self.implicit and role is not None:
            call, role = self._role_inputs(call, contract, role)
            call = self._current_solids(call, contract)
        if not problems and contract is not None:
            problems = cs.check_requires(call, contract)    # one input that needs another: said before anything is built
        if not problems and contract is not None:
            problems = cs.sense(call, contract, self._boxes(call))   # a point off the body, a length far beyond the part (page 19)
        if problems:
            return problems, None
        call, contract = self._made_already(call, contract)
        saved = self.part.snapshot()
        before = self._before(call, contract)
        used = [value for value in _flat(call['inputs']) if isinstance(value, str) and self.part.kinds.get(value) == 'Solid']
        try:
            for helper in self._extra_calls:              # the plane a sketch sits on, written by the harness before the sketch
                helper_resolved, helper_extra = self._resolve(helper)
                self.part.add(helper_resolved, cs.contract(helper['class'], self.root), helper_extra, sub)
            resolved, extra = self._resolve(call)
            self.part.add(resolved, contract, extra, sub)
            if self._placing:
                self._comment_before(call, self._placing['comment'])
            problems, measured = self._check(contract, row, before)
        except (ValueError, cs.SchemaError) as error:
            problems, measured = [str(error)], None
        if problems:
            if self.pictures:
                made = self.part.calls[-1]['name'] if self.part.calls and self.part.calls[-1]['name'] == call['name'] else None
                if made and made in self.part.refs and self.part.kinds.get(made) == 'Solid':
                    others = [name for name in [self.part.part, *self.part.pieces] if name and name != made]
                    self._try_picture = self._picture([*others, made], highlight=('part' if not others else f'piece{len(others)}',))
                else:
                    self._try_picture = None
            self.part.restore(saved)
            closed = self._close_gap(call, contract, row, sub) if contract is not None else None
            if closed is None and contract is not None and any('did not go down' in str(problem) for problem in problems):
                closed = self._close_cut(call, contract, row, sub)
            if closed is not None:
                return closed
            where = self._where(used)
            hint = _round_end_hint(call) if any('build' in problem for problem in problems) else ''
            return problems + ([where] if where else []) + ([hint] if hint else []), measured
        self.written.extend({**helper, **({'part': sub} if sub != 'main' else {})} for helper in self._extra_calls)
        self.written.append({**call, **({'part': sub} if sub != 'main' else {}), **({'placed': self._placing['comment']} if self._placing and self._placing['comment'] else {})})
        if self._placing:
            self.placements.append(self._placing['record'])
        self._extra_calls, self._placing = [], None
        if self.implicit and role in JOIN_CLASS and contract is not None:
            joined = self._join_piece(call, contract, role, row, sub, saved)
            if joined is not None:
                return joined
        self._rename()
        return [], measured

    # ---- page 22, phases 2 to 4: placed by relation (placing.py) --------------------------------------------------------------
    def _hole_classes(self, candidates: list) -> list:
        """HoleSolid drills only down: with relations its answers go to HoleAtPoints, which drills into the face it is given."""
        if not any(contract['class'] == placing.HOLE_SOLID for contract in candidates):
            return candidates
        kept = [contract for contract in candidates if contract['class'] != placing.HOLE_SOLID]
        if not any(contract['class'] == placing.HOLE_CLASS for contract in kept):
            try:
                at = next(n for n, contract in enumerate(candidates) if contract['class'] == placing.HOLE_SOLID)
                kept.insert(at, cs.contract(placing.HOLE_CLASS, self.root))
            except cs.SchemaError:
                return candidates
        return kept

    def _relation_schema(self, schema: dict, shown: dict | None, candidates: list, text: str = '', role: str | None = None,
                         full: bool = False) -> tuple[dict, str]:
        """The step's schema with relations in place of positions, and the words that say how (only for the kinds offered). A piece's
        first answer is one sentence out of the placements the harness offers (`placing.place_options`); `full`: the retry, where the
        model may also say the place itself."""
        part_box = shown['box_mm'] if shown and shown.get('builds') else None
        real = [row['name'] for row in self.named.get('faces') or [] if row.get('kind') == 'flat' and row.get('role') in relations.SIDES]
        refs = relations.references(self.named if self.use_names else None, part_box=part_box)
        bodies = relations.bodies_of(refs)
        self._place_refs = {'refs': refs, 'bodies': bodies, 'real': real, 'part_box': part_box}
        kinds = {placing.kind_of(contract['class'], {'properties': {'inputs': {'properties': {i['name']: {} for i in contract['inputs']}}}}): contract
                 for contract in candidates}
        words = []
        pieces = [contract for contract in candidates if placing.kind_of(contract['class']) == 'piece']
        options = placing.place_options(text, refs, bodies, role) if pieces else []
        self._options = {said: place for said, place in options}
        if pieces and not full:
            words.append(placing.CHOICE_WORDS)
        if 'hole' in kinds and real:
            words.append(placing.HOLE_WORDS)
        if 'on' in kinds:
            words.append(placing.SKETCH_WORDS)
        if 'extrude' in kinds:
            words.append(placing.EXTENT_WORDS)
        text = ('References (by name: the way each faces and its size; there are no coordinates to work from):\n'
                + placing.reference_words(refs, tuple(real)) + '\n' + ''.join(f'{line}\n' for line in words))
        return placing.with_relations(schema, refs, bodies, real, options, full), text

    @staticmethod
    def _unsized(inputs: dict, contract: dict, port: str) -> str:
        """A placed piece whose answer gives none of its lengths is built at the class's defaults (a Box of 1000 mm each way: 3.2 on the
        page 22 rerun, where the slab came out 1 m across and every later join failed). Refused, with the lengths it has."""
        lengths = [row['name'] for row in contract['inputs']
                   if row['name'] != port and row.get('kind', 'value') == 'value' and str(row['type']).endswith('Length')]
        if not lengths or any(name in inputs for name in lengths):
            return ''
        return f'no size was given, so it would be built at the class defaults: give its sizes ({", ".join(lengths[:6])}) as the step says.'

    def _alone(self, inputs: dict, contract: dict) -> dict:
        """The piece's inputs for measuring it at the origin: built as a new body, with nothing it was told to join, cut or stand on.
        The model's operation and targets are only turned into the role later (`_role_inputs`); measured with them, the probe was the
        part with the piece joined or cut (3.3 and 3.4 on the page 22 rerun: the collar measured 100 mm long, a cutter the whole block)."""
        alone = {key: value for key, value in inputs.items()
                 if not (isinstance(value, str) and self.part.kinds.get(value.split('.')[0]) == 'Solid')
                 and not (isinstance(value, list) and any(isinstance(item, str) and self.part.kinds.get(item.split('.')[0]) == 'Solid' for item in value))}
        entry = next((row for row in contract['inputs'] if row['name'] == 'operation'), None)
        if entry is not None and 'new' in (entry.get('choices') or ()):
            alone['operation'] = 'new'
        return alone

    def _place(self, call: dict, contract: dict, role: str | None, sub: str) -> tuple[dict, list[str]]:
        """An answer's relations made into the class's own inputs: the place of a piece, the points of holes, the plane of a sketch, the
        distance and side of an extrude. Returns the call as the class takes it, or the problems (a closed question when a relation
        does not resolve)."""
        known = self._place_refs
        refs, part_box = known['refs'], known['part_box']
        if 'placement' in call:
            chosen = call['placement']
            if chosen == placing.NONE or chosen not in self._options:
                return call, ['None of the placements offered fits: say where the piece goes yourself, with "place" (the next answer may).']
            call = {**{key: value for key, value in call.items() if key != 'placement'}, 'place': self._options[chosen]}
        inputs = dict(call['inputs'])
        said, kept, note = [], {}, ''
        try:
            if 'place' in call:
                port = placing.piece_inputs()[call['class']]
                unsized = self._unsized(inputs, contract, port)
                if unsized:
                    return call, [unsized]
                probe = {**{key: value for key, value in call.items() if key != 'place'}, 'inputs': {**self._alone(inputs, contract), port: {'x': 0, 'y': 0, 'z': 0}}}
                saved = self.part.snapshot()
                try:
                    probe_resolved, probe_extra = self._resolve(probe)
                    self.part.add(probe_resolved, contract, probe_extra, sub)
                    measured = self._measure([call['name']])
                except (ValueError, cs.SchemaError) as error:
                    measured = {'builds': False, 'error': str(error)}
                finally:
                    self.part.restore(saved)
                if not measured.get('builds') or not measured.get('box_mm'):
                    return call, [f'{call["name"]} does not build as answered: {(measured.get("error") or "")[:200]}']
                inputs[port], resolved = placing.piece_point(measured['box_mm'], call['place'], refs, part_box)
                said, kept = placing.from_place(call['place']), {'box': resolved['box'], 'notes': resolved['notes'], 'written': {port: inputs[port]}}
                self._pending.extend(resolved['notes'])
            if 'hole' in call:
                entered: list = []
                inputs['at'] = placing.hole_points(call['hole'], refs, part_box, entered)
                self._pending.extend(entered)
                said = [{**spec, 'mine': f'hole {number}'} for number, specs in enumerate(call['hole']['holes'], 1) for spec in specs]
                kept = {'enters': call['hole']['enters'], 'written': {'at': inputs['at']}}
                note = f'// placed: into {call["hole"]["enters"]}; ' + '; '.join(
                    f'hole {number} ' + ', '.join(placing.say_spec(spec) for spec in specs) for number, specs in enumerate(call['hole']['holes'], 1))
            if 'on' in call:
                facts = placing.plane_facts(call['on'], refs)
                if facts.get('standard'):
                    inputs['plane'] = call['on']
                else:
                    taken = self.part.taken()
                    name = next(f'{call["name"]}Plane{suffix}' for suffix in ('', *range(2, 99)) if f'{call["name"]}Plane{suffix}' not in taken)
                    solid = self.part.subs.get(sub) or self.part.part
                    self._extra_calls.append({'class': placing.FACE_PLANE, 'name': name, 'inputs': {'solid': solid, 'at': [call['on']]}})
                    inputs['plane'] = name
                self._plane_facts[call['name']] = facts
                said = [{'relation': 'on', 'mine': 'plane', 'to': call['on']}]
                kept = {'written': {'plane': inputs['plane']}}
                note = f'// placed: on {call["on"]}'
            if 'extent' in call:
                profile = str(inputs.get('profile') or '')
                owner = profile.split('.')[0]
                facts = self._plane_facts.get(owner)
                if facts is None:
                    return call, [f'extent: the plane of {profile or "the profile"} is not known. Put its sketch or profile "on" a face first.']
                inputs['plane'] = f'{owner}.plane' if f'{owner}.plane' in self.part.refs else next(
                    (made['inputs'].get('plane') for made in self.part.calls if made['name'] == owner), None)
                inputs.update(placing.extrude_inputs(call['extent'], facts, role, refs, part_box))
                said = [{'relation': next(iter(call['extent'])), 'mine': 'extrude', 'to': call['extent'].get('up_to', 'part'),
                         **({'mm': call['extent']['depth']} if 'depth' in call['extent'] else {})}]
                kept = {'written': {key: inputs[key] for key in ('distance', 'reverse', 'plane')}}
                extent = call['extent']
                note = '// placed: ' + (f'{extent["depth"]:g} deep' if 'depth' in extent else 'through the part' if extent.get('through') else f'up to {extent["up_to"]}')
        except relations.Unresolved as error:
            return call, [f'{row["question"]} ({" / ".join(row["options"][:6])})' for row in error.questions]
        except (placing.Refused, ValueError) as error:
            return call, [str(error)]
        self._placing = {'comment': note or (relations.comment(said) if said else ''),
                         'record': {'step': call['name'], 'class': call['class'], 'relations': said, **kept}}
        return {key: value for key, value in call.items() if key not in ('place', 'hole', 'on', 'extent')} | {'inputs': inputs}, []

    def _comment_before(self, call: dict, text: str):
        """The relations as a comment line above the step's module (the numbers are the MT; the relations say why)."""
        if not text:
            return
        line = next((n for n, value in enumerate(self.part.lines) if value.startswith('module ') and value.rstrip(';').endswith(f' {call["name"]}')), None)
        if line is not None:
            self.part.lines.insert(line, text)

    # ---- page 22, phase 1: the part is implicit ------------------------------------------------------------------------------
    def _role_inputs(self, call: dict, contract: dict, role: str | None) -> tuple[dict, str | None]:
        """A solid maker's own operation (join / cut with targets) said as the role: the piece is made new and the harness joins or cuts
        it, so there is one way a piece reaches the part. A role of add or cut wins over an operation that disagrees, and the warning
        says so."""
        entry = next((row for row in contract['inputs'] if row['name'] == 'operation'), None)
        operation = call['inputs'].get('operation')
        if entry is None or 'new' not in (entry.get('choices') or ()) or operation not in OPERATION_ROLE:
            return call, role
        said = OPERATION_ROLE[operation]
        if role in JOIN_CLASS and role != said:
            self._pending.append(f'operation {operation} and role {role} disagree: the role was kept')
        role = role if role in JOIN_CLASS else said
        inputs = {key: value for key, value in call['inputs'].items() if key != 'targets'}
        inputs['operation'] = 'new'
        return {**call, 'inputs': inputs}, role

    def _current_solids(self, call: dict, contract: dict) -> dict:
        """A solid input that names an older state of a sub-part (the block before its hole was drilled) is given the sub-part as it is
        now: page 22's misses had a hole drilled into one solid and the union made with another, so the hole was lost."""
        currents = list(self.part.subs.values())
        named = {value for value in _flat(call['inputs']) if isinstance(value, str)}
        inputs, said = dict(call['inputs']), []

        def now(value):
            if not (isinstance(value, str) and self.part.kinds.get(value) == 'Solid') or value in currents:
                return value
            later = next((current for current in currents if current != value and value.split('.')[0] in self.part.history(current)), None)
            if later is None or later in named:
                return value
            said.append(f'{value} is an earlier state of the part: {later}, the part as it is now, was used')
            return later
        for entry in contract['inputs']:
            if entry['item'] != 'Solid' or entry['name'] not in inputs:
                continue
            value = inputs[entry['name']]
            inputs[entry['name']] = [now(item) for item in value] if isinstance(value, list) else now(value)
        self._pending.extend(said)
        return {**call, 'inputs': inputs} if said else call

    def _join_piece(self, call: dict, contract: dict, role: str, row: dict, sub: str, saved) -> tuple[list[str], dict] | None:
        """A piece with role add or cut, built apart, is joined into (or cut from) the sub-part it belongs to by a written BooleanUnion or
        BooleanDifference, with the gap and cut closing of `_try`. None when there is nothing to join it to (the first piece, or a step
        that changed the part itself); the step's result otherwise. A join that fails undoes the piece too, and the model is told why."""
        solids = [row_ for row_ in contract['outputs'] if row_['type'] == 'Solid']
        if not solids:
            return None
        piece = call['name'] if len(contract['outputs']) == 1 else f"{call['name']}.{solids[0]['name']}"
        owner, target = self.part.sub_of(piece), self.part.subs.get(sub)
        if owner == sub and target == piece:
            # it took the part as an input (to stand on it, a gusset in a corner): when its class makes a new body, not the part
            # changed, the part as it was is what it joins
            from mtstudio.harness import class_facts
            before = (saved.get('subs') or {}).get(sub)
            if class_facts.facts(contract, call).get('returns') == 'new' and before and before != piece:
                owner, target = None, before
                if self.part.kinds.get(before) != 'Solid':
                    return None
                owner = 'taken'
        if owner is None or owner == sub or not target:
            if role == 'cut' and owner is not None and not target:
                self._pending.append(f'{piece} is a cutter, and there is no part yet to cut it from: it is kept apart')
            return None
        pending = list(self._pending)
        join_contract = cs.contract(JOIN_CLASS[role], self.root)
        base = call['name'] + ('Joined' if role == 'add' else 'Cut')
        taken = self.part.taken()
        name = base if base not in taken else next(f'{base}{number}' for number in range(2, 999) if f'{base}{number}' not in taken)
        join = {'class': join_contract['class'], 'name': name, 'inputs': {'target': target, 'tool': piece}}
        problems, measured = self._try(join, {}, cs.schema(join_contract, self._names()), [join_contract], row, sub)
        self.telemetry.append({'what': f'harness {"join" if role == "add" else "cut"}', 'class': join_contract['class'], 'name': name,
                               'inputs': join['inputs'], 'pass': not problems, 'problems': problems[:4]})
        if problems:                                     # the join is undone by its own try; the piece goes with it
            self.part.restore(saved)
            if self.written and self.written[-1]['name'] == call['name']:
                self.written.pop()
            self._pending = pending
            done = 'join it into' if role == 'add' else 'cut it from'
            return [f'{piece} was made, and the harness could not {done} {target}: ' + problems[0], *problems[1:]], measured
        self._pending = pending + self._pending          # the join's own warnings (a gap the harness closed) stay
        return [], measured

    def _fill(self, call: dict) -> tuple[dict, list[str]]:
        """The numbers the model gets wrong, worked out by the harness before the call is checked (docs/harness/18, phase 2; each is the
        top failure of its class in the fifth runs). Returns the call as changed, and problems when it cannot be right as it is. What is
        changed is said in the step's warnings; the telemetry keeps the model's own inputs."""
        kind, inputs = call.get('class'), dict(call['inputs'])
        if kind == 'Geometry.Sketches.Sketch' and isinstance(inputs.get('entities'), list):
            # a point the model names O or origin at (0, 0) is the sketch's own origin (15 of 15 "names O again" in the fifth runs)
            kept = [item for item in inputs['entities'] if not (isinstance(item, dict) and item.get('kind') == 'point'
                    and item.get('name') in ('O', *cs.ORIGIN_WORDS) and not item.get('u') and not item.get('v'))]
            if len(kept) != len(inputs['entities']):
                inputs['entities'] = kept
                self._pending.append('the point at the sketch origin was left out: the sketch has it already, as O')
        if kind == 'Geometry.Solids.Cylinder' and inputs.get('axisAt') and not inputs.get('axisSolid'):
            # axisAt with no body (42 of 51 Cylinder failures): the body whose box holds the point
            owner = self._holding(inputs['axisAt'][0] if isinstance(inputs['axisAt'], list) else inputs['axisAt'])
            if owner:
                inputs['axisSolid'] = owner
                self._pending.append(f'axisSolid was not given: {owner}, the body the axisAt point is on, was used')
        if kind == 'Geometry.Operations.HoleSolid' and isinstance(inputs.get('solid'), str) and self.part.kinds.get(inputs['solid']) == 'Solid':
            problem = self._fit_hole(inputs)
            if problem:
                return {**call, 'inputs': inputs}, [problem]
        depth = inputs.get('depth')
        if kind == 'Geometry.Operations.HoleAtPoints' and isinstance(depth, (int, float)) and 0 < depth < MIN_HOLE_DEPTH_MM:
            # 0.001 mm for "through" (page 22 rerun, 3.6): a hole that deep removes nothing, and the cut check fails with no reason given
            return {**call, 'inputs': inputs}, [f'depth {depth:g} mm drills almost nothing: give the depth the hole goes, or 0 to drill right through.']
        return {**call, 'inputs': inputs}, []

    def _boxes(self, call: dict) -> dict:
        """{name: box} of the solids a call names, and of the part, as built now."""
        names = [value for value in _flat(call['inputs']) if isinstance(value, str) and self.part.kinds.get(value) == 'Solid']
        out = {}
        for name in dict.fromkeys([*names, *([self.part.part] if self.part.part else [])]):
            measured = self._measure([name])
            if measured.get('builds') and measured.get('box_mm'):
                out[name] = measured['box_mm']
        return out

    def _holding(self, point) -> str | None:
        """The solid whose box holds a point (within 0.5 mm): the part first, then the other pieces."""
        if not (isinstance(point, dict) and set(point) >= {'x', 'y', 'z'}):
            return None
        at = [float(point[axis]) for axis in 'xyz']
        for name in [self.part.part, *self.part.pieces]:
            if not name:
                continue
            measured = self._measure([name])
            box = measured.get('box_mm') if measured.get('builds') else None
            if box and all(box[n] - 0.5 <= at[n] <= box[n + 3] + 0.5 for n in range(3)):
                return name
        return None

    def _fit_hole(self, inputs: dict) -> str:
        """A HoleSolid drills down -Z from (x, y, z). Its z is put on the top of the solid, keeping where the hole ends, so a hole the model
        starts at the bottom or inside still cuts (most of its 51 "no new hole" failures started at z 0 of a part above it). A point off
        the solid's footprint, or on its edge, is refused: that hole goes into a side face, which HoleSolid cannot drill."""
        measured = self._measure([inputs['solid']])
        if not measured.get('builds'):
            return ''
        box = measured['box_mm']
        x, y = float(inputs.get('x') or 0), float(inputs.get('y') or 0)
        radius = float(inputs.get('diameter') or 6) / 2
        footprint = f'x {box[0]:g} to {box[3]:g}, y {box[1]:g} to {box[4]:g}'
        if not (box[0] < x < box[3] and box[1] < y < box[4]):
            return (f'the hole at x {x:g}, y {y:g} is off the top of {inputs["solid"]} (its footprint is {footprint}). HoleSolid drills straight '
                    f'down (-Z) only. A hole into a side face goes along X or Y: use CylinderAt with direction X or Y and operation cut.')
        if min(x - box[0], box[3] - x, y - box[1], box[4] - y) < radius:
            return (f'the hole at x {x:g}, y {y:g} (radius {radius:g}) runs over the edge of {inputs["solid"]} (footprint {footprint}): '
                    f'put it further in, or if it goes into a side face use CylinderAt with direction X or Y and operation cut.')
        top = box[5]
        z = float(inputs.get('z') or 0)                 # the class's default is z 0
        depth = float(inputs.get('depth') or 10)
        if abs(z - top) > 1e-3:
            bottom = z - depth
            if bottom >= top:
                return f'the hole ends at z {bottom:g}, above {inputs["solid"]} (its top is z {top:g}): start it on the top, z {top:g}'
            inputs['z'], inputs['depth'] = top, round(top - bottom, 4)
            self._pending.append(f'the hole was started on the top of {inputs["solid"]} (z {top:g}), not at z {z:g}, and drilled to z {bottom:g}')
        return ''

    def _made_already(self, call: dict, contract: dict | None) -> tuple[dict, dict | None]:
        """A cut whose tool is made from its own target: the tool is the target with the cut made already (HoleSolid drills the solid it
        is given), and cutting it from the target leaves only the plug. Fourth and fifth runs: 1.1, 1.12, 1.13, 1.18 and 2.1 came out
        95-100 % off this way, 6 parts a run. The step takes the tool as it is (moved by nothing, under the step's name), and says so."""
        if contract is None or cs.rules(contract)['effects'].get('volume') != 'down':
            return call, contract
        solids = [value for value in _flat(call['inputs']) if isinstance(value, str) and self.part.kinds.get(value) == 'Solid']
        for tool in solids:
            for target in solids:
                if tool != target and target.split('.')[0] in self.part.history(tool, through_planes=False):
                    self._pending.append(f'{tool} is {target} with the cut made already (its class cuts the solid it is given), so '
                                         f'{call["name"]} is {tool} as it is: cutting it from {target} would leave only the piece removed')
                    return ({'class': MOVE_CLASS, 'name': call['name'], 'inputs': {'solid': tool}},
                            cs.contract(MOVE_CLASS, self.root))
        return call, contract

    def _close_gap(self, call: dict, contract: dict, row: dict, sub: str) -> tuple[list[str], dict] | None:
        """A join that failed because a piece is a hair from its target (page 18 item 4, page 20 step 2.3): each tool apart from the target
        along one axis only, by less than GAP_MM, is moved across by a written TranslateSolid step to overlap it by GAP_OVERLAP_MM, and the
        join is made again with the moved piece. Its result, or None when that is not the case or the join still fails (the model is then
        told the boxes and the distances, by `_where`). A larger gap is still the model's to fix."""
        if cs.rules(contract)['effects'].get('bodies') != 'one':
            return None
        solids = []                                  # in the contract's order: the target first
        for entry in contract['inputs']:
            value = call['inputs'].get(entry['name'])
            for name in (value if isinstance(value, list) else [value]):
                if entry['item'] == 'Solid' and isinstance(name, str) and self.part.kinds.get(name) == 'Solid' and name not in solids:
                    solids.append(name)
        if len(solids) < 2:
            return None
        boxes = {name: (self._measure([name]) or {}) for name in solids}
        if not all(measured.get('builds') and measured.get('box_mm') for measured in boxes.values()):
            return None
        target = boxes[solids[0]]['box_mm']
        moves, said = {}, []
        for tool in solids[1:]:
            box = boxes[tool]['box_mm']
            apart = []
            for number, axis in enumerate('xyz'):
                short, past = target[number] - box[number + 3], box[number] - target[number + 3]   # >= 0: apart along this axis
                if max(short, past) >= -1e-6:
                    apart.append((axis, short if short >= past else -past))
            base = tool.replace('.', '_') + '_closed'
            taken = self.part.taken() | {move['name'] for move in moves.values()}
            name = base if base not in taken else next(f'{base}_{n}' for n in range(2, 999) if f'{base}_{n}' not in taken)
            if len(apart) == 1 and abs(apart[0][1]) < GAP_MM:
                axis, gap = apart[0]
                shift = round(gap + GAP_OVERLAP_MM if gap >= 0 else gap - GAP_OVERLAP_MM, 4)
                moves[tool] = {'class': MOVE_CLASS, 'name': name, 'inputs': {'solid': tool, f'd{axis}': shift}}
                said.append(f'{tool} was {abs(gap):g} mm from {solids[0]} in {axis}: moved {shift:g} mm in {axis} by {name} so they overlap')
                continue
            # page 21: a piece several mm off (the queen's top ball 4 mm above her, the king's cross bars 3 mm off), or off a curved body
            # whose box it overlaps, was not closed by the model in two tries with the distance said. The true gap, between the closest
            # points of the piece and every other piece of the join, is closed by the harness up to PLACE_MM; farther, the model's.
            move = self._exact_move(tool, [name_ for name_ in solids if name_ != tool], box)
            if move is None:
                if apart:
                    return None
                continue                             # touching or overlapping: the join failed for another reason
            gap, shift = move
            moves[tool] = {'class': MOVE_CLASS, 'name': name, 'inputs': {'solid': tool, **shift}}
            said.append(f'{tool} was {gap:g} mm from the other pieces of the join: moved '
                        + ', '.join(f'{value:g} mm in {key[1]}' for key, value in shift.items()) + f' by {name} so they overlap')
        if not moves:
            return None
        saved, mover = self.part.snapshot(), cs.contract(MOVE_CLASS, self.root)
        joined = {**call, 'inputs': {key: ([moves[v]['name'] if v in moves else v for v in value] if isinstance(value, list)
                                           else moves[value]['name'] if isinstance(value, str) and value in moves else value)
                                     for key, value in call['inputs'].items()}}
        placed = []
        try:
            for tool, move in moves.items():
                owner = self.part.sub_of(tool) or sub
                resolved, extra = self._resolve(move)
                self.part.add(resolved, mover, extra, owner)
                placed.append({**move, **({'part': owner} if owner != 'main' else {})})
            before = self._before(joined, contract)
            resolved, extra = self._resolve(joined)
            self.part.add(resolved, contract, extra, sub)
            problems, measured = self._check(contract, row, before)
        except (ValueError, cs.SchemaError):
            problems, measured = ['not closed'], None
        if problems:
            self.part.restore(saved)
            return None
        self.written.extend(placed)
        self.written.append({**joined, **({'part': sub} if sub != 'main' else {})})
        self._pending.extend(said)
        self._rename()
        return [], measured

    def _close_cut(self, call: dict, contract: dict, row: dict, sub: str) -> tuple[list[str], dict] | None:
        """A cut that removed nothing (docs/harness/21: the knight's eye ball where the head has no material, three runs; the rook's
        notch where an earlier notch had cut already). Two cases the harness settles itself, said in the warnings:
        - the cutter is apart from the body by up to PLACE_MM: it is moved across the gap until it sinks half its own size along the
          way it moved (an eye's ball half in the face, a notch's box half in the edge), and the cut is made again;
        - it touches the body and removes nothing because an earlier cutter of this part took that material already: the step is done
          (the part is what it should be), kept as written.
        Anything else (a cutter far off, in a hollow no cut made) is None: the model is told the boxes and the gap, by `_where`."""
        from mtstudio.harness import part_grade
        inputs = call['inputs']
        own = inputs.get('operation') == 'cut' and isinstance(inputs.get('targets'), list) and bool(inputs['targets'])
        if own:
            target, cutter_call = inputs['targets'][0], {**call, 'name': f'{call["name"]}_cutter',
                                                         'inputs': {key: value for key, value in inputs.items() if key != 'targets'} | {'operation': 'new'}}
        else:
            names = [value for entry in contract['inputs'] if entry['item'] == 'Solid'
                     for value in (inputs.get(entry['name']) if isinstance(inputs.get(entry['name']), list) else [inputs.get(entry['name'])])
                     if isinstance(value, str) and self.part.kinds.get(value) == 'Solid']
            names = list(dict.fromkeys(names))
            if len(names) != 2:
                return None
            target, cutter_call = names[0], None
        if not isinstance(target, str) or self.part.kinds.get(target) != 'Solid':
            return None
        saved = self.part.snapshot()
        try:
            if own:
                resolved, extra = self._resolve(cutter_call)
                self.part.add(resolved, contract, extra, sub)
                cutter = cutter_call['name']
            else:
                cutter = names[1]
            cutter_solids = part_grade.solids_of(self.root, self.source_path, self.part.source([cutter]))
            cutter_box = (self._measure([cutter]) or {}).get('box_mm')
        except (ValueError, cs.SchemaError):
            self.part.restore(saved)
            return None
        target_solids = part_grade.solids_of(self.root, self.source_path, self.part.source([target]))
        found = part_grade.nearest(target_solids, cutter_solids)
        if not found or not cutter_box:
            self.part.restore(saved)
            return None
        # in the space an earlier cutter emptied (touching what is left or not): that cut was made already
        already = self._cut_already(call, contract, row, sub, cutter_solids, saved)
        if already is not None or found['gap_mm'] < 1e-4:
            if already is None:
                self.part.restore(saved)
            return already
        gap = round(found['gap_mm'], 3)
        if gap > PLACE_MM:
            self.part.restore(saved)
            return None
        unit = [value / found['gap_mm'] for value in found['move_mm']]
        half = sum(abs(u) * (cutter_box[i + 3] - cutter_box[i]) for i, u in enumerate(unit)) / 2      # the cutter's half-size that way
        shift = {f'd{axis}': round(u * (gap + half), 3) for axis, u in zip('xyz', unit) if abs(u * (gap + half)) >= 1e-3}
        base = cutter.replace('.', '_') + '_placed'
        taken = self.part.taken()
        moved = base if base not in taken else next(f'{base}_{n}' for n in range(2, 999) if f'{base}_{n}' not in taken)
        move = {'class': MOVE_CLASS, 'name': moved, 'inputs': {'solid': cutter, **shift}}
        if own:
            difference = cs.contract('Geometry.Boolean.BooleanDifference', self.root)
            cut = {'class': difference['class'], 'name': call['name'], 'inputs': {'target': target, 'tool': moved}}
        else:
            difference = contract
            cut = {**call, 'inputs': {key: (moved if value == cutter else [moved if v == cutter else v for v in value] if isinstance(value, list) else value)
                                      for key, value in inputs.items()}}
        try:
            resolved, extra = self._resolve(move)
            self.part.add(resolved, cs.contract(MOVE_CLASS, self.root), extra, self.part.sub_of(cutter) or sub)
            before = self._before(cut, difference)
            resolved, extra = self._resolve(cut)
            self.part.add(resolved, difference, extra, sub)
            problems, measured = self._check(difference, row, before)
        except (ValueError, cs.SchemaError):
            problems, measured = ['not placed'], None
        if problems:
            self.part.restore(saved)
            return None
        self.written.extend(([{**cutter_call, **({'part': sub} if sub != 'main' else {})}] if own else [])
                            + [{**move, **({'part': sub} if sub != 'main' else {})}, {**cut, **({'part': sub} if sub != 'main' else {})}])
        self._pending.append(f'{cutter} was {gap:g} mm from {target} and cut nothing: moved '
                             + ', '.join(f'{value:g} mm in {key[1]}' for key, value in shift.items())
                             + f' by {moved}, half its size into {target}, and the cut made again')
        self._rename()
        return [], measured

    def _cut_already(self, call: dict, contract: dict, row: dict, sub: str, cutter_solids: list, saved) -> tuple[list[str], dict] | None:
        """The cutter touches the body and removes nothing: when an earlier cutter of this part overlaps it, that cut took the material
        already and this step is done as written (the rook's second notch on a side the first notch had cut through)."""
        from mtstudio.harness import part_grade
        for written in reversed(self.written):
            ins = written.get('inputs') or {}
            earlier = [ins.get('tool')] + list(ins.get('tools') or []) if isinstance(ins.get('tool'), str) or ins.get('tools') else []
            if ins.get('operation') == 'cut':
                earlier.append(written['name'] + '_cutter' if written['name'] + '_cutter' in self.part.kinds else None)
            if not (ins.get('operation') == 'cut' or CUTS.search(written['class'])):      # a union's tool is no cut
                continue
            for name in earlier:
                if not isinstance(name, str) or self.part.kinds.get(name) != 'Solid':
                    continue
                found = part_grade.nearest(part_grade.solids_of(self.root, self.source_path, self.part.source([name])), cutter_solids)
                if found and found['gap_mm'] < 1e-4:
                    self.part.restore(saved)          # the part as it was before this step (an own cutter measured is taken out)
                    try:
                        resolved, extra = self._resolve(call)
                        self.part.add(resolved, contract, extra, sub)
                        measured = self._measure([self.part.calls[-1]['name']])
                    except (ValueError, cs.SchemaError):
                        self.part.restore(saved)
                        return None
                    if not measured.get('builds'):
                        self.part.restore(saved)
                        return None
                    self.written.append({**call, **({'part': sub} if sub != 'main' else {})})
                    self._pending.append(f'{call["name"]} removed nothing: {written["name"]} had cut that material already, so this cut '
                                         f'is made; leave it out of later steps if it was meant elsewhere')
                    self._rename()
                    return [], measured
        return None

    def _exact_move(self, tool: str, others: list, box) -> tuple[float, dict] | None:
        """The move that takes `tool` across its true gap to the nearest of `others`, PLACE_OVERLAP_MM into it: (gap_mm, {dx, dy, dz}),
        or None when it touches already, or the gap is over PLACE_MM or over the piece's own largest side."""
        from mtstudio.harness import part_grade
        moving = part_grade.solids_of(self.root, self.source_path, self.part.source([tool]))
        fixed = [solid for name in others for solid in part_grade.solids_of(self.root, self.source_path, self.part.source([name]))]
        found = part_grade.nearest(fixed, moving)
        if not found or found['gap_mm'] < 1e-4:
            return None
        gap = found['gap_mm']
        if gap > PLACE_MM or gap > max(box[3] - box[0], box[4] - box[1], box[5] - box[2]):
            return None
        scale = (gap + PLACE_OVERLAP_MM) / gap
        shift = {f'd{axis}': round(value * scale, 3) for axis, value in zip('xyz', found['move_mm']) if abs(value * scale) >= 1e-3}
        return round(gap, 3), shift

    def _where(self, names: list) -> str:
        """Where the bodies a failed step used are: their boxes (second round: a cut that removed nothing, an empty difference and a union
        of bodies that only touch were 7 of the stops, and the model could not see that the cutter was beside the body)."""
        out, boxes = [], {}
        for name in list(dict.fromkeys(names))[:4]:
            measured = self._measure([name])
            if measured.get('builds'):
                box = boxes[name] = measured['box_mm']
                out.append(f'{name} x {box[0]:g} to {box[3]:g}, y {box[1]:g} to {box[4]:g}, z {box[2]:g} to {box[5]:g}')
        if not out:
            return ''
        # Said outright when a body does not reach the first (the target): fourth round, the cutter-beside-the-body stops stayed with
        # the boxes shown, as the model did not compare them.
        apart = [_apart(name, box, *next(iter(boxes.items()))) for name, box in list(boxes.items())[1:]]
        return 'Where the bodies it used are: ' + '; '.join(out) + '.' + ''.join(f' {line}' for line in apart if line)

    def _change(self, call: dict, contract: dict | None) -> tuple[list[str], dict | None]:
        """An earlier step called again under its own name: the steps done are applied again from nothing with that call in its place.
        Undone, with why, if the part then does not build."""
        from mtstudio.harness.part_spec import kernel_reason
        if contract is None:
            return [f'{call.get("class")} cannot change {call["name"]} here.'], None
        problems = cs.check_requires(call, contract)
        if problems:
            return problems, None
        position = next(number for number, written in enumerate(self.written) if written['name'] == call['name'])
        old = self.written[position]
        calls = [*self.written[:position], *self._extra_calls, {**call, **({'part': old['part']} if old.get('part') else {})}, *self.written[position + 1:]]
        saved = (self.part, self.named, self.written)
        try:
            self.replay(calls)
            if not self.part.part:        # nothing solid yet (a sketch changed): its file built with its first output
                first = next(name for name, ref in self.part.refs.items() if ref.split('.')[0] == call['name'])
                problems = self._builds(first)
                if problems:
                    raise ValueError(problems[0])
            measured = self._measure() if self.part.part else {'builds': True}
            problems = [] if measured.get('builds') else [f'With {call["name"]} changed the part does not build: {kernel_reason([measured.get("error") or ""])}']
        except (ValueError, KeyError, cs.SchemaError) as error:
            problems, measured = [f'With {call["name"]} changed, the steps after it no longer fit: {error}'], None
        if problems:
            self.part, self.named, self.written = saved
            return problems, measured
        self._changed = call['name']
        return [], measured

    def _log(self, row, call, usage, measured, tries):
        if not self.log_path:
            return
        record = {'at': time.strftime('%Y-%m-%dT%H:%M:%S'), 'step': row['do'], 'call': call, 'model': usage.get('model'), 'tries': tries,
                  'volume_mm3': (measured or {}).get('volume_mm3'), 'bodies': (measured or {}).get('bodies'), 'holes': len((measured or {}).get('holes') or [])}
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with self.log_path.open('a', encoding='utf-8') as handle:
            handle.write(json.dumps(record) + '\n')

    def _qualified(self, name: str) -> str:
        try:
            return cs.contract(name, self.root)['class']
        except cs.SchemaError:
            return name

    def _builds(self, name: str) -> list[str]:
        """A step that makes no solid (a profile, a plane, a point): its file built with it as the output; the errors that come back."""
        from mtstudio.harness.part_spec import kernel_reason
        from mtstudio.studio.studio_library_workspace import evaluate_library_workspace
        target = self.root / self.source_path
        target.parent.mkdir(parents=True, exist_ok=True)
        source = self.part.source([name])
        target.write_text(source, encoding='utf-8', newline='\n')
        try:
            result = evaluate_library_workspace(self.root, {'source_path': self.source_path, 'source': source})
        except Exception as error:   # noqa: BLE001  (a file that does not build is the answer)
            return [f'It does not build: {kernel_reason([str(error)])}']
        errors = [str(row) for row in result.get('warnings', []) if 'error' in str(row).lower() or str(row).startswith('Not built')]
        return [f'It does not build: {kernel_reason(errors)}'] if errors else []

    def _before(self, call: dict, contract: dict) -> dict | None:
        """What the step changes, measured before it: the solid its first solid input names (a cut's target, a move's solid). None for a
        step that starts a new solid."""
        for entry in contract['inputs']:
            value = call['inputs'].get(entry['name'])
            if entry['item'] == 'Solid' and not entry['list'] and isinstance(value, str) and self.part.kinds.get(value) == 'Solid':
                return self._measure([value])
        targets = call['inputs'].get('targets')      # a solid maker with operation join / cut / intersect changes its first target
        if (call['inputs'].get('operation') in ('join', 'cut', 'intersect') and isinstance(targets, list) and targets
                and isinstance(targets[0], str) and self.part.kinds.get(targets[0]) == 'Solid'):
            return self._measure([targets[0]])
        return None

    def _check(self, contract: dict, row: dict, before: dict | None) -> tuple[list[str], dict]:
        from mtstudio.harness.part_spec import kernel_reason
        made = self.part.calls[-1]['name']
        if not any(output['type'] == 'Solid' for output in contract['outputs']):
            first = next(name for name, ref in self.part.refs.items() if ref.split('.')[0] == made)
            return self._builds(first), None
        solids = [row for row in contract['outputs'] if row['type'] == 'Solid']
        made_solid = made if len(contract['outputs']) == 1 else f'{made}.{solids[0]["name"]}'
        owner = self.part.sub_of(made_solid) or 'main'
        measured = self._measure([made_solid])                    # this step's sub-part alone: its own test
        if not measured.get('builds'):
            return [f'It does not build: {kernel_reason([measured.get("error") or ""])}'], measured
        from mtstudio.harness import class_facts
        effects = class_facts.facts(contract, self.part.calls[-1]).get('effects') or cs.rules(contract)['effects']
        started = before is None or not any(value in self.part.refs and self.part.kinds.get(value) == 'Solid'
                                             for value in _flat(self.part.calls[-1]['inputs']) if isinstance(value, str))
        problems = cs.check_effects(effects, None if started else before, measured)
        what = 'The part' if made_solid == self.part.part else f'Sub-part {owner}'
        size = stated_size(self.features, getattr(self, 'description', ''))
        if not problems and size and made_solid == self.part.part and measured.get('box_mm'):
            # page 20, step 2.2: the commonest miss was the wrong overall size, found only at the end. The part (not a cutter or a piece
            # still to join) is never larger than the finished size the description states, so a step that makes it larger is refused here.
            box = measured['box_mm']
            got = [box[3] - box[0], box[4] - box[1], box[5] - box[2]]
            over = larger_than(got, size)
            if over and getattr(self, '_attempt', 0):
                # the retry kept the size: the feature list may have read the description wrong (a base plate's size given as the whole
                # part's). It passes, and the later steps are told.
                self._pending.append(f'the part is {" x ".join(f"{v:g}" for v in got)} mm, larger than the stated {" x ".join(f"{v:g}" for v in size)} mm')
            elif over:
                problems = [f'{what} is now {" x ".join(f"{v:g}" for v in got)} mm (x, y, z), larger than the finished part the description '
                            f'states ({" x ".join(f"{v:g}" for v in size)} mm): ' + '; '.join(over) + '. Give this step the sizes and place '
                            'that keep the part within it.']
        # The plan's numbers are for the whole part, and they are the model's own guess, not a test: in the first runs a wrong guess (the
        # hole tool's size given as the part's) stopped 6 of 23 correct parts. So they are warnings: the step passes, and the next steps
        # are told how the part differs. Checked only while the part is one piece (a wall still to join and a drill look the same).
        if (row.get('size_mm') or row.get('holes') is not None) and len(self.part.subs) == 1 and not problems:
            whole = measured
            if whole.get('builds') and row.get('size_mm'):
                box = whole['box_mm']
                got = [box[3] - box[0], box[4] - box[1], box[5] - box[2]]
                if any(abs(a - b) > SIZE_TOLERANCE for a, b in zip(got, row['size_mm'])):
                    self._pending.append(f'the part is {got[0]:g} x {got[1]:g} x {got[2]:g} mm (x, y, z); the plan said '
                                         f'{" x ".join(f"{v:g}" for v in row["size_mm"])}')
            if whole.get('builds') and row.get('holes') is not None and len(whole['holes']) != row['holes']:
                self._pending.append(f'the part has {len(whole["holes"])} round holes; the plan said {row["holes"]}')
        return problems, measured

    def replay(self, calls: list[dict]) -> str:
        """The calls as the model wrote them, applied again from nothing, each name and placement resolved on the part as it is then:
        the MT that comes out (page 17's rule: the recorded calls rebuild the same part)."""
        self.part, self.named, self.written = Part(self.part.class_name), {'faces': [], 'edges': []}, []
        for call in calls:
            contract = cs.contract(call['class'], self.root)
            resolved, extra = self._resolve(call)
            self.part.add(resolved, contract, extra, call.get('part') or 'main')
            self._comment_before(call, call.get('placed', ''))       # the relations a step was placed by (page 22)
            self.written.append(call)
            self._rename()
        return self.part.source()

    def run(self, description: str) -> dict:
        started = time.monotonic()
        self.description = description
        try:
            if self.use_features:
                self.features = self.extract(description)
            plan = self.plan(description)
        except Stopped:
            return self._result('stopped', 'Stopped.', started, [])
        except ValueError as error:
            return self._result('no_plan', str(error), started, [])
        self.on_event({'type': 'plan', 'plan': plan})
        results, replans, index = [], 0, 0
        reviews, reviewed, saved = 0, None, None     # the review: the plan's length when it ran, and the part as it was then
        while index < len(plan['steps']):
            try:
                result = self.step(description, plan, index)
            except Stopped:
                return self._result('stopped', 'Stopped.', started, results, plan)
            results.append(result)
            if not result['ok'] and reviewed is not None and index >= reviewed:
                # a step the review asked for failed: the part goes back to what it was before the review, which built
                self.part, self.named, self.written, self.notes = saved
                self.notes.append(f'The review asked for "{plan["steps"][index]["do"]}" and it failed: {"; ".join(result["problems"][:2])}')
                plan = {**plan, 'steps': plan['steps'][:reviewed]}
                break
            if not result['ok']:
                # tried twice: the rest of the plan is written again another way, at most REPLANS times; then the person is asked.
                # The run never loops: every replan is counted, and a step that keeps failing ends it.
                rest = None
                if replans < REPLANS:
                    try:
                        rest = self.replan(description, plan, index, result['problems'])
                    except Stopped:
                        return self._result('stopped', 'Stopped.', started, results, plan)
                    except ValueError:
                        rest = None
                if not rest:
                    return self._result('asked', f'Step {index + 1} ({plan["steps"][index]["do"]}) failed twice: ' + '; '.join(result['problems'][:3]),
                                        started, results, plan)
                replans += 1
                plan = {**plan, 'steps': (plan['steps'][:index] + rest)[:MAX_STEPS]}
                self.on_event({'type': 'plan', 'plan': plan, 'replan': index})
                continue
            index += 1
            if index == len(plan['steps']) and reviews < REVIEWS:
                # The plan is done: the part is checked against the description, feature by feature, and what is missing comes back as
                # steps (fourth round: most parts that built and failed had left a cut, a hole or a join out). Once, and undone if it fails.
                reviews += 1
                differs = self.differences() if self.features else None
                if differs == []:
                    # the part has every listed feature and the size: nothing to review (fifth runs: the review's own judgement
                    # found something "missing" on parts that had it, and never made a part pass)
                    self.telemetry.append({'what': 'review skipped', 'pass': True, 'problems': []})
                    continue
                try:
                    missing = self.review(description, plan, differs)
                except Stopped:
                    return self._result('stopped', 'Stopped.', started, results, plan)
                except ValueError:
                    missing = []
                if missing:
                    saved = (copy.deepcopy(self.part), copy.deepcopy(self.named), list(self.written), list(self.notes))
                    reviewed = len(plan['steps'])
                    plan = {**plan, 'steps': plan['steps'] + missing[:REVIEW_STEPS]}
                    self.on_event({'type': 'plan', 'plan': plan, 'review': reviewed})
        if reviewed is not None and len(plan['steps']) > reviewed:
            why = self._review_worse(saved[0])
            if why:
                # Every step the review asked for built, and the part is worse (fourth round: a review of 6 steps rebuilt the part beside
                # the old one and the new pieces became the output; 1.12 went from 1.8 % to 100 % off). The part goes back.
                self.part, self.named, self.written, self.notes = saved
                self.notes.append(f'The review\'s steps were undone: {why}')
                self.telemetry.append({'what': 'review undone', 'pass': False, 'problems': [why]})
                self.on_event({'type': 'plan', 'plan': {**plan, 'steps': plan['steps'][:reviewed]}, 'review_undone': why})
                plan = {**plan, 'steps': plan['steps'][:reviewed]}
        self._drop_unused()
        final = self._measure()
        status = 'built' if final.get('builds') and final.get('bodies') == 1 else 'built_with_issues'
        return self._result(status, '' if status == 'built' else 'The finished part is not one solid.', started, results, plan)

    def extract(self, description: str) -> dict | None:
        """The description as a feature list: each hole group (count, diameter, axis), slot, pocket, boss... and the whole size. None
        when the answer does not fit (the run goes on without it, as before)."""
        messages = [{'role': 'system', 'content': RULES},
                    {'role': 'user', 'content': f'The part:\n{description}\n\nList its features as the description gives them: every hole group (how many, '
                                                'the diameter, the direction it is drilled: z is down from the top), slot, pocket, boss, rib, lug, flange, '
                                                'cut, fillet and chamfer, one entry per group of the same feature, and the whole size along x, y, z when it '
                                                'is given. Only what the description says; nothing about how to build it. '
                                                'Answer {"size_mm": [x, y, z], "features": [{"kind": "hole", "count": 4, "diameter_mm": 9, "axis": "z", '
                                                '"what": "through the base plate, 10 mm in from each corner"}]}.'}]
        value, usage = self._ask(messages, FEATURES_SCHEMA, 'features')
        errors = ['The answer holds no JSON object.'] if value is None else cs.validate(value, FEATURES_SCHEMA, 'the features')
        self.telemetry.append({**usage, 'pass': not errors, 'problems': errors[:4], 'features': value if not errors else None})
        return None if errors else value

    def _feature_list(self) -> str:
        rows = []
        for item in (self.features or {}).get('features') or []:
            size = f' diameter {item["diameter_mm"]:g} mm' if item.get('diameter_mm') else ''
            axis = f' along {item["axis"]}' if item.get('axis') and item['axis'] != 'unknown' else ''
            rows.append(f'- {item["count"]} x {item["kind"]}{size}{axis}' + (f': {item["what"]}' if item.get('what') else ''))
        size = stated_size(self.features, getattr(self, 'description', ''))     # a size the description does not state is not listed (page 20, 2.4)
        return '\n'.join(rows + ([f'- the whole part {" x ".join(f"{v:g}" for v in size)} mm (x, y, z)'] if size else []))

    def differences(self) -> list[str]:
        """Where the built part differs from the feature list, said as facts: the size, each hole group's count, diameter and axis, one
        body. Only what can be measured; a slot or a lug is the review's to judge."""
        part = self.part.part
        measured = self._measure([part]) if part else {}
        if not measured.get('builds'):
            return ['the part does not build']
        out = []
        if measured.get('bodies') != 1:
            out.append(f'the part is {measured.get("bodies")} separate solids, not one')
        size = stated_size(self.features, getattr(self, 'description', ''))     # only a stated size is compared (page 20, step 2.4)
        if size:
            box = measured['box_mm']
            got = [box[3] - box[0], box[4] - box[1], box[5] - box[2]]
            if any(abs(a - b) > SIZE_MM for a, b in zip(sorted(got), sorted(size))):
                out.append(f'the part is {" x ".join(f"{v:g}" for v in got)} mm; the description says {" x ".join(f"{v:g}" for v in size)} mm')
        holes = list(measured.get('holes') or [])
        for item in (self.features or {}).get('features') or []:
            if item['kind'] != 'hole' or not item.get('diameter_mm'):
                continue
            axis = item.get('axis') if item.get('axis') in ('x', 'y', 'z') else None
            fits = [hole for hole in holes if abs(hole['diameter_mm'] - item['diameter_mm']) <= HOLE_MM
                    and (axis is None or _axis_letter(hole['axis']) == axis)]
            if len(fits) < item['count']:
                where = f' along {axis}' if axis else ''
                others = ', '.join(sorted({f'{hole["diameter_mm"]:g} mm along {_axis_letter(hole["axis"])}' for hole in holes if hole not in fits})) or 'none'
                out.append(f'the description has {item["count"]} round holes of {item["diameter_mm"]:g} mm{where}'
                           + (f' ({item["what"]})' if item.get('what') else '') + f'; the part has {len(fits)} (its other holes: {others})')
            for hole in fits[:item['count']]:
                holes.remove(hole)
        return out

    def review(self, description: str, plan: dict, differs: list | None = None) -> list[dict]:
        """The built part against the description: what it measures, its holes one by one, the pieces never joined or cut. The model
        lists the features the part is missing or has wrong as steps; an empty list when it has them all."""
        part = self.part.part
        shown = self._measure([part]) if part else None
        holes = '\n'.join(f'- diameter {hole["diameter_mm"]:g} mm, axis {_axis_word(hole["axis"])}, through ' +
                          ', '.join(f'{axis} {value:g}' for axis, value, way in zip('xyz', hole['at_mm'], hole['axis']) if abs(way) < 0.5)
                          for hole in ((shown or {}).get('holes') or [])[:16]) or '- none'
        loose = [name for name in self.part.pieces
                 if not any(name in [value for value in _flat(call['inputs']) if isinstance(value, str)] for call in self.part.calls)]
        done = '\n'.join(f'{number}. {step["do"]}' for number, step in enumerate(plan['steps'], 1))
        messages = [{'role': 'system', 'content': RULES},
                    {'role': 'user', 'content': f'The part:\n{description}\n\nThe steps done:\n{done}\n\n{self.part.report(shown)}\n'
                                                f'Its round holes:\n{holes}\n'
                                                + (f'Pieces made and never joined or cut with (they are left out of the part): {", ".join(loose)}\n' if loose else '')
                                                + ('Measured against the description, the part differs (these are facts, not guesses):\n'
                                                   + ''.join(f'- {line}\n' for line in differs) + 'Put these right first.\n' if differs else '')
                                                + '\nCheck the part against the description, feature by feature: every hole (its size, how many, where), slot, '
                                                'pocket, cut, step, lug, boss, rib, flange and join it names, and the overall size. List as steps the features the '
                                                'part is MISSING or has wrong, each ONE operation, in building order, said from the faces of the part as built. '
                                                'Do not repeat what is done and right. When the part has everything, answer {"steps": []}. '
                                                + (f'{ROLE_WORDS} Answer {{"steps": [{{"do": "...", "role": "feature", "use": "Class"}}]}}.' if self.implicit
                                                   else 'Answer {"steps": [{"do": "...", "use": "Class"}]}.')}]
        value, usage = self._ask(messages, plan_with_role(REVIEW_SCHEMA) if self.implicit else REVIEW_SCHEMA, 'review')
        errors = ['The answer holds no JSON object.'] if value is None else cs.validate(value, REVIEW_SCHEMA, 'the review')
        self.telemetry.append({**usage, 'pass': not errors, 'problems': errors[:4], 'missing': len((value or {}).get('steps') or [])})
        if errors:
            raise ValueError('The review does not fit: ' + '; '.join(errors[:3]))
        return value['steps']

    def _review_worse(self, old: 'Part') -> str:
        """Why the part after the review's steps is worse than the part before them, or '' when it is not: the part must be built from
        the old part (the review adds to it, it does not start another), and it must keep at least REVIEW_KEEP of its volume (a cut or a
        hole takes a little; a part that loses half of itself was replaced)."""
        before, after = old.part, self.part.part
        if not before or not after:
            return ''
        if before.split('.')[0] not in self.part.history(after):
            return f'the part became {after}, which is not made from the part {before} as it was before the review'
        saved_part, self.part = self.part, old
        try:
            was = self._measure([before])
        finally:
            self.part = saved_part
        now = self._measure([after])
        if was.get('builds') and now.get('builds') and (now.get('volume_mm3') or 0) < REVIEW_KEEP * (was.get('volume_mm3') or 0):
            return (f'the part went from {was["volume_mm3"]:g} to {now["volume_mm3"]:g} mm3; the review\'s steps should add a feature, '
                    f'not take away most of the part')
        return ''

    def _drop_unused(self):
        """Pieces nothing used are left out of the finished part: a cutter made for a hole that was then drilled another way (first runs,
        1.1). Every piece no step used is left out of the outputs (its lines stay in the file), and the result names each one, so a wall
        that was never joined is reported, not hidden."""
        part = self.part.part
        for sub in list(self.part.subs):
            name = self.part.subs[sub]
            if name == part:
                continue
            used = any(name in [value for value in _flat(call['inputs']) if isinstance(value, str)] for call in self.part.calls)
            if used:
                continue
            del self.part.subs[sub]
            self.dropped.append(name)

    def _result(self, status, message, started, results, plan=None) -> dict:
        self._measure() if self.part.calls else None   # the file holds the part as far as it got
        if self.dropped and status in ('built', 'built_with_issues'):
            message = (message + ' ' if message else '') + f'Left out, as nothing used them: {", ".join(self.dropped)}.'
        return {'status': status, 'message': message, 'seconds': round(time.monotonic() - started, 1), 'plan': plan, 'steps': results,
                'calls': self.part.calls, 'written': self.written, 'warnings': list(self.notes), 'dropped': list(self.dropped),
                'placements': list(self.placements),
                'names': {'faces': [row['name'] for row in self.named['faces']], 'edges': [row['name'] for row in self.named['edges']]}, 'source': self.part.source() if self.part.calls else '', 'telemetry': self.telemetry}
