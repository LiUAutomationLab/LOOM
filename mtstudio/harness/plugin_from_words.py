"""Write a plugin from a description (2026-12-14): a person says what it should add, a model writes the draft, the person edits and saves.

The model gives the parts as JSON; plugin.json and the files are put together here, with `needs` worked out from what is there. A draft holds
MT classes, commands made of the Studio's own editing steps, ribbon buttons, Chat commands, standing notes, and skills that teach agents the
method of using its parts (2026-12-22), each with a worked example that is built as one of the plugin's checks. Not agents, automations or MCP
servers: those stay for a plugin written by hand (studio_plugins.py says how).

`check` tries the draft for real, in a process of its own on a scratch copy of the Standard Library: the manifest, every class, every check
model, and every command run on an empty model with its default inputs, then built. So the library and the plugins of the person are not touched,
and a kernel crash is the draft failing. What fails goes back to the model, at most twice.

Nothing is written by a model. `save` (a person's click) writes `plugins/<Name>/` beside the library; the plugin is off until the person turns it
on, which checks it again (studio_plugins.enable).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mtstudio.harness import maker
from mtstudio.harness.maker import Stopped

REPO = Path(__file__).resolve().parents[2]
MIN_WORDS, MAX_WORDS, ROUNDS = 15, 4000, 5   # a build stops at its first fault, so each round shows one more
MAX_FILES, MAX_FILE = 30, 40_000
MAX_SKILLS = 2
CHECK_SECONDS = 240
FILE = re.compile(r'^(plugin\.json|README\.md|CONTEXT\.md|(?:classes|checks)/[A-Za-z_]\w*\.mt|commands/[a-z][a-z0-9-]*\.md'
                  r'|skills/[a-z][a-z0-9-]*/(?:SKILL\.md|examples/[A-Za-z_]\w*\.mt|evals/(?:evals|triggers)\.json))$')

_TEXT, _LIST = {'type': 'string'}, {'type': 'array', 'items': {'type': 'string'}}


def _rows(**fields) -> dict:
    return {'type': 'array', 'items': {'type': 'object', 'required': [key for key in fields if key in ('name', 'id', 'label', 'source', 'steps', 'text')], 'properties': fields}}


SCHEMA = {'type': 'object', 'required': ['name', 'description', 'classes', 'commands', 'buttons', 'checks'], 'properties': {
    'name': _TEXT, 'description': _TEXT, 'classes': _rows(name=_TEXT, source=_TEXT),
    'commands': _rows(id=_TEXT, label=_TEXT, description=_TEXT, inputs=_rows(name=_TEXT, description=_TEXT, default=_TEXT), steps=_rows(command=_TEXT, params={'type': 'object'})),
    'buttons': _rows(label=_TEXT, command=_TEXT, **{'class': _TEXT}, icon=_TEXT, tip=_TEXT), 'checks': _rows(name=_TEXT, source=_TEXT, solids={'type': 'integer'}),
    'chat_commands': _rows(name=_TEXT, description=_TEXT, hint=_TEXT, text=_TEXT), 'notes': _TEXT, 'assumed': _LIST,
    'skills': _rows(name=_TEXT, description=_TEXT, when=_LIST, says=_LIST, unless=_LIST, uses=_LIST, tools=_LIST, checks=_LIST, body=_TEXT, pick=_LIST, skip=_LIST,
                    evals=_rows(id=_TEXT, kind=_TEXT, prompt=_TEXT, why=_TEXT), example={'type': 'object', 'properties': {'name': _TEXT, 'source': _TEXT, 'solids': {'type': 'integer'}}})}}

RULES = """You write one plugin for LOOM, a CAD program whose models are text in the MT language. A plugin adds things to the program and runs no code of
its own. The person below says what it should add. Answer with one JSON object and nothing else. Leave out (empty list, empty text) what they did not ask for:
the smallest plugin that does the job is the best one.

- name: one word starting with a capital, letters and digits only ("Brackets"). Its classes become Plugins.<name>.<Class>.
- description: one or two lines: what it adds and who it is for.
- commands: buttons that change the open model, as a list of the program's own steps. id in lower case with dashes. inputs: what the person is asked,
  each {name, description, default}, the default with its unit ("60 mm"). steps: each {command, params}. The step commands are module.insert {class, name,
  bindings: {input: expression}}, module.edit {name, bindings}, module.rename {name, new_name}, module.delete {name}, module.suppress {name}, module.unsuppress
  {name}, parameter.add {name, type, default}, parameter.edit {name, default}, parameter.set {values: {name: expression}}. Write {input} where an input's value
  goes. A command must work on an empty model with its defaults, unless it changes a module the person names. Read what one module makes in the next step as
  steps.<module name>.<output>.
- classes: a new MT class, only when no library class does the job. Each {name, source}, the source a whole "MT <name> { ... }" file as in the example.
  Sizes are parameters with a default and a domain. An input of type List<...> takes square brackets, also for one: feet.at = [a.point, b.point]. Leave out
  every input whose default is right, and keep to the limits given after "in". Use only library classes and inputs that are listed below. Never invent one.
- checks: for every class, one model {name, source, solids} that uses it with its defaults; solids is how many bodies it must make.
- buttons: each {label, icon, tip} with either "class" (a class of this plugin as Plugins.<name>.<Class>, or a library class) or "command" (an id above), not both.
  icon: a Lucide icon name ("Box", "Copy", "Wrench").
- chat_commands: each {name, description, hint, text}: a prompt sent as the Chat message for /<name>; $ARGUMENTS is what the person types after it.
- notes: under 1500 characters, standing rules agents read while the plugin is on. Empty unless the person gave rules.
- skills: only when agents need a METHOD to use the plugin's parts well (an order of steps, choices, mistakes to avoid), at most two. Each
  {name, description, when, says, uses, tools, checks, body, pick, skip, evals, example}. name: lower-case words with hyphens, for the goal.
  description: what it does, then "Use when ...", then "Not for ...". when: 4 to 12 phrases of 1 to 3 words a task would use. body: Markdown under
  4500 characters, "# Title", "## ..." sections with short numbered steps, the mistakes to avoid, last "## Check before you finish"; no formula and no
  table of sizes (those belong in a class). pick: 4 tasks a person would type that need it; skip: 3 near misses. evals: 2 tasks {id, kind "build",
  prompt, why}. example: {name, source, solids}: a whole MT model that uses the plugin's classes the way the body teaches; it is built as a check, and
  agents copy it more than they follow the body, so show the habit there.
- assumed: what you decided that the person did not say. When something cannot be done with steps, classes, prompts or notes (reading a file, calling a
  program, a new kind of geometry), say so here as "Needs code, which a plugin cannot hold: ..." and do not pretend."""


# ---- from the answer to files -------------------------------------------------------------------------------------------------------

def _line(value, size: int = 300) -> str:
    return ' '.join(str(value or '').split())[:size]


def _list(answer: dict, key: str, count: int) -> list[dict]:
    rows = answer.get(key) if isinstance(answer.get(key), list) else []
    return [row for row in rows if isinstance(row, dict)][:count]


def _slug(text, spare: str) -> str:
    return re.sub(r'[^a-z0-9]+', '-', str(text or '').lower()).strip('-')[:40].strip('-') or spare


def files_of(answer: dict) -> tuple[str, dict]:
    """(name, {path: text}) of a model's answer: plugin.json and the files it names."""
    words = re.findall(r'[A-Za-z0-9]+', str(answer.get('name') or ''))
    name = re.sub(r'^\d+', '', ''.join(word[:1].upper() + word[1:] for word in words))[:40] or 'NewPlugin'
    files, needs = {}, []
    for row in _list(answer, 'classes', 6):
        stem = re.sub(r'\W', '', str(row.get('name') or ''))
        if stem and str(row.get('source') or '').strip():
            files[f'classes/{stem}.mt'] = str(row['source']).replace('\r\n', '\n').strip() + '\n'
    checks = []
    for row in _list(answer, 'checks', 6):
        stem = re.sub(r'\W', '', str(row.get('name') or ''))
        if stem and str(row.get('source') or '').strip():
            files[f'checks/{stem}.mt'] = str(row['source']).replace('\r\n', '\n').strip() + '\n'
            checks.append({'model': f'checks/{stem}.mt', 'expect': {'solids': row['solids']} if isinstance(row.get('solids'), int) and row['solids'] > 0 else {}})
    commands = []
    for number, row in enumerate(_list(answer, 'commands', 8), start=1):
        commands.append({'id': _slug(row.get('id') or row.get('label'), f'command-{number}'), 'label': _line(row.get('label') or row.get('id'), 60), 'description': _line(row.get('description'), 400),
                         'inputs': [{'name': _line(item.get('name'), 40), 'description': _line(item.get('description'), 200), 'default': _line(item.get('default'), 200)} for item in _list(row, 'inputs', 12)],
                         'steps': [{'command': str(step.get('command') or ''), 'params': step.get('params') if isinstance(step.get('params'), dict) else {}} for step in _list(row, 'steps', 30)]})
    buttons = []
    for row in _list(answer, 'buttons', 12):
        button = {key: _line(row.get(key), 200) for key in ('label', 'class', 'command', 'icon', 'tip') if _line(row.get(key), 200)}
        if button.get('command'):
            button['command'] = _slug(button['command'].rsplit('.', 1)[-1], button['command'])
            button.pop('class', None)
        buttons.append(button)
    for number, row in enumerate(_list(answer, 'chat_commands', 8), start=1):
        if str(row.get('text') or '').strip():
            front = [f'{key}: {_line(row.get(key), 200)}' for key in ('description', 'hint') if _line(row.get(key), 200)]
            files[f'commands/{_slug(row.get("name"), f"prompt-{number}")}.md'] = '\n'.join(['---', *front, '---', str(row['text']).replace('\r\n', '\n').strip()]) + '\n'
    if str(answer.get('notes') or '').strip():
        files['CONTEXT.md'] = str(answer['notes']).replace('\r\n', '\n').strip()[:1500] + '\n'
    for row in _list(answer, 'skills', MAX_SKILLS):
        if not str(row.get('body') or '').strip():
            continue
        from mtstudio.harness import skill_from_words, skills
        skill, made, _ = skill_from_words.files_of(row, skills.discover()[0])   # SKILL.md and evals as New skill writes them; tools, checks and uses that do not exist dropped
        files.update({f'skills/{skill}/{path}': text for path, text in made.items()})
        example = row.get('example') if isinstance(row.get('example'), dict) else {}
        stem = re.sub(r'\W', '', str(example.get('name') or '')) or 'example'
        if str(example.get('source') or '').strip():   # the worked example is built with the plugin's checks: an example that fails would teach the fault
            files[f'skills/{skill}/examples/{stem}.mt'] = str(example['source']).replace('\r\n', '\n').strip() + '\n'
            checks.append({'model': f'skills/{skill}/examples/{stem}.mt', 'expect': {'solids': example['solids']} if isinstance(example.get('solids'), int) and example['solids'] > 0 else {}})
    manifest = {'id': f'user.{name.lower()}', 'name': name, 'version': '1.0.0', 'description': _line(answer.get('description'), 600), 'author': '', 'needs': needs}
    if any(path.startswith('classes/') for path in files):
        needs.append('library.classes')
        manifest['classes'] = 'classes'
    if buttons:
        needs.append('ribbon')
        manifest['ribbon'] = [{'tab': re.sub(r'(?<=[a-z0-9])(?=[A-Z])', ' ', name), 'workspace': 'design', 'panel': 'Create', 'buttons': buttons}]
    if commands:
        needs.append('model.edit')
        manifest['commands'] = commands
    if any(path.startswith('commands/') for path in files):
        needs.append('chat.commands')
        manifest['prompts'] = 'commands'
    if 'CONTEXT.md' in files:
        needs.append('agent.context')
        manifest['context'] = 'CONTEXT.md'
    if any(path.startswith('skills/') for path in files):
        needs.append('agent.skills')
        manifest['skills'] = 'skills'
    if checks:
        manifest['checks'] = checks
    files['README.md'] = f'# {name}\n\n{manifest["description"]}\n'
    return name, {'plugin.json': json.dumps(manifest, indent=2, ensure_ascii=False) + '\n', **dict(sorted(files.items()))}


# ---- checking a draft ---------------------------------------------------------------------------------------------------------------

def _refused(files) -> str:
    """Why these are not the files of a plugin draft, or ''."""
    if not isinstance(files, dict) or 'plugin.json' not in files or len(files) > MAX_FILES:
        return f'A plugin draft has a plugin.json and at most {MAX_FILES} files.'
    for path, text in files.items():
        if not isinstance(path, str) or not FILE.match(path) or not isinstance(text, str) or len(text) > MAX_FILE:
            return (f'{path!r} is not a file a plugin draft holds (plugin.json, README.md, CONTEXT.md, classes/*.mt, checks/*.mt, commands/*.md, '
                    f'skills/<name>/SKILL.md, skills/<name>/examples/*.mt, skills/<name>/evals/evals.json or triggers.json), or it is too long.')
    if len({path.split('/')[1] for path in files if path.startswith('skills/')}) > MAX_SKILLS:
        return f'A plugin draft holds at most {MAX_SKILLS} skills.'
    return ''


def _put(folder: Path, files: dict) -> None:
    for path, text in files.items():
        target = folder / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text.replace('\r\n', '\n'), encoding='utf-8', newline='\n')


def _taken(root, manifest: dict) -> list[str]:
    """A name or id in use: of a plugin found beside the library or shipped with the app. A draft that does what another does is said too."""
    from mtstudio.studio import studio_plugins
    rows = []
    for other in studio_plugins.discover(root):
        if str(other['name']).lower() == str(manifest.get('name') or '').lower() or (other['id'] and other['id'] == manifest.get('id')):
            rows.append(f'There is a plugin {other["name"]} already: choose another name.')
        mine, theirs = {row['id'] for row in manifest.get('commands') or []}, {row['id'] for row in other.get('commands') or []}
        if mine and mine == theirs:
            rows.append(f'The plugin {other["name"]} has the same commands already: turn that one on instead, or say what yours adds.')
    return rows


def _skill_problems(root, files: dict) -> list[str]:
    """What New skill would say of each skill in the draft, and a skill without a worked example."""
    from mtstudio.harness import skill_from_words, skills
    own_classes = {Path(path).stem for path in files if path.startswith('classes/')}
    found = skills.discover(root)[0]
    rows = []
    for name in sorted({path.split('/')[1] for path in files if path.startswith('skills/')}):
        own = {path[len(f'skills/{name}/'):]: text for path, text in files.items() if path.startswith(f'skills/{name}/')}
        if 'SKILL.md' not in own:
            rows.append(f'Skill {name} has no SKILL.md.')
            continue
        rows += [f'Skill {name}: {row}' for row in skill_from_words.problems_of(name, own, found, root, own_classes)]
        if not any(path.startswith('examples/') for path in own):
            rows.append(f'Skill {name} has no worked example: add a model that uses the classes the way the skill teaches. Agents copy an example more than they follow the text.')
    return rows


def check(root, files) -> dict:
    """{problems, notes} of a draft, tried on a scratch copy of the Standard Library in a process of its own. Writes nothing in the library."""
    refused = _refused(files)
    if refused:
        return {'problems': [refused], 'notes': []}
    from mtstudio.studio import studio_plugins
    root = Path(root).resolve()
    with tempfile.TemporaryDirectory(prefix='mt-plugin-', ignore_cleanup_errors=True) as temp:
        folder = Path(temp) / 'plugins' / 'Draft'
        _put(folder, files)
        try:
            manifest = studio_plugins.read_manifest(folder)
        except studio_plugins.PluginError as error:
            return {'problems': error.problems, 'notes': []}
        problems = _taken(root, manifest)
        if not (manifest['classes'] or manifest['commands'] or manifest['prompts'] or manifest['context'] or manifest['ribbon'] or manifest['skills']):
            problems.append('The plugin adds nothing.')
        tried = [text for other, text in files.items() if other.startswith('checks/') or re.match(r'skills/[^/]+/examples/', other)]
        without = [Path(path).stem for path in files if path.startswith('classes/') and not any(re.search(rf'\b{re.escape(Path(path).stem)}\b', text) for text in tried)]
        if without:
            problems.append(f'No check model uses the class {", ".join(without)}: add one, so a person can trust that it builds.')
        problems += _skill_problems(root, files)
        shutil.copytree(root / 'Standard Library', Path(temp) / 'model_library' / 'Standard Library', ignore=shutil.ignore_patterns('Plugins'))
        if (root / 'materials.json').is_file():
            shutil.copyfile(root / 'materials.json', Path(temp) / 'model_library' / 'materials.json')
        (Path(temp) / 'model_library' / 'User Library' / 'Try').mkdir(parents=True)
        try:
            done = subprocess.run([sys.executable, '-m', 'mtstudio.harness.plugin_from_words', temp], cwd=REPO, capture_output=True, text=True, encoding='utf-8', errors='replace',
                                  timeout=CHECK_SECONDS, env={**os.environ, 'MT_HELD': '0', 'PYTHONIOENCODING': 'utf-8'}, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            found = json.loads(done.stdout.strip().splitlines()[-1])
        except subprocess.TimeoutExpired:
            return {'problems': [*problems, f'Trying it took longer than {CHECK_SECONDS // 60} minutes: something in it is too heavy to build.'], 'notes': []}
        except (ValueError, IndexError):
            return {'problems': [*problems, 'Trying it stopped the geometry kernel: a class or a command makes a shape that cannot be built.'], 'notes': []}
    volumes = found.get('volumes') or {}
    from mtstudio.harness.skills import VOLUME
    filled = {path: f'// expected volume: {round(volumes[path], 1):g} mm3\n' + text for path, text in files.items() if path in volumes and not VOLUME.search(text)}
    notes = [*found['notes'], *[f'{path}: measured {round(volumes[path], 1):g} mm3 and written at its top, as the skill loader asks.' for path in filled]]
    return {'problems': [*problems, *found['problems']], 'notes': notes, **({'files': {**files, **filled}} if filled else {})}


def _try_here(temp: Path) -> dict:
    """In the scratch process: install the draft, build its check models, run each command on an empty model and build what it made."""
    from mtstudio.harness.draft import Draft
    from mtstudio.studio import studio_new_model, studio_plugins
    from mtstudio.studio.studio_commands import COMMANDS
    root = temp / 'model_library'
    manifest = studio_plugins.read_manifest(temp / 'plugins' / 'Draft')
    report = studio_plugins.check(root, manifest['id'])
    problems, notes = list(report['problems']), [f'{row["model"]} builds: {row["solids"]} solid{"" if row["solids"] == 1 else "s"}.' for row in report['checks'] if row['ok']]
    if problems:
        return {'problems': problems, 'notes': notes}
    studio_plugins.install(root, manifest)
    names = {row['name'] for row in _catalog(root)}
    for tab in manifest['ribbon']:
        for button in tab['buttons']:
            if button.get('class') and button['class'] not in names:
                problems.append(f'Button {button["label"]}: there is no class {button["class"]}.')
    studio_plugins.register_commands(manifest)
    empty = None   # what the empty model shows: its origin point draws no mesh, so "one more than empty" is the test, not "two or more" (2026-12-22)
    for command in manifest['commands']:
        made = {str((step['params'] or {}).get('name') or '') for step in command['steps'] if step['command'] == 'module.insert'}
        outside = [step for step in command['steps'] if step['command'] in ('module.edit', 'module.rename', 'module.delete', 'module.suppress', 'module.unsuppress', 'parameter.edit', 'parameter.set')
                   and str((step['params'] or {}).get('name') or '') not in made]
        if outside:
            notes.append(f'{command["label"]} was not tried: it changes something the open model must already have.')
            continue
        file = root / 'User Library' / 'Try' / 'Try.mt'
        source = studio_new_model.starter_source('Try')   # what File > New gives: a point at the origin
        try:
            if empty is None:
                file.write_text(source, encoding='utf-8', newline='\n')
                empty = len(Draft(root, 'User Library/Try/Try.mt').context().built()[0])
            source = COMMANDS[studio_plugins.command_key(manifest, command['id'])][2](root, source, {})[0]
            file.write_text(source, encoding='utf-8', newline='\n')
            meshes, warnings = Draft(root, 'User Library/Try/Try.mt').context().built()
            solids = sum(1 for mesh in meshes if isinstance(mesh, dict) and str(mesh.get('kind', '')).endswith('solid'))
            if any(step['command'] == 'module.insert' for step in command['steps']) and len(meshes) <= empty:   # only what the empty model shows
                problems.append(f'Command {command["id"]}: run on an empty model with its defaults it shows nothing{": " + str(warnings[0]) if warnings else ""}.')
            else:
                notes.append(f'{command["label"]} runs on an empty model: {solids} solid{"" if solids == 1 else "s"}.')
        except Exception as error:   # noqa: BLE001  (whatever stops the command is what the person must know)
            problems.append(f'Command {command["id"]}: run on an empty model with its defaults it stops: {_line(error, 300)}')
    return {'problems': problems + _measure_examples(root, manifest, volumes := {}), 'notes': notes, 'volumes': volumes}


def _measure_examples(root: Path, manifest: dict, volumes: dict) -> list[str]:
    """Build each skill's worked examples as the skill loader will and measure them. A skill example must start with its volume
    (skills.VOLUME), which a model cannot work out; one that has no such line gets the measured one (in `volumes`), one that has it must match."""
    from mtstudio.harness import skills
    from mtstudio.studio import studio_plugins
    if not manifest['skills']:
        return []
    problems, placed = [], set()
    for folder in sorted(path.parent for path in studio_plugins._inside(Path(manifest['folder']), manifest['skills']).glob('*/SKILL.md')):
        for example in (folder / 'examples').glob('*.mt'):
            text = example.read_text(encoding='utf-8')
            if not skills.VOLUME.search(text):
                placed.add(f'{folder.name}/{example.name}')
                example.write_text('// expected volume: 1 mm3\n' + text, encoding='utf-8', newline='\n')   # measured below
        try:
            skill = skills.load(folder, 'plugin')
        except skills.SkillError as error:
            problems.append(f'Skill {folder.name}: {error}')
            continue
        for row in skills.run_evals(skill, root):
            path = f'skills/{folder.name}/examples/{row["example"]}'
            if row['measured_mm3'] is None:
                problems.append(f'{path} does not build to a solid: {row["error"]}')
            elif f'{folder.name}/{row["example"]}' in placed or row['pass']:
                volumes[path] = row['measured_mm3']
            else:
                problems.append(f'{path} declares a volume it does not have: {row["error"]}. Take the "// expected volume" line out and it is measured for you.')
    return problems


def _catalog(root) -> list[dict]:
    from mtstudio.studio.studio_commands import library_catalog
    return [{**row, 'name': row['class']} for row in library_catalog(Path(root))]


# ---- asking a model -----------------------------------------------------------------------------------------------------------------

def _class_text(row: dict) -> str:
    """A class in a few lines, every input of it: as whole JSON it was cut off before the last inputs, and their types were then guessed."""
    inputs = []
    for item in row.get('inputs') or []:
        default = 'needed' if item.get('required') else f'= {item["default"]}' if item.get('default') else 'may be left out'
        inputs.append(f'  {item["name"]}: {item["type"]} {default}' + (f' in {item["domain"]}' if item.get('domain') else ''))
    outputs = ', '.join(f'{item["name"]}: {item["type"]}' for item in row.get('outputs') or [])
    return f'{row["qualified_name"]}: {_line(row.get("summary"), 700)}\n' + '\n'.join(inputs[:40]) + f'\n  gives {outputs}'


def _classes_for(root, words: str) -> str:
    """The library classes that bear on the description, with their inputs and outputs, so none is guessed."""
    from mtstudio.harness import mt_tools, tools  # noqa: F401  (registers mt.*)
    context = tools.ToolContext(Path(root), allow=('read',))
    names = []
    for query in [words[:300], *[part for part in re.split(r'[.,;:\n]+', words) if len(part.split()) > 1][:8]]:
        found = tools.call('mt.find_class', context, {'query': _line(query, 200), 'limit': 4, 'scope': 'standard'}) if query.strip() else {'ok': False}
        if not found['ok']:
            found = tools.call('mt.find_class', context, {'query': _line(query, 200)})
        names += [row.get('qualified_name') or row.get('name') for row in (found.get('data') or {}).get('matches') or []]
    names += ['Geometry.Solids.Box', 'Geometry.Solids.Cylinder', 'Geometry.Points.PointXYZ', 'Geometry.Boolean.BooleanUnion', 'Geometry.Boolean.BooleanDifference']
    rows = []
    for name in [item for item in dict.fromkeys(names) if item][:16]:
        facts = tools.call('mt.describe_class', context, {'name': name})
        if facts['ok']:
            rows.append(_class_text(facts['data']))
    return '\n\n'.join(rows)


def _example() -> str:
    """The shipped plugin as the answer a model should give: an example is copied more than a rule is followed."""
    folder = REPO / 'plugins' / 'brackets'
    raw = json.loads((folder / 'plugin.json').read_text(encoding='utf-8'))
    read = lambda path: (folder / path).read_text(encoding='utf-8')   # noqa: E731
    from mtstudio.harness import skills
    meta, body = skills.parse(read('skills/l-bracket/SKILL.md'), 'SKILL.md')
    cases, tasks = json.loads(read('skills/l-bracket/evals/triggers.json')), json.loads(read('skills/l-bracket/evals/evals.json'))['tasks']
    skill = {**{key: meta[key] for key in ('name', 'description', 'when', 'says', 'unless', 'tools', 'checks') if meta.get(key)}, 'body': body.strip(), 'pick': cases['pick'], 'skip': cases['skip'],
             'evals': [{'id': row['id'], 'kind': 'build', 'prompt': row['prompt'], 'why': row['why']} for row in tasks],
             'example': {'name': 'one_bracket', 'source': skills.VOLUME.sub('', read('skills/l-bracket/examples/one_bracket.mt')).strip(), 'solids': 1}}   # the volume is measured, not written by the model
    return json.dumps({'name': raw['name'], 'description': raw['description'], 'classes': [{'name': 'LBracket', 'source': read('classes/LBracket.mt')}], 'commands': raw['commands'],
                       'buttons': raw['ribbon'][0]['buttons'], 'checks': [{'name': 'OneBracket', 'source': read('checks/OneBracket.mt'), 'solids': 1}], 'chat_commands': [], 'notes': '', 'skills': [skill],
                       'assumed': ['The outer corner of the base is its origin.']}, ensure_ascii=False)


def write(root, words: str, ask, job=None, ask_first: bool = False) -> dict:
    """The draft: {id, name, folder, files, problems, notes, assumed, rounds}, or {questions} when something essential is missing."""
    stop = (lambda: job.cancelled) if job is not None else (lambda: False)
    say = (lambda part, text: job.update(part, text)) if job is not None else (lambda part, text: None)
    if ask_first:
        say(0, 'Reading what you wrote')
        try:
            missing = maker.questions('plugin', words, ask, stop)
        except Stopped:
            return {}
        if missing:
            return {'questions': missing}
    opening = '\n\n'.join([RULES, f'An example of a whole answer, for another request:\n{_example()}', f'Library classes that may help, with their inputs and outputs:\n{_classes_for(root, words)}',
                           f'What the person wants:\n<<<\n{words}\n>>>'])
    best, said, wrong = None, '', []
    for number in range(ROUNDS):
        if stop():
            break
        say(number / ROUNDS, 'Writing the plugin' if not number else f'Correcting {len(wrong)} thing{"" if len(wrong) == 1 else "s"} the check found')
        messages = [{'role': 'user', 'content': opening}]
        if number:
            messages += [{'role': 'assistant', 'content': said}, {'role': 'user', 'content': 'Your answer was tried. Fix these and give the whole JSON object again, with the rest as it was:\n- ' + '\n- '.join(wrong)}]
        try:
            said = ask(messages, stop, schema=SCHEMA)
        except Stopped:
            break
        except (RuntimeError, ValueError) as error:   # its limit, a lost connection: what it had written so far is not thrown away
            if best is None:
                raise
            best['stopped'] = str(error)[:400]
            break
        try:
            answer = maker.read_object(said, 'description')
        except ValueError:
            wrong = ['The answer is not one JSON object with name, description, classes, commands, buttons and checks.']
            continue
        name, files = files_of(answer)
        say((number + 0.6) / ROUNDS, 'Trying it on a copy of the library')
        tried = check(root, files)
        files = tried.pop('files', files)
        wrong = tried['problems']
        if best is None or len(wrong) <= len(best['problems']):   # as many left: the later one, which has the earlier ones fixed
            best = {'name': name, 'folder': f'plugins/{name}', 'files': files, 'problems': wrong, 'notes': tried['notes'], 'assumed': [_line(row) for row in (answer.get('assumed') if isinstance(answer.get('assumed'), list) else [])][:8],
                    'about': _line(answer.get('description')), 'rounds': number + 1}
        if not wrong:
            break
    if best is None and not stop():
        raise ValueError('The model did not write a plugin that can be read. Try again, say it more simply, or choose a larger model.')
    if best:
        best['id'] = maker.keep(root, 'plugin', best, words=words)
    return best or {}


def start(root, words: str, *, answers=None, ask_first: bool = False, model: str = '', opencode: str = '', manager=None, ask=None) -> dict:
    """Have the draft written in the background. Returns the job and the model that writes it."""
    from mtstudio.harness import skill_from_words
    from mtstudio.harness.jobs import MANAGER
    words = str(words or '').replace('\r\n', '\n').strip()
    if len(words) < MIN_WORDS:
        raise ValueError('Say what the plugin should add: which buttons or commands, what each makes, and the sizes it asks for.')
    if len(words) > MAX_WORDS:
        raise ValueError(f'The description is longer than {MAX_WORDS} characters: keep to what the plugin adds.')
    name, online = 'a scripted model', False
    if ask is None:
        ask, name, online = skill_from_words.asker(root, model, opencode)
    job = (manager or MANAGER).submit('plugin-draft', 'Write a plugin', lambda job: write(root, maker.with_answers(words, answers), ask, job, ask_first=ask_first), exclusive_key='plugin-draft')
    return {'job': job.id, 'model': name, 'online': online}


def status(job_id: str, manager=None, stop: bool = False) -> dict:
    return maker.job_status('plugin', job_id, manager, stop)


# ---- saving -------------------------------------------------------------------------------------------------------------------------

def save(root, files) -> dict:
    """Write a reviewed draft as `plugins/<Name>/` beside the library, switched off. Refuses a name in use and a manifest the app would not read."""
    from mtstudio.studio import studio_plugins
    refused = _refused(files)
    if refused:
        raise ValueError(refused)
    with tempfile.TemporaryDirectory(prefix='mt-plugin-', ignore_cleanup_errors=True) as temp:   # read before anything is written beside the library
        _put(Path(temp) / 'Draft', files)
        manifest = studio_plugins.read_manifest(Path(temp) / 'Draft')
        wrong = studio_plugins.check_classes(manifest)
    wrong = [row for row in _taken(root, manifest) if 'choose another name' in row] + wrong
    if wrong:
        raise ValueError(' '.join(wrong))
    base = Path(root).resolve().parent / 'plugins'
    folder = base / manifest['name']
    if folder.exists():
        raise ValueError(f'There is a folder plugins/{manifest["name"]} already: choose another name (an existing plugin is never overwritten).')
    try:
        _put(folder, files)
    except OSError:
        shutil.rmtree(folder, ignore_errors=True)   # half a plugin is never left behind
        raise
    return {'id': manifest['id'], 'name': manifest['name'], 'folder': f'plugins/{manifest["name"]}', 'files': sorted(files)}


# ---- an agent's draft ---------------------------------------------------------------------------------------------------------------

def _draft_tool(context, keep_anyway=False, **answer) -> dict:
    from mtstudio.harness.tools import ToolError, result, source
    name, files = files_of(answer)
    tried = check(context.root, files)
    files = tried.pop('files', files)
    if tried['problems'] and not keep_anyway:
        raise ToolError('The draft was tried and is not ready:\n- ' + '\n- '.join(tried['problems']), hint='Fix these and call plugin_draft again with the whole plugin. If you tried twice, call it with '
                        'keep_anyway=true: the person then sees what is left to fix.')
    draft = {'name': name, 'folder': f'plugins/{name}', 'files': files, **tried, 'assumed': [_line(row) for row in answer.get('assumed') or []][:8], 'about': _line(answer.get('description'))}
    try:
        draft_id = maker.keep(context.root, 'plugin', draft, by='an agent')
    except ValueError as error:
        raise ToolError(str(error)) from None
    shown = {'id': draft_id, 'kind': 'plugin', 'name': name, 'project': '', **tried}
    context.state['maker_draft'] = shown
    return result({**shown, 'note': 'Kept as a draft. It is NOT installed: the person reads it on Agentic > Plugins, presses Save plugin there, and turns it on.'}, [source('plugin', f'draft:{name}', name)])


def register_tools() -> None:
    from mtstudio.harness.tools import Param, Tool, register

    def rows(name, about):
        return Param(name, 'array', about, False, default=[], items='object')
    register(Tool('plugin.draft', 'Draft a plugin', 'Draft a plugin (ribbon buttons, commands made of Studio editing steps, MT classes, Chat commands, agent notes, skills with a worked example) and have it tried on a copy of the library: classes and examples built, '
                  'commands run on an empty model. Read the skill write-a-plugin first. It installs nothing: a person reads the draft and saves it on Agentic > Plugins. Only when the person asked for a plugin.',
                  (Param('name', 'string', 'One word starting with a capital, such as Brackets'), Param('description', 'string', 'What it adds, one or two lines'),
                   rows('commands', '{id, label, description, inputs: [{name, description, default}], steps: [{command, params}]}'), rows('buttons', '{label, icon, tip, and either class or command}'),
                   rows('classes', '{name, source}: a whole MT file each'), rows('checks', '{name, source, solids}: a model that uses each class'), rows('chat_commands', '{name, description, hint, text}'),
                   rows('skills', '{name, description, when, body, pick, skip, evals, example: {name, source, solids}}: a method for using its parts, as write-a-skill says'),
                   Param('notes', 'string', 'Standing rules for agents, under 1500 characters', False, default=''), Param('assumed', 'array', 'What you decided that the person did not say', False, default=[]),
                   Param('keep_anyway', 'boolean', 'Keep it although the check found something', False, default=False)),
                  _draft_tool, access='propose', returns='{id, name, problems, notes, note}'))


register_tools()


if __name__ == '__main__':   # the scratch process `check` starts
    import contextlib
    out = sys.stdout
    with contextlib.redirect_stdout(sys.stderr):
        answer_ = _try_here(Path(sys.argv[1]))
    print(json.dumps(answer_, ensure_ascii=False), file=out)
