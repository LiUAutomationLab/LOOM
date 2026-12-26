"""MT names made from outside text: one place that knows what an MT identifier is.

A class name, module id, port or parameter written by an importer or generator comes from text MT does not control: a STEP part
number ("6658K721"), a file name ("1 test (1).stl"), a drawing title ("3D bracket"). The parser reads a name as `[A-Za-z_]\\w*`, so a
leading digit lexes as a number and the file no longer parses. `mt_name` turns any text into a valid, non-reserved name;
`is_mt_name` says whether a name typed by a person can be used as it is (commands refuse it otherwise, with `name_problem`'s message).

RESERVED is derived from the language, not guessed; tests/test_mt_names.py parses a small class with each word as a class name, module
id, port and parameter (and in a legacy geometry section, and after an if) and shows each one fails or changes meaning:
  - the words that begin an algorithm/collections statement or an expression (module, map, let, check, for, append, if, else, not,
    true, false, components) and `none` (read as null by `literal`);
  - the statement words of the legacy geometry section (frame, object, output, operation, arguments, interface, realize, ...);
  - the scopes a body reference starts with (mt_component_sections RESERVED and BODY_SCOPES: algorithm, configuration, inputs, ...) and
    `declarations`;
  - the sections the readers find by searching the text for `<word> {` (kg2_methods._block: descriptor, configuration, outputs,
    about, geometry, geometryObjects, declarations, annotations, geometryMethods): a class so named is found in their place;
  - the unit words, which a number takes as its unit (`2 mm`, `3 count`);
  - `class`: the call-cache fingerprint (mt_call_cache.fingerprint) reads every dict's 'class' key as a module class, so a bindings
    dict with an input named `class` is taken for a module (the project rule: never name an MT input class).
`MT` (the header is the first `MT <name> {`) and the other section names (layout, diagram, primitive, contract, ...) read as names
everywhere but the top level, and words such as value, values, input, parameter and method parse as names everywhere (the library
uses them as ports), so they are not reserved.
"""
from __future__ import annotations

import os
import re
import unicodedata
from pathlib import Path

from mtstudio.language.mt_component_sections import BODY_SCOPES, RESERVED as _SCOPE_WORDS
from mtstudio.language.mt_descriptor import UNIT_ALIASES, UNITS, class_parts, strip_order_prefix  # noqa: F401  (re-exported: the one rule for the library's ordering prefix)

_STATEMENT_WORDS = {'module', 'map', 'let', 'check', 'for', 'append', 'if', 'else', 'not', 'true', 'false', 'none', 'components'}
_LEGACY_GEOMETRY_WORDS = {'frame', 'object', 'placement', 'output', 'operation', 'arguments', 'interface', 'realize', 'compute',
                          'bindings', 'conventions', 'relationships', 'connections', 'require', 'expose', 'placeholder'}
_TEXT_LOOKUP_SECTIONS = {'descriptor', 'configuration', 'methodSignature', 'naturalLanguage', 'geometry', 'geometryObjects', 'geometryMethods',
                         'declarations', 'annotations'}
_CACHE_WORDS = {'class'}
# The words of the sections and prefixes since 2026-12-14 (mt_words): a step called `steps` would read as the prefix. A parameter may be called so.
_NEW_WORDS = {'outputs', 'parameters', 'steps'}      # `about` is never a prefix and reads as an ordinary name

RESERVED = frozenset(_STATEMENT_WORDS | _LEGACY_GEOMETRY_WORDS | set(_SCOPE_WORDS) | set(BODY_SCOPES) | _TEXT_LOOKUP_SECTIONS
                     | set(UNITS) | set(UNIT_ALIASES) | _CACHE_WORDS | _NEW_WORDS)

# A name a person types (a new module, parameter, project or file) is refused only for the words that break a modern MT file. The legacy
# geometry words (frame, object, output ...) only clash inside an old-style geometry section, and the unit aliases (count, meters ...) are
# common port and parameter names (the Standard Library has count as a parameter 21 times), so a person may still use them; names made from
# outside text by mt_name avoid the whole RESERVED set, since a prefix costs nothing there.
TYPING_RESERVED = frozenset(RESERVED - _LEGACY_GEOMETRY_WORDS - (set(UNIT_ALIASES) - set(UNITS)))

_NAME = re.compile(r'[A-Za-z_][A-Za-z0-9_]*')
_STYLES = ('pascal', 'title', 'snake', 'keep')
# Letters NFKD does not split into a base letter and a mark.
_LETTERS = {'Ø': 'O', 'ø': 'o', 'Æ': 'AE', 'æ': 'ae', 'Œ': 'OE', 'œ': 'oe', 'ß': 'ss', 'Đ': 'D', 'đ': 'd', 'Ð': 'D', 'ð': 'd',
            'Ł': 'L', 'ł': 'l', 'Þ': 'Th', 'þ': 'th', 'ı': 'i', 'Ħ': 'H', 'ħ': 'h'}


def is_mt_name(text) -> bool:
    """True only for a valid, non-reserved MT identifier: an ASCII letter or underscore, then ASCII letters, digits or underscores."""
    return isinstance(text, str) and bool(_NAME.fullmatch(text)) and text not in RESERVED


def name_problem(text, what: str = 'name') -> str | None:
    """None when `text` can be used as a name a person typed; otherwise what is wrong with it and a name that would do."""
    taken = TYPING_RESERVED - _NEW_WORDS if what.startswith('parameter') else TYPING_RESERVED
    if isinstance(text, str) and _NAME.fullmatch(text) and text not in taken:
        return None
    text = text if isinstance(text, str) else ''
    if not text.strip():
        reason = 'is empty'
    elif text in taken:
        reason = 'is a word MT reserves'
    elif text[0].isdigit():
        reason = 'starts with a digit'
    else:
        reason = 'may only use the letters A-Z and a-z, digits and underscores, starting with a letter or underscore'
    return f"'{text}' is not a valid {what}: it {reason}. Try '{mt_name(text, style='keep')}'"


def check_name(text, what: str = 'name') -> str:
    """`text` when it can be used as an MT name, else ValueError with name_problem's message (for names a person typed)."""
    problem = name_problem(text, what)
    if problem:
        raise ValueError(problem)
    return text


def _ascii(text: str) -> str:
    text = ''.join(_LETTERS.get(ch, ch) for ch in str(text))
    return ''.join(ch for ch in unicodedata.normalize('NFKD', text) if ord(ch) < 128)


def name_part(text) -> str:
    """A piece of text for inside a name, after a fixed prefix (Fastener_<part>): ASCII letters and digits, other runs one underscore,
    none at the ends. It may be empty or start with a digit, so it is never a name on its own."""
    return re.sub(r'[^A-Za-z0-9]+', '_', _ascii(text)).strip('_')


def mt_name(text, *, style: str = 'pascal', prefix: str = 'N', taken=None, max_len: int = 60, fold: bool = False) -> str:
    """A valid MT name made from any text, deterministically.

    Accents are transliterated (Ø→O, é→e), other non-ASCII is dropped and every other character is a word break. Styles:
      pascal  each word's first letter upper case, the rest as written (GearBoxHousing);
      title   Python's str.title over each word, except a word already in mixed case, which keeps it (the STEP and file import project
              names: "BOLT m6" → BoltM6, "MountingBracket" → MountingBracket);
      snake   words lower case, joined by underscores (open_hand);
      keep    a valid name comes back unchanged; otherwise each run of other characters becomes one underscore.
    `prefix` goes in front when the result is empty, starts with a digit (or an underscore and a digit) or is reserved
    ("6658K721" → Part6658K721 with prefix='Part'). The name is cut to `max_len` and, when it is in `taken`, gets _2, _3 ...
    With `fold=True` `taken` is compared without regard to case: pass it when the name becomes a file or folder name, because Windows
    and macOS do not tell Bolt and bolt apart and a library made on Linux must still open there.
    """
    if style not in _STYLES:
        raise ValueError(f'style is one of {", ".join(_STYLES)}')
    if not _NAME.fullmatch(prefix or ''):
        raise ValueError('The prefix must itself be a valid MT name')
    text = '' if text is None else str(text)
    if style == 'keep' and _NAME.fullmatch(text) and not re.match(r'_*\d', text):
        name = text
    else:
        plain = _ascii(text)
        words = [word for word in re.split(r'[^A-Za-z0-9]+', plain) if word]
        if style == 'pascal':
            name = ''.join(word[:1].upper() + word[1:] for word in words)
        elif style == 'title':      # a word written in mixed case keeps it (MountingBracket, not Mountingbracket: audit EXC-007)
            name = ''.join(word[:1].upper() + word[1:] if re.search(r'[a-z]', word) and re.search(r'[A-Z]', word) else word.title() for word in words)
        elif style == 'snake':
            name = '_'.join(word.lower() for word in words)
        else:
            name = re.sub(r'[^A-Za-z0-9_]+', '_', plain).strip('_')
    if not name or re.match(r'_*\d', name) or name in RESERVED:
        name = prefix + name
    name = name[:max(1, max_len)]
    if name in RESERVED:          # a prefix that cut back to a reserved word
        name = (prefix + name)[:max(len(prefix) + 1, max_len)]
    taken = {item.casefold() for item in taken} if fold and taken else (taken or ())
    key = (lambda text: text.casefold()) if fold else (lambda text: text)
    if key(name) in taken:
        number = 2
        while True:
            suffix = f'_{number}'
            candidate = name[:max(1, max_len - len(suffix))] + suffix
            if key(candidate) not in taken:
                name = candidate
                break
            number += 1
    return name


# ---- names that become a file or folder in the library ----------------------------------------------------------------------------------
# Windows (and macOS) do not tell `table` and `Table` apart: a file made as `table` on Linux next to `Table.mt` would overwrite or shadow it
# there. So creating or renaming anything in the library refuses a name that differs from an existing sibling only in case, on every OS.

def case_clash(directory, name: str):
    """The existing entry of `directory` whose name differs from `name` only in upper/lower case, or None. An entry with exactly this
    name is not a clash (the caller's own 'already exists' check says that)."""
    try:
        entries = os.listdir(directory)
    except OSError:
        return None
    wanted = str(name).casefold()
    for entry in sorted(entries):
        if entry != name and entry.casefold() == wanted:
            return entry
    return None


def _shown(name: str) -> str:
    return name[:-3] if name.endswith('.mt') else name


def check_free_name(directory, name: str) -> None:
    """ValueError naming the existing item when `name` is the same as a sibling in `directory` except for case."""
    existing = case_clash(directory, name)
    if existing:
        raise ValueError(f"'{_shown(name)}' is the same name as the existing '{_shown(existing)}' on this computer, which does not tell them "
                         'apart: choose another name')


def check_path_case(root, relative) -> None:
    """check_free_name for every part of a new library path (`User Library/Proj/Sub/x.mt`): the folders that would be made as well as
    the file. A folder that exists with exactly this spelling is fine; the walk stops at the first folder that does not exist."""
    directory = Path(root)
    for part in Path(relative).parts:
        check_free_name(directory, part)
        directory = directory / part
        if not directory.is_dir():
            return


def free_name(directory, base: str, suffix: str = '') -> str:
    """`base`, or base2, base3 ... : the first whose `<name><suffix>` is not in `directory` in any spelling of its case."""
    try:
        taken = {entry.casefold() for entry in os.listdir(directory)}
    except OSError:
        taken = set()
    name, number = base, 1
    while f'{name}{suffix}'.casefold() in taken:
        number += 1
        name = f'{base}{number}'
    return name
