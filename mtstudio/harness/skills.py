"""Skills as files: what a skill is for, the tools it uses, worked examples, and the checks its result must pass.

A skill is a folder (see `skills/README.md`):

    skills/<name>/SKILL.md            front matter (name, description, when, tools, checks, optional uses) and a markdown body
    skills/<name>/examples/*.mt       complete MT models that build; each starts with `// expected volume: <number> mm3`
    skills/<name>/references/*.md     detail read only when needed (skill.read with reference=...), not loaded with the body
    skills/<name>/evals/triggers.json tasks that must pick the skill and near misses that must not (tests/test_skill_triggers.py)
    skills/<name>/evals/evals.json    task prompts the skill is judged on, with and without it (tools/skill_evals.py)

It is the layout of Anthropic's Agent Skills (a folder with SKILL.md whose front matter has name and description, and files loaded only
when needed) with three additions: `when` (the words a task must hold, so a small model is handed the right skill without choosing; `says` and
`unless` are optional phrases matched word for word, to pick a skill or to keep it out),
`checks` (the evaluators the result must pass) and `uses`. Loading is in levels: every skill's name and description are always cheap to
show; the body comes when the skill is picked; examples and references when asked for.

Scopes, narrowest first: a project's own skills in `<project>/harness/skills/<name>/` (User Library), then those of enabled plugins
(studio_plugins), then the Standard skills in
`skills/` at the repository root. A project skill of the same name overrides the Standard one. Personal and course scopes come later and
slot in the same way. A skill moves outward only after its examples pass their evals (tests/test_harness_skills.py builds them).

Everything here is deterministic and reads files only: no model picks a skill, the `when` words and the task text do.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from mtstudio.harness import search

REPO = Path(__file__).resolve().parents[2]
STANDARD = Path(os.environ['MT_STANDARD_SKILLS']) if os.environ.get('MT_STANDARD_SKILLS') else REPO / 'skills'   # a frozen copy for a before/after eval
PROJECT = ('harness', 'skills')   # inside a User Library project folder
FILE = 'SKILL.md'
NAME = re.compile(r'^[a-z0-9][a-z0-9-]{0,62}$')
REQUIRED = ('name', 'description', 'when', 'tools', 'checks')
LISTS = ('when', 'tools', 'checks', 'uses', 'says', 'unless', 'kinds')
OPTIONAL = ('uses', 'says', 'unless', 'kinds', 'user-invocable')
KINDS = ('part', 'assembly', 'document', 'drawing')   # the kinds of file a skill can go with (file_kind.pointer names them when an agent opens one)
FLAGS = ('user-invocable',)   # true or false; user-invocable: false hides a reference skill from the Chat's /<skill> commands
VOLUME = re.compile(r'^\s*//\s*expected volume:\s*([0-9]+(?:\.[0-9]+)?)\s*mm3\s*$', re.M | re.I)
DESCRIPTION_LIMIT = 1024   # Anthropic's limit for an Agent Skill's description: what the skill does and when to use it


class SkillError(ValueError):
    """A skill file that cannot be used, with the file and the field in the message."""


@dataclass(frozen=True)
class Example:
    name: str            # the file name, such as l_bracket.mt
    path: Path
    volume_mm3: float    # what the built model must measure

    def text(self) -> str:
        return self.path.read_text(encoding='utf-8')


@dataclass(frozen=True)
class Skill:
    name: str
    description: str
    when: tuple
    tools: tuple
    checks: tuple
    uses: tuple
    body: str
    folder: Path
    scope: str           # 'project' or 'standard'
    examples: tuple = field(default=())
    says: tuple = field(default=(), kw_only=True)     # phrases a task says word for word, where `when` is too loose ("does not build")
    unless: tuple = field(default=(), kw_only=True)   # phrases that say the task is not for this skill
    references: tuple = field(default=())     # names of the files in references/, read one at a time when needed
    kinds: tuple = field(default=(), kw_only=True)    # the kinds of file this skill goes with: named when an agent opens such a file
    invocable: bool = True    # offered as /<name> in the Chat; false for a reference skill that comes in through `uses`

    def brief(self) -> dict:
        return {'name': self.name, 'description': self.description, 'when': list(self.when), 'scope': self.scope, 'uses': list(self.uses), 'kinds': list(self.kinds),
                'examples': [example.name for example in self.examples], 'references': list(self.references), 'invocable': self.invocable}

    def reference(self, name: str) -> str:
        """The text of one reference file, by its name with or without .md."""
        stem = str(name).strip().removesuffix('.md')
        if stem not in self.references:
            raise SkillError(f'{self.name} has no reference {name!r}; it has: {", ".join(self.references) or "none"}.')
        return (self.folder / 'references' / f'{stem}.md').read_text(encoding='utf-8')


# ---- parsing ----------------------------------------------------------------------------------------------------------------------

def _value(raw: str):
    raw = raw.strip()
    if raw.startswith('['):
        if not raw.endswith(']'):
            raise ValueError('a list opens with [ and must close with ] on the same line')
        return [item.strip().strip('"\'') for item in raw[1:-1].split(',') if item.strip()]
    return raw.strip('"\'')


def parse(text: str, where: str = FILE) -> tuple[dict, str]:
    """(front matter, body) of a SKILL.md. The front matter is `key: value` lines between `---` lines; a list is `[a, b, c]`."""
    text = text.replace('\r\n', '\n').lstrip('﻿')
    if not text.startswith('---\n'):
        raise SkillError(f'{where}: a skill starts with a front-matter block: a line "---", then name, description, when, tools and checks, then "---".')
    end = text.find('\n---', 4)
    if end < 0:
        raise SkillError(f'{where}: the front-matter block has no closing "---" line.')
    meta: dict = {}
    for number, line in enumerate(text[4:end].split('\n'), start=2):
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        key, colon, raw = line.partition(':')
        key = key.strip()
        if not colon or not key:
            raise SkillError(f'{where}: line {number} is not "key: value": {line.strip()!r}.')
        if key in meta:
            raise SkillError(f'{where}: {key!r} is given twice.')
        try:
            meta[key] = _value(raw)
        except ValueError as error:
            raise SkillError(f'{where}: line {number} ({key}): {error}.') from None
    body = text[end + 4:].split('\n', 1)[1] if '\n' in text[end + 4:] else ''
    return meta, body.strip() + '\n'


def validate(meta: dict, where: str, folder_name: str | None = None) -> dict:
    """The front matter, checked and cleaned: every field present and of the right shape, the name that of the folder."""
    unknown = sorted(set(meta) - set(REQUIRED) - set(OPTIONAL))
    if unknown:
        raise SkillError(f'{where}: unknown field(s) {", ".join(unknown)}; a skill has {", ".join(REQUIRED + OPTIONAL)}.')
    missing = [key for key in REQUIRED if key not in meta]
    if missing:
        raise SkillError(f'{where}: missing {", ".join(missing)}.')
    clean = {}
    for key in REQUIRED + OPTIONAL:
        if key in FLAGS:
            value = str(meta.get(key, 'true')).strip().lower()
            if value not in ('true', 'false'):
                raise SkillError(f'{where}: {key} is true or false.')
            clean[key] = value == 'true'
            continue
        value = meta.get(key, [] if key in LISTS else '')
        if key in LISTS:
            if isinstance(value, str):
                value = [value] if value else []
            if key in REQUIRED and not value:
                raise SkillError(f'{where}: {key} must list at least one entry, as [a, b].')
            clean[key] = tuple(value)
        else:
            if not isinstance(value, str) or not value.strip():
                raise SkillError(f'{where}: {key} must be a non-empty line of text.')
            clean[key] = value.strip()
    if not NAME.match(clean['name']):
        raise SkillError(f'{where}: name {clean["name"]!r} must be lower-case letters, digits and hyphens, such as part-modelling.')
    if folder_name is not None and clean['name'] != folder_name:
        raise SkillError(f'{where}: name {clean["name"]!r} must match its folder {folder_name!r}.')
    if len(clean['description']) > DESCRIPTION_LIMIT:
        raise SkillError(f'{where}: the description is one line of at most {DESCRIPTION_LIMIT} characters: what the skill does and when to use it.')
    for kind in clean['kinds']:
        if kind not in KINDS:
            raise SkillError(f'{where}: {kind!r} is not a kind of file; kinds has {", ".join(KINDS)}.')
    for tool_id in clean['tools']:
        if not re.match(r'^[a-z_]+\.[a-z_.]+$', tool_id):
            raise SkillError(f'{where}: {tool_id!r} is not a tool id (such as mt.grammar).')
    return clean


def examples_of(folder: Path, where: str) -> tuple:
    rows = []
    for path in sorted((folder / 'examples').glob('*.mt')):
        found = VOLUME.search(path.read_text(encoding='utf-8'))
        if not found:
            raise SkillError(f'{where}: examples/{path.name} does not declare its volume: start it with a line "// expected volume: 71214.6 mm3".')
        rows.append(Example(path.name, path, float(found.group(1))))
    return tuple(rows)


def load(folder: Path, scope: str = 'standard') -> Skill:
    folder = Path(folder)
    where = f'{scope} skill {folder.name}/{FILE}'
    file = folder / FILE
    if not file.is_file():
        raise SkillError(f'{where}: there is no {FILE} in the folder.')
    meta, body = parse(file.read_text(encoding='utf-8'), where)
    clean = validate(meta, where, folder.name)
    references = tuple(sorted(path.stem for path in (folder / 'references').glob('*.md')))
    return Skill(clean['name'], clean['description'], clean['when'], clean['tools'], clean['checks'], clean['uses'], body, folder, scope,
                 examples_of(folder, where), references, clean['user-invocable'], says=clean['says'], unless=clean['unless'], kinds=clean['kinds'])


# ---- discovery --------------------------------------------------------------------------------------------------------------------

def project_root(root, project) -> Path | None:
    if not project:
        return None
    folder = Path(root) / 'User Library' / str(project)
    if not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9 _.-]{0,80}', str(project)) or not folder.is_dir():
        return None
    return folder.joinpath(*PROJECT)


def _scan(base: Path | None, scope: str, found: dict, problems: list) -> None:
    if base is None or not base.is_dir():
        return
    for folder in sorted(path for path in base.iterdir() if path.is_dir()):
        try:
            skill = load(folder, scope)
        except (SkillError, OSError, UnicodeDecodeError) as error:
            problems.append(str(error))
            continue
        found.setdefault(skill.name, skill)   # the narrower scope is scanned first and wins


def _plugin_folders(root) -> list:
    if root is None:
        return []
    try:
        from mtstudio.studio import studio_plugins
        return studio_plugins.skill_folders(root)
    except Exception:   # a broken plugin state never stops an agent run
        return []


def discover(root=None, project=None, *, standard: Path | None = None) -> tuple[dict, list]:
    """({name: Skill}, problems) for a project: its own skills first, then the Standard ones it does not override.

    A broken skill is left out and described in `problems`, so one bad file never stops an agent run.
    """
    found: dict = {}
    problems: list = []
    _scan(project_root(root, project) if root is not None else None, 'project', found, problems)
    for folder in _plugin_folders(root):   # the skills of the plugins a person enabled (studio_plugins), after the project's own
        _scan(folder, 'plugin', found, problems)
    _scan(STANDARD if standard is None else Path(standard), 'standard', found, problems)
    for skill in found.values():
        for other in skill.uses:
            if other not in found:
                problems.append(f'{skill.scope} skill {skill.name}: it uses {other!r}, which is not a skill here.')
    return found, problems


# ---- matching ---------------------------------------------------------------------------------------------------------------------

def _stem(word: str) -> str:
    if len(word) > 4 and word.endswith('ies'):
        return word[:-3] + 'y'
    if len(word) > 3 and word.endswith('es') and word[-3] in 'sxz':
        return word[:-2]
    if len(word) > 3 and word.endswith('s') and not word.endswith('ss'):
        return word[:-1]
    return word


def _plain(text: str) -> str:
    return ' '.join(re.findall(r'[a-z0-9]+', str(text or '').lower()))


def _terms(text: str) -> list[str]:
    return [_stem(word) for word in search.words(text)]


@lru_cache(maxsize=4096)
def _phrase(phrase: str) -> tuple:
    """(pattern, not before, words) of one `says` or `unless` phrase. Three marks widen or narrow it: `m#` is any metric size (M6, M2.5,
    M6 x 20), `*` at most one word of any kind, and `!word` a word that must not come within the three words before the phrase (written
    first) or right after it (written last), one or many: "m# screw !hole" is "an M6 screw" and not "M6 screw holes"."""
    parts, before, after, words = [], [], [], 0
    for token in str(phrase).lower().split():
        if token.startswith('!'):
            (after if words else before).append(_plain(token))
        elif token == '*':
            parts.append(r'(?:[a-z0-9]+ )?')
        elif token == 'm#':
            parts.append(r'm\d+(?:(?: x |x| )\d+)* ')
            words += 1
        elif _plain(token):
            parts.append(re.escape(_plain(token)) + ' ')
            words += len(_plain(token).split())
    ends = ''.join(rf'(?!{re.escape(word)}s? )' for word in after)
    return re.compile(r'(?<= )' + ''.join(parts) + ends) if words else None, frozenset(before), words


def _says(phrase: str, said: str) -> int:
    """How many words of the phrase the task (plain, with a space on both sides) says, 0 when it does not."""
    pattern, before, words = _phrase(phrase)
    if pattern is None:
        return 0
    return words if any(not before & set(said[:found.start()].split()[-3:]) for found in pattern.finditer(said)) else 0


def score(skill: Skill, task: str) -> int:
    """How well a skill's `when` phrases fit a task: each phrase whose words all appear in the task scores its word count, and so
    does each `says` phrase the task holds word for word and in order (small words count there: "does not build").
    A task that says one of its `unless` phrases, also word for word, is not for this skill ("make a drawing" is not "from a drawing")."""
    said = f' {_plain(task)} '
    if any(_says(phrase, said) for phrase in skill.unless):
        return 0
    words = set(_terms(task))
    total = sum(_says(phrase, said) for phrase in skill.says)
    for phrase in skill.when:
        terms = set(_terms(phrase))
        if terms and terms <= words:
            total += len(terms)
    return total


def match(task: str, skills: dict, limit: int = 3) -> list[tuple[Skill, int]]:
    """The skills that fit a task, best first (ties by name), each with its score.

    A skill that fits on its own words also counts the words of every skill it builds on (its `uses`, and theirs): it is the more specific
    one (drawing-to-part builds on part-modelling), so a task about building a part from a drawing ranks it first. The skills a match uses follow it, even when
    their own words do not appear in the task.
    """
    own = {name: score(skill, task) for name, skill in skills.items()}

    def below(name):   # every skill it builds on, directly or through others, each once (assembly-mating and -structure use each other)
        seen, todo = set(), list(skills[name].uses)
        while todo:
            other = todo.pop()
            if other in seen or other == name or other not in skills:
                continue
            seen.add(other)
            todo += skills[other].uses
        return seen

    # a skill that fits on its own words also counts the words of all it builds on, so it never ranks under a skill it builds on
    total = {name: value + sum(own[other] for other in below(name)) if value > 0 else 0 for name, value in own.items()}
    ranked = sorted(skills.values(), key=lambda skill: (-total[skill.name], skill.name))
    picked, seen = [], set()
    for skill in ranked:
        if total[skill.name] <= 0:
            break
        for item in [skill] + [skills[name] for name in skill.uses if name in skills]:
            if item.name not in seen:
                seen.add(item.name)
                picked.append((item, total[item.name]))
    return picked[:limit]


CHANGE = 'model-editing'
FILE_SKILLS = (('Geometry.SheetMetal.', 'sheet-metal-part'), ('Geometry.Weldments.', 'weldment'))   # how the open part is made, by its classes


def for_change(task: str, skills: dict, kind: str = '', classes=()) -> list[Skill]:
    """The skills for a change to a file that already holds something, best first: those the words fit, with model-editing after them.
    When the words fit none ("make it more complex"), model-editing and the skill for what the file is: sheet metal or a weldment by the
    classes it uses, else an assembly or a part. Agent runs and outside agents use this; the Chat's change turns have their own rule (chat/sight.py)."""
    picked = [skill for skill, _ in match(task, skills)]
    if CHANGE not in skills or not str(task or '').strip():
        return picked
    if picked:
        return picked if any(skill.name == CHANGE for skill in picked) else [*picked, skills[CHANGE]]
    made = next((name for start, name in FILE_SKILLS if name in skills and any(str(used).startswith(start) for used in classes)), '')
    second = skills.get('assembly-structure' if kind == 'assembly' else made or 'part-modelling')
    return [skills[CHANGE], *([second] if second is not None else [])]


def best_example(skill: Skill, task: str):
    """The worked example that fits the task best: the one whose name and header comment (its leading // lines) share the most words
    with the task, the first in name order (the skill's main example) unless
    another fits clearly better. None when the skill has no example."""
    if not skill.examples:
        return None
    words = set(_terms(task or ''))

    def fit(example) -> int:
        header = []
        for line in example.text().splitlines():
            if not line.lstrip().startswith('//'):
                break
            header.append(line)
        return len(words & set(_terms(example.name.replace('_', ' ') + ' ' + ' '.join(header))))

    scores = [fit(example) for example in skill.examples]
    best = scores.index(max(scores))
    return skill.examples[best] if scores[best] >= scores[0] + 2 else skill.examples[0]   # the first is the skill's main example: another wins only clearly


def read(skill: Skill, *, examples: int | None = None, reference: str | None = None) -> dict:
    """A skill's body and its examples (all, or the first `examples`), ready to show to a model; with `reference`, that one reference file
    instead (the detail the body points to)."""
    if reference:
        return {'name': skill.name, 'reference': str(reference).removesuffix('.md'), 'text': skill.reference(reference), 'references': list(skill.references)}
    rows = skill.examples if examples is None else skill.examples[:examples]
    return {**skill.brief(), 'tools': list(skill.tools), 'checks': list(skill.checks), 'body': skill.body,
            'examples': [{'name': row.name, 'expected_volume_mm3': row.volume_mm3, 'source': row.text()} for row in rows]}


DESIGNER = 'working-with-the-designer'   # the process skill whose short form goes into every change and build turn
SHORT_FORM = 'short-form'                 # its reference that holds the short form
SHORT_CAP = 900                           # characters: a few lines, whatever the file says


def short_form(skills: dict, name: str = DESIGNER) -> str:
    """The few lines of a process skill that go into every change and build turn (the Chat's notes, the design agent's opening), from
    its `references/short-form.md` without the heading. '' when the skill or the file is not there: nothing breaks without it."""
    skill = skills.get(name)
    if skill is None or SHORT_FORM not in skill.references:
        return ''
    try:
        text = skill.reference(SHORT_FORM)
    except (OSError, SkillError):
        return ''
    lines = [line for line in text.splitlines() if not line.lstrip().startswith('#')]
    return ' '.join(' '.join(lines).split())[:SHORT_CAP]


def catalog(skills: dict) -> str:
    """Every skill as one line, name and description, for a model that chooses its own skills (Anthropic's first level of loading)."""
    return '\n'.join(f'- {skill.name}: {skill.description}' for skill in sorted(skills.values(), key=lambda item: item.name))


def passages(standard: Path | None = None) -> list[dict]:
    """The Standard skills cut into passages for `mt.grammar`: one per heading of a body, and one per example."""
    rows = []
    found, _ = discover(standard=standard)
    for skill in sorted(found.values(), key=lambda item: item.name):
        relative = f'skills/{skill.name}/{FILE}'
        for chunk in re.split(r'\n(?=#{1,3} )', skill.body):
            heading = chunk.split('\n', 1)[0].lstrip('# ').strip()
            text = re.sub(r'\s+', ' ', chunk).strip()
            if len(text) > 120:
                rows.append({'ref': f'{relative}#{heading}', 'heading': heading, 'text': text[:1800]})
        for example in skill.examples:
            source_text = example.text()
            summary = re.search(r'summary\s+"([^"]*)"', source_text)
            heading = f'Example {example.name}: ' + (summary.group(1) if summary else skill.description)
            rows.append({'ref': f'skills/{skill.name}/examples/{example.name}', 'heading': heading, 'text': re.sub(r'\s+', ' ', source_text).strip()[:1800]})
    return rows


# ---- tools ------------------------------------------------------------------------------------------------------------------------

def _project_of(context) -> str | None:
    return context.project or context.state.get('project')


def _skill_list(context):
    from mtstudio.harness.tools import result, source
    found, problems = discover(context.root, _project_of(context))
    rows = [{key: value for key, value in skill.brief().items() if key in ('name', 'description', 'when', 'scope', 'uses', 'kinds', 'references')}
            for skill in sorted(found.values(), key=lambda item: item.name)]
    return result({'skills': rows, 'problems': problems, 'note': 'Read one with skill_read: its how-to and worked examples.' if rows else 'There are no skills here.'},
                  [source('skill', f'{skill.scope}:{skill.name}', skill.description) for skill in found.values()])


def _skill_read(context, name, examples, reference=''):
    from mtstudio.harness.tools import ToolError, result, source
    found, _ = discover(context.root, _project_of(context))
    skill = found.get(str(name).strip().lower())
    if skill is None:
        raise ToolError(f'There is no skill called {name!r}.', hint='Use skill_list to see the skills.', suggestions=sorted(found))
    if reference:
        try:
            data = read(skill, reference=reference)
        except SkillError as error:
            raise ToolError(str(error), hint='Read the skill without reference to see its references.', suggestions=list(skill.references)) from None
        return result(data, [source('skill', f'{skill.scope}:{skill.name}/references/{data["reference"]}', skill.description)])
    data = read(skill, examples=None if examples < 0 else examples)
    return result(data, [source('skill', f'{skill.scope}:{skill.name}', skill.description)] + [source('model', f'skills/{skill.name}/examples/{row["name"]}', row['name']) for row in data['examples']])


def register_tools():
    from mtstudio.harness.tools import Param, Tool, register
    register(Tool('skill.list', 'List skills', 'List the skills for this project: how-to guides with worked MT examples, such as building a part from sketches or reading an engineering drawing. Each has a name, a description saying what it is for and when to use it, the words it applies to and its reference files.',
                  (), _skill_list, returns='{skills: [{name, description, when, scope, uses, references}], problems}'))
    register(Tool('skill.read', 'Read a skill', 'Read one skill: its how-to (syntax, steps, checks) and its worked examples, complete MT models that build. Use it before writing MT for a task a skill covers, and copy the example\'s patterns.',
                  (Param('name', 'string', 'The skill name, such as part-modelling'), Param('examples', 'integer', 'How many examples to include (-1 for all)', False, default=-1),
                   Param('reference', 'string', 'One of the skill\'s reference files to read instead of its body (the detail its body points to), such as joints', False, default='')),
                  _skill_read, returns='{name, description, body, tools, checks, references, examples: [{name, expected_volume_mm3, source}]}, or {name, reference, text}', example='skill_read(name="part-modelling", examples=1)'))


register_tools()


# ---- evals ------------------------------------------------------------------------------------------------------------------------

TOLERANCE = 0.001   # 0.1 % of the declared volume, as the practice bench


def run_evals(skill: Skill, library) -> list[dict]:
    """Build every example of a skill in `library` (a model_library holding the Standard Library) and compare its volume with the declared
    one. One row per example: {skill, example, expected_mm3, measured_mm3, pass, error}. A skill moves outward only when every row passes."""
    from mtstudio.harness import builtin, evaluators  # noqa: F401  (importing registers geometry.mass)
    folder = Path(library) / 'User Library' / '_skill_evals' / skill.name
    folder.mkdir(parents=True, exist_ok=True)
    rows = []
    for example in skill.examples:
        (folder / example.name).write_text(example.text(), encoding='utf-8', newline='\n')
        row = {'skill': skill.name, 'example': example.name, 'expected_mm3': example.volume_mm3, 'measured_mm3': None, 'pass': False, 'error': ''}
        try:
            context = evaluators.Context(library, f'User Library/_skill_evals/{skill.name}/{example.name}')
            measured = {item.get('quantity'): item for item in evaluators.run('geometry.mass', context)}
            _, warnings = context.built()
            volume = (measured.get('volume') or {}).get('value')
            if volume is None:
                row['error'] = '; '.join(str(item.get('note') or item.get('status')) for item in measured.values())[:300] or 'it measured no volume'
            else:
                row['measured_mm3'] = round(volume * 1e9, 3)
                row['pass'] = abs(row['measured_mm3'] - example.volume_mm3) <= TOLERANCE * example.volume_mm3
                if not row['pass']:
                    row['error'] = f'it measures {row["measured_mm3"]:g} mm3, not {example.volume_mm3:g} mm3' + (f' ({"; ".join(map(str, warnings[:2]))})' if warnings else '')
        except Exception as error:   # a build that raises is a failed eval, reported with the rest
            row['error'] = f'{type(error).__name__}: {error}'[:300]
        rows.append(row)
    return rows
