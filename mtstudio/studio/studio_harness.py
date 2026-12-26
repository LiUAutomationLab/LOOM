"""The Studio's side of the design harness: the brief of a project, the evaluators, and verifying a model against its brief.

Everything here is called by a person from the Studio window, so requirement decisions (agree, waive, remove) are made `by_person`.
An agent will reach the same functions through its own tools, with `by_person=False`, and can then only propose.
"""
from __future__ import annotations

from pathlib import Path

from mtstudio.harness import brief as briefs
from mtstudio.harness import builtin, evaluators, units, verification  # noqa: F401  (builtin registers the first evaluators)


def overview(root: Path, project: str) -> dict:
    """The saved brief with what is needed to edit it: operators, units, priorities and the evaluators a check can name."""
    state = briefs.read(root, project)
    return {**state, 'project': project, 'operators': briefs.OPERATORS, 'priorities': list(briefs.PRIORITIES), 'statuses': list(briefs.STATUSES),
            'source_kinds': list(briefs.SOURCE_KINDS), 'units': sorted({units.label(unit) for family in units.FAMILIES.values() for unit in family if unit}),
            'evaluators': evaluators.catalog()}


def catalog() -> dict:
    return {'evaluators': evaluators.catalog(), 'fidelity': evaluators.FIDELITY}


def save(root: Path, project: str, brief: dict) -> dict:
    return briefs.write(root, project, brief)


def upsert(root: Path, project: str, row: dict) -> dict:
    return briefs.upsert(root, project, row, by_person=True)


def decide(root: Path, project: str, rid: str, status: str, by: str, reason: str) -> dict:
    return briefs.decide(root, project, rid, status, by=(by or 'A person').strip()[:80] or 'A person', reason=(reason or '').strip())


def remove(root: Path, project: str, rid: str) -> dict:
    return briefs.remove(root, project, rid, by_person=True)


def verify(root: Path, project: str, source_path: str) -> dict:
    """Verify one model of the project against its brief. The model must be a .mt file inside the project's own folder."""
    folder = briefs.project_folder(root, project)
    if not isinstance(source_path, str) or not source_path.endswith('.mt'):
        raise ValueError('Choose a .mt model of this project to verify.')
    target = (Path(root).resolve() / source_path).resolve()
    if folder not in target.parents or not target.is_file():
        raise ValueError('Choose a .mt model of this project to verify.')
    report = verification.verify(root, project, source_path, record=True)
    from mtstudio.harness import baselines
    report['baseline'] = baselines.compare(baselines.latest(root, project), report['verdicts'])   # how this measurement moved from what a person last signed
    return report


def baselines_read(root: Path, project: str) -> dict:
    from mtstudio.harness import baselines
    return {'baselines': baselines.list_all(root, project)}


def baseline_sign(root: Path, project: str, source_path: str, by: str, note: str) -> dict:
    from mtstudio.harness import baselines
    baselines.sign(root, project, source_path, by, note)
    return baselines_read(root, project)


def condition_answer(root: Path, project: str, requirement: str, number, said: str, by: str) -> dict:
    """A person says yes or no to a sentence condition of a requirement."""
    verification.answer(root, project, requirement, int(number), said, (by or 'A person').strip()[:80] or 'A person')
    return {'requirement': requirement, 'number': int(number), 'answer': said}


# ---- agent runs ------------------------------------------------------------------------------------------------------------------

def agents_warning(model: str) -> str:
    from mtstudio.harness import agents
    return agents._warning(agents.AGENTS[1], model, agents.scores())


def agent_status(root: Path, preferred: str = '') -> dict:
    """Can an agent run here, and with which model? Preferences > Assistant > Agent model, else the Chat model, else the largest installed Ollama model that can use tools."""
    from mtstudio.studio import studio_helper_model as roles
    chosen = roles.resolve_agent(root, preferred)
    helper = roles.resolve(root, '')
    return {'ready': chosen is not None, 'model': chosen['model'] if chosen else '', 'endpoint': chosen['base_url'] if chosen else roles.DEFAULT_URL, 'source': chosen['source'] if chosen else '',
            'helper_model': helper['model'] if helper else '',
            'warning': agents_warning(chosen['model']) if chosen else '',   # a model nobody measured on the agent benchmarks: said beside Start
            'note': '' if chosen else 'No model is available for an agent. Install a large Ollama model that can use tools, or choose one under Preferences, Assistant, Agent model.'}


def run_start(root: Path, project: str, source_path: str, task: str, budget: dict | None = None, objective: dict | None = None, model: str = '', escalate: bool = False, variants: int = 1, safe: bool = False,
              attachments: list | None = None, spec: bool = False, agent: str = '', plan_first: bool = False, variant_models: list | None = None, goal: str = '', show_thinking: bool = False) -> dict:
    """Start an agent run, or 2-3 variants of one. `variant_models` (the Arena) names a model per variant, in order; '' keeps the agent model.
    `goal` (/goal in the Chat) is a requirement id of the Brief: the run stops when it passes."""
    from mtstudio.harness import design_agent, model_answerer
    if goal and int(variants or 1) > 1:
        raise ValueError('A goal run is one run: start variants with /variant instead.')
    if plan_first and int(variants or 1) > 1:
        raise ValueError('Plan first works with one variant: a plan is read and approved for one run.')
    if agent:   # an agent written for the project (harness/agents/<name>.md): its model, limits and instructions
        from mtstudio.harness import agents
        settings = agents.run_settings(agents.read_agent(root, project, agent), task, budget, model, safe)
        task, budget, model, safe = settings['task'], settings['budget'], settings['model'], settings['safe']
    status = agent_status(root, model)
    if not status['ready']:
        raise ValueError(status['note'])
    client = model_answerer.OllamaClient(status['endpoint'], status['model'])
    if int(variants or 1) > 1:   # the same task from up to three angles, one after the other; each is its own proposal
        choices = _variant_choices(root, variant_models, status['model'])
        members = design_agent.start_variants(root, project, source_path=source_path, task=task, client=client, model=status['model'], count=int(variants), budget=budget, objective=objective, mode='safe' if safe else '',
                                              choices=choices)
        return {'id': members[0]['id'], 'status': members[0]['status'], 'job': members[0].get('job'), 'group': members[0]['group'], 'ids': [member['id'] for member in members], 'models': [member['model'] for member in members]}
    ladder = []
    if escalate:   # a stuck run goes to a bigger installed model on its own, up to two steps up
        from mtstudio.studio import studio_helper_model as roles
        ladder = [(model_answerer.OllamaClient(row['base_url'], row['model']), row['model']) for row in roles.escalation_ladder(root, {'base_url': status['endpoint'], 'model': status['model']})]
    run = design_agent.start(root, project, source_path=source_path, task=task, client=client, model=status['model'], budget=budget, objective=objective, ladder=ladder, mode='safe' if safe else '',
                             attachments=attachments, spec=spec, agent=agent, plan_first=plan_first, goal=goal, show_thinking=show_thinking, report={})   # a fault of Studio it meets: drafted on its card
    return {key: run.get(key) for key in ('id', 'status', 'job')}


def _variant_choices(root: Path, names, default: str) -> list | None:
    """The Arena: a (client, model) pair per variant that names a model other than the agent's, None for the others. None when no variant does."""
    from mtstudio.harness import model_answerer
    if not names:
        return None
    if not isinstance(names, list) or len(names) > 3:
        raise ValueError('Name at most one model per variant.')
    choices = []
    for name in names:
        name = str(name or '').strip()
        if len(name) > 80:
            raise ValueError('That is not a model name.')
        if not name or name == default:
            choices.append(None)
            continue
        status = agent_status(root, name)
        if not status['ready']:
            raise ValueError(status['note'])
        choices.append((model_answerer.OllamaClient(status['endpoint'], status['model']), status['model']))
    return choices if any(choices) else None


def run_build_plan(root: Path, project: str, run_id: str, plan: str, model: str = '', by: str = '') -> dict:
    """A person builds a plan-first run's plan, as written or edited: the same run continues with it as its guide, on the agent model from Preferences."""
    from mtstudio.harness import design_agent, model_answerer
    status = agent_status(root, model)
    if not status['ready']:
        raise ValueError(status['note'])
    client = model_answerer.OllamaClient(status['endpoint'], status['model'])
    run = design_agent.build_plan(root, project, run_id, plan=str(plan or ''), client=client, model=status['model'], by=(by or 'A person').strip()[:80] or 'A person')
    return {key: run.get(key) for key in ('id', 'status', 'job', 'plan')}


def run_discard_plan(root: Path, project: str, run_id: str, by: str = '') -> dict:
    from mtstudio.harness import runs
    return runs.discard_plan(root, project, run_id, (by or 'A person').strip()[:80] or 'A person')


def run_resume(root: Path, project: str, run_id: str, model: str = '', carry: bool = True, upto: int | None = None) -> dict:
    """Continue a run that stopped without a proposal, from its steps (or fresh, with carry off), on this model: a bigger one if the first gave up.
    `upto` keeps only its first N steps: a person goes back to step N and lets the agent try again from there (HB-030)."""
    from mtstudio.harness import design_agent, model_answerer, runs
    status = agent_status(root, model)
    if not status['ready']:
        raise ValueError(status['note'])
    earlier = runs.resume_plan(root, project, run_id)
    script = earlier.get('script') or []
    if upto is not None:
        if isinstance(upto, bool) or not isinstance(upto, int) or not 0 <= upto <= len(script):
            raise ValueError(f'Pick a step from 0 to {len(script)}.')
        script = script[:upto]
    client = model_answerer.OllamaClient(status['endpoint'], status['model'])
    run = design_agent.start(root, project, source_path=earlier['source_path'], task=earlier['task'], client=client, model=status['model'], budget=earlier.get('budget'),
                             objective=earlier.get('objective'), parent=run_id, seed=(script or None) if carry and design_agent.carryable(earlier) else None, mode=earlier.get('mode') or '',
                             goal=earlier.get('goal') or '')
    return {key: run.get(key) for key in ('id', 'status', 'job')} | {'model': status['model'], 'carried': len(run.get('seed') or [])}


_QUEUE_SEEN: dict = {}


def gpu_queue_state(ttl: float = 10.0) -> dict:
    """What the GPU queue (tools/gpu_queue.py) runs and holds now, read from its tickets: an agent run started here waits while a queued job
    holds the GPUs (harness/gpu_gate.py), and Proposals says so beside Start (audit AW-022). This Studio's own runs (holding the queue) are not
    listed: they share the slot. Read at most every `ttl` seconds."""
    import time
    from mtstudio.harness import run_cli
    if _QUEUE_SEEN.get('at', 0) > time.monotonic() - ttl:
        return _QUEUE_SEEN['state']
    folder = run_cli.queue_folder()
    running, waiting = [], 0
    try:
        tickets = sorted(folder.glob('*.json'), key=lambda path: path.stat().st_mtime, reverse=True)[:200]
    except OSError:
        tickets = []
    for path in tickets:
        found = run_cli.ticket(path.stem)
        if not found:
            continue
        if found['state'] == 'running':
            if str(found.get('name') or '').startswith('Studio run '):
                continue
            running.append(str(found.get('name') or found.get('id')))
        elif found['state'] == 'waiting':
            waiting += 1
    state = {'running': running, 'waiting': waiting, 'paused': (folder / 'paused.pause').is_file()}
    _QUEUE_SEEN.update(at=time.monotonic(), state=state)
    return state


def run_list(root: Path, project: str, model: str = '') -> dict:
    from mtstudio.harness import runs
    runs.recover(root, project)   # runs left working by a Studio that has since restarted are marked failed; live ones are left alone
    return {'runs': runs.listing(root, project), 'agent': agent_status(root, model), 'gpu_queue': gpu_queue_state()}


def _run_baseline(root: Path, project: str, run: dict):
    """What a proposal's result is against the newest signed baseline, requirement by requirement; None when nothing is signed or the run has no result."""
    from mtstudio.harness import baselines
    result = run.get('after') or run.get('before')
    try:
        return baselines.compare(baselines.latest(root, project), result['verdicts']) if result else None
    except ValueError:
        return None


def _variants(root: Path, project: str, run: dict):
    from mtstudio.harness import variants
    try:
        return variants.compare(root, project, run['group']) if run.get('group') else None
    except ValueError:
        return None


def run_read(root: Path, project: str, run_id: str) -> dict:
    from mtstudio.harness import runs
    run = runs.read(root, project, run_id)
    asked = runs.cancel_requested(root, run)   # Cancel was pressed: the page says it stops after the current model turn (audit AW-020)
    return {**run, **({'cancel_requested': True, 'message': CANCEL_NOTE} if asked else {}), 'freshness': runs.freshness(root, run), 'baseline': _run_baseline(root, project, run),
            'variants': _variants(root, project, run)}   # a proposal made on a model that has changed since says so


def run_recheck(root: Path, project: str, run_id: str) -> dict:
    from mtstudio.harness import runs
    run = runs.recheck(root, project, run_id)
    return {**run, 'freshness': runs.freshness(root, run), 'baseline': _run_baseline(root, project, run)}


def run_apply(root: Path, project: str, run_id: str, by: str) -> dict:
    from mtstudio.harness import runs
    return runs.apply(root, project, run_id, (by or 'A person').strip()[:80] or 'A person')


def run_reject(root: Path, project: str, run_id: str, by: str, reason: str, remember: str = '') -> dict:
    """Reject a proposal. With `remember` (a sentence), the rejection is also kept as a lesson for the next one."""
    from mtstudio.harness import lessons, runs
    name = (by or 'A person').strip()[:80] or 'A person'
    if remember and remember.strip():
        lessons.read(root, project)   # a damaged lessons file refuses before the run is changed
    run = runs.reject(root, project, run_id, name, reason or '')
    if remember and remember.strip():
        lessons.add(root, project, remember, reason or '', name, run)
    return run


def lesson_remove(root: Path, project: str, lesson_id: str) -> dict:
    from mtstudio.harness import lessons
    lessons.remove(root, project, str(lesson_id or ''))
    return rules_read(root, project)


def run_scratch(root: Path, project: str, run_id: str) -> dict:
    from mtstudio.harness import runs
    run = runs.scratch(root, project, run_id)
    return {'id': run['id'], 'scratch': run['scratch']}


CANCEL_NOTE = 'Cancel requested: it stops after the model turn it is in (a large model can take a minute or two)'


def run_cancel(root: Path, project: str, run_id: str, every: bool = False) -> dict:
    """Stop a working run. A variant stops alone (its marker); `every` cancels the whole ask (every variant, and a ladder's later rungs).
    A run that another Studio on this library or a command-line run works on gets the marker, which that process reads between model turns."""
    from mtstudio.harness import jobs, runs
    run = runs.read(root, project, run_id)
    if run['status'] not in {'queued', 'running', 'checking'}:
        raise ValueError(f'This run is {run["status"]}; there is nothing to cancel.')
    marker = runs.cancel_marker(root, project, run_id)
    if run.get('kind') == 'helper':   # a building helper stops alone at its marker; the agent that asked it carries on (design_agent._build_piece)
        marker.write_text('cancel\n', encoding='utf-8')
        return {**run, 'message': 'The helper stops before its next model turn; the agent that asked carries on.', 'cancel_requested': True}
    if run.get('kind') == 'step-build':   # the Chat's step agent: its thread stops at its stop event (HB-007)
        marker.write_text('cancel\n', encoding='utf-8')
        if runs.stop_held(run_id):
            return {**run, 'message': 'The build stops after the step it is on.', 'cancel_requested': True}
        if runs.foreign_owner(run):
            return {**run, 'message': CANCEL_NOTE, 'cancel_requested': True}
        runs.recover(root, project)   # nothing here builds it: a restart left it, so it is marked failed
        return runs.read(root, project, run_id)
    if runs.headless_alive(run) or runs.foreign_owner(run):   # a command-line run (harness/run_cli.py) or another Studio stops at the marker before its next model turn
        marker.write_text('cancel\n', encoding='utf-8')
        return {**run, 'message': CANCEL_NOTE, 'cancel_requested': True}
    try:
        job = jobs.MANAGER.get(run.get('job') or '')
    except ValueError:   # the Studio restarted and the job is gone: the run can only be marked failed
        runs.recover(root, project)
        return runs.read(root, project, run_id)
    if run.get('group') and job.kind == 'agent-variants' and not every:   # this variant only: the others of the ask carry on (audit AW-002)
        marker.write_text('cancel\n', encoding='utf-8')
        if run['status'] == 'queued':
            return runs.cancel_queued(root, project, run_id)
        return {**run, 'message': CANCEL_NOTE, 'cancel_requested': True}
    jobs.MANAGER.cancel(job.id)
    done = runs.cancel_queued(root, project, run_id)   # a queued run never reaches the agent, so it is cancelled here
    return {**done, **({'message': CANCEL_NOTE, 'cancel_requested': True} if done['status'] in runs.WORKING else {})}


# ---- evidence --------------------------------------------------------------------------------------------------------------------

def evidence(root: Path, project: str, source_path: str | None = None, requirement: str | None = None, limit: int = 60) -> dict:
    """The ledger as the workspace shows it: recent records, what is currently known per quantity (with stale ones marked) and whether the chain is intact."""
    from mtstudio.harness import ledger
    from mtstudio.language.mt_source_document import content_hash, read_source
    revision = None
    if source_path:
        file = (Path(root).resolve() / source_path).resolve()
        if Path(root).resolve() not in file.parents or file.suffix != '.mt':
            raise ValueError('The model must be a .mt file inside the library.')
        if file.is_file():
            from mtstudio.harness.draft import fingerprint
            revision = fingerprint(read_source(file))
    known = ledger.latest(root, project, source_path)
    rows = ledger.history(root, project, requirement, limit) if requirement else ledger.read(root, project, source_path=source_path, limit=max(1, min(int(limit or 60), 300)))
    return {'records': rows, 'known': [{**row, 'stale': ledger.stale(row, revision)} for row in known.values()], 'chain': ledger.verify_chain(root, project), 'revision': revision}


def assert_value(root: Path, project: str, quantity: str, value, unit: str, by: str, reason: str, source_path: str | None = None) -> dict:
    """A person states a value that nothing measured: recorded as asserted, with their name, so it is never mistaken for a measurement."""
    from mtstudio.harness import ledger
    if not (value is None or isinstance(value, (bool, str, int, float))):
        raise ValueError('A value is a number, a true or false, or a short text.')
    number = value if isinstance(value, (bool, str)) or value is None else float(value)
    return ledger.append(root, project, {'kind': 'asserted', 'quantity': quantity, 'value': number, 'unit': unit or '', 'subject': {'source_path': source_path or '', 'revision': ''},
                                         'provenance': {'by': (by or '').strip()[:80] or 'A person', 'reason': reason or ''}})


# ---- load cases ------------------------------------------------------------------------------------------------------------------

def rules_read(root: Path, project: str) -> dict:
    """What a person has fenced off for agents: protected values and allowed engagements."""
    from mtstudio.harness import allowances, lessons, protected
    return {'protected': protected.read(root, project), 'allow': allowances.read(root, project), 'lessons': lessons.read(root, project)}


def clash_accept(root: Path, payload: dict) -> dict:
    """Analysis > Check > Interference: a person accepts overlaps or gaps, or takes one back ({'forget': true}, named by the rule's own patterns)."""
    from mtstudio.harness import allowances, guards
    project = guards.project_of(str(payload.get('path') or ''))
    if not project:
        raise ValueError('Accepted pairs are kept with a User Library project: save this model in one first.')
    if payload.get('forget'):
        return {'allow': allowances.forget(root, project, str(payload.get('a') or ''), str(payload.get('b') or ''))}
    pairs = payload.get('pairs')
    if not isinstance(pairs, list) or not pairs or not all(isinstance(pair, dict) for pair in pairs):
        raise ValueError('Send the pairs to accept.')
    allow = allowances.accept(root, project, pairs, reason=str(payload.get('reason') or ''))
    return {'allow': allow, 'rules': [[allowances._exactly(pair['a']), allowances._exactly(pair['b'])] for pair in pairs], 'on': allow[-1].get('on', '')}


def stack_keep(root: Path, payload: dict) -> dict:
    """Analysis > Check > Tolerance stack-up: a person saves a stack with the project, or removes one ({'forget': true, 'name'})."""
    from mtstudio.harness import guards, tolerance_stack
    project = guards.project_of(str(payload.get('path') or ''))
    if not project:
        raise ValueError('Tolerance stacks are kept with a User Library project: save this model in one first.')
    if payload.get('forget'):
        return {'stacks': tolerance_stack.remove(root, project, str(payload.get('name') or ''))}
    return {'stacks': tolerance_stack.save(root, project, payload.get('stack'))}


def watch_keep(root: Path, payload: dict) -> dict:
    """Review > Model check > Watched values: a person adds or changes a watched value of a model, or drops one ({'forget': true, 'name'})."""
    from mtstudio.harness import guards, watches
    path = str(payload.get('path') or '')
    project = guards.project_of(path)
    if not project:
        raise ValueError('Watched values are kept with a User Library project: save this model in one first.')
    if payload.get('forget'):
        return {'rows': watches.remove(root, project, path, str(payload.get('name') or ''))}
    row = payload.get('row')
    if not isinstance(row, dict):
        raise ValueError('Send the value to watch.')
    return {'rows': watches.save(root, project, {**row, 'file': path})}


def rules_save(root: Path, project: str, rules, allow) -> dict:
    from mtstudio.harness import allowances, protected
    if not isinstance(rules, list) or not isinstance(allow, list):   # a missing list is not an empty one: saving would wipe a file the page never sent
        raise ValueError('Send both lists, protected and allow (an empty list clears one on purpose).')
    protected.clean(rules)
    allowances.clean(allow)   # both are checked before either is written, so a bad second list does not leave the first changed
    protected.write(root, project, rules)
    allowances.write(root, project, allow)
    return rules_read(root, project)


def loadcases_read(root: Path, project: str) -> dict:
    from mtstudio.harness import loadcases
    return {**loadcases.read(root, project), 'fixity': sorted(loadcases.FIXITY)}


def loadcases_save(root: Path, project: str, name: str, case: dict) -> dict:
    from mtstudio.harness import loadcases
    return loadcases.save(root, project, name, case)


def loadcases_remove(root: Path, project: str, name: str) -> dict:
    from mtstudio.harness import loadcases
    return loadcases.remove(root, project, name)


# ---- web data sources ------------------------------------------------------------------------------------------------------------

def sources_read(root: Path, project: str) -> dict:
    from mtstudio.harness import webdata
    return {**webdata.read(root, project), 'trust': list(webdata.TRUST)}


def sources_declare(root: Path, project: str, row: dict) -> dict:
    """A person declares a web data source for the project. Agents cannot: there is no tool that does this."""
    from mtstudio.harness import webdata
    return webdata.declare(root, project, row)


def sources_forget(root: Path, project: str, identifier: str) -> dict:
    from mtstudio.harness import webdata
    return webdata.forget(root, project, identifier)


# ---- from a drawing: attachments and the part spec -------------------------------------------------------------------------------

def attachment_save(root: Path, project: str, name: str, data: str) -> dict:
    """Keep an image a person dropped in (a drawing, a hand sketch, a photo) in the project, under harness/attachments, for a spec or a run."""
    import base64, re
    from mtstudio.harness import brief as briefs, runs
    folder = briefs.project_folder(Path(root), project) / 'harness' / 'attachments'
    stem, dot, suffix = str(name or 'drawing.png').rpartition('.')
    suffix = '.' + suffix.lower() if dot else ''
    if suffix not in runs.IMAGE_TYPES:
        raise ValueError('Attach an image: png, jpg or webp.')
    stem = re.sub(r'[^A-Za-z0-9_-]+', '_', stem or 'drawing').strip('_')[:60] or 'drawing'
    text = str(data or '')
    raw = base64.b64decode(text.split(',', 1)[1] if text.startswith('data:') else text, validate=True)
    if not raw or len(raw) > runs.MAX_ATTACHMENT_BYTES:
        raise ValueError(f'The image is empty or larger than {runs.MAX_ATTACHMENT_BYTES // 1_000_000} MB.')
    folder.mkdir(parents=True, exist_ok=True)
    target, number = folder / f'{stem}{suffix}', 1
    while target.exists():
        number += 1
        target = folder / f'{stem}-{number}{suffix}'
    target.write_bytes(raw)
    return {'path': target.relative_to(folder.parent.parent).as_posix(), 'bytes': len(raw)}


def spec_get(root: Path, project: str, model: str = '', agent_model: str = '') -> dict:
    from mtstudio.harness import part_spec, spec_reader
    spec = part_spec.read(root, project)
    described = {}
    for feature in (spec or {}).get('features') or []:   # each feature in words, for the panel's table
        try:
            described[feature['id']] = part_spec.describe(feature)
        except (KeyError, TypeError):
            described[feature.get('id', '?')] = feature.get('kind', '')
    from mtstudio.harness import build_instructions
    return {'spec': spec, 'status': spec_reader.status(root, project), 'reader': reader_status(root, model, agent_model), 'described': described,
            'instructions': build_instructions.find(root, project)}


def reader_status(root: Path, preferred: str = '', agent_preferred: str = '') -> dict:
    """Which model reads drawings: Preferences > Assistant > Drawing reader model, else the agent model if it can see images, else the largest
    installed model that can. A cloud model runs on ollama.com through this computer's Ollama, which must be signed in."""
    from mtstudio.studio import studio_helper_model as roles
    chosen = roles.resolve_reader(root, preferred, agent_preferred)
    return {'ready': chosen is not None, 'model': chosen['model'] if chosen else '', 'endpoint': chosen['base_url'] if chosen else roles.DEFAULT_URL,
            'source': chosen['source'] if chosen else '', 'cloud': bool(chosen and chosen.get('cloud')),
            'note': '' if chosen else 'No model that can read a drawing. Choose one under Preferences, Assistant, Drawing reader model (a vision model, or an Ollama cloud model).'}


def spec_read_start(root: Path, project: str, attachments: list | None, note: str = '', model: str = '', agent_model: str = '', attempts: int = 1) -> dict:
    """Have the drawing reader model read the drawing into a part spec, in the background."""
    from mtstudio.harness import model_answerer, spec_reader
    status = reader_status(root, model, agent_model)
    if not status['ready']:
        raise ValueError(status['note'])
    client = model_answerer.OllamaClient(status['endpoint'], status['model'], timeout=900, context=model_answerer.reading_context(status['endpoint'], status['model']))   # images and three rounds of feedback overflow a 4096 default
    attempts = 3 if int(attempts or 1) >= 3 else 1   # one reading, or the best of three by the check
    return {**spec_reader.start(root, project, attachments=attachments or [], note=note or '', client=client, attempts=attempts), 'model': status['model'], 'cloud': status['cloud'], 'attempts': attempts}


def instructions_draft_start(root: Path, project: str, attachments: list | None, note: str = '', model: str = '', agent_model: str = '') -> dict:
    """Have the drawing reader write build instructions from the drawing, as a draft document in the project, in the background."""
    from mtstudio.harness import build_instructions, model_answerer
    status = reader_status(root, model, agent_model)
    if not status['ready']:
        raise ValueError(status['note'])
    client = model_answerer.OllamaClient(status['endpoint'], status['model'], timeout=1200, context=model_answerer.reading_context(status['endpoint'], status['model']))
    return {**build_instructions.start_draft(root, project, attachments=attachments or [], note=note or '', client=client), 'model': status['model']}


def spec_build_start(root: Path, project: str, document: str, model: str = '') -> dict:
    """Have the agent model write the spec from a build-instructions document, one step at a time, in the background. No drawing is
    read, so the agent model (a local one) is enough."""
    from mtstudio.harness import build_instructions, model_answerer
    status = agent_status(root, model)
    if not status['ready']:
        raise ValueError(status['note'])
    client = model_answerer.OllamaClient(status['endpoint'], status['model'], timeout=1200, context=model_answerer.reading_context(status['endpoint'], status['model']))
    return {**build_instructions.start(root, project, str(document or ''), client=client), 'model': status['model']}


def spec_save(root: Path, project: str, spec: dict) -> dict:
    """A person's edit of the spec: checked again and saved with what the check found."""
    from mtstudio.harness import part_spec
    previous = part_spec.read(root, project) or {}
    spec = {**{key: value for key, value in spec.items() if key != 'accepted'}, 'sources': spec.get('sources') or previous.get('sources') or []}   # a changed spec is accepted again
    return {'spec': part_spec.write(root, project, spec)}


def spec_accept(root: Path, project: str, by: str = '', anyway: bool = False) -> dict:
    """A person accepts the spec: what the finished model must measure (one solid, its size, its volume) goes into the brief as agreed
    requirements, so every run and every check holds the model to the spec."""
    from mtstudio.harness import part_spec
    stored = part_spec.read(root, project)
    if not stored:
        raise ValueError('There is no part spec to accept.')
    found = stored.get('check') or {}
    if not found.get('geometry'):
        raise ValueError('The spec does not build, so there is nothing to accept: ' + '; '.join(found.get('issues') or ['it was not built']))
    if not found.get('ok') and not anyway:   # a person may accept it with its issues on record: the model is then held to the spec as it is
        raise ValueError('Fix the spec\'s issues first, or accept it with them: ' + '; '.join(found.get('issues')))
    who = (by or 'A person').strip()[:80] or 'A person'
    for row in part_spec.requirements(found['geometry']):
        briefs.upsert(root, project, {**row, 'status': 'agreed', 'source': {'kind': 'person', 'ref': '/'.join(part_spec.SPEC_PATH), 'note': f'part spec accepted by {who}'}}, by_person=True)
    stored['accepted'] = {'by': who, 'at': briefs.now(), **({'open_issues': list(found.get('issues') or [])[:20]} if not found.get('ok') else {})}
    part_spec.write(root, project, stored)
    return {'accepted': True, 'requirements': [row['id'] for row in part_spec.requirements(found['geometry'])]}


def spec_model(root: Path, project: str, name: str = '') -> dict:
    """Write the accepted spec out as an MT model in the project, mechanically (no agent): one Studio operation per feature. The file
    says which model read the drawing; an existing file is never overwritten. A name typed for it must be a valid MT name."""
    from mtstudio.harness import part_spec, spec_mt, spec_reader
    from mtstudio.language.mt_names import check_name, mt_name, name_part
    from mtstudio.language.mt_written import check_written
    if name:
        check_name(name, 'model name')
    stored = part_spec.read(root, project)
    if not stored:
        raise ValueError('There is no part spec to build.')
    if not stored.get('accepted'):
        raise ValueError('Accept the spec first: the model is built from what a person agreed.')
    reader = str(spec_reader.status(root, project).get('model') or 'a person')
    stem = mt_name(name or stored.get('title') or 'FromSpec', style='keep', prefix='Part', max_len=60)      # a title "3D bracket" is Part3D_bracket
    if not name:
        stem += '_' + name_part(reader.split(':')[0])
    folder = briefs.project_folder(Path(root), project)
    target, number = folder / f'{stem}.mt', 1
    while target.exists():
        number += 1
        target = folder / f'{stem}_{number}.mt'
    geometry = (stored.get('check') or {}).get('geometry') or {}
    stated = (stored.get('stated') or {}).get('volume_mm3')
    note = (f'Read from the drawing by {reader} and built from the accepted spec: {geometry.get("volume_mm3", 0):g} mm3'
            + (f', drawing states {stated:g} mm3' if stated else ''))
    target.write_text(spec_mt.to_mt(stored, target.stem, note), encoding='utf-8')
    try:
        check_written([target], root)
    except ValueError:
        target.unlink()      # never leave a model that does not open behind
        raise
    return {'path': target.relative_to(Path(root)).as_posix(), 'name': target.name}

