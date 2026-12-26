"""The Chat's slash commands that need the Studio but no language model: /check, /measure, /param and /diff.

Each one answers at once with a card for the Chat thread, measured on the draft on screen (or the saved file when there is no draft):

  /check [brief|<evaluator> [name=value ...]]   the project's Brief, or one evaluator, with pass/fail and the values
  /measure                                      mass, volume and bounding box; with two 3D picks also their distance and angle
  /param <name> <value with unit>               a parameter changed in a copy of the draft by the Studio's own parameter.set command,
                                                checked against the project's rules (harness/guards.py); the Chat puts it in the draft
                                                (/api/harness/guard again, then the editor), or asks first, as for its own changes
  /diff                                         what the draft changes against the saved file, in MT terms (studio_versions.semantic_diff)
  /skills                                       the skills the Chat can be handed, with their `when` words; each is also /<name> <task>
  /brief                                        the project's Brief with pass/fail (the same as /check brief); /brief <text> is the window's
  /goal <sentence>                              the sentence read as a Brief requirement (harness/goal.py) and measured on the draft; the
                                                person adds it to the Brief, then may start a run that stops when it passes
  /<project command> [arguments]                a file in <project>/harness/commands (`prompt`): the filled message, its skill and checks
  /remember <fact>, /forget <words>, /memory    the project's remembered facts, through chat/service.py as the Chat's "remember that ..." and
                                                "forget that ..." and the Project memory page (the 40-fact cap; several matches forget nothing)
  /clash [clearance=2mm], /mates                geometry.interference and assembly.mates on the draft, each thing found a row
  /explain <module>                             a module's class, inputs with values, what it uses and what uses it, from the text alone
  /model [name]                                 the Chat, agent and helper models and where each choice comes from; with a name the Chat's is
                                                switched by Preferences' own save (chat/model.py), unless the environment sets it
  /status                                       Ollama's installed and loaded models (short timeout), the GPU queue, the jobs and runs working
  /context                                      how full the thread (sent by the window) is for the local model (chat/context.py estimates)
  /find <words | output type>, /class <Name>    Standard Library classes from the library's own declarations (harness/mtlib.py)
  /material [module] [name]                     the model's materials and densities, or a change to one, offered as /param offers its change
  /checkpoint [message]                         a named version of the saved file (studio_versions.checkpoint, as the Checkpoint dialog)
  /compact [keep|undo], /recap                  older turns folded for the model, and a recap of the thread (chat/compact.py)

/remember, /forget and /model <name> change what a person decides, so they are answered only from the Studio window (run's from_window).

/help, /undo, /new and the others need no server and are answered in the window (ui/src/chat/slashCommands.js). A wrong argument is a
short card that says what to type, never an error page: `run` answers ValueError as such a card.
"""
from __future__ import annotations

import difflib
import re
from collections import Counter
from pathlib import Path

from mtstudio.harness import units

SERVER_COMMANDS = ('check', 'measure', 'param', 'diff', 'skills', 'brief', 'prompt', 'remember', 'forget', 'memory', 'clash', 'mates', 'explain',
                   'model', 'status', 'context', 'goal')
NO_FILE = ('skills', 'prompt', 'remember', 'forget', 'memory', 'model', 'status', 'context')   # answered with no model open
NUMBER = re.compile(r'^\s*(-?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?)\s*([^\d\s].*?)?\s*$')
NAME = re.compile(r'^[A-Za-z_]\w*$')


class Refusal(ValueError):
    """A command that cannot run as typed: the message says what to type instead."""


def card(command: str, title: str, *, ok: bool = True, rows: list | None = None, lines: list | None = None, **extra) -> dict:
    """What the Chat shows: a title, rows of [label, value, status] and lines of text; `ok` false draws it as a refusal."""
    return {'command': command, 'title': title, 'ok': ok, 'rows': rows or [], 'lines': [line for line in (lines or []) if line], **extra}


def _safe_path(source_path: str) -> str:
    path = str(source_path or '').replace('\\', '/').strip()
    if not path:
        raise Refusal('Open a model first: the command works on the model open in the Studio.')
    if path.startswith('/') or ':' in path or '..' in path.split('/') or not path.lower().endswith('.mt'):
        raise Refusal(f'{path} is not a model in the library.')
    return path


def _saved(root: Path, source_path: str) -> str | None:
    file = Path(root) / source_path
    if not file.is_file():
        return None
    from mtstudio.language.mt_source_document import read_source
    return read_source(file)


def _same(a: str | None, b: str | None) -> bool:
    return (a or '').replace('\r\n', '\n').strip() == (b or '').replace('\r\n', '\n').strip()


def _draft_of(root: Path, source_path: str, source) -> tuple[str | None, bool]:
    """(the text to measure, whether it is an unsaved draft). None means: measure the saved file."""
    saved = _saved(root, source_path)
    if isinstance(source, str) and source.strip() and not _same(source, saved):
        return source, True
    if saved is None:
        raise Refusal(f'There is no model at {source_path}.')
    return None, False


def show(value, unit: str = '') -> str:
    """A measured value as a person reads it: lengths in mm, volumes in cm3, plain numbers to four figures."""
    if value is None:
        return 'no value'
    if isinstance(value, bool):
        return 'yes' if value else 'no'
    if not isinstance(value, (int, float)):
        return str(value)
    key = units.normal(unit)
    if key == 'm':
        value, unit = value * 1000, 'mm'
    elif key == 'm3':
        value, unit = value * 1e6, 'cm³'
    elif key == 'm2':
        value, unit = value * 1e6, 'mm²'
    elif key == 'count':
        unit = ''
    text = f'{value:.4g}' if isinstance(value, float) else str(value)
    if 'e' in text:
        text = f'{value:.3e}'
    return f'{text} {units.label(unit) if units.known(unit) and key not in ("m", "m3", "m2") else unit}'.strip()


def _evaluators():
    from mtstudio.harness import builtin  # noqa: F401  (importing registers the evaluators)
    from mtstudio.harness import evaluators
    for name in ('assembly_evaluators', 'fabrication_evaluators', 'motion_evaluators', 'robotics_evaluators', 'drawing_evaluators', 'model_lints', 'part_grade', 'part_topology'):
        try:   # the others register theirs when imported; one that cannot load here only leaves its evaluators out
            __import__(f'mtstudio.harness.{name}')
        except Exception:   # noqa: BLE001
            pass
    return evaluators


def _context(root: Path, source_path: str, source):
    evaluators = _evaluators()
    text, unsaved = _draft_of(root, source_path, source)
    return evaluators.Context(root, source_path, source=text), unsaved


def _where(unsaved: bool) -> str:
    return 'On the unsaved draft.' if unsaved else 'On the saved file (there is no unsaved draft).'


# ---- /check -------------------------------------------------------------------------------------------------------------------------

def _argument(text: str):
    text = text.strip()
    if text.lower() in ('true', 'false'):
        return text.lower() == 'true'
    found = NUMBER.match(text)
    if found:
        number = float(found[1])
        unit = (found[2] or '').strip()
        if not unit:
            return number
        if units.family(unit) is None:
            raise Refusal(f'{unit} is not a unit the evaluators know.')
        base = {'length': 'm', 'angle': 'deg', 'mass': 'kg', 'area': 'm2', 'volume': 'm3'}.get(units.family(unit))
        return units.convert(number, unit, base) if base else number
    return text.strip('"\'')


def check(root: Path, source_path: str, source, words: list[str]) -> dict:
    evaluators = _evaluators()
    what = words[0] if words else 'brief'
    if what.lower() in ('brief', 'all'):
        return _check_brief(root, source_path, source)
    if what not in evaluators.REGISTRY:
        near = difflib.get_close_matches(what, list(evaluators.REGISTRY), n=3, cutoff=0.5)
        raise Refusal(f'There is no evaluator {what}.' + (f' Did you mean {", ".join(near)}?' if near else '') + ' Type /check and a space to see them.')
    args = {}
    for word in words[1:]:
        if '=' not in word:
            raise Refusal(f'Write an evaluator argument as name=value, such as clearance=2mm (not {word}).')
        key, value = word.split('=', 1)
        args[key.strip()] = _argument(value)
    context, unsaved = _context(root, source_path, source)
    try:
        rows = evaluators.run(what, context, args)
    except ValueError as error:   # a wrong argument: what it takes
        raise Refusal(str(error)) from error
    label = evaluators.get(what).label
    def verdict(row):   # a yes/no result passes or fails; a number is measured (the Brief judges numbers against limits)
        if row['status'] != 'ok':
            return {'failed': 'fail', 'unavailable': 'unknown'}.get(row['status'], row['status'])
        return ('pass' if row['value'] else 'fail') if isinstance(row['value'], bool) else 'measured'
    notes = sorted({row['note'] for row in rows if row.get('note')})
    shown = [[row['quantity'].replace('_', ' '), show(row['value'], row['unit']), verdict(row)] for row in rows]
    ok = all(row[2] in ('pass', 'measured', 'not_applicable') for row in shown)
    return card('check', f'{label} ({what})', ok=ok, rows=shown,
                lines=[*notes[:3], _where(unsaved)], evaluator=what)


def brief(root: Path, source_path: str, source) -> dict:
    """/brief: the Brief's requirements with pass/fail, as /check brief. (/brief <text> opens the Brief's form in the window.)"""
    return {**_check_brief(root, source_path, source), 'command': 'brief'}


def _check_brief(root: Path, source_path: str, source) -> dict:
    from mtstudio.harness import brief as briefs
    from mtstudio.harness import guards, verification
    project = guards.project_of(source_path)
    if not project:
        raise Refusal('Only a model in a User Library project has a Brief. Run one evaluator instead, such as /check geometry.mass.')
    brief = briefs.read(root, project)['brief']
    if not brief['requirements']:
        return card('check', f'The Brief of {project} has no requirements', ok=True,
                    lines=['Add requirements in Agentic > Brief, or run one evaluator: /check geometry.mass or /check model.builds.'])
    context, unsaved = _context(root, source_path, source)
    report = verification.verify_brief(brief, context, verification.answers_of(root, project))
    rows = []
    for row in report['verdicts']:
        value = show(row.get('value'), row.get('unit') or '') if row.get('value') is not None else ''
        rows.append([f"{row['id']} {row.get('title') or ''}".strip(), value or (row.get('note') or ''), row['verdict']])
    summary = report['summary']
    counts = ', '.join(f'{n} {name.replace("_", " ")}' for name, n in summary['counts'].items() if n)
    return card('check', f'Brief of {project}: {summary["overall"].replace("_", " ")}', ok=summary['overall'] not in ('blocked',), rows=rows,
                lines=[summary['explanation'], counts, _where(unsaved)], overall=summary['overall'])


# ---- /goal --------------------------------------------------------------------------------------------------------------------------

def goal(root: Path, source_path: str, source, text: str) -> dict:
    """/goal <sentence>: the sentence read as a Brief requirement (harness/goal.py) and measured on the draft through the Brief's own check.
    Nothing is written here: the window shows Add to the Brief (the person accepts it) and then Start a run until this passes, whose goal is
    the requirement's id. A sentence that cannot be read comes back `unparsed`: the window opens the Brief's Add requirement form with it."""
    from mtstudio.harness import brief as briefs
    from mtstudio.harness import goal as goals
    from mtstudio.harness import guards, verification
    from mtstudio.studio.studio_commands import list_parameters
    project = guards.project_of(source_path)
    if not project:
        raise Refusal('Only a model in a User Library project has a Brief. Open a model of a project, then type /goal and the requirement in words.')
    text = ' '.join(str(text or '').split())
    if not text:
        raise Refusal('Write /goal and the requirement in words, such as /goal keep the mass under 2 kg.')
    model = source if isinstance(source, str) and source.strip() else _saved(root, source_path)
    parameters = {row['name']: _current(model, row['name'])[1] for row in list_parameters(model)} if model else {}
    try:
        found = goals.parse(text, parameters)
    except goals.NotUnderstood as error:
        return card('goal', 'Not read as a requirement', ok=False, unparsed=True, text=text,
                    lines=[str(error), 'The Brief\'s Add requirement form is open with your words: choose what measures it and the limit, then Save.'])
    requirement = found['requirement']
    brief = briefs.read(root, project)['brief']
    existing = next((row for row in brief['requirements'] if goals.same(row, requirement)), None)
    rid = existing['id'] if existing else briefs.next_id(brief)
    row = existing or {**requirement, 'id': rid}
    context, unsaved = _context(root, source_path, source)
    verdict = verification.verify_brief({'requirements': [row]}, context)['verdicts'][0]
    check = row['check']
    measured = f"{check['evaluator']} {check.get('quantity') or ''}".strip() + ''.join(f' {key}={value}' for key, value in (check.get('args') or {}).items())
    now = show(verdict['value'], row.get('unit') or '') if verdict.get('value') is not None else (verdict.get('note') or 'not measured')
    rows = [['Requirement', found['understood'], ''], ['Measured by', measured, ''], ['Now', now, verdict['verdict']]]
    lines = [f'The Brief already has this as {rid} ({existing["status"]}): a run can aim at it.' if existing
             else f'Not on the Brief yet: Add to the Brief saves it as a requirement agreed by you. The Chat does not write the Brief: you do.',
             'It already passes, so no run is needed.' if verdict['verdict'] == 'pass' else '',
             f'Equal within ± {requirement["tolerance"]:g} {units.label(requirement.get("unit") or "")}; change the tolerance on the Brief.'.replace(' ;', ';') if requirement['op'] == '==' else '',
             _where(unsaved)]
    return card('goal', f'Goal: {found["understood"]}', rows=rows, lines=lines, project=project, requirement=requirement, id=rid,
                existing=rid if existing else '', verdict=verdict['verdict'], task=f'Meet the requirement: {text}')


# ---- /measure -----------------------------------------------------------------------------------------------------------------------

def measure(root: Path, source_path: str, source, picks: list) -> dict:
    evaluators = _evaluators()
    context, unsaved = _context(root, source_path, source)
    rows, lines = [], []
    found = {row['quantity']: row for row in evaluators.run('geometry.mass', context)}
    if found.get('mass', {}).get('status') == 'ok':
        mass = found['mass']
        rows.append(['Mass', show(mass['value'], 'kg'), ''])
        rows.append(['Volume', show(found['volume']['value'], 'm3'), ''])
        size = [found[f'size_{axis}']['value'] for axis in 'xyz']
        rows.append(['Bounding box', ' × '.join(f'{value * 1000:.4g}' for value in size) + ' mm', ''])
        rows.append(['Solids', show(found['parts']['value'], 'count'), ''])
        if found['parts_without_material']['value']:
            lines.append(f"{found['parts_without_material']['value']} solid(s) have no material, so they add no mass.")
    else:
        row = next(iter(found.values()), {})
        lines.append(f"Mass and size could not be measured: {row.get('note') or row.get('status') or 'no reason given'}.")
    picks = [pick for pick in (picks or []) if isinstance(pick, dict) and pick.get('body')][-2:]
    if len(picks) == 2:
        from mtstudio.studio.studio_analysis import run_analysis
        options = {'picks': [{'body': str(pick['body']), 'point': pick.get('point'), 'kind': pick.get('kind') if pick.get('kind') in ('face', 'edge', 'vertex') else 'auto'} for pick in picks]}
        try:
            report = run_analysis(Path(root), source_path, 'measure', options, context.source)
        except ValueError as error:
            lines.append(f'The two picks could not be measured: {error}')
        else:
            between = (report.get('report') or {}).get('between') or {}
            names = [f"{pick.get('kind') or 'item'} of {pick.get('owner') or pick['body']}" for pick in picks]
            lines.insert(0, f'Between the {names[0]} and the {names[1]}:')
            for key, label in (('distance_m', 'Shortest distance'), ('plane_gap_m', 'Distance between the planes'), ('axis_gap_m', 'Distance between the axes'),
                               ('centre_distance_m', 'Distance between the centres'), ('angle_deg', 'Angle')):
                if key in between:
                    rows.append([label, show(between[key], 'deg' if key == 'angle_deg' else 'm'), ''])
    elif len(picks) == 1:
        lines.append('One item is picked: pick a second face, edge or corner with the crosshair by the Chat box, then /measure again for the distance and angle between them.')
    else:
        lines.append('For a distance or an angle: pick two faces, edges or corners with the crosshair by the Chat box, then /measure.')
    lines.append(_where(unsaved))
    return card('measure', 'Measure', ok=bool(rows), rows=rows, lines=lines)


# ---- /param -------------------------------------------------------------------------------------------------------------------------

def parse_param(words: list[str]) -> tuple[str, str]:
    """`/param width 80 mm` -> ('width', '80 mm'); also width=80mm. The value is a number with an optional unit, or an MT expression."""
    text = ' '.join(words).strip()
    if '=' in text.split(' ', 1)[0]:
        text = text.replace('=', ' ', 1)
    parts = text.split(None, 1)
    if len(parts) < 2:
        raise Refusal('Write /param, the parameter name and the value with its unit, such as /param width 80 mm.')
    name, value = parts[0], parts[1].strip()
    if not NAME.match(name):
        raise Refusal(f'{name} is not a parameter name.')
    found = NUMBER.match(value)
    if found and found[2]:
        unit = found[2].strip()
        if units.family(unit) is None:
            raise Refusal(f'{unit} is not a unit. Write the value with a unit such as mm, m, in, deg or kg.')
        value = f'{found[1]} {unit}'
    return name, value


def _current(source: str, name: str) -> tuple[str, str]:
    """(the default as written, its unit) of a parameter, or ('', '')."""
    from mtstudio.studio.studio_configuration import parameter_default_span
    try:
        _, start, end = parameter_default_span(source, name)
    except ValueError:
        return '', ''
    written = source[start:end].replace('default', '', 1).strip()
    found = NUMBER.match(written)
    return written, (found[2] or '').strip() if found else ''


def param(root: Path, source_path: str, source, words: list[str]) -> dict:
    from mtstudio.harness import guards
    from mtstudio.harness.draft import Draft
    from mtstudio.studio.studio_commands import list_parameters
    name, value = parse_param(words)
    before = source if isinstance(source, str) and source.strip() else _saved(root, source_path)
    if before is None:
        raise Refusal(f'There is no model at {source_path}.')
    names = [row['name'] for row in list_parameters(before)]
    if name not in names:
        near = difflib.get_close_matches(name, names, n=3, cutoff=0.5)
        raise Refusal(f'There is no parameter {name}.' + (f' Did you mean {", ".join(near)}?' if near else '')
                      + (f' The parameters are: {", ".join(names)}.' if names else ' This model has no parameters; change a module input in the editor instead.'))
    was, was_unit = _current(before, name)
    given = NUMBER.match(value)
    if given and given[2] and was_unit and units.family(was_unit) and units.family(given[2]) != units.family(was_unit):
        raise Refusal(f'{name} is a {units.family(was_unit)} (now {was}); {value} is a {units.family(given[2])}.')
    draft = Draft(root, source_path, before)
    try:
        draft.apply('parameter.set', {'values': {name: value}})
    except (ValueError, KeyError) as error:
        raise Refusal(f'{name} could not be set to {value}: {str(error).splitlines()[0]}') from error
    now, _ = _current(draft.source, name)
    if _same(draft.source, before):
        return card('param', f'{name} is already {now or value}', rows=[[name, now or value, '']], lines=['Nothing to change.'])
    rows = guards.check_source(root, source_path, before, draft.source)
    failed = [row['message'] for row in rows if row.get('level') == 'fail']
    lines = [f'A bare number is taken in the unit of {name} ({was_unit}).' if given and not given[2] and was_unit else '']
    if failed:
        return card('param', f'{name} was not changed', ok=False, rows=[[name, f'{was} → {now}', 'fail']], lines=[*failed, 'The project\'s rules keep it as it is.'], guards=rows)
    return card('param', f'Set {name} to {now or value}', rows=[[name, f'{was} → {now}', '']], lines=[*lines, *[row['message'] for row in rows]],
                guards=rows, proposed_source=draft.source, label=f'{name} = {now or value}')


# ---- /diff --------------------------------------------------------------------------------------------------------------------------

def diff(root: Path, source_path: str, source) -> dict:
    from mtstudio.studio.studio_versions import semantic_diff
    saved = _saved(root, source_path)
    if saved is None:
        return card('diff', 'Not saved yet', lines=['This model has no saved file to compare with: all of it is new.'])
    if not isinstance(source, str) or _same(source, saved):
        return card('diff', 'No changes', lines=['The draft is the same as the saved file.'])
    found = semantic_diff(Path(root), source_path, saved, source)
    if found.get('errors'):
        side = 'draft' if 'after' in found['errors'] else 'saved file'
        return card('diff', 'Could not compare', ok=False, lines=[f'The {side} could not be read as MT: {next(iter(found["errors"].values()))}'])
    short = lambda symbol: symbol.split('.', 1)[-1] if symbol.count('.') > 1 else symbol
    rows = []
    for row in found['changed']:
        for field in row['fields']:
            if field['field'] in ('value_number', 'unit') and any(f['field'] == 'expression_text' for f in row['fields']):
                continue
            rows.append([short(row['symbol']), f"{field['before'] if field['before'] is not None else '—'} → {field['after'] if field['after'] is not None else '—'}", 'changed'])
    rows += [[short(row['symbol']), row.get('type') or row.get('value') or '', 'added'] for row in found['added']]
    rows += [[short(row['symbol']), row.get('type') or row.get('value') or '', 'removed'] for row in found['removed']]
    seen = {row[0] for row in rows}
    rows += [[row['slot'], f"{row['before'] or '—'} → {row['after'] or '—'}", 'changed'] for row in found['bindings'] if row['slot'] not in seen][:40]
    if not rows:
        return card('diff', 'No model changes', lines=['The text differs from the saved file (layout or comments), but no object, parameter or binding changed.'])
    return card('diff', 'Draft against the saved file', rows=rows[:60], lines=[found['summary'][:1].upper() + found['summary'][1:], 'Nothing is saved until you save.'])


# ---- /skills ------------------------------------------------------------------------------------------------------------------------

def skill_rows(root: Path, project: str | None) -> list[dict]:
    """The skills a person can name in the Chat (/<name> <task>): every one but the reference skills (user-invocable: false)."""
    from mtstudio.harness import skills
    found, _ = skills.discover(root, project or None)
    return [{'name': skill.name, 'description': skill.description, 'when': list(skill.when), 'scope': skill.scope}
            for skill in sorted(found.values(), key=lambda item: (item.scope != 'project', item.name)) if skill.invocable]


def list_skills(root: Path, source_path: str) -> dict:
    from mtstudio.harness import guards
    path = str(source_path or '').replace('\\', '/')
    project = guards.project_of(path) if path.startswith('User Library/') else None
    rows = skill_rows(root, project)
    commands, problems = prompt_commands(root, project)   # the project's own commands ride along, so the window reads both at once
    commands = [{key: value for key, value in row.items() if key != 'body'} for row in commands]
    if not rows:
        return card('skills', 'No skills', lines=['There are no skills to hand the Chat. They are folders in skills/ (Agents > Skills).'],
                    skills=[], commands=commands, command_problems=problems)
    first = lambda text: text.split('. ')[0].rstrip('.') + '.'
    return card('skills', f'Skills ({len(rows)})', rows=[[f"/{row['name']}", first(row['description']), ', '.join(row['when'][:6])] for row in rows],
                lines=['The Chat picks a skill when your words match its words (the last column). To hand it one yourself, type /<skill> and the task, '
                       'such as /sheet-metal-part a tray 200 x 100 mm.', *problems[:3]], skills=rows, commands=commands, command_problems=problems)


# ---- project commands: <project>/harness/commands/<name>.md ------------------------------------------------------------------------
#
# A person writes them (no agent tool does); docs/agentic/PROMPT_COMMANDS.md has the format. Front matter as a SKILL.md (`key: value`,
# lists as [a, b]): label, description, argument-hint, skill, checks, arguments (typed: chat/command_args.py); the body is the message,
# with $name of each typed argument, $ARGUMENTS and $1..$9 filled in.

COMMAND_FILE = re.compile(r'^[a-z][a-z0-9-]{0,39}$')
COMMANDS_DIR = ('harness', 'commands')
COMMAND_KEYS = {'label', 'description', 'argument-hint', 'skill', 'checks', 'arguments'}   # arguments: typed, chat/command_args.py
# The window's own commands (ui/src/chat/slashCommands.js SLASH_HELP and the panel's everyday and library commands): they win a clash.
BUILTIN_NAMES = frozenset(('help', 'check', 'measure', 'param', 'diff', 'brief', 'skills', 'plan', 'mode', 'proposal', 'agent', 'variant',
                           'undo', 'redo', 'new', 'room', 'selected', 'inspect', 'methods', 'similar', 'prompt', 'remember', 'forget', 'memory',
                           'clash', 'mates', 'explain', 'model', 'status', 'context', 'goal'))
MAX_BODY = 6000
_read_cache: dict = {}   # path -> ((mtime_ns, size), parsed): a file is read again only when it changed


def commands_folder(root: Path, project: str | None) -> Path | None:
    from mtstudio.harness import skills
    folder = skills.project_root(root, project)   # checks the project name and that the project exists
    return folder.parent.parent.joinpath(*COMMANDS_DIR) if folder is not None else None


def parse_command(text: str, name: str) -> dict:
    """One command file as {name, label, description, hint, skill, checks, body}; SkillError (a ValueError) says what is wrong."""
    from mtstudio.harness import skills
    from mtstudio.studio.chat import command_args
    where = f'commands/{name}.md'
    text, typed = command_args.take_arguments(text)   # its items hold commas and colons: read apart from the other fields
    meta, body = skills.parse(text, where)
    arguments = command_args.parse_arguments(typed, where) if typed is not None else []
    unknown = sorted(set(meta) - COMMAND_KEYS)
    if unknown:
        raise skills.SkillError(f'{where}: {", ".join(unknown)} is not a command field; the fields are {", ".join(sorted(COMMAND_KEYS))}.')
    checks = meta.get('checks') or []
    checks = [checks] if isinstance(checks, str) else checks
    for check in checks:
        if not re.fullmatch(r'[A-Za-z][\w.]*', check):
            raise skills.SkillError(f'{where}: check {check!r} is not an evaluator name or brief.')
    skill = meta.get('skill') or ''
    if skill and (not isinstance(skill, str) or not re.fullmatch(r'[a-z0-9][a-z0-9-]*', skill)):
        raise skills.SkillError(f'{where}: skill {skill!r} is not a skill name.')
    if not body.strip():
        raise skills.SkillError(f'{where}: the body (the message the command sends) is empty.')
    if len(body) > MAX_BODY:
        raise skills.SkillError(f'{where}: the body is longer than {MAX_BODY} characters.')
    text_of = lambda key: meta.get(key) if isinstance(meta.get(key), str) else ''
    return {'name': name, 'label': text_of('label') or name, 'description': text_of('description'),
            'hint': text_of('argument-hint') or command_args.hint_of(arguments), 'skill': skill, 'checks': list(checks), 'body': body,
            'arguments': arguments}


def _read_command(file: Path) -> dict:
    stat = file.stat()
    key, stamp = str(file), (stat.st_mtime_ns, stat.st_size)
    held = _read_cache.get(key)
    if held and held[0] == stamp:
        return held[1]
    parsed = parse_command(file.read_text(encoding='utf-8'), file.stem)
    _read_cache[key] = (stamp, parsed)
    return parsed


def plugin_command_folders(root: Path) -> list:
    """The prompt-command folders of the plugins a person enabled (studio_plugins), same file format; [] while there are none."""
    try:
        from mtstudio.studio import studio_plugins
        return list(getattr(studio_plugins, 'plugin_command_dirs', lambda root: [])(root) or [])
    except Exception:   # noqa: BLE001  (a broken plugin state never stops the project's own commands)
        return []


def _scan_commands(folder: Path, scope: str, rows: list, problems: list) -> None:
    taken = {row['name'] for row in rows}
    for file in sorted(Path(folder).glob('*.md')):
        name = file.stem
        if not COMMAND_FILE.match(name) or file.is_symlink() or not file.is_file():
            problems.append(f'commands/{file.name}: a command file name is lower-case letters, digits and -, such as tighten-walls.md.')
            continue
        if name in BUILTIN_NAMES:
            problems.append(f'commands/{file.name}: /{name} is a built-in command, which wins; rename the file.')
            continue
        if name in taken:   # the project's own command (or an earlier plugin's) wins
            continue
        try:
            rows.append({**_read_command(file), 'scope': scope})
        except (OSError, ValueError) as error:
            problems.append(str(error))


def prompt_commands(root: Path, project: str | None, extra_dirs=None) -> tuple[list[dict], list[str]]:
    """(the commands, problems): the project's own, then those in `extra_dirs` (default: the enabled plugins' command folders) whose
    names the project does not use. A file with a bad name, a broken file or a built-in's name is left out and described."""
    rows, problems = [], []
    folder = commands_folder(root, project)
    if folder is not None and folder.is_dir():
        _scan_commands(folder, 'project', rows, problems)
    for extra in (plugin_command_folders(root) if extra_dirs is None else extra_dirs):
        if extra and Path(extra).is_dir():
            _scan_commands(Path(extra), 'plugin', rows, problems)
    return rows, problems


def fill(body: str, args: str) -> str:
    """The body with $ARGUMENTS (everything typed after the command) and $1..$9 (its words; a missing one is empty) filled in."""
    words = str(args or '').split()
    text = body.replace('$ARGUMENTS', str(args or '').strip())
    text = re.sub(r'\$([1-9])(?!\d)', lambda found: words[int(found[1]) - 1] if int(found[1]) <= len(words) else '', text)
    return text.strip()


def prompt(root: Path, source_path: str, name: str, args: str, source=None) -> dict:
    """/<project command> <args>: the file read fresh, filled; the window sends `message` as the Chat message (with `skill` handed) and
    then runs each of `checks` as /check."""
    from mtstudio.harness import guards
    path = str(source_path or '').replace('\\', '/')
    project = guards.project_of(path) if path.startswith('User Library/') else ''
    name = str(name or '').strip().lstrip('/').lower()
    if not COMMAND_FILE.match(name) or name in BUILTIN_NAMES:
        raise Refusal(f'/{name} is not a project command.')
    rows, problems = prompt_commands(root, project)
    found = next((row for row in rows if row['name'] == name), None)
    if found is None:
        problem = next((line for line in problems if f'commands/{name}.md' in line), '')
        raise Refusal(problem or (f'{project} has no command /{name} (harness/commands/{name}.md), and no enabled plugin has one.' if project
                                  else f'There is no command /{name}: project commands belong to a User Library project (open a model of one), and no enabled plugin has /{name}.'))
    body, values = found['body'], {}
    if found.get('arguments'):   # typed arguments: each checked before anything is sent (chat/command_args.py)
        from mtstudio.studio.chat import command_args
        def model_text():
            if isinstance(source, str) and source.strip():
                return source
            return _saved(root, _safe_path(source_path)) if str(source_path or '').strip() else None
        try:
            values = command_args.checked_values(found['arguments'], args, name, model_text)
        except command_args.ArgumentError as error:
            raise Refusal(str(error)) from None
        body = command_args.fill_named(body, values)
    message = fill(body, args)
    if not message:
        raise Refusal(f'/{name} filled in to an empty message.')
    return card('prompt', f'/{name}: {found["label"]}', lines=[found['description']], name=name, message=message,
                skill=found['skill'], checks=found['checks'], values=values)


# ---- /remember, /forget, /memory: the project's remembered facts (chat/service.py, chat/memory.py) -------------------------------------

def _chat(root):
    from mtstudio.studio.chat.service import chat_service
    return chat_service(root)


def _project_for_memory(payload: dict) -> str:
    project = str(payload.get('project') or '').strip()
    if not project:
        raise Refusal('Open a model of a project first: remembered facts belong to a project.')
    return project


def _memory_call(action):
    try:
        return action()
    except ValueError as error:   # 'Choose a project' and the service's own refusals: what to type instead
        text = str(error)
        raise Refusal('Open a model of a project first: remembered facts belong to a project.' if text == 'Choose a project' else text) from error


def _window_only(from_window: bool, what: str) -> None:
    if not from_window:   # a person's decision, as the Project memory page's buttons are (studio_server: X-MT-Transport)
        raise Refusal(f'{what} only from the LOOM window.')


def remember(root, payload: dict, args: str, from_window: bool) -> dict:
    """/remember <fact>: kept for the project as "remember that ..." in the Chat keeps it, refused at the cap."""
    from mtstudio.studio.chat.memory import MAX_FACTS
    project = _project_for_memory(payload)
    fact = ' '.join(str(args or '').split())
    if len(fact) < 3:
        raise Refusal('Write /remember and the fact, such as /remember the lid is ABS.')
    _window_only(from_window, 'Facts are remembered')
    found = _memory_call(lambda: _chat(root).fact_remember({'project': project, 'fact': fact}))
    count = len(found['memory'])
    if found.get('memory_full'):
        return card('remember', f'Not remembered: {project} already keeps {MAX_FACTS} facts', ok=False, refused=True,
                    lines=['Nothing is dropped to make room. Forget one first: /forget <words>, or the Project memory page (/memory lists them).'])
    if found.get('already'):
        return card('remember', 'Already remembered', rows=[['Fact', found['fact'], '']], lines=[f'{project} keeps {count} of {MAX_FACTS} facts.'])
    lines = [f'This looks like a newer value for “{found["memory_replaces"]}”. Both are kept until you merge them on the Project memory page.'
             if found.get('memory_replaces') else '',
             f'{project} keeps {count} of {MAX_FACTS} facts. The Chat reads them in every answer; /forget takes one back.']
    return card('remember', 'Remembered', rows=[['Fact', found['fact'], 'added']], lines=lines, remembered=found['fact'], project=project)


def forget(root, payload: dict, args: str, from_window: bool) -> dict:
    """/forget <fact or words>: the fact the words name goes; several equally good matches are listed and nothing goes."""
    project = _project_for_memory(payload)
    words = ' '.join(str(args or '').split())
    if len(words) < 2:
        raise Refusal('Write /forget and the fact or some of its words, such as /forget the lid is ABS. /memory lists the facts.')
    _window_only(from_window, 'Facts are forgotten')
    found = _memory_call(lambda: _chat(root).fact_forget_words({'project': project, 'query': words}, how='slash'))
    if found.get('forgot'):
        return card('forget', 'Forgotten', rows=[['Fact', found['forgot'], 'removed']],
                    lines=[f'It is no longer in the memory of {project}; the Project memory page logs it.'], forgot=found['forgot'], project=project)
    if found.get('several'):
        return card('forget', f'Several facts match “{found["query"]}”: nothing was forgotten', ok=False,
                    rows=[[f'{index}', text, ''] for index, text in enumerate(found['several'][:10], 1)],
                    lines=['Type /forget with more of the words of the one to go.'], several=found['several'])
    return card('forget', f'No remembered fact matches “{found["query"]}”', ok=False, lines=['Nothing was forgotten. /memory lists the facts.'])


def memory(root, payload: dict) -> dict:
    """/memory: the project's remembered facts, how many of the cap, and the near-duplicates the Project memory page would merge."""
    project = _project_for_memory(payload)
    found = _memory_call(lambda: _chat(root).fact_upkeep({'project': project}))
    upkeep, facts = found['upkeep'], found['memory']
    if not facts:
        return card('memory', f'{project} remembers no facts', lines=['Type /remember and a fact, or start a message with “Remember that …”.'],
                    count=0, cap=upkeep['cap'])
    doubled = {item.get('id') for group in upkeep['duplicates'] for item in group['drop']}
    rows = [[f'{index}', item['text'], 'duplicate' if item.get('id') in doubled else ''] for index, item in enumerate(facts, 1)]
    lines = [f'{upkeep["count"]} of {upkeep["cap"]} facts.' + (' Full: a new fact is refused until one is forgotten.' if upkeep['full'] else '')]
    if doubled:
        lines.append(f'{len(doubled)} marked duplicate look{"s" if len(doubled) == 1 else ""} like an older value of a newer fact: '
                     'Merge on the Project memory page keeps the newest.')
    if upkeep['full'] and upkeep['forget']:
        lines.append('Oldest unused: ' + '; '.join(f'“{item["text"]}”' for item in upkeep['forget'][:3]) + '.')
    lines.append('/forget <words> takes one back.')
    return card('memory', f'Memory of {project} ({len(facts)})', rows=rows, lines=lines, count=upkeep['count'], cap=upkeep['cap'],
                duplicates=len(upkeep['duplicates']))


# ---- /clash, /mates: the interference and mating checks, as /check runs them --------------------------------------------------------

def _evaluator_card(root: Path, source_path: str, source, command: str, evaluator: str, count: str, args: dict, clean: str) -> dict:
    """One evaluator on the draft, as /check runs it, judged by its count (0 passes), with each thing it found as a row."""
    evaluators = _evaluators()
    context, unsaved = _context(root, source_path, source)
    try:
        rows = evaluators.run(evaluator, context, args)
    except ValueError as error:   # a wrong argument: what it takes
        raise Refusal(str(error)) from error
    label = evaluators.get(evaluator).label
    head = next((row for row in rows if row['quantity'] == count), {})
    if head.get('status') != 'ok':
        reason = head.get('note') or head.get('status') or 'no reason given'
        applies = head.get('status') == 'not_applicable'
        return card(command, f'{label}: does not apply' if applies else f'{label}: not measured', ok=applies, lines=[reason, _where(unsaved)], evaluator=evaluator)
    issues = int(head.get('value') or 0)
    shown = [[row['quantity'].replace('_', ' '), show(row['value'], row['unit']), ('fail' if issues else 'pass') if row is head else '']
             for row in rows]
    shown += [[item['item'], item['detail'], 'fail'] for item in (head.get('findings') or [])[:20]]
    notes = [row['note'] for row in rows if row.get('note') and row is not head][:2]
    return card(command, f'{label}: ' + (f'{issues} to look at' if issues else clean), ok=not issues, rows=shown,
                lines=[head.get('note') or '', *notes, _where(unsaved)], evaluator=evaluator)


def clash(root: Path, source_path: str, source, words: list[str]) -> dict:
    """/clash [clearance=2mm]: solids whose volumes overlap (geometry.interference), each pair named."""
    args = {}
    for word in words:
        if '=' not in word:
            raise Refusal(f'Write /clash alone, or with a clearance such as /clash clearance=2mm (not {word}).')
        key, value = word.split('=', 1)
        args[key.strip()] = _argument(value)
    return _evaluator_card(root, source_path, source, 'clash', 'geometry.interference', 'interference_count', args, 'no overlaps')


def mates(root: Path, source_path: str, source) -> dict:
    """/mates: how the assembly is held together (assembly.mates), each part or mate to change named."""
    return _evaluator_card(root, source_path, source, 'mates', 'assembly.mates', 'mate_issues', {}, 'every part held')


# ---- /explain: one module of the model, read from its text ----------------------------------------------------------------------------

REFERENCE = re.compile(r'(?<![\w.])([A-Za-z_]\w*)\.(\w+)')


def explain(root: Path, source_path: str, source, words: list[str]) -> dict:
    """/explain <module> (or @module): its class and what the class does, its inputs with their values, what it uses and what uses it.
    A parameter's name is answered too. Read from the text: nothing is built and no model is asked."""
    from mtstudio.studio.studio_commands import OUTPUT_LINE, library_catalog, list_modules, list_parameters
    name = re.sub(r'\.(module|parameter)$', '', (words[0] if words else '').lstrip('@'))
    if not name:
        raise Refusal('Write /explain and a module name, such as /explain block (type /explain and a space to see them).')
    text = source if isinstance(source, str) and source.strip() else _saved(root, source_path)
    if text is None:
        raise Refusal(f'There is no model at {source_path}.')
    modules = [row for row in list_modules(text) if not row['suppressed']]
    parameters = {row['name']: row for row in list_parameters(text)}
    by_name = {row['name']: row for row in modules}
    if name not in by_name and name in parameters:   # /explain length: the parameter
        row = parameters[name]
        return card('explain', f'{name}: a parameter', rows=[['Type', row['type'], ''], ['Value', row['default'] or 'none written', ''],
                                                            ['Used by', ', '.join(row['users']) or 'no module', '']],
                    lines=[f'/param {name} <value> changes it.'], parameter=name)
    if name not in by_name:
        near = difflib.get_close_matches(name, list(by_name), n=3, cutoff=0.5)
        raise Refusal(f'There is no module {name} in this model.' + (f' Did you mean {", ".join(near)}?' if near else '')
                      + (f' The modules are: {", ".join(list(by_name)[:12])}{"…" if len(by_name) > 12 else ""}.' if by_name else ''))
    module = by_name[name]
    found = next((row for row in library_catalog(root) if row['class'] == module['class']), None)
    rows = [['Class', module['class'], '']]
    lines = [found['summary'] if found and found.get('summary') else
             f'{module["class"]} is not a class of the Standard Library: a class of this project, or a part model.']
    uses, parameters_used = [], []
    for port, value in module['bindings'].items():
        shown = ' '.join(value.split())
        for other, _ in REFERENCE.findall(value):
            if other in by_name and other != name and other not in uses:
                uses.append(other)
        for used in re.findall(r'\binputs\.(\w+)', value):
            if used in parameters:
                parameters_used.append(used)
                if parameters[used]['default']:
                    shown += f'  (now {parameters[used]["default"]})'
        rows.append([port, shown, ''])
    if found:
        unset = [row for row in found.get('inputs') or [] if row['name'] not in module['bindings']]
        kept = [f'{row["name"]} {row["default"]}' for row in unset if row.get('default') not in (None, '', '[]')]
        missing = [row['name'] for row in unset if row.get('required')]
        if kept:
            lines.append('Left at the class default: ' + ', '.join(kept[:8]) + ('…' if len(kept) > 8 else '') + '.')
        if missing:
            lines.append('Required but not given: ' + ', '.join(missing) + '.')
        gives = ', '.join(f'{row["name"]} ({row["type"]})' for row in found.get('outputs') or [])
        if gives:
            rows.append(['Gives', gives, ''])
    used_by = [row['name'] for row in modules if row['name'] != name
               and any(other == name for value in row['bindings'].values() for other, _ in REFERENCE.findall(value))]
    outputs = [line.group(3) for line in OUTPUT_LINE.finditer(text) if line.group(4) == name]
    rows.append(['Uses', ', '.join(uses + [f'parameter {item}' for item in dict.fromkeys(parameters_used)]) or 'nothing else in the model', ''])
    rows.append(['Used by', ', '.join(used_by) or 'no other module', ''])
    if outputs:
        rows.append(['Model output', ', '.join(outputs), ''])
    lines.append(f'Line {module["line"]} of {source_path.split("/")[-1]}. Read from the text; nothing was built.')
    return card('explain', f'{name}: {module["class"].split(".")[-1]}', rows=rows, lines=lines, module=name, uses=uses, used_by=used_by)


# ---- /model, /status, /context: which models answer and what the computer is doing --------------------------------------------------

ORIGIN_WORDS = {'preferences': 'Preferences > Assistant (output/chat/model-settings.json)', 'environment': 'MT_CHAT_* in the Studio\'s environment',
                '.env': 'MT_CHAT_* in cadagent/.env', '': 'nothing set'}


def model_card(root: Path, payload: dict, args: str, from_window: bool) -> dict:
    """/model: which model answers the Chat, works agent runs and answers the helper, and where each choice comes from (studio_helper_model).
    /model <name>: the Chat's model switched through Preferences' own save (chat/model.py save), when the choice is not held elsewhere."""
    from mtstudio.studio import studio_helper_model as roles
    from mtstudio.studio.chat import model as chat_model
    from mtstudio.studio.chat.service import ModelConfig
    name = str(args or '').strip()
    if name:
        return _switch_model(root, name, from_window)
    config = ModelConfig.load(root)
    problem = config.problem()
    rows = [['Chat', f'{config.model} ({config.provider})' if config.model else 'none', 'unknown' if problem else '']]
    lines = [f'Chat: from {ORIGIN_WORDS.get(config.origin, config.origin)}.' + (f' {problem}' if problem else '')]
    try:
        agent = roles.resolve_agent(root, str(payload.get('agent_model') or ''))
    except Exception as error:   # noqa: BLE001  (Ollama or the scores unreadable: say so, the others still show)
        agent = None
        lines.append(f'The agent model could not be worked out: {error}')
    rows.append(['Agent runs', agent['model'] if agent else 'none found', '' if agent else 'unknown'])
    if agent:
        lines.append('Agent runs: ' + ('Preferences > Agent model' if agent.get('source') == 'preferences' else agent.get('source') or 'chosen') + '.')
    try:
        helper = roles.resolve(root, str(payload.get('helper_model') or ''))
    except Exception as error:   # noqa: BLE001
        helper = None
        lines.append(f'The helper model could not be worked out: {error}')
    rows.append(['Helper', helper['model'] if helper else 'none (it answers from the search alone)', ''])
    if helper:
        where = helper.get('source') or ('Preferences > Helper model' if not helper.get('auto') else
                                         'the Chat model (no small model is installed)' if helper['model'] == config.model and config.provider == 'ollama'
                                         else 'the smallest installed model that uses tools')
        lines.append(f'Helper: {where}.')
    lines.append('/model <name> switches the Chat model; the agent and helper models are set in Preferences > Assistant.')
    return card('model', 'Models', rows=rows, lines=lines, chat={'provider': config.provider, 'model': config.model, 'origin': config.origin},
                saved=chat_model.public(chat_model.load_saved(root)), agent=agent, helper=helper)


def _switch_model(root: Path, name: str, from_window: bool) -> dict:
    from mtstudio.studio.chat import model as chat_model
    from mtstudio.studio.chat.service import ModelConfig, ollama_root
    if len(name) > 80 or not re.fullmatch(r'[\w.:/-]+', name):
        raise Refusal(f'{name[:40]} is not a model name: write it as Ollama lists it, such as /model qwen3.8:27b.')
    _window_only(from_window, 'The Chat model is changed')
    config = ModelConfig.load(root)
    if config.origin == 'environment':
        raise Refusal(f'The Chat model is set by MT_CHAT_MODEL in the Studio\'s environment ({config.model or "none"}), which wins over a saved choice: change it there.')
    if name == config.model:
        return card('model', f'The Chat already uses {name}', rows=[['Chat', name, '']])
    saved = chat_model.load_saved(root) or {}
    if name in chat_model.CLAUDE_MODELS:
        provider, base = 'anthropic', ''
    else:
        provider = 'ollama'
        base = ((saved.get('base_url') if saved.get('provider') == 'ollama' else '') or (ollama_root(config.base_url) if config.provider == 'ollama' and config.base_url else '')
                or chat_model.LOCAL_URL)
        listed = _ollama_get(base, '/api/tags', 'models')
        if listed is None:
            raise Refusal(f'Ollama at {base} did not answer, so {name} cannot be checked. Start Ollama, or choose the model in Preferences > Assistant.')
        names = [str(row.get('name') or '') for row in listed]
        if name not in names and f'{name}:latest' not in names:
            near = difflib.get_close_matches(name, names, n=3, cutoff=0.4)
            raise Refusal(f'{name} is not installed on Ollama at {base}.' + (f' Did you mean {", ".join(near)}?' if near else '') + ' /status lists the installed models.')
    try:
        chosen = chat_model.save(root, provider, name, base, saved.get('include_source', True))
    except ValueError as error:
        raise Refusal(f'Not switched: {error}.') from error
    return card('model', f'The Chat now answers with {chosen["model"]}', rows=[['Chat', f'{config.model or "none"} → {chosen["model"]}', 'changed']],
                lines=['Saved as Preferences > Assistant saves it. The next message uses it; the first answer after a switch includes loading time.'],
                switched=True, saved=chosen)


def _ollama_get(base: str, path: str, key: str, seconds: float = 1.5):
    """A list from Ollama (/api/tags or /api/ps: `key` models), or None when it does not answer in time."""
    import json
    import urllib.request
    try:
        with urllib.request.urlopen(str(base).rstrip('/') + path, timeout=seconds) as reply:
            rows = json.loads(reply.read().decode('utf-8')).get(key) or []
    except Exception:   # noqa: BLE001  (Ollama is optional: no answer is a row of the card, not an error)
        return None
    return [row for row in rows if isinstance(row, dict)]


def _gpu_queue():
    """tools/gpu_queue.py, loaded fresh so it reads its folder (GPU_QUEUE_DIR) as it is now; None when this checkout has none."""
    import importlib.util
    path = Path(__file__).resolve().parents[3] / 'tools' / 'gpu_queue.py'
    if not path.is_file():
        return None
    spec = importlib.util.spec_from_file_location('_mt_gpu_queue_status', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def status(root: Path, payload: dict) -> dict:
    """/status: the Ollama models installed and loaded, the GPU queue, and the jobs and agent runs working now. Nothing is started or stopped."""
    from mtstudio.studio.chat.service import ModelConfig, ollama_root
    config = ModelConfig.load(root)
    base = ollama_root(config.base_url) if config.provider == 'ollama' and config.base_url else 'http://127.0.0.1:11434'
    rows, lines = [], []
    installed, loaded = _ollama_get(base, '/api/tags', 'models'), _ollama_get(base, '/api/ps', 'models')
    if installed is None:
        rows.append(['Ollama', f'no answer at {base}', 'unknown'])
    else:
        rows.append(['Ollama', f'{len(installed)} model{"" if len(installed) == 1 else "s"} installed at {base}', ''])
        rows.append(['Loaded now', ', '.join(f'{row.get("name")} ({(row.get("size_vram") or row.get("size") or 0) / 1e9:.1f} GB)' for row in loaded or []) or 'nothing', ''])
        if installed:
            names = sorted(str(row.get('name') or '') for row in installed)
            lines.append('Installed: ' + ', '.join(names[:20]) + ('…' if len(names) > 20 else '') + '.')
    try:
        queue = _gpu_queue()
    except Exception as error:   # noqa: BLE001
        queue = None
        lines.append(f'The GPU queue could not be read: {error}')
    if queue is not None:
        tickets = queue.tickets()
        running = [row for row in tickets if row.get('state') == 'running']
        waiting = queue.order(tickets)
        held = queue.pause_state()
        rows.append(['GPU queue', (f'running {running[0].get("name")} ({running[0].get("owner") or "?"})' if running else 'nothing running')
                     + f', {len(waiting)} waiting' + (', paused' if held else ''), ''])
        for place, row in enumerate(waiting[:5], 1):
            ready, why = queue.window_open(row)
            rows.append([f'{place}. waiting', f'{row.get("name")} p{row.get("priority")} ~{row.get("minutes")} min' + ('' if ready else f' [{why}]'), ''])
        if held:
            line = queue._pause_line(held)
            lines.append(line[:1].upper() + line[1:] + '.')
    live = []
    try:
        from mtstudio.harness import jobs
        live = [job.describe() for job in list(jobs.MANAGER._jobs.values()) if job.status not in jobs.FINAL]
    except Exception:   # noqa: BLE001
        pass
    rows.append(['Jobs in this Studio', f'{len(live)} working' + (': ' + ', '.join(str(job.get('label') or job.get('kind'))[:40] for job in live[:3]) if live else ''), ''])
    path = str(payload.get('source_path') or '').replace('\\', '/')
    if path.startswith('User Library/'):
        from mtstudio.harness import guards, runs
        from mtstudio.studio.studio_agents import LIVE_RUNS
        project = guards.project_of(path) or ''
        if project:
            try:
                working = [row for row in runs.listing(root, project) if row.get('status') in LIVE_RUNS]
            except (OSError, ValueError):
                working = []
            rows.append([f'Agent runs of {project}', f'{len(working)} working'
                         + (': ' + ', '.join(f'“{str(row.get("task") or "")[:40]}”' for row in working[:3]) if working else ''), ''])
    lines.append('Read only: nothing was started, stopped or loaded. Agentic > Proposals shows the runs.')
    return card('status', 'Status', rows=rows, lines=lines, ollama=installed is not None, loaded=[row.get('name') for row in loaded or []],
                waiting=len(waiting) if queue is not None else None)


def openCodeish(payload: dict) -> bool:
    """The conversation is answered by OpenCode or the Claude Agent (the page says so in `agent`), whose context Studio does not see."""
    return str(payload.get('agent') or '').lower() in ('opencode', 'claude', 'claude-agent')


def _instruction_tokens() -> int:
    """The fixed part of a Chat prompt, estimated as agent._messages builds it: the rules, the change format, and the tool list the model is
    given as JSON schemas (about 4,000 tokens alone, which /context left out) (CH-006)."""
    from mtstudio.studio.chat import context as chat_context
    texts = []
    try:
        from mtstudio.studio.chat import agent
        texts.append(agent.SUPERVISOR_PROMPT + '\n'.join(agent.TOOL_RULES.values()))
    except Exception:   # noqa: BLE001
        return 0
    try:
        from mtstudio.studio.chat import edit
        texts.append(edit.edit_prompt('ask'))
    except Exception:   # noqa: BLE001
        pass
    try:
        import json as _json
        from mtstudio.studio.chat import sight, skills as chat_skills
        texts.append(_json.dumps([{'name': name, 'description': row.get('description'), 'parameters': row.get('parameters')}
                                  for name, row in {**chat_skills.SKILLS, **sight.contracts()}.items()]))
    except Exception:   # noqa: BLE001  no schemas here: the prompt and rules alone
        pass
    return chat_context.tokens(texts)


SENT_TURNS = 6   # chat/agent.py _messages: the last six turns go word for word (chat/context.py fit summarises older ones when they do not fit)


def context_card(root: Path, payload: dict) -> dict:
    """/context: how full the thread is for the local model, by chat/context.py's own estimate (four characters a token)."""
    from mtstudio.studio.chat import context as chat_context
    from mtstudio.studio.chat.service import ModelConfig
    config = ModelConfig.load(root)
    window = config.context or chat_context.context_tokens()
    budget = int(window * chat_context.SHARE)
    raw = payload.get('turns') if isinstance(payload.get('turns'), list) else []
    turns = [{'question': str(row.get('question') or '')[:20000], 'reply': str(row.get('reply') or '')[:20000]}
             for row in raw[-200:] if isinstance(row, dict) and (row.get('question') or row.get('reply'))]
    sent = turns[-SENT_TURNS:]
    marker = None
    if payload.get('thread_id'):   # a /compact summary stands in for the folded turns (CH-006)
        try:
            from mtstudio.studio.chat import compact as chat_compact
            _, marker = _thread_call(lambda: chat_compact.stored(_chat(root), payload))
        except Exception:   # noqa: BLE001  the thread cannot be read: counted as the page sent it
            marker = None
    if marker:
        from mtstudio.studio.chat import compact as chat_compact
        thread = chat_compact.sent_tokens(turns, marker)
        sent = turns[min(len(turns), marker['folded']):][-chat_compact.MAX_KEEP:]
    else:
        thread = chat_context.tokens([text for turn in sent for text in (turn['question'], turn['reply'])]) if sent else 0
    instructions = _instruction_tokens()
    source = payload.get('source') if isinstance(payload.get('source'), str) else ''
    source_tokens = chat_context.tokens([source]) if source and config.include_source else 0
    notes_tokens = 0
    if payload.get('project'):
        try:
            from mtstudio.studio.chat.memory import notes_prompt
            text = notes_prompt(_chat(root).notes({'project': payload['project']}))
            notes_tokens = chat_context.tokens([text]) if text else 0
        except (ValueError, OSError):
            pass
    used = instructions + source_tokens + notes_tokens + thread
    measured = chat_context.LAST_PROMPT.get(payload.get('thread_id') or '')
    local = not config.provider or config.provider == 'ollama'
    if measured and local:   # what the model itself counted on the last turn: a fact, where the rest is an estimate
        used = max(used, int(measured['tokens']))
    share = used / budget if budget else 0
    rows = [['Thread', f'{len(turns)} turn{"" if len(turns) == 1 else "s"}; the last {len(sent)} sent word for word'
             + (f', {marker["folded"]} folded into a summary (/compact)' if marker else '') + f', about {thread:,} tokens', ''],
            ['Instructions and tools', f'about {instructions:,} tokens (the rules, the change format and the tool list)' if instructions else 'not counted here', ''],
            ['Open file', f'about {source_tokens:,} tokens' if source_tokens else ('not sent (Preferences > Assistant)' if source else 'none'), ''],
            ['Project memory', f'about {notes_tokens:,} tokens' if notes_tokens else 'none', ''],
            *([['Last turn, measured', f'{int(measured["tokens"]):,} tokens in its largest model call (counted by {measured.get("model") or "the model"})', '']] if measured and local else []),
            ['In all', f'about {used:,} of {budget:,} tokens ({share:.0%})', 'pass' if used <= budget else 'fail']]
    lines = [f'The local model has {window:,} tokens; {chat_context.SHARE:.0%} of them hold the instructions, the file and the thread, the rest the '
             'tools, the evidence and the answer. A rough count: four characters a token.']
    if used > budget or len(turns) > SENT_TURNS:
        lines.append(f'Older turns go in as a short summary (the last {chat_context.KEEP} word for word when the thread does not fit). '
                     '/new starts a fresh conversation.')
    if not local:
        lines.append(f'The Chat now uses {config.model} ({config.provider}), whose context is larger: this is the local budget, not measured for it.')
    if openCodeish(payload):
        lines.append('OpenCode and the Claude Agent keep their own context: it is not measured here.')
    return card('context', f'Context: {share:.0%} used', rows=rows, lines=lines, tokens=used, budget=budget, window=window)


# ---- /find, /class, /material: the Standard Library and the material table, looked up without a model -----------------------------
#
# /find <words | output type>   the best-matching Standard Library classes (each class is also a method: it takes inputs and gives
#                               outputs); a word that names an output type as the library writes it (Solid, List<Point>) keeps only the
#                               classes that give one. Each row runs /class <Name> when clicked (row_commands).
# /class <Name>                 a class's summary, inputs (type, default, required), outputs and one real use from the library; a
#                               misspelt name gets "Did you mean".
# /material [module] [name]     the open model's materials and densities as the model has them (the file's default from Document
#                               Settings, each module's material input), or a change to another material from the material table, offered
#                               as a card the person applies (a copy of the draft changed by the Studio's own commands, as /param).

FIND_LIMIT = 10
PICKED_TYPES = ('Face', 'Edge', 'Vertex', 'Corner')   # not outputs: picked on a solid (at, selector), so /find Face looks for the classes that take them
TYPE_WORD = re.compile(r'^(?:->|output:|type:)?([A-Z][\w<>, ]*)$', re.I)


def _library(root: Path):
    from mtstudio.harness.mtlib import STANDARD, library
    lib = library(root)
    return lib, [item for item in lib.classes() if item.scope == STANDARD]


def _first_sentence(text: str, limit: int = 160) -> str:
    text = ' '.join(str(text or '').split())
    first = re.split(r'(?<=[.!?])\s', text, maxsplit=1)[0]
    return first if len(first) <= limit else first[:limit - 1].rstrip() + '…'


def _gives(item) -> str:
    return ', '.join(f'{row["name"]} ({row["type"]})' for row in item.outputs) or 'no outputs'


def _short_name(item, classes) -> str:
    """The name a person types: the short name when no other Standard Library class has it, else the qualified one."""
    if _short_counts.get('key') is not classes:
        _short_counts.update(key=classes, counts=Counter(other.name for other in classes))
    return item.name if _short_counts['counts'][item.name] == 1 else item.qualified_name


_short_counts: dict = {}   # the class list last counted and how many classes share each short name


def _use_counts(lib) -> dict:
    lib.usages('')   # builds the library's index of uses
    return {name: len(rows) for name, rows in (lib._usage or {}).items()}


def find(root: Path, words: list[str]) -> dict:
    """/find <words or output type>: the classes that fit best, at most FIND_LIMIT, each a row that opens /class."""
    text = ' '.join(words).strip()
    if not text:
        raise Refusal('Write /find and what to make or the type it gives, such as /find hole, /find fillet edges or /find Solid.')
    lib, classes = _library(root)
    types = {row['type'] for item in classes for row in item.outputs}
    lowered = {name.lower(): name for name in types}
    wanted, rest, unknown = [], [], []
    for word in words:
        found = TYPE_WORD.match(word)
        name = lowered.get(found[1].lower()) if found else None
        if name and (word[0].isupper() or word.startswith(('->', 'output:', 'type:'))):
            wanted.append(name)
        elif found and (word.startswith(('->', 'output:', 'type:')) or found[1] in PICKED_TYPES):
            unknown.append(found[1])
        else:
            rest.append(word)
    lines = []
    if unknown:
        lines.append(f'No Standard Library class gives a {", ".join(unknown)} as an output'
                     + (' (faces, edges and corners are picked on a solid)' if set(unknown) & set(PICKED_TYPES) else '') + ': these match the words instead.')
        rest += unknown
    keep = (lambda item: any(row['type'] in wanted for row in item.outputs)) if wanted else (lambda item: True)
    query = ' '.join(rest)
    if query:
        ranked = [item for item, _ in lib.search(query, limit=200, scope='standard') if keep(item)]
    else:   # a type alone: the classes that give it, the library's most used first
        uses = _use_counts(lib)
        ranked = sorted((item for item in classes if keep(item)), key=lambda item: (-uses.get(item.qualified_name, 0), item.qualified_name))
    total = len(ranked)
    ranked = ranked[:FIND_LIMIT]
    what = ' '.join([query, *(f'giving {name}' for name in wanted)]).strip()
    if not ranked:
        return card('find', f'No Standard Library class matches “{what}”', ok=False,
                    lines=[*lines, 'Try other words (box, hole, fillet, pattern, extrude, union), or an output type as the library writes it, such as Solid or List<Point>.'])
    names = [_short_name(item, classes) for item in ranked]
    rows = [[name, _first_sentence(item.summary) or item.qualified_name, _gives(item)] for name, item in zip(names, ranked)]
    lines += [f'{total} classes fit; the best {len(ranked)} are shown.' if total > len(ranked) else '',
              'Click a name, or type /class and the name, for its inputs, outputs and an example.']
    return card('find', f'Standard Library: {what}', rows=rows, lines=lines, plain=True, row_commands=[f'/class {name}' for name in names],
                classes=[item.qualified_name for item in ranked])


def class_names(root: Path) -> list[dict]:
    """The Standard Library classes for the / menu: [{name, detail}], name as /class takes it."""
    _, classes = _library(root)
    return sorted(({'name': _short_name(item, classes), 'detail': _first_sentence(item.summary, 70)} for item in classes), key=lambda row: row['name'].lower())


def _input_text(row: dict) -> str:
    unit = f' ({row["unit"]})' if row.get('unit') else ''
    if row.get('required'):
        state = 'required' + (f' unless {row["unless"]} is given' if row.get('unless') else '')
    elif row.get('default') not in (None, ''):
        state = f'default {row["default"]}'
    else:
        state = 'optional'
    return f'{row.get("type") or "?"}{unit} · {state}'


def class_card(root: Path, words: list[str]) -> dict:
    """/class <Name>: the class's summary, inputs, outputs and one use from the library, read from its declaration."""
    name = ' '.join(words).strip().strip('`"\'')
    if not name:
        return card('class', 'Write /class and a class name, such as /class Box or /class Geometry.Operations.FilletEdges.', ok=False, refused=True,
                    lines=['/find <words> finds one by what it makes.'])
    lib, classes = _library(root)
    item, several = lib.resolve(name, scope='standard')
    if item is None and not several:
        item, several = lib.resolve(name)
    if item is None:
        if several:
            chosen = several[:FIND_LIMIT]
            return card('class', f'Several classes are called {name}', ok=False, plain=True,
                        rows=[[row.qualified_name, _first_sentence(row.summary), _gives(row)] for row in chosen],
                        row_commands=[f'/class {row.qualified_name}' for row in chosen], lines=['Type /class and the whole name.'])
        near = [lib.resolve(hit)[0] for hit in lib.suggest(name, limit=6)]
        near = [hit for hit in near if hit is not None and hit.scope == 'standard'][:4]
        if not near:
            near = [hit for hit, _ in lib.search(name, limit=4, scope='standard')]
        shown = [_short_name(hit, classes) for hit in near]
        return card('class', f'There is no class {name}.' + (f' Did you mean {", ".join(shown)}?' if shown else ''), ok=False, plain=True,
                    rows=[[label, _first_sentence(hit.summary), _gives(hit)] for label, hit in zip(shown, near)],
                    row_commands=[f'/class {label}' for label in shown], lines=['/find <words> searches the library by what a class makes.'])
    rows = [['Inputs']] + ([[row['name'], _input_text(row), ''] for row in item.inputs] or [['none', 'it takes no inputs', '']])
    rows += [['Outputs']] + ([[row['name'], row['type'] + (f' ({row["unit"]})' if row.get('unit') else ''), ''] for row in item.outputs]
                             or [['none', 'it gives no outputs', '']])
    use = lib.usages(item.qualified_name, limit=1)
    kind = {'primitive': 'a kernel operation', 'composed': 'built from other classes', 'declared': 'a declaration or interface'}.get(item.kind, item.kind)
    lines = [' '.join(item.summary.split()) or 'The class has no summary.',
             f'{item.qualified_name}: {kind}; {item.source_path}.',
             f'Used like this in {use[0]["source_path"].split("/")[-1]}:' if use else 'No model in the library uses it yet.']
    return card('class', f'{item.name} ({item.qualified_name})', rows=rows, lines=lines, example=use[0]['snippet'] if use else '',
                qualified=item.qualified_name, aliases=item.aliases[:8])


# ---- /material ----------------------------------------------------------------------------------------------------------------------

MATERIAL_INPUT = 'material'
LITERAL = re.compile(r'^\s*"((?:[^"\\]|\\.)*)"\s*$')
PARAMETER_REF = re.compile(r'^\s*(?:inputs|parameters|configuration)\.(\w+)\s*$')


def _materials(root: Path) -> dict:
    from mtstudio.kernel import materials
    try:
        return materials.catalog(root)
    except ValueError as error:   # a broken materials.json: say so
        raise Refusal(f'The material table could not be read: {error}') from error


def _density(table: dict, name: str | None) -> str:
    from mtstudio.kernel import materials
    if not name:
        return ''
    base, _, _ = materials.split_finish(name)
    row = table.get(base)
    return f'{row["density"]:g} kg/m³' if row and row.get('density') is not None else 'not in the material table'


def material_names(root: Path) -> list[dict]:
    """The material table for the / menu: [{name, detail}]."""
    return [{'name': name, 'detail': f'{row.get("density"):g} kg/m³ · {row.get("category") or ""}'.rstrip(' ·')}
            for name, row in sorted(_materials(root).items(), key=lambda item: item[0].lower())]


def _material_uses(root: Path, text: str) -> list[dict]:
    """Every module that gives its solid a material: [{module, class, how ('set', 'parameter', 'class default', 'expression'),
    material, parameter}]. A module whose class has a material input and does not set it takes the class's default."""
    from mtstudio.studio.studio_commands import library_catalog, list_modules, list_parameters
    parameters = {row['name']: row for row in list_parameters(text)}
    inputs = {row['class']: {port['name']: port for port in row.get('inputs') or []} for row in library_catalog(root)}
    found = []
    for module in list_modules(text):
        if module['suppressed']:
            continue
        port = inputs.get(module['class'], {}).get(MATERIAL_INPUT)
        bound = module['bindings'].get(MATERIAL_INPUT)
        if bound is None and port is None:
            continue
        row = {'module': module['name'], 'class': module['class'], 'parameter': ''}
        if bound is None:
            literal = LITERAL.match(str(port.get('default') or ''))
            row.update(how='class default', material=literal[1] if literal else None)
        elif LITERAL.match(bound):
            row.update(how='set', material=LITERAL.match(bound)[1])
        elif PARAMETER_REF.match(bound) and PARAMETER_REF.match(bound)[1] in parameters:
            name = PARAMETER_REF.match(bound)[1]
            literal = LITERAL.match(str(parameters[name].get('default') or ''))
            row.update(how='parameter', parameter=name, material=literal[1] if literal else None)
        else:
            row.update(how='expression', material=None, expression=' '.join(bound.split()))
        found.append(row)
    return found


def _model_text(root: Path, source_path: str, source) -> tuple[str, bool]:
    saved = _saved(root, source_path)
    if isinstance(source, str) and source.strip():
        return source, not _same(source, saved)
    if saved is None:
        raise Refusal(f'There is no model at {source_path}.')
    return saved, False


def _material_rows(table: dict, default: str | None, uses: list[dict]) -> list:
    rows = [['Default material', f'{default} · {_density(table, default)}' if default else 'none set (Document Settings)', '']]
    for use in uses:
        how = {'set': 'set on the module', 'parameter': f'parameter {use["parameter"]}', 'class default': 'the class default'}.get(use['how'], 'an expression')
        shown = use.get('material') or use.get('expression') or 'none'
        rows.append([use['module'], f'{shown} · {_density(table, use.get("material"))} ({how})' if use.get('material') else f'{shown} ({how})', ''])
    return rows


def material(root: Path, source_path: str, source, words: list[str]) -> dict:
    """/material: the model's materials and densities. /material <name>: the whole part changed to one material of the table;
    /material <module> <name>: that module's material. Unknown names list the near ones. Never writes the file."""
    from mtstudio.studio.studio_document import document_properties
    table = _materials(root)
    text, unsaved = _model_text(root, source_path, source)
    default = document_properties(text).get('material')
    uses = _material_uses(root, text)
    if not words:
        rows = _material_rows(table, default, uses)
        used = {use['material'] for use in uses if use.get('material')} | ({default} if default else set())
        lines = ['Mass (/measure, geometry.mass) takes each solid\'s density from the material table: a module\'s own material first, then the '
                 'file\'s default; a solid with neither adds no mass.',
                 '' if used else 'This model names no material, so its solids add no mass. /material <name> gives it one, such as /material Aluminium 6061.',
                 '/material <name> changes it; /material <module> <name> changes one module.', _where(unsaved)]
        return card('material', f'Materials of {source_path.split("/")[-1]}', rows=rows, lines=lines, materials=sorted(used), default=default)
    modules = {use['module']: use for use in uses}
    from mtstudio.studio.studio_commands import list_modules
    every = {row['name'] for row in list_modules(text) if not row['suppressed']}
    target = None
    if len(words) > 1 and words[0] in every:
        target, words = words[0], words[1:]
        if target not in modules:
            raise Refusal(f'{target} takes no material: only a module that makes a solid with a material input (or AssignMaterial) has one. '
                          '/material alone lists the ones that do.')
    asked = ' '.join(words).strip().strip('"\'')
    by_lower = {name.lower(): name for name in table}
    name = by_lower.get(' '.join(asked.split()).lower())
    if name is None:
        pool = list(table)
        near = [hit for hit in pool if asked.lower() in hit.lower()][:8]
        near += [hit for hit in difflib.get_close_matches(asked, pool, n=6, cutoff=0.5) if hit not in near]
        near += [by_lower[hit] for hit in difflib.get_close_matches(asked.lower(), list(by_lower), n=6, cutoff=0.5) if by_lower[hit] not in near]
        near = near[:8]
        prefix = f'/material {target} ' if target else '/material '
        return card('material', f'There is no material {asked} in the material table.' + (' Did you mean one of these?' if near else ''), ok=False, plain=True,
                    rows=[[hit, _density(table, hit), table[hit].get('category') or ''] for hit in near], row_commands=[prefix + hit for hit in near],
                    lines=['Type /material and a space to see the whole table, or add a material in Preferences > Materials (materials.json).'])
    return _material_change(root, source_path, text, name, target, default, uses, table)


def _material_change(root: Path, source_path: str, text: str, name: str, target: str | None, default: str | None, uses: list[dict], table: dict) -> dict:
    from mtstudio.harness import guards
    from mtstudio.harness.draft import Draft
    draft = Draft(root, source_path, text)
    changes, lines = [], []
    quoted = '"' + name.replace('\\', '\\\\').replace('"', '\\"') + '"'

    def set_module(use):
        if use['how'] == 'parameter':
            draft.apply('parameter.set', {'values': {use['parameter']: quoted}})
            changes.append([f'parameter {use["parameter"]}', f'{use.get("material") or "—"} → {name}', 'changed'])
        else:
            draft.apply('module.edit', {'name': use['module'], 'bindings': {MATERIAL_INPUT: quoted}})
            changes.append([use['module'], f'{use.get("material") or use.get("expression") or "—"} → {name}', 'changed'])

    try:
        if target:
            set_module(next(use for use in uses if use['module'] == target))
        else:
            kinds = {use.get('material') or use.get('expression') for use in uses}
            if len(kinds) > 1:   # several materials in one model (an assembly, a multi-material part): only the default changes
                lines.append(f'The modules use {len(kinds)} different materials, so they keep theirs; /material <module> {name} changes one.')
                uses = []
            if default != name:
                draft.apply('document.properties.set', {'values': {'material': name}})
                changes.append(['Default material', f'{default or "none"} → {name}', 'changed'])
            done = set()
            for use in uses:   # each module that names another material, a shared parameter once
                if use.get('material') == name or (use['how'] == 'parameter' and use['parameter'] in done):
                    continue
                set_module(use)
                done.add(use['parameter'])
    except (ValueError, KeyError) as error:
        raise Refusal(f'The material could not be changed to {name}: {str(error).splitlines()[0]}') from error
    density = _density(table, name)
    if not changes or _same(draft.source, text):
        return card('material', f'It is already {name}', rows=[['Material', f'{name} · {density}', '']], lines=['Nothing to change.'])
    rows = guards.check_source(root, source_path, text, draft.source)
    failed = [row['message'] for row in rows if row.get('level') == 'fail']
    if failed:
        return card('material', 'The material was not changed', ok=False, rows=[[*row[:2], 'fail'] for row in changes],
                    lines=[*failed, 'The project\'s rules keep it as it is.'], guards=rows)
    lines.append(f'{name}: {density}. /measure gives the new mass once it is in the draft.')
    return card('material', f'Make {target or "it"} {name}', rows=changes, lines=[*lines, *[row['message'] for row in rows]], guards=rows,
                proposed_source=draft.source, label=f'material {name}' if not target else f'{target} material {name}', material=name)


SERVER_COMMANDS += ('find', 'class', 'material')
NO_FILE += ('find', 'class')
BUILTIN_NAMES = frozenset((*BUILTIN_NAMES, 'find', 'class', 'material'))


def completion(root: Path, kind: str) -> dict:
    """The names the / menu completes after /class (the classes) and /material (the material table): {names: [{name, detail}]}."""
    names = class_names(root) if kind == 'classes' else material_names(root) if kind == 'materials' else []
    return card(kind, kind, names=names)
# ---- /checkpoint, /compact, /recap ---------------------------------------------------------------------------------------------------

def _version_time(date: str) -> str:
    from datetime import datetime
    try:
        return datetime.fromisoformat(str(date).replace('Z', '+00:00')).astimezone().strftime('%Y-%m-%d %H:%M')
    except ValueError:
        return str(date or '')


def checkpoint_card(root: Path, path: str, payload: dict, text: str, from_window: bool) -> dict:
    """/checkpoint [message]: a named version of the saved file through the Versions save (studio_versions.checkpoint, as the Checkpoint
    dialog saves one: tagged for the file, so the file's checkpoints and rewind across saves name it). An unsaved draft is not saved here:
    the card says the version is of the saved file and offers Save first (`of_saved` checkpoints the saved file as it is)."""
    from mtstudio.studio import studio_versions as versions
    _window_only(from_window, 'Versions are saved')
    parts = path.split('/')
    if len(parts) < 3 or parts[0] != 'User Library':
        raise Refusal('Versions are kept per User Library project: open a model of a project first.')
    project, relative = parts[1], '/'.join(parts[2:])
    saved = _saved(root, path)
    if saved is None:
        raise Refusal(f'{relative} has not been saved yet: save it first, then /checkpoint.')
    try:
        tracking = versions.tracking(root, project)
    except ValueError as error:
        raise Refusal(str(error)) from error
    if not tracking:
        raise Refusal(f'{project} keeps no version history yet. Start one on Agentic > Versions, then /checkpoint saves a named version.')
    message = ' '.join(str(text or '').split())[:200] or f'Checkpoint of {relative}'
    source = payload.get('source')
    unsaved = isinstance(source, str) and bool(source.strip()) and not _same(source, saved)
    if unsaved and not payload.get('of_saved'):
        return card('checkpoint', 'The draft has unsaved changes', unsaved=True, message=message,
                    lines=[f'/checkpoint saves a version of the saved {relative}, which does not hold the draft\'s changes.',
                           'Save first to put the draft in the version, or checkpoint the saved file as it is.'],
                    actions=[{'label': 'Save, then checkpoint', 'save': True}, {'label': 'Checkpoint the saved file', 'of_saved': True}])
    try:
        versions.checkpoint(root, project, message, path=relative, editor={'source': saved})
    except ValueError as error:
        raise Refusal(str(error)) from error
    head = versions._run(root, project, 'log', '-1', '--format=' + versions.FIELD.join(['%h', '%H', '%cI']), 'HEAD')
    short, full, date = (head.stdout.strip().split(versions.FIELD) + ['', '', ''])[:3]
    rows = [['Version', short, ''], ['Saved', _version_time(date), ''], ['Message', message, ''],
            ['File', relative + (' (as saved; the draft\'s changes are not in it)' if unsaved else ''), '']]
    return card('checkpoint', f'Saved version {short}: {message}', rows=rows, version=short, hash=full, date=date, project=project, path=relative,
                lines=['Agentic > Versions lists it; Checkpoint > Restore opens it as a draft. A Chat change saved after it offers this version '
                       'under "Restore the version before this change".'])


def _thread_call(action):
    try:
        return action()
    except ValueError as error:   # the conversation's scope, or none stored yet
        raise Refusal(str(error)) from error


COMPACT_UNDO = ('undo', 'off', 'unfold')


def compact_card(root: Path, payload: dict, text: str, from_window: bool) -> dict:
    """/compact [turns to keep] folds the older turns into a summary for the model; /compact undo sends them word for word again. The
    stored turns stay as they are (chat/compact.py)."""
    from mtstudio.studio.chat import compact as chat_compact
    _window_only(from_window, 'Conversations are compacted')
    service = _chat(root)
    word = str(text or '').strip().lower()
    if word in COMPACT_UNDO:
        previous = _thread_call(lambda: chat_compact.undo(service, payload))
        if not previous:
            return card('compact', 'Nothing is folded in this conversation', lines=['Every turn goes to the model as it was written (the last six word for word).'])
        return card('compact', f'Unfolded {previous["folded"]} turn{"" if previous["folded"] == 1 else "s"}',
                    lines=['The next answer sees the turns word for word again (the last six; older ones as the automatic summary when the thread does not fit).'])
    if word and not word.isdigit():
        raise Refusal('Write /compact, /compact <turns to keep> (0 to 6, such as /compact 3) or /compact undo.')
    keep = int(word) if word else chat_compact.KEEP
    if keep > chat_compact.MAX_KEEP:
        raise Refusal(f'/compact keeps at most {chat_compact.MAX_KEEP} turns word for word: the Chat sends no more than that.')
    turns, before_marker = _thread_call(lambda: chat_compact.stored(service, payload))
    done = _thread_call(lambda: chat_compact.compact(service, payload, keep))
    if not done['folded']:
        return card('compact', 'Nothing to fold yet', lines=[f'The conversation has {done["total"]} turn{"" if done["total"] == 1 else "s"}; '
                                                            f'/compact keeps the last {keep} word for word.'])
    before = chat_compact.sent_tokens(turns, before_marker)
    after = chat_compact.sent_tokens(done['turns'], {'folded': done['folded'], 'summary': done['summary']})
    window = context_card(root, {**payload, 'turns': [{'question': row.get('question'), 'reply': row.get('reply')} for row in turns]})
    counted = window.get('tokens') or 0
    plain_thread = chat_compact.sent_tokens(turns, None)   # /context counts the last six turns
    others = max(0, counted - plain_thread)
    budget = window.get('budget') or 0
    total_before, total_after = others + before, others + after
    rows = [['Folded', f'{done["folded"]} older turn{"" if done["folded"] == 1 else "s"} into a summary of about {len(done["summary"]) // 4:,} tokens', ''],
            ['Kept word for word', f'the last {done["kept"]}', ''],
            ['Thread', f'about {before:,} tokens before, {after:,} after', 'pass' if after <= before else ''],
            ['In all', f'about {total_before:,} before, {total_after:,} after, of {budget:,} tokens', 'pass' if total_after <= budget else 'fail']]
    lines = ['Only what is sent to the model changes: every turn stays in this conversation and on screen. /compact undo sends them word for word again.',
             'The summary is made without a model: each turn\'s question, the first line of its answer, the change it built and what it remembered.']
    return card('compact', f'Folded {done["folded"]} turn{"" if done["folded"] == 1 else "s"} for the model', rows=rows, lines=lines,
                tokens_before=total_before, tokens_after=total_after, budget=budget, summary=done['summary'],
                actions=[{'label': 'Undo', 'line': '/compact undo'}])


def recap_card(root: Path, payload: dict) -> dict:
    """/recap: what was asked, what changed in the model and what is open, from the stored turns and the window's own cards."""
    from mtstudio.studio.chat import compact as chat_compact
    turns, marker = _thread_call(lambda: chat_compact.stored(_chat(root), payload))
    cards = payload.get('cards') if isinstance(payload.get('cards'), list) else []
    if not turns:
        return card('recap', 'Nothing to recap yet', lines=['Ask something first.'])
    found = chat_compact.recap(root, turns, cards[-40:], marker)
    return card('recap', f'Recap: {found["asked"]} question{"" if found["asked"] == 1 else "s"}, {found["changes"]} change{"" if found["changes"] == 1 else "s"}'
                + (f', {len(found["open"])} open' if found['open'] else ''), rows=found['rows'], lines=found['lines'])


SERVER_COMMANDS += ('checkpoint', 'compact', 'recap')
BUILTIN_NAMES = BUILTIN_NAMES | {'checkpoint', 'compact', 'recap'}


# ---- the front door -----------------------------------------------------------------------------------------------------------------

def run(root, payload: dict, *, from_window: bool = False) -> dict:
    """One slash command from the Chat: {command, args, source_path, source, picks, project, turns, agent_model, helper_model}. Always a
    card; a refusal is a card too. `from_window`: the request came from the Studio page (its X-MT-Transport header), which /remember,
    /forget and /model <name> need."""
    command = str(payload.get('command') or '').strip().lstrip('/').lower()
    args = payload.get('args')
    words = [str(word) for word in args] if isinstance(args, list) else str(args or '').split()
    try:
        if payload.get('complete') in ('classes', 'materials'):   # the / menu's names after /class and /material
            return completion(Path(root), payload['complete'])
        if command not in SERVER_COMMANDS:
            raise Refusal(f'/{command} is not a command the Studio answers. Type /help for the list.')
        if command == 'skills':   # needs no open model: a model of a project adds that project's own skills
            return list_skills(Path(root), payload.get('source_path'))
        if command == 'prompt':   # a project command: its file read fresh and filled in
            return prompt(Path(root), payload.get('source_path'), payload.get('name'), ' '.join(words) if isinstance(args, list) else str(args or ''),
                          payload.get('source'))
        text = ' '.join(words) if isinstance(args, list) else str(args or '')
        if command == 'remember':
            return remember(Path(root), payload, text, from_window)
        if command == 'forget':
            return forget(Path(root), payload, text, from_window)
        if command == 'memory':
            return memory(Path(root), payload)
        if command == 'model':
            return model_card(Path(root), payload, text, from_window)
        if command == 'status':
            return status(Path(root), payload)
        if command == 'context':
            return context_card(Path(root), payload)
        if command == 'find':
            return find(Path(root), words)
        if command == 'class':
            return class_card(Path(root), words)
        if command == 'compact':
            return compact_card(Path(root), payload, text, from_window)
        if command == 'recap':
            return recap_card(Path(root), payload)
        path = _safe_path(payload.get('source_path'))
        if command == 'checkpoint':
            return checkpoint_card(Path(root), path, payload, text, from_window)
        if command == 'brief':
            return brief(Path(root), path, source=payload.get('source'))
        if command == 'goal':
            return goal(Path(root), path, payload.get('source'), ' '.join(words) if isinstance(args, list) else str(args or ''))
        source = payload.get('source')
        if command == 'check':
            return check(Path(root), path, source, words)
        if command == 'measure':
            return measure(Path(root), path, source, payload.get('picks') or [])
        if command == 'param':
            return param(Path(root), path, source, words)
        if command == 'clash':
            return clash(Path(root), path, source, words)
        if command == 'mates':
            return mates(Path(root), path, source)
        if command == 'explain':
            return explain(Path(root), path, source, words)
        if command == 'material':
            return material(Path(root), path, source, words)
        return diff(Path(root), path, source)
    except Refusal as error:
        return card(command, str(error), ok=False, refused=True)
