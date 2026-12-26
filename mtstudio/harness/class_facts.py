"""What each class returns, what it must change, which way it works, what its inputs mean and the rules between them (docs/harness/18
phase 1, docs/harness/19 item 3).

The knowledge is the class's own and lives beside it, in a companion file next to the class file (HoleSolid.mt -> HoleSolid.knowledge), so
the class file stays what the language and the kernel read. The class contract reads both (`class_schema.contract(...)['facts']`):

    knowledge Geometry.Operations.HoleSolid {
      returns "changed";                                    the solid it is given, changed; or "new", a separate body
      effects "volume down, bodies same, holes more";       what a call must change (the step check)
      works "drills straight down (-Z) only, ...";          which way it works
      notFor "a hole on a side face: use CylinderAt ...";   what it is misused for, and what to use (one line each)
      aliases { "drill"; "bore"; }                          other words people use for it (the class finder)
      input z "the height of the top face at x, y";         what an input means (the call's schema and the cards)
      needs "direction=face: solid, at";                    rules between inputs, checked before a call is built (see RULE_KINDS)
    }

The same fields may also stand in the class's own about block (an older place); the companion wins where both say a thing.
One source for three readers: the step agent's cards and step checks, the feature registry (a class record's `detail.facts`) and so the
helper's knowledge graph. A class that says nothing gets derived facts: what it returns from its inputs and outputs, what it must change
from the name rules in class_schema.rules. An `operation` input (join / cut / intersect) changes both, for any class that has one.
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from mtstudio.language.path_scope import mt_files

LIBRARY = Path(__file__).resolve().parents[2] / 'model_library'
NOT_GEOMETRY = ('Geometry.Operations.AssignMaterial', 'Geometry.Operations.SetProperty')
FIELD = re.compile(r'\b(returns|effects|works|notFor|leaves|frames)\s+"((?:[^"\\]|\\.)*)"\s*;')
BY_OPERATION = {'join': {'returns': 'changed', 'effects': {'volume': 'up', 'bodies': 'one'}},
                'cut': {'returns': 'changed', 'effects': {'volume': 'down', 'bodies': 'same'}},
                'intersect': {'returns': 'changed', 'effects': {'volume': 'down'}}}


STRING = re.compile(r'"(?:[^"\\]|\\.)*"')
BLOCK_START = re.compile(r'\b(?:about|naturalLanguage|knowledge(?:\s+[A-Za-z_][\w.]*)?)\s*\{')
SUFFIX = '.knowledge'


def block(text: str) -> str | None:
    """The inside of the file's about block, found by matching braces (braces inside strings do not count), or None."""
    found = BLOCK_START.search(text)
    if not found:
        return None
    depth, at = 0, found.end() - 1
    while at < len(text):
        char = text[at]
        if char == '"':
            at += 1
            while at < len(text) and text[at] != '"':
                at += 2 if text[at] == '\\' else 1
        elif char == '{':
            depth += 1
        elif char == '}':
            depth -= 1
            if depth == 0:
                return text[found.end():at]
        at += 1
    return None                 # an unclosed block states nothing


def field_names(body: str) -> list[str]:
    """The name each statement of an about block starts with (`summary "...";` -> summary), in order."""
    names, depth, start = [], 0, True     # only the block's own statements: `concepts { A.B; }` is one statement, concepts
    for token in re.finditer(r'[A-Za-z_][\w.]*|[{};]', STRING.sub('""', body)):
        word = token.group(0)
        if word == '{':
            depth += 1
        elif word == '}':
            depth -= 1
            start = depth == 0
        elif word == ';':
            start = depth == 0
        elif start and depth == 0:
            names.append(word)
            start = False
    return names


def aliases(text: str) -> list[str]:
    """The other words people use for the class (`aliases { "hollow out"; "shell"; }` in its about block): the finder reads them."""
    body = block(text)
    found = re.search(r'\baliases\s*\{((?:[^{}"]|"(?:[^"\\]|\\.)*")*)\}', body or '')
    return [value.replace('\\"', '"') for value in re.findall(r'"((?:[^"\\]|\\.)*)"', found.group(1))] if found else []


# the fields an about block may have: what people read (summary, useWhen, concepts, aliases) and the facts read here
KNOWN_FIELDS = frozenset({'summary', 'useWhen', 'concepts', 'aliases', 'returns', 'effects', 'works', 'notFor', 'input',
                          'needs', 'atMostOne', 'distinct', 'nonzero', 'anyNonzero', 'source',   # RULE_KINDS, and who wrote a draft
                          'object', 'level', 'instanceOf',   # a document or a drawing: what it is about
                          'shows',
                          'leaves', 'frames'})   # a joint: the motion it leaves, and how its frames are given (skills/assembly-mating)   # how the Studio Browser shows the class where the worked-out way is wrong (studio/class_presentation.py)


def unknown_fields(text: str) -> list[str]:
    """Field names in the file's about block that nothing reads (a misspelt `retruns` is one): a test lists them."""
    body = block(text)
    return [name for name in field_names(body) if name not in KNOWN_FIELDS] if body is not None else []


def parse(text: str) -> dict:
    """The facts a class file's about block states: {returns, effects: {volume, bodies, holes}, direction, misuse: [{when, say}]}.
    Only the block itself is read, so a word in a later section is never taken for a fact."""
    body = block(text)
    if body is None:
        return {}
    out: dict = {}
    for key, value in FIELD.findall(_top_level(body)):
        value = value.replace('\\"', '"')
        if key == 'returns':
            out['returns'] = value
        elif key == 'effects':
            out['effects'] = dict(part.strip().split(None, 1) for part in value.split(',') if len(part.strip().split(None, 1)) == 2)
        elif key == 'works':
            out['direction'] = value
        elif key in ('leaves', 'frames'):        # a joint's mating facts: what motion it leaves, how its frames are given
            out.setdefault('mate', {})[key] = value
        else:
            when, _, say = value.partition(': ')
            out.setdefault('misuse', []).append({'when': when, 'say': say})
    for name, value in INPUT.findall(_top_level(body)):
        out.setdefault('about', {})[name] = value.replace('\\"', '"')
    for kind, value in RULE.findall(_top_level(body)):
        out.setdefault('rules', []).append(rule(kind, value.replace('\\"', '"')))
    return out


# ---- what an input means, and the rules between inputs (docs/harness/19, item 3) ------------------------------------------------------
# In the about block, one line each, read by the contract and checked before a call is built:
#     input z "the height of the top face at x, y: the hole goes down from here";
#     needs "direction=face: solid, at";          when direction is face, solid and at must be given ("always: a | b": one of a or b)
#     atMostOne "radius, diameter";               not both
#     distinct "target, tool";                    not the same thing twice
#     nonzero "sizeX, sizeY, sizeZ";              a number given must not be zero
#     anyNonzero "direction=vector: dx, dy, dz";  not all zero (defaults count)
INPUT = re.compile(r'\binput\s+([A-Za-z_]\w*)\s+"((?:[^"\\]|\\.)*)"\s*;')
RULE_KINDS = ('needs', 'atMostOne', 'distinct', 'nonzero', 'anyNonzero')
RULE = re.compile(r'\b(' + '|'.join(RULE_KINDS) + r')\s+"((?:[^"\\]|\\.)*)"\s*;')


def _top_level(body: str) -> str:
    """The block without its nested blocks (concepts, aliases), so a word inside them is never read as a field."""
    out, depth, at = [], 0, 0
    while at < len(body):
        char = body[at]
        if char == '"':
            end = at + 1
            while end < len(body) and body[end] != '"':
                end += 2 if body[end] == '\\' else 1
            if depth == 0:
                out.append(body[at:end + 1])
            at = end + 1
            continue
        depth += char == '{'
        if depth == 0:
            out.append(char)
        depth -= char == '}'
        at += 1
    return ''.join(out)


def rule(kind: str, text: str) -> dict:
    """`needs "direction=face: solid, at"` -> {kind, when: {input, equals}, items: [['solid'], ['at']], text}. An item `a | b` is a choice."""
    condition, _, items = text.rpartition(':') if ':' in text else ('', '', text)
    when = None
    if condition.strip() and condition.strip() != 'always':
        name, _, equals = condition.strip().partition('=')
        when = {'input': name.strip(), 'equals': [value.strip().strip('"') for value in equals.split('|')] if equals else None}
    return {'kind': kind, 'when': when, 'items': [[name.strip() for name in item.split('|') if name.strip()] for item in items.split(',') if item.strip()],
            'text': f'{kind} "{text}"'}


def facts(contract: dict, call: dict | None = None) -> dict:
    """The class's facts, for this call when one is given. Keys: returns, effects, direction, misuse, mate (a joint's leaves and frames) (each may be missing), and written
    (False when nothing is stated in the class and the facts are derived)."""
    from mtstudio.harness import class_schema as cs
    own = {key: value for key, value in (contract.get('facts') or {}).items() if key in ('returns', 'effects', 'direction', 'misuse', 'mate')}
    guessed = {'returns': _derived_returns(contract), 'effects': cs.rules(contract)['effects']}
    seen = measured(contract['class'])            # what it did in the library's own models, where it states nothing (item 5)
    # (the volume against the body it was given says something only when the result IS that body changed, or when it keeps the volume:
    # a weld bead or a mirror image is a new body, and its volume is not a change of the one it was given)
    if seen.get('volume') and (seen.get('returns') == 'changed' or seen['volume'] == 'same'):
        guessed['effects'] = {**guessed['effects'], 'volume': seen['volume']}
    if seen.get('returns'):
        guessed['returns'] = seen['returns']
    out = {**guessed, **own, 'written': bool(own), 'measured': bool(seen)}
    operation = ((call or {}).get('inputs') or {}).get('operation')
    if operation in BY_OPERATION and any(entry['name'] == 'operation' for entry in contract['inputs']):
        out.update(BY_OPERATION[operation])
    # a class that joins its copies only when asked (a pattern, a mirror with `join`): left unjoined, the copies are separate bodies by
    # design, a grid of 64 pocket cutters for one cut (docs/harness/21: the board's pattern step was refused as "64 separate solids")
    if (any(entry['name'] == 'join' for entry in contract['inputs']) and not ((call or {}).get('inputs') or {}).get('join')
            and (out.get('effects') or {}).get('bodies') == 'one'):
        out['effects'] = {**out['effects'], 'bodies': 'any'}
    return out


MEASURED = Path(__file__).resolve().parents[2] / 'docs' / 'feature_registry' / 'measured_facts.json'
PROBED = MEASURED.with_name('class_probes.json')          # each class built on the test fixtures (tools/probe_classes.py, page 20 step 3.2)
CLEAR = 1.0          # a measured fact is used only when every one of a class's real calls agrees (at least 3): the step check refuses on it


@lru_cache(maxsize=1)
def _measured_file() -> dict:
    import json
    try:
        return json.loads(MEASURED.read_text(encoding='utf-8')).get('classes') or {}
    except (OSError, ValueError):
        return {}


@lru_cache(maxsize=1)
def _probed_file() -> dict:
    import json
    try:
        return json.loads(PROBED.read_text(encoding='utf-8')).get('classes') or {}
    except (OSError, ValueError):
        return {}


def measured(qualified: str, probe: bool = True) -> dict:
    """{volume: up/down/same, returns: changed/new} as the class did them in the library's models (tools/measure_class_facts.py), where
    they are clear; {} when it was not measured or its calls disagree (a TranslateSolid keeps the volume, a Boolean may add or remove).
    The probe on the test fixtures is one call more, and enough alone: it is a call made to show the class (tools/probe_classes.py)."""
    row = _measured_file().get(qualified) or {}
    probe = ((_probed_file().get(qualified) or {}).get('facts') or {}) if probe else {}
    out = {}
    for key in ('volume', 'returns'):
        counts = dict(row.get(key) or {})
        if probe.get(key):
            counts[probe[key]] = counts.get(probe[key], 0) + 1
        total = sum(counts.values())
        if total >= 3 or (probe.get(key) and total):
            best, count = max(counts.items(), key=lambda item: item[1])
            if count / total >= CLEAR:
                out[key] = best
    return out


def companion(path) -> Path:
    """The class's knowledge file: HoleSolid.mt -> HoleSolid.knowledge, beside it."""
    return Path(path).with_suffix(SUFFIX)


def companion_text(path) -> str:
    try:
        return companion(path).read_text(encoding='utf-8-sig')
    except OSError:
        return ''


def merge(own: dict, beside: dict) -> dict:
    """The class file's facts with its companion's on top: a single value from the companion wins; lists and meanings add up."""
    out = {**own, **{key: value for key, value in beside.items() if key not in ('misuse', 'rules', 'about')}}
    for key in ('misuse', 'rules'):
        if own.get(key) or beside.get(key):
            out[key] = [*(own.get(key) or []), *(beside.get(key) or [])]
    if own.get('about') or beside.get('about'):
        out['about'] = {**(own.get('about') or {}), **(beside.get('about') or {})}
    return out


def of(qualified: str, library=None) -> dict | None:
    """The facts a class states, by its name (for the registry and the helper), or None."""
    from mtstudio.harness import class_schema as cs
    try:
        return dict(cs.contract(qualified, library or LIBRARY).get('facts') or {}) or None
    except Exception:          # noqa: BLE001  (a class the contract cannot read states nothing)
        return None


def _derived_returns(contract: dict) -> str:
    """'changed' when a required Solid input goes in and a Solid comes out (a hole, a fillet, a move); 'new' otherwise."""
    solid_in = any(entry['item'] == 'Solid' and entry['required'] and not entry['list'] for entry in contract['inputs'])
    solid_out = any(row['type'] == 'Solid' for row in contract['outputs'])
    return 'changed' if solid_in and solid_out else 'new'


def card_lines(contract: dict) -> list[str]:
    """The lines a class's card adds: which way it works, what it returns, and each misuse with what to do."""
    found = facts(contract)
    lines = []
    if found.get('direction'):
        lines.append(f"  works: {found['direction']}")
    if found.get('written') and any(row['type'] == 'Solid' for row in contract['outputs']):
        lines.append('  returns: ' + ('the solid it is given, changed (not a cutter: use its output as the part)' if found.get('returns') == 'changed'
                                       else 'a new, separate body'))
    for key in ('leaves', 'frames'):            # a joint's mating facts
        if (found.get('mate') or {}).get(key):
            lines.append(f"  {key}: {found['mate'][key]}")
    for row in found.get('misuse') or []:
        lines.append(f"  not for: {row['when']}: {row['say']}")
    after = [(name, count) for name, count in usually_next(contract['class'], LIBRARY, keep=6) if name not in NOT_GEOMETRY][:3]
    if after:
        lines.append('  in the library its output usually goes to: ' + ', '.join(f"{name.rsplit('.', 1)[-1]} ({count})" for name, count in after))
    return lines



# ---- how classes are used together (docs/harness/18, phase 5) ------------------------------------------------------------------------
MODULE = re.compile(r'^\s*module\s+([A-Za-z_][\w.]*)\s+([A-Za-z_]\w*)\s*;', re.M)
BINDING = re.compile(r'^\s*([A-Za-z_]\w*)\.\w+\s*=\s*\[?\s*([A-Za-z_]\w*)\.\w+', re.M)


@lru_cache(maxsize=4)
def _committed(library: str):
    """The .mt files git tracks under the library, or None outside a git checkout: how classes are used is read from committed models only,
    as the registry's examples are (someone's work in progress is not the library), so every checkout counts the same."""
    import subprocess
    try:
        done = subprocess.run(['git', 'ls-files', '-z', '--', '*.mt'], cwd=library, capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode != 0:
        return None
    return frozenset((Path(library) / name).resolve() for name in done.stdout.decode('utf-8', 'replace').split(chr(0)) if name)


@lru_cache(maxsize=4)
def feeds(library: str) -> dict:
    """{class A: {class B: n}}: in the library's own models, how often an output of a class A module is bound to an input of a class B
    module (`b.solid = a.solid;`). What usually comes after a class, read from real use, so it cannot drift from the library."""
    out: dict = {}
    committed = _committed(str(Path(library)))
    for path in mt_files(Path(library)):
        if any(part in {'old', '.test-tmp', '_StepBuild'} for part in path.parts) or (committed is not None and path.resolve() not in committed):
            continue
        try:
            text = path.read_text(encoding='utf-8', errors='replace')
        except OSError:
            continue
        modules = {name: kind for kind, name in MODULE.findall(text)}
        for later, earlier in BINDING.findall(text):
            a, b = modules.get(earlier), modules.get(later)
            if a and b:
                out.setdefault(a, {})
                out[a][b] = out[a].get(b, 0) + 1
    return out


PORT_BINDING = re.compile(r'^\s*([A-Za-z_]\w*)\.(\w+)\s*=\s*\[?\s*([A-Za-z_]\w*)\.(\w+)', re.M)


@lru_cache(maxsize=4)
def feeds_by_port(library: str) -> dict:
    """{(class A, class B): {(A's output, B's input): n}}: which output goes into which input, as the library's models bind them."""
    out: dict = {}
    committed = _committed(str(Path(library)))
    for path in mt_files(Path(library)):
        if any(part in {'old', '.test-tmp', '_StepBuild'} for part in path.parts) or (committed is not None and path.resolve() not in committed):
            continue
        try:
            text = path.read_text(encoding='utf-8', errors='replace')
        except OSError:
            continue
        modules = {name: kind for kind, name in MODULE.findall(text)}
        for later, port_in, earlier, port_out in PORT_BINDING.findall(text):
            a, b = modules.get(earlier), modules.get(later)
            if a and b:
                pair = out.setdefault((a, b), {})
                pair[(port_out, port_in)] = pair.get((port_out, port_in), 0) + 1
    return out


def usually_next(qualified: str, library, keep: int = 4, least: int = 2) -> list[tuple[str, int]]:
    """The classes that most often take this class's output in the library, with how often (at least `least` times)."""
    rows = feeds(str(Path(library)))
    return [(name, count) for name, count in sorted((rows.get(qualified) or {}).items(), key=lambda item: -item[1]) if count >= least][:keep]
