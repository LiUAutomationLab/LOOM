"""The document vocabulary, read from the classes in Standard Library/Documents (docs/proposals/LIBRARY_ROOTS.md section 3).

The parser keeps the grammar of each block keyword (how a `requirement` or a `table` is written). Which class a keyword is
the short form of, which profiles exist, and which document types exist are read from the library classes:

- a block class names its keyword in its descriptor (`keyword "requirement";`), so each parsed unit is an instance of it;
- a profile class names its profile word (`profile "norm";`);
- a document type extends a profile or another type and names its profile, and a document may say which type it is an
  instance of with `documentType "Documents.Types.Standards.DimensionalStandard";`.

`classify` tags the units of a parsed document with their classes and returns what does not fit, as document issues.
A library without the Documents classes (an old copy, a test folder) has no vocabulary, and nothing is checked.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
import re

from mtstudio.language.mt_declarations import extends_of
from mtstudio.language.path_scope import mt_files

FOLDER = Path('Standard Library') / 'Documents'
DESCRIPTOR = re.compile(r'descriptor\s*\{([^}]*)\}')
PROPERTY = re.compile(r'(\w+)\s+"([^"]*)"\s*;')
# Rules a profile or type class may state in its descriptor, which classify applies:
#   decisions "proposed only"   a decision in this kind of document can only propose (a mail, minutes); accepting one is an act,
#                               recorded in a change order or concession (the SPS2027 trap: a proposal in a mail read as a decision)
#   effectivity "required"      every accepted decision says where it applies (`applies when "serial 0400 and later"`)
#   act "authority signed ..."  every accepted decision states these act fields (parser ACT_FIELDS: who decided, and when it
#                               was signed, takes effect and was recorded)
#   basis "resolved rejected"   (on a block class) units in these states say how they are known: an identity that is resolved
#                               or rejected gives its `basis`; a candidate is only a guess and needs none
RULES = ('decisions', 'effectivity', 'act', 'basis')


def _qualified(relative: Path) -> str:
    from mtstudio.language.mt_descriptor import class_parts
    return '.'.join(class_parts(relative.with_suffix('').parts))


@lru_cache(maxsize=8)
def _read(folder: str, signature: tuple) -> dict:
    root = Path(folder)
    keywords, profiles, types, rules = {}, {}, {}, {}
    for path in sorted(mt_files((root / FOLDER))):
        source = path.read_text(encoding='utf-8-sig')
        match = DESCRIPTOR.search(source)
        properties = dict(PROPERTY.findall(match[1])) if match else {}
        name = _qualified(path.relative_to(root))
        rules[name] = {key: properties[key] for key in RULES if key in properties}
        if properties.get('keyword'):
            keywords[properties['keyword']] = name
        if name.startswith('Documents.Profiles.') and properties.get('profile'):
            profiles[properties['profile']] = name
        if name.startswith('Documents.Types.'):
            types[name] = {'profile': properties.get('profile'), 'extends': extends_of(source)}
    for name in types:   # a type keeps the rules of the types and the profile it extends, unless it says otherwise
        chain, step, seen = [], name, set()
        while step and step not in seen:
            seen.add(step); chain.append(step)
            step = types[step]['extends'] if step in types else None
        if types[name]['profile'] in profiles:
            chain.append(profiles[types[name]['profile']])
        merged = {}
        for step in reversed(chain):
            merged.update(rules.get(step, {}))
        types[name]['rules'] = merged
    return {'keywords': keywords, 'profiles': profiles, 'types': types, 'rules': rules}


def vocabulary(library_root: Path) -> dict:
    """{'keywords': {keyword: class}, 'profiles': {profile: class}, 'types': {class: {profile, extends}}}, read again when a class changes."""
    root = Path(library_root).resolve()
    folder = root / FOLDER
    signature = tuple(sorted((p.name, p.stat().st_mtime_ns) for p in mt_files(folder))) if folder.is_dir() else ()
    return _read(str(root), signature)


def _issue(message: str, level: str = 'warning', anchor: str | None = None, line: int | None = None) -> dict:
    return {'level': level, 'kind': 'class', 'anchor': anchor, 'line': line, 'message': message}


def classify(library_root: Path, parsed: dict) -> dict:
    """Tag each unit with its block class (`unit['class']`) and return {'profile_class', 'type', 'issues'}."""
    found = vocabulary(library_root)
    result = {'profile_class': None, 'type': None, 'issues': []}
    if not found['keywords'] and not found['profiles']:
        return result
    from mtstudio.documents.parser import KEYWORD_OF_UNIT_KIND
    for unit in parsed.get('units', []):
        name = found['keywords'].get(KEYWORD_OF_UNIT_KIND.get(unit.get('kind'), unit.get('kind')))
        if name:
            unit['class'] = name
        else:
            result['issues'].append(_issue(f"'{unit.get('kind')}' has no block class in {FOLDER.as_posix()}", anchor=unit.get('anchor'),
                                           line=(unit.get('locator') or {}).get('mt_line')))
    descriptor = parsed.get('descriptor') or {}
    profile = descriptor.get('profile')
    result['profile_class'] = found['profiles'].get(profile)
    if profile and not result['profile_class']:
        result['issues'].append(_issue(f"profile {profile} is not a profile class; the profiles are {', '.join(sorted(found['profiles']))}"))
    elif not profile:
        result['issues'].append(_issue('The descriptor names no profile'))
    kind = descriptor.get('documentType')
    if kind and profile == 'draw' and '.' not in kind:   # a model's drawing: the words its title block prints ("Assembly drawing"), with the class of that name when there is one
        named = 'Documents.Types.Design.' + ''.join(word.capitalize() for word in kind.split())
        result['type'], kind = (named if named in found['types'] else None), None
    if kind:
        if kind not in found['types']:
            result['issues'].append(_issue(f'documentType {kind} is not a document type in {FOLDER.as_posix()}/08Types', level='error'))
        else:
            result['type'] = kind
            expected = found['types'][kind]['profile']
            if expected and profile and expected != profile:
                result['issues'].append(_issue(f'{kind} is a {expected} document, and this one says profile {profile}'))
    rules = dict(found['rules'].get(result['profile_class'] or '', {}))
    if result['type']:
        rules.update(found['types'][result['type']]['rules'])
    pairs = {}
    for unit in parsed.get('units', []):
        if unit.get('kind') != 'identity':
            continue
        where = {'anchor': unit.get('anchor'), 'line': (unit.get('locator') or {}).get('mt_line')}
        needs = found['rules'].get(unit.get('class') or '', {}).get('basis', '').split()
        if unit.get('state') in needs and not unit.get('basis'):
            result['issues'].append(_issue(f"{unit.get('anchor')} is {unit['state']} without a basis: say how it is known, "
                                           'such as basis "same drawing number and revision".', level='error', **where))
        pair = frozenset(name.strip().lower() for name in unit.get('names', []))
        earlier = pairs.get(pair)
        if earlier and earlier['state'] != unit.get('state'):
            result['issues'].append(_issue(f"{unit.get('anchor')} says {' and '.join(unit['names'])} are {unit['state']}, "
                                           f"and {earlier['anchor']} says {earlier['state']}", **where))
        pairs.setdefault(pair, unit)
    for unit in parsed.get('units', []):
        if unit.get('kind') != 'decision':
            continue
        where = {'anchor': unit.get('anchor'), 'line': (unit.get('locator') or {}).get('mt_line')}
        act = unit.get('act') or {}
        if act.get('recorded') and act.get('signed') and act['recorded'] < act['signed']:   # ISO dates compare as text
            result['issues'].append(_issue(f"{unit.get('anchor')} is recorded on {act['recorded']}, before it was signed on {act['signed']}", level='error', **where))
        if act.get('effective') and act.get('signed') and act['effective'] < act['signed']:
            result['issues'].append(_issue(f"{unit.get('anchor')} takes effect on {act['effective']}, before it was signed on {act['signed']}: "
                                           'a change that applies backwards needs saying so in the text', **where))
        if unit.get('state') != 'accepted':
            continue
        missing = [field for field in rules.get('act', '').split() if not act.get(field)]
        if missing:
            result['issues'].append(_issue(f"{unit.get('anchor')} is accepted without saying {' and '.join(missing)}: "
                                           'an act names who decided and when, such as authority "Change board" signed "2026-10-10".',
                                           level='error', **where))
        if rules.get('decisions') == 'proposed only':
            result['issues'].append(_issue(f"{unit.get('anchor')} is accepted in a conversation (profile {profile}), which can only propose. "
                                           'Accepting it is an act: record it in a change order or a concession.', **where))
        if rules.get('effectivity') == 'required' and not unit.get('applies'):
            result['issues'].append(_issue(f"{unit.get('anchor')} is accepted without saying where it applies: "
                                           'write `applies when "..."`, such as the serials or lots it covers.', level='error', **where))
    return result
