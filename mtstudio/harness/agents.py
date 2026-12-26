"""The assistants LOOM runs, each defined in one place: its job, the model it uses and where that choice comes from, what it may do, its limits,
and how its model did on the agent benchmarks.

Before this, a model was chosen in four places (the Chat's model menu, free-text boxes under Preferences > Assistant, the Models page that only
showed them, and a chip on Proposals), and the agent model fell back to the Chat model, so agent runs could go to a small model nobody had
measured. Each definition here names the setting that chooses its model; `describe` resolves it the same way the running code does and says when a
model has no benchmark score. The Agentic Agents page shows this and changes the settings.

Access levels are the harness's (tools.ACCESS): read, propose (a change a person applies), act, reach (web, MCP), screen. No assistant has act.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

SCORES = Path(__file__).with_name('model_scores.json')
GOOD_SHARE = 0.8   # a model that passed at least this share of an agent benchmark counts as measured good for agent runs

AGENTS = [
    {'id': 'chat', 'label': 'Chat assistant', 'job': 'Answers questions about the open model and proposes changes in the Chat. It measures with the Studio\'s evaluators and may ask a read-only helper a side question. A change is built, measured and checked against the project rules before you see it; you put it in the draft, where the project\'s before-apply hooks run. /plan asks it for the steps only; /check, /measure, /param, /diff, /clash, /mates, /explain and /goal are answered by the Studio without the model; /proposal and /variant hand the task to the design agent.',
     'setting': 'chat', 'access': ['read', 'propose'], 'skills': 'The Chat\'s tools, and the matching SKILL.md skill as notes',
     'limits': '2 rounds of tools before it must answer, 6 rounds a turn in all (fixing a change included), 8 tool calls a turn, 2 tries to fix a change that fails its checks', 'benchmarked': False},
    {'id': 'design', 'label': 'Design agent', 'job': 'Works on a draft of a model with the Studio\'s own commands, measures itself against the Brief and comes back with a proposal you apply or reject. Started from Agents > Proposals, from /proposal or /variant in the Chat, from a /goal (it works until that requirement passes) or for a Chat change that failed. With Plan first it stops with a plan for you to edit and build. An agent written for the project runs as this agent with its own model, limits, instructions and a narrower tool list.',
     'setting': 'assistant.agentModel', 'access': ['read', 'propose'], 'skills': 'SKILL.md skills: the project\'s, enabled plugins\', then the Standard ones',
     'limits': 'No step or time limit unless you set one; it stops when done, when you cancel, or when it repeats itself; up to 3 helper questions a run; a stuck run can go to a bigger model', 'benchmarked': True},
    {'id': 'reader', 'label': 'Drawing reader', 'job': 'Reads a drawing, hand sketch or photo into a part spec that is checked before anything is built.',
     'setting': 'assistant.readerModel', 'access': ['read'], 'skills': 'The part spec format', 'limits': 'Readings per drawing: Preferences > Assistant', 'benchmarked': False},
    {'id': 'helper', 'label': 'Helper in the corner', 'job': 'Answers short questions about LOOM and the MT language from the app\'s own pages, and routes you to a tutorial. A question about your own model it hands to the Chat.',
     'setting': 'assistant.helperModel', 'access': ['read'], 'skills': 'The app\'s help, error catalogue and tutorials', 'limits': 'Short answers; cannot see or change your model', 'benchmarked': False},
    {'id': 'subagent', 'label': 'Helper agent (sub-agent)', 'job': 'Answers one narrow question the Chat or the design agent asks it (where something is, what it measures, whether the Brief holds), in a fresh context with only the question and the model. Its answer goes back to the agent that asked, marked as the helper\'s, with the tool calls behind it.',
     'setting': 'caller', 'access': ['read'], 'skills': 'Read the source, list modules and parameters, find which step makes something, measure with one evaluator, check the Brief, read a class',
     'limits': '6 tool steps and 60 seconds a question; one level deep: a helper cannot ask another helper', 'benchmarked': False},
]
# The helper agent (harness/helper_agent.py): the same local model as the agent that asks it (model 'caller'), so nothing new is downloaded.
HELPER = {'model': 'caller', 'steps': 6, 'seconds': 60, 'depth': 1}


def scores() -> list[dict]:
    try:
        return json.loads(SCORES.read_text(encoding='utf-8')).get('scores', [])
    except (OSError, ValueError):
        return []


def benchmark_labels() -> dict:
    try:
        return {key: row.get('label') or key for key, row in (json.loads(SCORES.read_text(encoding='utf-8')).get('benchmarks') or {}).items()}
    except (OSError, ValueError, AttributeError):
        return {}


def scores_of(model: str, rows: list[dict] | None = None) -> list[dict]:
    name = str(model or '').strip().lower()
    return [row for row in (scores() if rows is None else rows) if str(row.get('model', '')).lower() == name]


SCORE_DAYS = 120   # a score older than this no longer makes a model 'measured good': the agents have changed since (HB-024)


def age_days(row: dict, today=None) -> int | None:
    from datetime import date
    try:
        return ((today or date.today()) - date.fromisoformat(str(row.get('date') or ''))).days
    except ValueError:
        return None


def fresh(rows: list[dict], today=None) -> list[dict]:
    return [row for row in rows if (age_days(row, today) is not None and age_days(row, today) <= SCORE_DAYS)]


def record_score(model: str, bench: str, passed: int, of: int, *, note: str = '', declined_all: bool = True, label: str = '', what: str = '', when=None) -> dict:
    """A benchmark run writes its result here (create_bench, practice_bench, the validator run), so 'measured good' follows the work agents
    do now rather than two November edit benchmarks (HB-024). One row per model, benchmark and day: a rerun the same day replaces it."""
    from datetime import date
    if not model or not bench or not of:
        raise ValueError('A score needs the model, the benchmark and how many tasks it ran.')
    data = json.loads(SCORES.read_text(encoding='utf-8')) if SCORES.is_file() else {'about': '', 'benchmarks': {}, 'scores': []}
    row = {'model': model, 'bench': bench, 'passed': int(passed), 'of': int(of), 'declined_all': bool(declined_all), 'date': (when or date.today()).isoformat(), 'note': str(note)[:200]}
    data['scores'] = [item for item in data.get('scores') or [] if (item.get('model'), item.get('bench'), item.get('date')) != (row['model'], row['bench'], row['date'])] + [row]
    if bench not in (data.get('benchmarks') or {}):
        data.setdefault('benchmarks', {})[bench] = {'label': label or bench, 'what': what}
    SCORES.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8', newline='\n')
    return row


def is_good(model: str, rows: list[dict] | None = None) -> bool:
    """Measured lately, and passed at least GOOD_SHARE of every agent benchmark it ran then, declining what cannot be done."""
    found = fresh(scores_of(model, rows))
    return bool(found) and all(row.get('of') and row['passed'] / row['of'] >= GOOD_SHARE and row.get('declined_all', True) for row in found)


def best_measured(names: list[str], rows: list[dict] | None = None) -> str | None:
    """Of the installed models, the one that did best on the agent benchmarks (most tasks passed), among those that count as good."""
    rows = scores() if rows is None else rows
    good = [name for name in names if is_good(name, rows)]
    if not good:
        return None
    return max(good, key=lambda name: (sum(row['passed'] for row in fresh(scores_of(name, rows))), sum(row['of'] for row in fresh(scores_of(name, rows)))))


def _warning(agent: dict, model: str, rows: list[dict]) -> str:
    if not model:
        return 'No model is available for it.'
    if not agent['benchmarked']:
        return ''
    if not scores_of(model, rows):
        return f'{model} has not been measured on the agent benchmarks. Choose a measured model, or run the benchmark first.'
    if not is_good(model, rows):
        return f'{model} passed less than {round(GOOD_SHARE * 100)} % of an agent benchmark.'
    return ''


def describe(root, preferences: dict | None = None) -> dict:
    """Every assistant with the model it would use now and why. `preferences` holds the browser's settings (assistant.agentModel and so on),
    which the running code is given the same way."""
    from mtstudio.studio import studio_helper_model as roles
    prefs = {key: str(value or '').strip()[:80] for key, value in (preferences or {}).items()}
    rows = scores()
    labels = benchmark_labels()
    resolved = {}
    try:
        from mtstudio.studio.chat.service import ModelConfig
        config = ModelConfig.load(root)
        resolved['chat'] = {'model': config.model or '', 'provider': config.provider or '', 'source': config.origin or 'not set', 'endpoint': config.base_url or ''}
    except Exception as error:   # noqa: BLE001
        resolved['chat'] = {'model': '', 'provider': '', 'source': f'could not be read ({type(error).__name__})', 'endpoint': ''}
    agent = roles.resolve_agent(root, prefs.get('assistant.agentModel', ''))
    resolved['design'] = {'model': agent['model'], 'provider': 'ollama', 'source': agent['source'], 'endpoint': agent['base_url']} if agent else {'model': '', 'source': 'none found'}
    reader = roles.resolve_reader(root, prefs.get('assistant.readerModel', ''), prefs.get('assistant.agentModel', ''))
    resolved['reader'] = {'model': reader['model'], 'provider': 'ollama', 'source': reader.get('source', ''), 'endpoint': reader['base_url']} if reader else {'model': '', 'source': 'none found'}
    helper = roles.resolve(root, prefs.get('assistant.helperModel', ''))
    resolved['helper'] = {'model': helper['model'], 'provider': 'ollama', 'source': 'automatic: the smallest suitable model' if helper and helper.get('auto') else 'preferences',
                          'endpoint': helper['base_url']} if helper else {'model': '', 'source': 'none found'}
    resolved['subagent'] = {**resolved['chat'], 'source': 'the same model as the agent that asks it (shown: the Chat\'s; a design agent\'s helper uses the design agent\'s)'}
    out = []
    for definition in AGENTS:
        now = resolved.get(definition['id'], {})
        out.append({**definition, **now, 'chosen': prefs.get(definition['setting'], '') if definition['setting'] not in ('chat', 'caller') else '',
                    'scores': [{**row, 'label': labels.get(row.get('bench'), row.get('bench'))} for row in scores_of(now.get('model', ''), rows)],   # named and dated on the card (audit AW-025)
                    'warning': _warning(definition, now.get('model', ''), rows)})
    return {'agents': out}


# ---- agents a person writes for a project ---------------------------------------------------------------------------------------------
# `<project>/harness/agents/<name>.md`: a short header of `key: value` lines between --- marks, then the agent's instructions in plain words.
#
#     ---
#     label: Light-weighting
#     model: qwen3.8:27b
#     skills: machined-part, design-intent
#     steps: 20
#     seconds: 900
#     safe: true
#     tools: draft.state, draft.measure, draft.set_parameter
#     ---
#     Take mass out without touching the mounting holes. Prefer pockets to thinner walls.
#
# It is a design agent with these settings: Proposals offers it beside the default one, and a run started with it carries its name, model,
# limits and instructions. Only a person's route writes these files.
#
# `tools` only narrows: the run keeps the design-agent tools of its route (default, safe, create, drawing) that are on the list, so a tool
# the route does not offer is never added, unknown names are ignored, and the access classes still apply. No list: the route's tools.
# Enabled plugins bring agents in the same format (plugins/<x>/agents/<name>.md); they are named <plugin>:<name>, read only, and their label
# says which plugin they come from.
import re as _re

AGENT_NAME = _re.compile(r'[a-z][a-z0-9-]{0,39}')
MAX_INSTRUCTIONS = 1200
FIELDS = ('label', 'model', 'skills', 'steps', 'seconds', 'tokens', 'safe', 'tools', 'not_tools')   # not_tools: every tool but these (PG-028)
TOOL_NAME = _re.compile(r'[a-z][a-z0-9_]*[._][a-z0-9_.]+')
PLUGIN_AGENT = _re.compile(r'([a-z][a-z0-9]*):([a-z][a-z0-9-]{0,39})')


MINE = 'my'   # a person's own agents, offered in every project: <library>/My agents/<name>.md, named my:<name> (PG-029)
MY_FOLDER = 'My agents'


def _my_folder(root) -> Path:
    return Path(root) / MY_FOLDER


def my_agents(root) -> dict:
    """The person's own agents, in every project: named my:<name>, labelled "yours, every project"."""
    rows, problems = [], []
    folder = _my_folder(root)
    for path in sorted(folder.glob('*.md')) if folder.is_dir() else []:
        try:
            agent = parse_agent(path.stem, path.read_text(encoding='utf-8'))
        except (OSError, ValueError) as error:
            problems.append(f'{MY_FOLDER}/{path.name}: {error}')
            continue
        rows.append({**agent, 'name': f'{MINE}:{agent["name"]}', 'label': f'{agent["label"]} (yours, every project)', 'mine': True})
    return {'agents': rows, 'problems': problems}


def _agents_folder(root, project: str) -> Path:
    from mtstudio.harness import brief as briefs
    return briefs.project_folder(Path(root), project) / 'harness' / 'agents'


def clean_agent(name: str, fields: dict) -> dict:
    """One agent definition, checked; the error names the first thing that is wrong."""
    if not isinstance(name, str) or not AGENT_NAME.fullmatch(name):
        raise ValueError('An agent name is lower-case letters, digits and dashes, starting with a letter (for example light-weighting).')
    fields = fields if isinstance(fields, dict) else {}
    out = {'name': name, 'label': str(fields.get('label') or name).strip()[:80], 'model': str(fields.get('model') or '').strip()[:80],
           'skills': [item.strip() for item in (fields.get('skills') if isinstance(fields.get('skills'), list) else str(fields.get('skills') or '').split(',')) if str(item).strip()][:8],
           'safe': str(fields.get('safe')).strip().lower() in ('true', '1', 'yes', 'on'), 'instructions': str(fields.get('instructions') or '').strip()[:MAX_INSTRUCTIONS]}
    for field in ('tools', 'not_tools'):
        listed = fields.get(field) if isinstance(fields.get(field), list) else str(fields.get(field) or '').split(',')
        names = [str(item).strip().replace('_', '.', 1) if '.' not in str(item) else str(item).strip() for item in listed if str(item).strip()]   # draft_state as the model sees it is draft.state
        if names:   # a name that is not a tool id is refused, never dropped: an empty list would mean every tool (PG-003)
            names = [_short_tool(name) for name in names]
            wrong = [name for name in names if not TOOL_NAME.fullmatch(name)]
            if wrong:
                raise ValueError(f'Agent {name}: {field} lists {", ".join(wrong)}, which is not a tool id. Write ids such as draft.measure or draft.set_parameter.')
            out[field] = list(dict.fromkeys(names))[:40]
    if out.get('tools') and out.get('not_tools'):
        raise ValueError(f'Agent {name}: give the tools it may use, or the tools it may not, not both.')
    for key, low, high in (('steps', 1, 1000), ('seconds', 10, 24 * 3600), ('tokens', 1000, 50_000_000)):   # empty: no limit (runs.DEFAULT_BUDGET); tokens PG-024
        value = fields.get(key)
        if value in (None, ''):
            continue
        try:
            number = int(value)
        except (TypeError, ValueError):
            raise ValueError(f'Agent {name}: {key} is a whole number.') from None
        if not low <= number <= high:
            raise ValueError(f'Agent {name}: {key} is {low} to {high}.')
        out[key] = number
    return out


def _short_tool(name: str) -> str:
    """A bare tool name such as measure is read as draft.measure when a route offers that tool; otherwise it is kept as written (and refused)."""
    if '.' in name or not _re.fullmatch(r'[a-z][a-z0-9_]*', name):
        return name
    try:
        known = route_tools()
    except Exception:   # noqa: BLE001  the routes cannot be read: keep the name, it is refused as not a tool id
        return name
    return f'draft.{name}' if f'draft.{name}' in known else name


def parse_agent(name: str, text: str) -> dict:
    head, body = {}, text
    found = _re.match(r'\s*---\s*\n(.*?)\n---\s*\n?(.*)\Z', text, _re.S)
    if found:
        for line in found.group(1).splitlines():
            key, sep, value = line.partition(':')
            if sep and key.strip() in FIELDS:
                head[key.strip()] = value.strip()
        body = found.group(2)
    return clean_agent(name, {**head, 'instructions': body})


def render_agent(agent: dict) -> str:
    lines = ['---', f'label: {agent["label"]}']
    if agent.get('model'):
        lines.append(f'model: {agent["model"]}')
    if agent.get('skills'):
        lines.append(f'skills: {", ".join(agent["skills"])}')
    for key in ('steps', 'seconds', 'tokens'):
        if agent.get(key):
            lines.append(f'{key}: {agent[key]}')
    if agent.get('safe'):
        lines.append('safe: true')
    if agent.get('tools'):
        lines.append(f'tools: {", ".join(agent["tools"])}')
    if agent.get('not_tools'):
        lines.append(f'not_tools: {", ".join(agent["not_tools"])}')
    return '\n'.join(lines + ['---', agent.get('instructions') or '']) + '\n'


def plugin_agents(root) -> dict:
    """The agents of the enabled plugins, named <plugin>:<name> and labelled with the plugin's name; read only."""
    from mtstudio.studio import studio_plugins
    rows, problems = [], []
    try:
        folders = studio_plugins.agent_folders(root)
    except Exception as error:   # noqa: BLE001  a plugin problem must not hide the project's own agents
        return {'agents': [], 'problems': [f'Plugin agents could not be read: {error}']}
    for plugin, folder in folders:
        prefix = plugin['name'].lower()
        for path in sorted(folder.glob('*.md')) if folder.is_dir() else []:
            try:
                agent = parse_agent(path.stem, path.read_text(encoding='utf-8'))
            except (OSError, ValueError) as error:
                problems.append(f'{plugin["name"]}/{path.name}: {error}')
                continue
            rows.append({**agent, 'name': f'{prefix}:{agent["name"]}', 'label': f'{agent["label"]} (plugin {plugin["name"]})', 'plugin': plugin['id'], 'plugin_name': plugin['name']})
    return {'agents': rows, 'problems': problems}


def project_agents(root, project: str) -> dict:
    """The agents written for the project, then the enabled plugins' agents, and the files that could not be read (named, never skipped silently)."""
    rows, problems = [], []
    try:
        folder = _agents_folder(root, project)
    except ValueError:
        return {'agents': [], 'problems': []}
    for path in sorted(folder.glob('*.md')) if folder.is_dir() else []:
        try:
            rows.append(parse_agent(path.stem, path.read_text(encoding='utf-8')))
        except (OSError, ValueError) as error:
            problems.append(f'{path.name}: {error}')
    mine = my_agents(root)   # after the project's own, before the plugins' (PG-029)
    found = plugin_agents(root)
    rows = rows + mine['agents'] + found['agents']
    return {'agents': rows, 'problems': problems + mine['problems'] + found['problems'] + unknown_tools(rows) + unknown_skills(root, project, rows),
            'tool_choices': tool_choices()}


def tool_choices() -> list[dict]:
    """The tools an agent form can tick (PG-028), grouped as a person reads them: Look, Change, Helper, Web. [{id, group, about}]"""
    from mtstudio.harness import tools
    out = []
    for name in sorted(route_tools()):
        spec = tools.REGISTRY.get(name)
        group = 'Helper' if name == 'agent.delegate' else 'Web' if name.startswith('web.') else 'Change' if getattr(spec, 'access', '') == 'propose' else 'Look'
        about = str(getattr(spec, 'description', '') or '').split('. ')[0][:140]
        out.append({'id': name, 'group': group, 'about': about})
    return out


def unknown_skills(root, project: str, rows: list[dict]) -> list[str]:
    """A `skills:` name the project cannot find: the run would be told to use a skill that is not there (audit AW-027)."""
    if not any(row.get('skills') for row in rows):
        return []
    from mtstudio.harness import skills
    try:
        known = set(skills.discover(root, project or None)[0])
    except (OSError, ValueError):
        return []
    out = []
    for row in rows:
        missing = [name for name in row.get('skills') or [] if name not in known]
        if missing:
            out.append(f'{row["name"]}: there is no skill {", ".join(missing)} (Agents > Skills lists them).')
    return out


def route_tools() -> set[str]:
    """Every tool a design-agent run can be offered on any route (default, safe, create, drawing), and the helper (agent.delegate)."""
    from mtstudio.harness import design_agent
    return set(design_agent.TOOLS) | set(design_agent.SAFE_TOOLS) | set(design_agent.CREATE_TOOLS) | set(design_agent.DRAWING_TOOLS) | set(design_agent.web_tools.IDS) | {'agent.delegate'}


def unknown_tools(rows: list[dict]) -> list[str]:
    """A `tools:` name no route offers is ignored when the agent runs (narrow_tools never adds one); a misspelt name would otherwise leave
    the agent with fewer tools and no word why, so it is named next to the agents (review 2026-12-09)."""
    if not any(row.get('tools') for row in rows):
        return []
    known = route_tools()
    out = []
    for row in rows:
        missing = [name for name in row.get('tools') or [] if name not in known and not name.startswith('mcp.')]   # a project MCP server's tool is offered when it is connected (PG-007)
        if missing:
            out.append(f'{row["name"]}: no design-agent route offers {", ".join(missing)}, so a run leaves them out.')
    return out


def _mine(name) -> str:
    """The file name of a person's own agent (my:<name>), or ''."""
    head, _, tail = str(name or '').partition(':')
    return tail if head == MINE and AGENT_NAME.fullmatch(tail) else ''


def read_agent(root, project: str, name: str) -> dict:
    if _mine(name):   # one of the person's own agents, in every project
        for row in my_agents(root)['agents']:
            if row['name'] == name:
                return row
        raise ValueError(f'There is no agent {name!r} in {MY_FOLDER}.')
    plugin = PLUGIN_AGENT.fullmatch(str(name or ''))
    if plugin:   # an enabled plugin's agent
        for row in plugin_agents(root)['agents']:
            if row['name'] == name:
                return row
        raise ValueError(f'There is no agent {name!r}: its plugin is off, or has no such agent.')
    path = _agents_folder(root, project) / f'{name}.md'
    if not AGENT_NAME.fullmatch(str(name or '')) or not path.is_file():
        raise ValueError(f'There is no agent {name!r} in {project}.')
    return parse_agent(name, path.read_text(encoding='utf-8'))


def narrow_tools(offered: list[str], agent: dict | None) -> list[str]:
    """The tools a run with this agent may use: those the route offers that the agent lists, in the route's order. Never adds one."""
    if agent and agent.get('not_tools'):   # every tool of the route but these (PG-028)
        dropped = set(agent['not_tools'])
        return [name for name in offered if name not in dropped]
    if not agent or 'tools' not in agent:   # no tools: line, so the route's tools
        return list(offered)
    wanted = set(agent.get('tools') or [])   # a tools: line never widens to every tool, even if nothing in it is offered (PG-003)
    return [name for name in offered if name in wanted]


def save_agent(root, project: str, name: str, fields: dict, replace: bool = False, mine: bool = False) -> dict:
    """Write a project agent, or with `mine` one of the person's own for every project (PG-029). A new one never overwrites an agent of the
    same name; Edit sends replace (PG-012)."""
    name = _mine(name) or name
    agent = clean_agent(name, fields)
    folder = _my_folder(root) if mine else _agents_folder(root, project)
    if not replace and (folder / f'{name}.md').is_file():
        raise ValueError(f'{"You have" if mine else "The project has"} an agent named {name} already: choose another name, or press Edit on that agent.')
    missing = unknown_skills(root, project, [agent])
    if missing:   # a misspelt skill is refused when saved, not silently passed to every run
        raise ValueError(missing[0])
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f'{name}.md').write_text(render_agent(agent), encoding='utf-8', newline='\n')
    return project_agents(root, project)


def remove_agent(root, project: str, name: str) -> dict:
    if _mine(name):
        read_agent(root, project, name)
        (_my_folder(root) / f'{_mine(name)}.md').unlink()
        return project_agents(root, project)
    if PLUGIN_AGENT.fullmatch(str(name or '')):
        raise ValueError('An agent of a plugin is part of the plugin: turn the plugin off instead.')
    read_agent(root, project, name)
    (_agents_folder(root, project) / f'{name}.md').unlink()
    return project_agents(root, project)


def run_settings(agent: dict, task: str, budget: dict | None, model: str, safe: bool) -> dict:
    """What a run started with this agent gets: its model, its limits and its instructions after the task (the person's own choices in the
    form win for model and limits only when the agent sets none)."""
    limits = dict(budget or {})
    for key in ('steps', 'seconds', 'tokens'):
        if agent.get(key):
            limits[key] = agent[key]
    extra = ''
    if agent.get('instructions'):
        extra += f'\n\nWork as the agent "{agent["label"]}": {agent["instructions"]}'
    if agent.get('skills'):
        extra += f'\nUse these skills first: {", ".join(agent["skills"])}.'
    from mtstudio.harness import runs
    return {'task': (task + extra)[:runs.MAX_TASK], 'budget': limits, 'model': agent.get('model') or model, 'safe': bool(safe or agent.get('safe'))}


def usage(root, project: str) -> dict:
    """What the project's runs cost so far: counts by outcome, edit steps, tool calls and minutes, by kind of run and by model."""
    from mtstudio.harness import runs
    rows = runs.listing(root, project)
    def total(group):
        return {'runs': len(group), 'proposed': sum(row['status'] == 'proposed' for row in group), 'merged': sum(row['status'] == 'merged' for row in group),
                'rejected': sum(row['status'] == 'rejected' for row in group), 'failed': sum(row['status'] in ('failed', 'cancelled') for row in group),
                'edit_steps': sum((row.get('usage') or {}).get('edit_steps') or 0 for row in group),
                'tool_calls': sum((row.get('usage') or {}).get('tool_calls') or 0 for row in group),
                'minutes': round(sum((row.get('usage') or {}).get('seconds') or 0 for row in group) / 60, 1),
                'tokens': sum(((row.get('usage') or {}).get('tokens_in') or 0) + ((row.get('usage') or {}).get('tokens_out') or 0) for row in group),   # PG-024
                'model_minutes': round(sum((row.get('usage') or {}).get('model_seconds') or 0 for row in group) / 60, 1),
                'cost': round(sum((row.get('usage') or {}).get('cost') or 0 for row in group), 4)}
    by = lambda key: {name: total([row for row in rows if (row.get(key) or 'agent') == name]) for name in sorted({row.get(key) or 'agent' for row in rows})}
    month = time.strftime('%Y-%m')   # this calendar month's runs, for the spend line above the table (PG-025)
    return {'project': project, 'all': total(rows), 'month': {**total([row for row in rows if str(row.get('created') or '').startswith(month)]), 'name': month}, 'by_kind': by('kind'), 'by_model': {name: total([row for row in rows if row.get('model') == name]) for name in sorted({row.get('model') or '' for row in rows}) if name}}
