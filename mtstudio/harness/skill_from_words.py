"""Write a skill from a description: a person says in words what the skill should teach, a model writes the draft, the person edits and saves.

The model gives only the parts (description, when words, how-to, tasks) as JSON; the files are put together here, so their format is always
right. Then the draft is checked with no model: its tools, checks and skills exist, every task in `evals/triggers.json` that must pick the
skill does (skills.match, the matching every agent uses), the near misses do not, and it takes no task from a skill that is there already.
What fails goes back to the model, at most twice; what still fails is said beside the draft.

Since 2026-12-14: the model first asks what is missing (maker.questions); the check also holds a draft to the rules of skills/README.md a program
can see (method_problems, duplicate_problems); `start_try` shows what agents would do with the draft on a task; and an agent may draft one with
the tool `skill.draft`, which keeps it for a person (maker.keep).

Nothing here writes a skill. Saving is skill_from_runs.save, which a person's click calls.
"""
from __future__ import annotations

import json
import re
import threading
from pathlib import Path

from mtstudio.harness import brief as briefs
from mtstudio.harness import maker, skills
from mtstudio.harness.maker import Stopped as _Stop
from mtstudio.language import mt_words
from mtstudio.language.path_scope import mt_files

MAX_WORDS, MIN_WORDS = 4000, 15        # characters of the description
ROUNDS = 3                             # the first answer and two corrections
MAX_BODY = 6000                        # skills/README.md, Size: a body and its first example fit an opening of 8,000
MIN_PICK, MIN_SKIP = 3, 2              # as tests/test_skill_triggers.py asks of a Standard skill
ALWAYS_TOOLS = ('draft.state', 'mt.describe_class', 'draft.verify', 'draft.measure')
ALWAYS_CHECKS = ('model.builds',)

_TEXT, _LIST = {'type': 'string'}, {'type': 'array', 'items': {'type': 'string'}}
SCHEMA = {'type': 'object', 'required': ['name', 'description', 'when', 'tools', 'checks', 'body', 'evals', 'pick', 'skip'],
          'properties': {'name': _TEXT, 'description': _TEXT, 'when': _LIST, 'says': _LIST, 'unless': _LIST, 'uses': _LIST, 'tools': _LIST, 'checks': _LIST, 'body': _TEXT,
                         'evals': {'type': 'array', 'items': {'type': 'object', 'required': ['id', 'prompt', 'why'], 'properties': {'id': _TEXT, 'prompt': _TEXT, 'why': _TEXT,
                                                                                                                                  'kind': {'type': 'string', 'enum': ['build', 'reply']}}}},
                         'pick': _LIST, 'skip': _LIST, 'assumed': _LIST}}

RULES = """You write one skill for the design agents of LOOM, a CAD program. A skill teaches a METHOD: the steps an expert takes, in order, and the
mistakes to avoid. The person below says what it should teach. Answer with one JSON object and nothing else.

- name: lower-case words with hyphens, for the GOAL ("pump-housing-design"), not for one command ("fillet").
- description: one line. What the skill does, then "Use when ...", then "Not for ...", naming the skill to use instead.
- when: 4 to 12 phrases of 1 to 3 words a task would use. All words of a phrase must be in the task, in any order. Common words (build, make, part,
  add, a, the) are dropped, so a phrase of only such words matches nothing. Be specific: a loose word takes tasks from other skills.
- says: phrases to match word for word, when the order matters ("can this be cast"). unless: phrases that mean the task is NOT for this skill.
- uses: 0 to 2 existing skills this one builds on. tools and checks: only ids from the lists below.
- body: the how-to in Markdown, under 4500 characters. "# Title", one or two lines on what good looks like, "## ..." sections with short numbered steps,
  the mistakes to avoid, and last "## Check before you finish". Plain words, no filler. Say what to decide and why, not what the class inputs are: an
  agent reads those itself. Keep every number the person gave. Do not invent a limit, a standard or a company rule: say "ask" or "measure" instead.
  No formula, no table of sizes, no list of part variants: those belong in an MT class or a parameter, where the model shows them. In MT code write the
  words of today: about, outputs, parameters, steps. Show the habit you want in a short worked example: agents copy an example more than a rule.
- evals: 2 or 3 tasks that show whether the skill helps. kind "build" for a model to make (give every size), "reply" for a question to answer.
- pick: 4 to 6 tasks a person would really type that need this skill. skip: 3 or 4 near misses that share a word with it but need another skill.
  Write them first, in a person's words, not as copies of `when`.
- assumed: what you decided that the person did not say, one short line each. When a step needs something no listed tool does, do not write it as if
  one did: give the way to do it with the listed tools, or leave the step to the person, and put "Needs a new tool: ..." here."""


# ---- from the answer to files -------------------------------------------------------------------------------------------------------

def _object(text: str) -> dict:
    try:
        return maker.read_object(text, 'body')
    except ValueError:
        raise ValueError('The answer is not one JSON object with name, description, when, body and the tasks.') from None


def _line(value, size: int = 300) -> str:
    return ' '.join(str(value or '').split())[:size]


def _items(value, count: int, size: int = 300) -> list[str]:
    rows = value if isinstance(value, list) else []
    return list(dict.fromkeys(_line(row, size) for row in rows if isinstance(row, (str, int, float)) and str(row).strip()))[:count]


def _phrases(value, count: int = 14) -> list[str]:
    """Front matter lists are written [a, b]: a phrase holds no comma, bracket or quote."""
    return list(dict.fromkeys(phrase for phrase in (re.sub(r'\s+', ' ', re.sub(r'[\[\],"\':#]', ' ', row)).strip().lower() for row in _items(value, count, 60)) if phrase))


def _known(asked: list[str], known, always: tuple, dropped: list, what: str) -> list[str]:
    """The ids that exist, the always-needed ones added; the others are named in `dropped`."""
    found = []
    for row in asked:
        row = row.strip()
        if row in known:
            found.append(row)
        elif row.replace('_', '.', 1) in known:   # draft_state, as a model calls it
            found.append(row.replace('_', '.', 1))
        else:
            dropped.append(f'{what} {row}')
    return list(dict.fromkeys([*found, *always]))[:14]


def files_of(answer: dict, found: dict) -> tuple[str, dict, list[str]]:
    """(name, {path: text}, what was left out because it does not exist) of a model's answer."""
    from mtstudio.harness import evaluators
    dropped: list[str] = []
    name = re.sub(r'-+', '-', re.sub(r'[^a-z0-9]+', '-', str(answer.get('name') or '').lower())).strip('-')[:60].strip('-') or 'new-skill'
    when, says, unless = _phrases(answer.get('when')), _phrases(answer.get('says'), 8), _phrases(answer.get('unless'), 8)
    uses = _known(_items(answer.get('uses'), 3), {key for key in found if key != name}, (), dropped, 'skill')
    tool_ids = _known(_items(answer.get('tools'), 14), set(_tools()), ALWAYS_TOOLS, dropped, 'tool')
    checks = _known(_items(answer.get('checks'), 10), set(evaluators.REGISTRY), ALWAYS_CHECKS, dropped, 'check')
    body = str(answer.get('body') or '').replace('\r\n', '\n').strip()
    if body.startswith('---'):   # the model wrote front matter too: the one made here stands
        body = re.sub(r'\A---\n.*?\n---\n?', '', body, flags=re.S).strip()
    if not body.startswith('#'):
        body = f'# {name.replace("-", " ").capitalize()}\n\n{body}'
    front = ['---', f'name: {name}', f'description: {_line(answer.get("description"), skills.DESCRIPTION_LIMIT)}', f'when: [{", ".join(when)}]']
    front += [f'{key}: [{", ".join(rows)}]' for key, rows in (('says', says), ('unless', unless), ('tools', tool_ids), ('checks', checks), ('uses', uses)) if rows]
    tasks = []
    given = [{'prompt': row} if isinstance(row, str) else row for row in (answer.get('evals') if isinstance(answer.get('evals'), list) else [])]
    given = [{**row, 'prompt': row.get('prompt') or row.get('task') or row.get('question') or ''} for row in given if isinstance(row, dict)]   # as models also call it
    for number, row in enumerate([row for row in given if str(row['prompt']).strip()][:5], start=1):
        key = re.sub(r'[^a-z0-9]+', '-', str(row.get('id') or '').lower()).strip('-')[:40] or f'task-{number}'
        reply = row.get('kind') == 'reply'
        tasks.append({'id': key, **({'kind': 'reply'} if reply else {}), 'prompt': _line(row['prompt'], 1500), 'expect': {'questions': 1} if reply else {'builds': True},
                      'why': _line(row.get('why')) or 'Written with the skill; add what it must measure.'})   # no volume: a size a model worked out is not evidence
    return name, {'SKILL.md': '\n'.join([*front, '---', body]) + '\n',
                  'evals/evals.json': json.dumps({'skill': name, 'tasks': tasks}, indent=2, ensure_ascii=False) + '\n',
                  'evals/triggers.json': json.dumps({'skill': name, 'pick': _items(answer.get('pick'), 10), 'skip': _items(answer.get('skip'), 10)}, indent=2, ensure_ascii=False) + '\n'}, dropped


def _tools() -> dict:
    """The tools a skill may name: the ones an agent that designs has, with their label."""
    from mtstudio.harness import design_agent, tools
    return {key: tools.REGISTRY[key].label for key in design_agent.TOOLS if key in tools.REGISTRY}


# ---- checking a draft ---------------------------------------------------------------------------------------------------------------

def _picked(name: str, task: str, found: dict) -> bool:
    """As tests/test_skill_triggers.py: it ranks first, or it comes in with the first one, which builds on it."""
    rows = [skill for skill, _ in skills.match(task, found)]
    return bool(rows) and (rows[0].name == name or (name in rows[0].uses and name in [row.name for row in rows]))


def _cases(skill) -> list[str]:
    try:
        return [str(row) for row in json.loads((skill.folder / 'evals' / 'triggers.json').read_text(encoding='utf-8')).get('pick') or []]
    except (OSError, ValueError, AttributeError):
        return []


# The rules of skills/README.md a program can see (user, 2026-12-09 and -13). Tried on the 35 Standard skills on 2026-12-14: next to no false alarm.
_FORMULA = re.compile(r'[A-Za-z_]\w*\s*=\s*[^=\n;,`]*[\w)]\s*[*/^×÷]\s*[\w(][^\n;`]{0,40}|\b(?:sqrt|sin|cos|tan)\s*\(|[π√]'
                      r'|\bpi\b\s*(?:[x*/(]|\w+\^)|\b\w+\s*\^\s*\d|\b0\.866\b')   # pi r^2, 5^2, a hex's 0.866 s^2 (HB-025)


def formula_lines(text: str) -> list[str]:
    """The lines of a skill's text that hold a hand formula: a skill says what to measure, not how to work it out (the user, 2026-12-13)."""
    return [line.strip() for line in text.splitlines() if _HAND.search(line) and not line.lstrip().startswith(('|', '//', '#'))]


_HAND = re.compile(r'\bpi\b\s*(?:[x*/(]|\w+\^)|\b\w+\s*\^\s*\d|\b0\.866\b|\bsqrt\s*\(|[π√]|\bvolume of [^.\n]*=\s*[\d(]', re.I)   # arithmetic done by hand, not an MT expression
_OLD = re.compile(r'\b(naturalLanguage|methodSignature)\b|\b(configuration|algorithm)\s*[.{]|\bvalues\s+(configuration)\b')
_CLASS = re.compile(r'`(?:[A-Z]\w*\.)*([A-Z][a-z]+(?:[A-Z][a-z0-9]+)+)`')
_TOOL = re.compile(r'`([a-z]+[_.][a-z_]+)\b')
_SIZES = re.compile(r'^\|(?:[^|\n]*\d[^|\n]*\|){2,}\s*$', re.M)
_PLAIN = {'how', 'to', 'use', 'using', 'make', 'create', 'insert', 'add', 'a', 'an', 'the', 'with', 'tool', 'feature', 'command', 'skill', 'guide', 'help', 'basics'}


def _kebab(name: str) -> str:
    return re.sub(r'(?<=[a-z0-9])(?=[A-Z])', '-', name).lower()


def class_names(root=None) -> set[str]:
    base = Path(root) / 'Standard Library' if root is not None else skills.STANDARD.parent / 'model_library' / 'Standard Library'
    return {path.stem for path in mt_files(base)}


def _one_tool(name: str, classes: set) -> str:
    """The class a skill is only about, by its name ("fillet", "extrude-cut"), or ''."""
    core = '-'.join(word for word in name.split('-') if word not in _PLAIN).rstrip('s')
    ends = f'-{core}' if core and '-' not in core else None
    return next((item for item in sorted(classes) if core and (_kebab(item) == core or (ends and _kebab(item).endswith(ends)))), '')


def method_problems(name: str, body: str, root=None, own_classes=()) -> list[str]:
    """Where the how-to is not a method, or names what LOOM does not have. own_classes: the classes of the plugin the skill comes with."""
    from mtstudio.harness import evaluators, tools
    _tools()   # registers every tool
    rows, classes = [], class_names(root) | set(own_classes)
    formula = _FORMULA.search(body)
    if formula:
        rows.append(f'It holds a formula ("{_line(formula.group(0), 60)}"). Nobody sees a formula in a skill: put it in an MT class or a parameter, and say here what to decide.')
    if len(_SIZES.findall(body)) >= 3:
        rows.append('It holds a table of sizes. Sizes belong in a library class or its variants; say here how to choose between them.')
    old = _OLD.search(body)
    if old:
        word = next(item for item in old.groups() if item)
        rows.append(f'It uses the old MT word {word}: write {mt_words.NEW[word]}.')
    twin = _one_tool(name, classes)
    if twin:
        rows.append(f'It looks like a skill for one tool ({twin}). Agents read the inputs of a class themselves: name the goal it serves, or leave the skill out when there is no method to teach.')
    known = {key.replace('_', '.') for key in {*tools.REGISTRY, *evaluators.REGISTRY}}
    groups = {key.partition('.')[0] for key in tools.REGISTRY}
    strange = sorted({item for item in _TOOL.findall(body) if item.replace('_', '.') not in known and re.split('[._]', item)[0] in groups})
    if strange:
        rows.append(f'It names tools LOOM does not have: {", ".join(strange[:5])}.')
    unknown = sorted({item for item in _CLASS.findall(body) if item not in classes}) if classes else []
    if unknown:
        rows.append(f'It names classes the library does not have: {", ".join(unknown[:5])}.')
    return rows


def _runs_of_words(body: str) -> set:
    words = re.findall(r'[a-z0-9]+', body.lower())
    return {tuple(words[index:index + 4]) for index in range(len(words) - 3)}


def duplicate_problems(body: str, pick: list[str], uses, others: dict) -> list[str]:
    """Whether a skill that is there already does this: the same text, or every task it is for goes to that one now."""
    mine, rows = _runs_of_words(body), []
    for other in others.values():
        theirs = _runs_of_words(other.body)
        if mine and theirs and len(mine & theirs) / min(len(mine), len(theirs)) >= 0.3:
            rows.append(f'Much of its text is the same as the skill {other.name}. Put {other.name} under `uses` and write only what is new.')
    first = {next((skill.name for skill, _ in skills.match(task, others, 1)), '') for task in pick}
    if not rows and len(pick) >= MIN_PICK and len(first) == 1 and '' not in first and not first & set(uses):
        other = first.pop()
        rows.append(f'The skill {other} is picked for all of these tasks already. If yours adds to it, put {other} under `uses` and say what is new; if not, you do not need a new skill.')
    return rows


def problems_of(name: str, files: dict, found: dict, root=None, own_classes=()) -> list[str]:
    """What is wrong with a draft, in words a person and a model can act on. `found`: the skills that are there; own_classes as in method_problems."""
    try:
        meta, body = skills.parse(files.get('SKILL.md') or '', 'SKILL.md')
        meta = skills.validate(meta, 'SKILL.md')
    except skills.SkillError as error:
        return [str(error)]
    rows = []
    if name in found:
        rows.append(f'There is a skill {name} already: choose another name.')
    if not re.search(r'\buse when\b', meta['description'], re.I):
        rows.append('The description does not say "Use when ...": it is all an agent sees when it chooses.')
    if len(body) > MAX_BODY:
        rows.append(f'The how-to is {len(body)} characters; keep it under {MAX_BODY}, or an agent will not see all of it.')
    if len(body) < 300:
        rows.append('The how-to is too short to teach a method.')
    if not re.search(r'^#+ .*check', body, re.I | re.M):
        rows.append('The how-to does not end with "## Check before you finish".')
    try:
        cases = json.loads(files.get('evals/triggers.json') or '{}')
        pick, skip = [str(row) for row in cases.get('pick') or []], [str(row) for row in cases.get('skip') or []]
    except (ValueError, AttributeError):
        return rows + ['evals/triggers.json is not {"skill": ..., "pick": [...], "skip": [...]}.']
    if len(pick) < MIN_PICK or len(skip) < MIN_SKIP:
        rows.append(f'evals/triggers.json needs at least {MIN_PICK} tasks that pick the skill and {MIN_SKIP} near misses.')
    try:
        if not json.loads(files.get('evals/evals.json') or '{}').get('tasks'):
            rows.append('`evals` has no task {"id", "kind", "prompt", "why"}: give 2 or 3, or nobody can tell whether the skill helps.')
    except (ValueError, AttributeError):
        rows.append('evals/evals.json is not {"skill": ..., "tasks": [...]}.')
    skill = skills.Skill(name, meta['description'], meta['when'], meta['tools'], meta['checks'], meta['uses'], body, Path('.'), 'project', says=meta['says'], unless=meta['unless'])
    others = {key: row for key, row in found.items() if key != name}
    both = {**others, name: skill}
    rows += method_problems(name, body, root, own_classes) + duplicate_problems(body, pick, meta['uses'], others)
    for task in pick:
        if not _picked(name, task, both):
            first = skills.match(task, both, 1)
            rows.append(f'This task should pick the skill and does not: "{task}" ' + (f'({first[0][0].name} is picked).' if first else '(no skill is picked).') + ' Add a phrase to `when` or `says` that it has.')
    for task in skip:
        ranked = skills.match(task, both, 1)
        if ranked and ranked[0][0].name == name:
            rows.append(f'This near miss picks the skill and should not: "{task}". Make `when` narrower, or add to `unless`.')
    taken = [(other.name, task) for other in others.values() for task in _cases(other) if _picked(other.name, task, others) and not _picked(other.name, task, both)]
    for other, task in taken[:5]:
        rows.append(f'It takes a task from the skill {other}: "{task}". Make `when` narrower.')
    if len(taken) > 5:
        rows.append(f'It takes {len(taken) - 5} more tasks from other skills: its `when` phrases are too loose.')
    return rows


def refuse_taken(root, project: str, name: str) -> None:
    """A project skill of a Standard skill's name is used instead of it: never by accident, so a described skill cannot be saved under a name in use."""
    if str(name).strip() in skills.discover(root, project)[0]:
        raise ValueError(f'There is a skill {name} already: choose another name.')


def near(words: str, found: dict) -> list[dict]:
    """The skills that already fit what the person described: maybe one of them is enough, or the one to build on."""
    rows = sorted(((skills.score(skill, words), skill) for skill in found.values() if skill.invocable), key=lambda row: (-row[0], row[1].name))
    return [{'name': skill.name, 'description': skill.description[:240]} for score, skill in rows[:3] if score >= 3]   # one shared word is not a fit


def check(root, project: str, name: str, files) -> dict:
    """An edited draft checked again: {problems}. Writes nothing."""
    briefs.project_folder(Path(root), project)
    if not isinstance(files, dict) or not all(isinstance(text, str) for text in files.values()):
        raise ValueError('There is no draft to check.')
    found, _ = skills.discover(root, project)
    return {'problems': problems_of(str(name or '').strip(), files, found, root)}


# ---- asking a model -----------------------------------------------------------------------------------------------------------------

def _opening(words: str, found: dict) -> str:
    from mtstudio.harness import evaluators
    return '\n\n'.join([RULES, 'The skills that exist:\n' + '\n'.join(f'- {skill.name}: {skill.description[:160]}' for skill in sorted(found.values(), key=lambda row: row.name)),
                        'Tool ids:\n' + '\n'.join(f'- {key}: {label}' for key, label in _tools().items()),
                        'Check ids:\n' + '\n'.join(f'- {key}: {row.label}' for key, row in evaluators.REGISTRY.items()),
                        f'What the person wants the skill to teach:\n<<<\n{words}\n>>>'])


def asker(root, model: str, opencode: str = ''):
    """(ask(messages, stop) -> text, the model's name, whether it runs elsewhere). `opencode`: the OpenCode model the Chat is set to, when it is."""
    from mtstudio.harness import model_answerer, opencode_acp
    if opencode:
        problem = opencode_acp.refusal(root, opencode)
        if problem:
            raise ValueError(problem)
        return (lambda messages, stop, schema=None: opencode_acp.ask(opencode, '\n\n'.join(row['content'] for row in messages), root=root, stop=stop)), opencode_acp.label(opencode), opencode_acp.online(opencode)
    from mtstudio.studio import studio_harness
    status = studio_harness.agent_status(Path(root), model)
    if not status['ready']:
        raise ValueError(status['note'])

    def ask(messages, stop, schema=SCHEMA):
        client = model_answerer.OllamaClient(status['endpoint'], status['model'], timeout=900, context=model_answerer.reading_context(status['endpoint'], status['model']), max_tokens=8000)
        client.abortable = True   # a Stop cuts the request, so the GPU is free at once
        done = threading.Event()

        def watch():
            while not done.wait(0.5):
                if stop():
                    client.abort()
                    return
        threading.Thread(target=watch, daemon=True).start()
        try:
            return client.answer(messages, schema)['content']
        except OSError as error:
            if stop():
                raise _Stop from None
            raise ValueError(f'The model {status["model"]} did not answer: {error}') from error
        finally:
            done.set()
    return ask, status['model'], opencode_acp.online(f'ollama/{status["model"]}')


def write(root, project: str, words: str, ask, job=None, ask_first: bool = False) -> dict:
    """The draft: {id, name, folder, files, problems, left_out, assumed, near, rounds}, the best of at most ROUNDS answers: the one with fewest
    problems. With `ask_first`, {questions} instead when something essential is missing."""
    found, _ = skills.discover(root, project)
    stop = (lambda: job.cancelled) if job is not None else (lambda: False)
    if ask_first:
        if job is not None:
            job.update(0, 'Reading what you wrote')
        try:
            missing = maker.questions('skill', words, ask, stop)
        except _Stop:
            return {}
        if missing:
            return {'questions': missing}
    opening, best, said, wrong = _opening(words, found), None, '', []
    for number in range(ROUNDS):
        if stop():
            break
        if job is not None:
            job.update(number / ROUNDS, 'Writing the skill' if not number else f'Correcting {len(wrong)} thing{"" if len(wrong) == 1 else "s"} the check found')
        messages = [{'role': 'user', 'content': opening}]
        if number:
            messages += [{'role': 'assistant', 'content': said}, {'role': 'user', 'content': 'Your answer was checked. Fix these and give the whole JSON object again, with the rest as it was:\n- ' + '\n- '.join(wrong)}]
        try:
            said = ask(messages, stop)
        except _Stop:
            break
        except (RuntimeError, ValueError) as error:   # its limit, a lost connection: what it had written so far is not thrown away
            if best is None:
                raise
            best['stopped'] = str(error)[:400]
            break
        try:
            answer = _object(said)
        except ValueError as error:
            wrong = [str(error)]
            continue
        name, files, dropped = files_of(answer, found)
        wrong = problems_of(name, files, found, root)
        if best is None or len(wrong) <= len(best['problems']):   # as many left: the later one, which has the earlier ones fixed
            best = {'name': name, 'folder': f'User Library/{project}/{"/".join(skills.PROJECT)}/{name}', 'files': files, 'problems': wrong, 'left_out': dropped,
                    'assumed': _items(answer.get('assumed'), 8), 'near': near(words, found), 'rounds': number + 1}
        if not wrong:
            break
    if best is None and not stop():
        raise ValueError('The model did not write a skill that can be read. Try again, say it more simply, or choose a larger model. ' + ' '.join(wrong)[:300])
    if best:
        best['id'] = maker.keep(root, 'skill', {**best, 'about': _about(best['files'])}, project=project, words=words)
    return best or {}


def _about(files: dict) -> str:
    try:
        return str(skills.parse(files.get('SKILL.md') or '')[0].get('description') or '')
    except skills.SkillError:
        return ''


def start(root, project: str, words: str, *, answers=None, ask_first: bool = False, model: str = '', opencode: str = '', manager=None, ask=None) -> dict:
    """Have the draft written in the background. Returns the job and the model that writes it. `answers`: to the questions it asked first."""
    from mtstudio.harness.jobs import MANAGER
    briefs.project_folder(Path(root), project)
    words = str(words or '').replace('\r\n', '\n').strip()
    if len(words) < MIN_WORDS:
        raise ValueError('Say what the skill should teach: the goal, how your team does it, and what must never happen.')
    if len(words) > MAX_WORDS:
        raise ValueError(f'The description is longer than {MAX_WORDS} characters: keep to the goal and the rules that matter.')
    name, online = 'a scripted model', False
    if ask is None:
        ask, name, online = asker(root, model, opencode)
    job = (manager or MANAGER).submit('skill-draft', f'Write a skill for {project}', lambda job: write(root, project, maker.with_answers(words, answers), ask, job, ask_first=ask_first), exclusive_key=f'skill-draft:{project}'.lower())
    return {'job': job.id, 'model': name, 'online': online}


def status(job_id: str, manager=None, stop: bool = False) -> dict:
    """How far it is, and the draft, the questions or the trial's answer when it is done."""
    return maker.job_status('skill', job_id, manager, stop)


# ---- trying a draft -----------------------------------------------------------------------------------------------------------------

def picked_for(root, project: str, name: str, files: dict, task: str) -> dict:
    """What agents would do with this task if the draft were saved: {picked, skills: [names, the first leads]}. No model."""
    found, _ = skills.discover(root, project)
    meta, body = skills.parse(files.get('SKILL.md') or '')
    meta = skills.validate(meta, 'SKILL.md')
    draft = skills.Skill(name, meta['description'], meta['when'], meta['tools'], meta['checks'], meta['uses'], body, Path('.'), 'project', says=meta['says'], unless=meta['unless'])
    both = {**found, name: draft}
    return {'picked': _picked(name, task, both), 'skills': [skill.name for skill, _ in skills.match(task, both)]}


def start_try(root, project: str, name: str, files, task: str, *, model: str = '', opencode: str = '', manager=None, ask=None) -> dict:
    """Try a draft on a task: whether agents would pick it (at once), and what the model says it would do with the how-to in hand (a job)."""
    from mtstudio.harness.jobs import MANAGER
    briefs.project_folder(Path(root), project)
    task = _line(task, 1000)
    if len(task) < 5:
        raise ValueError('Give a task to try it on, as you would ask it.')
    if not isinstance(files, dict) or not isinstance(files.get('SKILL.md'), str):
        raise ValueError('There is no draft to try.')
    fits = picked_for(root, project, str(name or '').strip(), files, task)
    label, online = 'a scripted model', False
    if ask is None:
        ask, label, online = asker(root, model, opencode)
    text = ('You are a design agent of LOOM, a CAD program. Say what you would do for the task below, following this skill. At most 12 short lines in plain words: what you would '
            'ask the person first, if anything; the steps in order, with the sizes you would use; what you would check at the end. Build nothing and write no code.\n\n'
            f'The skill:\n<<<\n{skills.parse(files["SKILL.md"])[1][:MAX_BODY]}\n>>>\n\nThe task: {task}')

    def work(job):
        job.update(0.1, 'Trying it')
        try:
            return {'answer': str(ask([{'role': 'user', 'content': text}], lambda: job.cancelled, schema=None)).strip()[:6000]}
        except _Stop:
            return {}
    job = (manager or MANAGER).submit('skill-draft', f'Try a skill for {project}', work, exclusive_key=f'skill-draft:{project}'.lower())
    return {**fits, 'job': job.id, 'model': label, 'online': online}


# ---- an agent's draft ---------------------------------------------------------------------------------------------------------------

def _draft_tool(context, project='', keep_anyway=False, **answer) -> dict:
    from mtstudio.harness.tools import ToolError, result, source
    project = str(context.state.get('pinned_project') or context.project or context.state.get('project') or project or '').strip()
    if not project or skills.project_root(context.root, project) is None:
        raise ToolError('Say which project the skill is for.', hint='skill_draft(project="Bicycle", ...): a project of the User Library.')
    found, _ = skills.discover(context.root, project)
    name, files, dropped = files_of(answer, found)
    wrong = problems_of(name, files, found, context.root)
    if name in found or (wrong and not keep_anyway):
        raise ToolError('The draft was checked and is not ready:\n- ' + '\n- '.join(wrong), hint='Fix these and call skill_draft again with the whole skill. If one of them is wrong for this '
                        'skill, or you tried twice, call it with keep_anyway=true: the person then sees what is left to fix.')
    draft = {'name': name, 'folder': f'User Library/{project}/{"/".join(skills.PROJECT)}/{name}', 'files': files, 'problems': wrong, 'left_out': dropped,
             'assumed': _items(answer.get('assumed'), 8), 'near': [], 'about': _about(files)}
    try:
        draft_id = maker.keep(context.root, 'skill', draft, project=project, by='an agent')
    except ValueError as error:
        raise ToolError(str(error)) from None
    shown = {'id': draft_id, 'kind': 'skill', 'name': name, 'project': project, 'problems': wrong, 'left_out': dropped}
    context.state['maker_draft'] = shown
    return result({**shown, 'note': 'Kept as a draft. It is NOT a skill yet and no agent uses it: the person reads it on Agentic > Skills and presses Save skill there.'}, [source('skill', f'draft:{name}', name)])


def register_tools() -> None:
    from mtstudio.harness.tools import Param, Tool, register

    def texts(name, about, needed=False):
        return Param(name, 'array', about, needed, default=[])
    register(Tool('skill.draft', 'Draft a skill', 'Draft a new skill for a project and have it checked: a method other agents will follow. Read the skill write-a-skill first. It saves no skill: a person reads the draft '
                  'and saves it on Agentic > Skills. Only when the person asked for a skill.',
                  (Param('name', 'string', 'Lower-case words with hyphens, for the goal: pump-housing-design'), Param('description', 'string', 'One line: what it does. Use when ... Not for ... (name the skill to use instead)'),
                   Param('body', 'string', 'The how-to in Markdown, under 4500 characters, ending with "## Check before you finish"'), texts('when', '4 to 12 phrases of 1 to 3 words a task would use', True),
                   texts('pick', "At least 3 tasks, in a person's words, that need this skill", True), texts('skip', 'At least 2 near misses that need another skill', True),
                   Param('evals', 'array', '2 or 3 tasks that show whether it helps: {"id", "kind": "build" or "reply", "prompt", "why"}', True, items='object'), texts('tools', 'Tool ids it uses'),
                   texts('checks', 'Evaluator ids its result must pass'), texts('says', 'Phrases matched word for word'), texts('unless', 'Phrases that mean it is not for this skill'),
                   texts('uses', 'At most 2 skills it builds on'), texts('assumed', 'What you decided that the person did not say'),
                   Param('project', 'string', 'The project, when none is open', False, default=''), Param('keep_anyway', 'boolean', 'Keep it although the check found something', False, default=False)),
                  _draft_tool, access='propose', returns='{id, name, project, problems, left_out, note}', aliases=(('how_to', 'body'), ('tasks', 'evals'))))


register_tools()
