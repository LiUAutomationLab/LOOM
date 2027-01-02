"""Tools for changing a model: open a draft, apply the Studio's own commands to it, check it, and produce a proposal.

All of these are `propose` tools: they change only the run's draft in memory. A person decides what reaches a file. They call the
same commands the buttons call (`studio_commands`), so what an agent can do is exactly what the app can do, no more and no less,
and the compiler vets every step.

Also here: **the language writes the tool surface.** `class_schemas` turns library classes into typed function schemas straight
from their declarations (inputs, types, units, defaults, ranges), and `workspace_classes` lists the classes behind a workspace's
buttons. Offering a model the classes of one workspace is offering it that workspace; when a class is added to the library or to a
workspace, the schema appears with it, written by no one.
"""
from __future__ import annotations

import json
import re

from mtstudio.harness import brief as briefs
from mtstudio.harness import builtin, evaluators, mt_tools, mtlib, ribbon, verification  # noqa: F401  (mt_tools provides the library facility, builtin the evaluators a brief names)
from mtstudio.harness import units
from mtstudio.harness import change_only
from mtstudio.harness.draft import Draft, editing_commands
from mtstudio.harness.drawing_draft import open_draft
from mtstudio.harness.tools import Param, Tool, ToolContext, ToolError, register, result, source
from mtstudio.language.mt_words import input_now, inputs_now


def _draft(context: ToolContext) -> Draft:
    draft = context.state.get('draft')
    if draft is None:
        raise ToolError('No draft is open.', hint='Call draft_open with the model to change first.')
    return change_only.hold(context, draft)


def _state(draft: Draft) -> dict:
    state = {'source_path': draft.source_path, 'revision': draft.revision, 'steps': len(draft.script), 'modules': [row['name'] + ': ' + row['class'] for row in draft.modules],
             'parameters': [row['name'] for row in draft.parameters]}
    if getattr(draft, 'kind', 'model') == 'drawing':   # a drawing has a sheet and views, not modules
        state['drawing'] = draft.description()
    return state


def _open(context, source_path):
    try:
        draft = open_draft(context.root, source_path)   # a drawing gets a drawing draft, a model a model draft
    except ValueError as error:
        raise ToolError(str(error), hint='Use the path of a .mt file relative to the library, such as User Library/Project/Model.mt.') from error
    context.state['draft'] = draft
    from mtstudio.harness import file_kind
    return result({**_state(draft), **file_kind.pointer(context, file_kind.kind_of(draft))}, [source('model', source_path)])


def _apply_hint(reason: str) -> str:
    """A hint for a refused command by what went wrong, not one sentence for all of them (TL-017)."""
    low = reason.lower()
    if reason.startswith('Only ') and ' may change, and ' in reason:   # "change only this" (change_only.py)
        return change_only.HINT
    if 'sketch statement' in low:      # what is wrong is in the statement, not in a class or a module name (2027-01-02)
        if 'point o already exists' in low:
            return 'Nothing was changed. O is the sketch\'s own origin and is always there: leave that statement out and use O.'
        if 'fillet of that radius does not fit' in low:
            return 'Nothing was changed. Make the radius smaller: a rounded rectangle takes at most half its shorter side.'
        return 'Nothing was changed. Correct that statement and send the sketch again; mt_grammar gives the form of each statement.'
    if 'used by' in low or 'depends on' in low or 'still uses' in low:
        return 'Nothing was changed. Something else uses it: change or delete that first (draft_read users_of=<name> lists them), or use module.delete with bridge: true.'
    if 'library' in low and ('outside' in low or 'not in' in low or 'read-only' in low or 'standard library' in low):
        return 'Nothing was changed. That file cannot be edited here: work on a model of a User Library project (file_switch, or file_copy_design to copy it there).'
    if 'unit' in low:
        return 'Nothing was changed. Write the value with its unit, as the input\'s type wants it (40 mm, 30 deg, 2 kg).'
    if 'no module' in low or 'unknown module' in low or 'there is no' in low:
        return 'Nothing was changed. draft_state lists the modules and parameters by their exact names.'
    if 'class' in low:
        return 'Nothing was changed. mt_find_class finds the class, and mt_describe_class lists its inputs and their types.'
    return 'Nothing was changed. Check class and input names with mt_describe_class, and module names with draft_state.'


def _apply(context, command, params):
    draft = _draft(context)
    allowed = context.state.get('allowed_commands')   # a run may narrow what its agent can do; none set means every editing command
    if allowed is not None and command not in allowed:
        raise ToolError(f'{command} is not available to this run.', hint='Available: ' + ', '.join(sorted(allowed)) + '.')
    if command in ('component.move_level', 'component.new_part', 'component.from_block', 'component.pose', 'component.save_out', 'component.link', 'links.keep', 'component.reach', 'component.tab_slot'):
        raise ToolError(f'{command} also changes a file beside this one, so it cannot be a step of a draft.', hint='Tell the person to do it: right-click the part in the Browser, Sub-assembly. Or make the new file with file_new.')
    if command == 'component.make_subassembly':
        raise ToolError('component.make_subassembly makes a new file: use assembly_group.', hint='assembly_group(parts=["axle", "wheel"], name="WheelSet")')
    if command == 'module.extract':
        raise ToolError('module.extract makes a new file: use file_extract_part.', hint='file_extract_part names the modules and the new part; the rest of the model then uses one instance of it.')
    try:
        step = draft.apply(command, params or {})
    except KeyError as error:   # a missing parameter: say which and what the command takes, not just the bare key
        if not (error.args and isinstance(error.args[0], str)) or error.args[0] in (params or {}):   # raised inside the compiler, not by a parameter left out
            raise ToolError(f'{command} stopped on an internal error: {error}.', hint='Nothing was changed, and the parameters are not at fault. Try it another way, and report it with report_bug.') from error
        spec = (editing_commands().get(command) or COMMAND_HELP.get(command) or {}).get('params', '')
        raise ToolError(f'{command} is missing the parameter {error}.', hint=f'{command} takes: {spec}. Example: draft_apply command=module.edit params={{"name": "frame", "bindings": {{"size": "\\"SHS 50x50x4\\""}}}}.' if command == 'module.edit' else f'{command} takes: {spec}.') from error
    except ValueError as error:   # the compiler's or the command's own reason: exactly what a model needs to correct itself
        if command.startswith('parameter.') and 'No parameter' in str(error):   # a module's input written as if it were a model parameter: the common mistake
            names = ', '.join(row['name'] for row in draft.parameters) or 'none'
            raise ToolError(str(error), hint=f'The model has these parameters: {names}. A size or value written inside a module is an input of that module: change it with draft_set_input (module, input, value) or draft_apply command=module.edit. Modules: ' + ', '.join(row['name'] for row in draft.modules[:12]) + '.') from error
        raise ToolError(str(error), hint=_apply_hint(str(error))) from error
    from mtstudio.harness.outside_agent import rules_for
    rules, allowed_pairs = rules_for(context, draft)   # values only a person may change, of the draft's own project (HB-005): checked on the model diff, so no command or sequence gets around it
    if (rules or allowed_pairs) and not step.get('unchanged'):   # a step that changed nothing was not added, so there is nothing of it to undo (TL-021)
        from mtstudio.harness import allowances, protected
        diff = draft.diff()
        found = protected.violations(diff, rules) if rules else []
        if found:
            draft.undo()
            raise ToolError(protected.message(found), hint='That step was undone. Leave it as it is and work with the other values, or say in your answer that it needs a person.')
        named = allowances.naming_violations(diff, allowed_pairs) if allowed_pairs else []
        if named:
            draft.undo()
            raise ToolError(f'The name {named[0].rsplit(".", 1)[-1]} matches an allowed engagement a person set up, so a part cannot be given that name.', hint='That step was undone. Choose a name that is not one of the allowed pairs; an overlap becomes allowed only when a person allows it.')
    return result({**_state(draft), 'applied': step['summary'], **({'unchanged': True} if step.get('unchanged') else {})}, [source('model', draft.source_path)])


REFERENCE = re.compile(r'^[A-Za-z_]\w*(\.[A-Za-z_]\w*)+$')   # inputs.width, sketch1.profile, Origin.XZ


def _quoted(text: str) -> str:
    return '"' + str(text).replace('\\', '\\\\').replace('"', '\\"') + '"'


def mt_value(value, type_name: str = '') -> str:
    """A value a model sent (a JSON list, a bare word, a number) as MT text for an input of this type. Models send sketch entities as a
    JSON list and a plane orientation as the bare word XZ; written as they came (a Python list, an unquoted word) the compiler refused
    them ("Unsupported MT token", "Unknown MT symbol XZ") and small models retried the same call dozens of times."""
    item_type = (re.match(r'^List<(.+)>$', type_name or '') or [None, ''])[1]
    if isinstance(value, str) and item_type and value.strip().startswith('[') and "'" in value:
        import ast
        try:   # a Python-style list written as text: ['point a 0 0', 'line l1 a b']
            value = ast.literal_eval(value.strip())
        except (ValueError, SyntaxError):
            pass
    if item_type and isinstance(value, str) and re.match(r'\s*\[\s*"', value):
        try:   # a JSON list as text: the named sizes of a sketch ["width = inputs.width"], or a sketch's dimensions ["inputs.boardSize"], which
            # was written with its quotes and refused: "List<String> cannot bind to List<Length>" (tic-tac-toe test, 2026-12-22)
            value = json.loads(value)
        except ValueError:
            pass
    if isinstance(value, (list, tuple)):
        return '[' + ', '.join(mt_value(item, item_type) for item in value) + ']'
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if isinstance(value, (int, float)):
        return repr(value)
    text = str(value).strip()
    if (type_name == 'String' or type_name.endswith('Selection')) and not (text.startswith('"') and text.endswith('"') and len(text) >= 2) and not REFERENCE.match(text):
        return _quoted(text)   # a plane orientation (PlaneSelection) sent as the bare word XZ is the word "XZ"
    return text


COORDINATES = re.compile(r'^\s*[\[(]\s*-?[0-9.]+(\s*[a-z]*)?\s*(,\s*-?[0-9.]+(\s*[a-z]*)?\s*){1,2}[\])]\s*$')


def check_value(input_name: str, type_name: str, value) -> None:
    """Refuse, with what to write instead, a value that cannot be what the input takes: coordinates as a list or tuple where the input
    takes a point or a direction (the create benchmark: llama3.1:8b sent corner [0, 0, 0] and axis (0, 1, 0) and looped on the parse error)."""
    text = str(value) if not isinstance(value, (list, tuple)) else '[' + ', '.join(map(str, value)) + ']'
    if type_name.startswith('List<') or not COORDINATES.match(text):
        return
    if type_name == 'Point':
        raise ToolError(f'{input_name} takes a point, written as a module output such as origin.point, not coordinates {text}.',
                        hint='Use origin.point for the origin. For a point elsewhere, insert Geometry.Points.PointXYZ with x, y, z (for example 10 mm) and use its .point.')
    raise ToolError(f'{input_name} takes a {type_name or "value"}, not coordinates {text}.',
                    hint='Read its type with mt_describe_class. A direction or an axis is usually a module output (a line, a plane) or a named axis such as Origin.Z.')


def _input_types(item) -> dict:
    """The inputs a module of the class takes: its own, and the place bindings (placeDx ..., mt_place) when it makes a solid (AS-014)."""
    from mtstudio.language import mt_place
    own = {str(row.get('name')): str(row.get('type') or '') for row in item.inputs}
    return {**own, **{port: kind for port, kind in mt_place.PORTS.items() if port not in own}} if mt_place.placeable({'outputs': item.outputs}) else own


def _missing_module(draft: Draft, module: str) -> ToolError:
    """The draft has no module of that name: say which it has, and that a new one is made with an insert (the create benchmark:
    llama3.1:8b set inputs on modules it had never made 37 times, each time refused with a reason that did not say this)."""
    have = ', '.join(row['name'] + ' (' + row['class'].rsplit('.', 1)[-1] + ')' for row in draft.modules if row.get('class')) or 'none'
    return ToolError(f'The draft has no module called {module!r}, so it has no input to change. Modules: {have}.',
                     hint=f'Modules now: {have}. Make a new module first with draft_insert (or part_sketch, part_extrude, part_cut, part_join), then change its inputs.')


def own_file_hint(module: str, item) -> str:
    """How to change a part that is a file of its own: only its inputs are in this draft (report 20261214-e6e3b684, point 5)."""
    path = str(getattr(item, 'source_path', '') or '').replace('\\', '/')
    if not path.startswith('User Library/'):
        return ''
    return f' The rest of {module} is in its own file: file_switch(source_path="{path}") opens it as the draft, and file_switch back to this one when it is changed (a live build stays in the open file: ask the person to open the part).'


def _set_input(context, module, input, value):
    """Change one input, writing the value as MT for that input's type (a list, a quoted word), like draft.insert does."""
    draft = _draft(context)
    row = next((row for row in draft.modules if row.get('name') == module and row.get('class')), None)
    if row is None:
        raise _missing_module(draft, module)
    item = context.get('library').resolve(row['class'])[0]
    input = input_now(item.qualified_name, input) if item is not None else input
    if item is not None and input not in _input_types(item):
        raise ToolError(f'{module} ({item.name}) has no input {input!r}.', hint=f'Its inputs: {_inputs_text(item)}.{own_file_hint(module, item)}')
    check_value(input, _input_types(item).get(input, '') if item else '', value)
    if item is not None and item.name == 'Sketch' and input == 'entities':
        from mtstudio.harness.part_tools import redrawn
        both = redrawn(context, row.get('bindings') or {}, value)
        if both:
            return _apply(context, 'module.edit', {'name': module, 'bindings': {key: text if key == 'sizes' else mt_value(text, _input_types(item).get(key, '')) for key, text in both.items()}})
    return _apply(context, 'module.edit', {'name': module, 'bindings': {input: mt_value(value, _input_types(item).get(input, '') if item else '')}})


def _inputs_text(item) -> str:
    return ', '.join(row['name'] + ' (' + str(row['type']) + (', required' if row['required'] else '') + ')' for row in item.inputs)


def _origin_point(draft: Draft) -> str | None:
    """The draft's origin point as an MT reference, when it has one (every new model starts with `origin`, a PointXYZ)."""
    row = next((row for row in draft.modules if row.get('name') == 'origin' and str(row.get('class', '')).endswith('PointXYZ')), None)
    return 'origin.point' if row else None


COMMON_COMMANDS = ('module.insert', 'module.mate', 'module.edit', 'module.rename', 'module.delete', 'module.suppress', 'module.unsuppress',
                   'parameter.add', 'parameter.edit', 'parameter.set', 'parameter.delete', 'parameter.rename', 'parameter.note', 'parameter.tolerance', 'sketch.commit', 'output.remove',
                   'component.place', 'component.fix', 'component.pattern', 'component.mirror', 'component.dissolve', 'explode.auto', 'explode.save', 'explode.delete')   # = design_agent.AGENT_COMMANDS (a test holds them equal)


STEP_LIMIT = 40   # the commands one draft_apply may carry


def _command_forms() -> str:
    """Each command an agent may apply with its params, read from the commands table the buttons use (studio_commands.COMMANDS), so the
    tool says what parameter.add wants (default, not value) instead of a model finding it from an error (cloud test 3.1, 2026-12-10)."""
    from mtstudio.studio.studio_commands import COMMANDS
    return ' Params per command (? = optional): ' + '; '.join(f'{name} {{{COMMANDS[name][1]}}}' for name in COMMON_COMMANDS if name in COMMANDS) + '.'


def _apply_command(context, command, params):
    """draft_apply: the bindings of a module.edit or module.insert written as MT for each input's type, as draft_set_input and
    draft_insert write them. Sent raw, a JSON list of sketch entities or targets reached the compiler as a Python list and was refused
    as "Unsupported MT token" (practice level 3, 2026-12-10: 3.7 six times, 3.8 on a join extrude); an edit of a module the draft does
    not have now says to insert it first."""
    params = dict(params or {})
    bindings = params.get('bindings')
    if command in ('module.edit', 'module.insert') and isinstance(bindings, dict):
        draft, library = _draft(context), context.get('library')
        if command == 'module.edit':
            row = next((row for row in draft.modules if row.get('name') == params.get('name') and row.get('class')), None)
            if row is None and params.get('name'):
                raise _missing_module(draft, params['name'])
            cls = row['class'] if row else ''
        else:
            cls = params.get('class') or ''
        item = library.resolve(cls)[0] if cls else None
        types = _input_types(item) if item is not None else {}
        written = {}
        if command == 'module.edit' and item is not None and item.name == 'Sketch' and bindings.get('entities'):      # the same words draft_set_input and part_sketch take
            from mtstudio.harness.part_tools import redrawn
            written = redrawn(context, {**(row.get('bindings') or {}), **{key: mt_value(value, types.get(key, '')) for key, value in bindings.items() if key != 'entities' and value is not None}}, bindings['entities']) or {}
        params['bindings'] = {key: value if value is None else mt_value(value, types.get(key, '')) for key, value in {**bindings, 'entities': written.get('entities', bindings.get('entities'))}.items()
                              if key != 'entities' or 'entities' in bindings}
        if 'sizes' in written:
            params['bindings']['sizes'] = written['sizes']
    return _apply(context, command, params)


def _apply_any(context, command='', params=None, steps=None):
    """draft_apply: one command, or several in one call. Several are kept together or not at all: naming the sizes of a chair took
    19 calls of one change each (a report, 2026-12-14)."""
    if not steps:
        if not command:
            raise ToolError('draft_apply needs a command, or steps.', hint='Example: draft_apply command=parameter.add params={"name": "width", "default": "80 mm"}.')
        return _apply_command(context, command, params)
    if isinstance(steps, str):   # the list sent as JSON text, as small models do
        try:
            steps = json.loads(steps)
        except ValueError as error:
            raise ToolError('steps is not a list of commands.', hint='Example: steps=[{"command": "parameter.add", "params": {"name": "width", "default": "80 mm"}}].') from error
    steps = [steps] if isinstance(steps, dict) else steps
    if command or params:
        raise ToolError('Give either command and params, or steps, not both.', hint='Put the command in steps as one more {command, params}.')
    if len(steps) > STEP_LIMIT:
        raise ToolError(f'{len(steps)} steps are too many for one call: at most {STEP_LIMIT}.', hint='Send them in two calls.')
    for number, step in enumerate(steps, 1):
        if not isinstance(step, dict) or not step.get('command') or not isinstance(step.get('params') or {}, dict):
            raise ToolError(f'Step {number} is not a command.', hint='Each step is {"command": "parameter.add", "params": {"name": "width", "default": "80 mm"}}.')
    draft = _draft(context)
    before, done, there = len(draft.script), [], {row['name'] for row in draft.modules}
    for number, step in enumerate(steps, 1):
        gone = (step.get('params') or {}).get('name') if step['command'] == 'module.delete' else None
        if gone in there and gone not in {row['name'] for row in draft.modules}:      # a plane goes with the last sketch on it; eight deletes were undone for that (2026-12-17)
            done.append(f'{gone} was gone already, with what used it')
            continue
        try:
            reply = _apply_command(context, str(step['command']), step.get('params'))
        except Exception as error:
            while len(draft.script) > before:
                draft.undo()
            if not isinstance(error, ToolError):
                raise
            raise ToolError(f'Step {number} of {len(steps)} ({step["command"]}): {error}', hint=f'None of the {len(steps)} steps was kept. {error.hint or ""}'.strip()) from error
        done.append(reply['data']['applied'])
    return result({**_state(draft), 'applied': '; '.join(done)}, [source('model', draft.source_path)])


def _insert(context, cls, bindings, name, after):
    library = context.get('library')
    item, candidates = library.resolve(cls)
    if item is None:
        raise ToolError(f'There is no class {cls!r}.', hint='Use mt_find_class, then the full class name.', suggestions=[c.qualified_name for c in candidates] or library.suggest(cls))
    types = _input_types(item)
    bindings = inputs_now(item.qualified_name, bindings or {})
    unknown = sorted(set(bindings) - set(types))
    if unknown:
        raise ToolError(f'{item.name} has no input ' + ', '.join(repr(name) for name in unknown) + '.', hint=f'Its inputs: {_inputs_text(item)}.')
    bindings = dict(bindings or {})
    origin = _origin_point(_draft(context))
    for row in item.inputs:   # a required point left out is the origin: Box without its corner was refused 34 times in the create benchmark
        if row['required'] and row['name'] not in bindings and row['type'] == 'Point' and origin:
            bindings[row['name']] = origin
    missing = [row['name'] for row in item.inputs if row['required'] and row['name'] not in bindings]
    if missing:
        raise ToolError(f'{item.name} needs {", ".join(missing)}.', hint=f'Give them in bindings. Its inputs: {_inputs_text(item)}.')
    for key, value in bindings.items():
        check_value(key, types.get(key, ''), value)
    params = {'class': item.qualified_name, 'bindings': {key: mt_value(value, types.get(key, '')) for key, value in bindings.items()}}
    if name:
        params['name'] = name
    if after:
        params['after'] = after
    # Like the insert panel: a new body (a class that makes a solid from no solid, such as Box or an extrude) is shown in 3D, i.e. becomes a
    # model output, so it is built and measured. A feature on a solid (a cut, a union) takes the place of the output it works on instead.
    solid = re.compile(r'^(List<)?Solid>?$')
    if any(solid.match(str(row.get('type', ''))) for row in item.outputs) and not any(solid.match(str(row.get('type', ''))) and row.get('required') for row in item.inputs):   # a required one: Box has an optional targets list
        params['expose'] = True
    return _apply(context, 'module.insert', params)


def _undo(context):
    draft = _draft(context)
    removed = draft.undo()
    return result({**_state(draft), 'undone': removed['summary'] if removed else 'nothing to undo'}, [source('model', draft.source_path)])


def _state_tool(context):
    return result(_state(_draft(context)), [source('model', _draft(context).source_path)])


def _read_tool(context, module='', lines='', users_of='', inputs_of='', component=''):
    """Exact numbered lines of the draft (or of a component file of the assembly): the Chat's read_source, over the draft as it is now."""
    from mtstudio.studio.chat.edit import read_source
    draft = _draft(context)
    if getattr(draft, 'kind', 'model') == 'drawing':
        raise ToolError('A drawing has no MT source to read.', hint='Use draft_state for its sheet and views.')
    try:
        data = read_source(draft.source, module or '', lines or '', users_of=users_of or '', inputs_of=inputs_of or '', component=component or '',
                           root=context.root, source_path=draft.source_path)
    except ValueError as error:
        raise ToolError(str(error), hint='draft_state lists the modules and parameters; read by module, lines "40-90", users_of or inputs_of.') from error
    from mtstudio.studio.chat.edit import READ_NOTE
    if str(data.get('note') or '').startswith(READ_NOTE):   # the Chat's note asks for SEARCH text, which no agent tool takes (TL-018)
        data['note'] = 'The "N: " numbers are line numbers, not MT. Change the draft with draft_set_input, draft_set_parameter or draft_apply.' + data['note'][len(READ_NOTE):]
    return result(data, [source('model', data.get('file') or draft.source_path)])


def _verify(context):
    draft = _draft(context)
    parts = draft.source_path.split('/')
    project = parts[1] if len(parts) > 2 and parts[0] == 'User Library' else ''
    try:
        state = briefs.read(context.root, project)
    except ValueError as error:
        raise ToolError(str(error), hint='Verification needs a model inside a User Library project, with a brief.') from error
    report = verification.verify_brief(briefs.for_agent(state['brief']), draft.context())   # never the hidden requirements (an answer key)
    rows = [{key: row[key] for key in ('id', 'title', 'verdict', 'value', 'unit', 'margin', 'note')} for row in report['verdicts']]
    return result({'summary': report['summary'], 'verdicts': rows, 'revision': report['revision']}, [source('model', draft.source_path)])


def _eval_list(context, all=False):
    """With a draft open: the few that fit it first, and the others by name only; the whole list was 8,000 tokens, of which a small model saw the first eight."""
    draft = context.state.get('draft')
    if draft is not None and not all and getattr(draft, 'kind', 'model') != 'drawing':
        from mtstudio.studio import fitting_checks
        try:
            meshes = _evaluation(context, draft).built()[0]
        except evaluators.Unavailable:
            meshes = []
        short = fitting_checks.for_agent(fitting_checks.look_closer(fitting_checks.fitting(meshes, draft.source), meshes))
        first = {row['evaluator'] for row in short['fits']} | set(short.get('does_not_fit') or {})
        return result({**short, 'others': ', '.join(row['id'] for row in evaluators.catalog() if row['id'] not in first), 'more': 'all=true: what each one reports and takes'},
                      [source('model', draft.source_path)])
    rows = [{'id': row['id'], 'label': row['label'], 'description': row['description'], 'fidelity': row['fidelity_name'], 'seconds': row['cost']['seconds'],
             'args': {name: spec.get('description', '') for name, spec in row['args'].items()},
             'reports': [f'{out["quantity"]}{" (" + out["unit"] + ")" if out["unit"] else ""}' for out in row['outputs']]} for row in evaluators.catalog()]
    return result({'evaluators': rows}, [source('evaluator', row['id'], row['label']) for row in rows])


def _evaluation(context, draft):
    cached = context.state.get('evaluation')
    if not cached or cached[0] != draft.revision:   # one build of the draft serves every evaluator until the draft changes
        cached = context.state['evaluation'] = (draft.revision, draft.context())
    return cached[1]


def _measure(context, evaluator, args, draft=None):
    draft = draft if draft is not None else _draft(context)
    try:
        rows = evaluators.run(evaluator, _evaluation(context, draft), args or {})
    except ValueError as error:
        raise ToolError(str(error), hint='Use eval_list to see the evaluators and the arguments they take.') from error
    keep = ('quantity', 'value', 'unit', 'low', 'high', 'status', 'note')
    shown = [{key: row[key] for key in keep} for row in rows]
    for row in shown:   # the evaluators speak SI; a part is drawn and talked about in mm (a live summary read "0.08 x 0.05 x 0.02 m", 2026-12-11)
        row.update(_in_mm(row.get('value'), row.get('unit')))
    return result({'evaluator': evaluator, 'revision': draft.revision, 'results': shown},
                  [source('evaluator', evaluator), source('model', draft.source_path)])


MM = {'length': 'mm', 'area': 'mm2', 'volume': 'mm3'}


def _in_mm(value, unit) -> dict:
    """{'in_mm': '80 mm'} for an SI length, area or volume (the value stays as the evaluator gave it, for graders and checks); else {}."""
    target = MM.get(units.family(unit) or '') if unit and isinstance(value, (int, float)) and not isinstance(value, bool) else None
    if not target or units.normal(unit) == units.normal(target):
        return {}
    try:
        converted = units.convert(float(value), unit, target)
    except (ValueError, KeyError):
        return {}
    return {'in_mm': f"{converted:.6g} {target.replace('mm2', 'mm²').replace('mm3', 'mm³')}"}


def _proposal(context):
    draft = _draft(context)
    proposal = draft.proposal()
    return result(proposal, [source('model', draft.source_path)])


def _try(context, command, params):
    """What a move would do, without keeping it: apply it to the draft, measure the brief, take it back. A person-set rule still refuses it, as it would the real step."""
    draft = _draft(context)
    parts = draft.source_path.split('/')
    project = parts[1] if len(parts) > 2 and parts[0] == 'User Library' else ''
    try:
        brief = briefs.for_agent(briefs.read(context.root, project)['brief'])
    except ValueError as error:
        raise ToolError(str(error), hint='Trying a move needs a model inside a User Library project, with a brief.') from error
    if not brief['requirements']:
        raise ToolError('The project has no requirements to try a move against.', hint='Make the change with draft_set_input or draft_set_parameter and look at the result with draft_measure.')
    then = verification.verify_brief(brief, draft.context())
    applied = _apply(context, command, params)   # refuses (and undoes) what the project's rules forbid
    try:
        now = verification.verify_brief(brief, draft.context())
    finally:
        if not applied['data'].get('unchanged'):
            draft.undo()   # whatever happened, the draft is as it was
    was = {row['id']: row for row in then['verdicts']}
    rows = []
    for row in now['verdicts']:
        old = was.get(row['id'], {})
        rows.append({'id': row['id'], 'title': row['title'], 'was': old.get('verdict'), 'would_be': row['verdict'], 'value': row['value'], 'unit': row['unit'], 'was_value': old.get('value')})
    better = [row['id'] for row in rows if row['was'] != 'pass' and row['would_be'] == 'pass']
    worse = [row['id'] for row in rows if row['was'] == 'pass' and row['would_be'] != 'pass']
    advice = 'It breaks ' + ', '.join(worse) + ': do not keep it.' if worse else ('It makes ' + ', '.join(better) + ' pass and breaks nothing: keep it with the same call to draft_set_input or draft_set_parameter.' if better else 'It changes no verdict.')
    return result({'tried': applied['data']['applied'], 'kept': False, 'improves': better, 'breaks': worse, 'verdicts': rows, 'advice': advice, 'revision': draft.revision}, [source('model', draft.source_path)])


def _flex(context, name, values=None):
    """The flex check (harness/flex.py): a parameter set to nearby values on copies of the draft, each rebuilt and compared; the draft is kept."""
    from mtstudio.harness import flex
    draft = _draft(context)
    if getattr(draft, 'kind', 'model') == 'drawing':
        raise ToolError('A drawing has no parameters to flex.', hint='Flex the part the drawing shows.')
    try:
        found = flex.flex(draft, name, [str(value) for value in values] if values else None)
    except ValueError as error:
        raise ToolError(str(error), hint='draft_state lists the parameters. Flex the one that drives the sketch or feature you made.') from error
    return result(found, [source('model', draft.source_path)])


GIVEN_DIMENSION = re.compile(r'^\s*(?P<name>[^=:]+?)\s*[=:]\s*(?P<value>-?\d+(?:\.\d+)?)\s*(?:mm)?\s*,?\s*at\s*\[?\s*(?P<at>-?\d+(?:\.\d+)?\s*,\s*-?\d+(?:\.\d+)?\s*,\s*-?\d+(?:\.\d+)?)\s*\]?\s*,?\s*along\s+(?P<along>[xyz])\b', re.I)


def _given_dimensions(rows) -> list:
    """Dimensions an agent lists itself: objects {name, value, at, along}, or strings "slot width = 10 at 30, 20, 15 along x"."""
    out = []
    for row in rows or []:
        if isinstance(row, str):
            found = GIVEN_DIMENSION.match(row)
            row = ({'name': found['name'], 'value': float(found['value']), 'at': [float(v) for v in found['at'].split(',')], 'along': found['along']}
                   if found else {'name': row[:60]})
        if isinstance(row, dict) and isinstance(row.get('at'), str):
            row = {**row, 'at': [float(v) for v in re.findall(r'-?\d+(?:\.\d+)?', row['at'])]}
        out.append(row if isinstance(row, dict) else {})
    return out


def _validate(context, dimensions=None):
    """The draft measured against the drawing dimension by dimension (validator.against_spec, no model): the project's part spec when it
    has one, and any dimensions the agent lists."""
    from mtstudio.harness import part_spec, part_tools, validator
    parts = (getattr(context.state.get('draft'), 'source_path', '') or '').split('/')
    project = context.state.get('project') or (parts[1] if len(parts) > 2 and parts[0] == 'User Library' else None)   # the in-app agent sets no project: the draft's path says it
    use = context.state.get('use_project_spec', True)   # a design-agent run says whether it builds from the saved spec (design_agent.py)
    spec = part_spec.read(context.root, project) if project and use else None
    given = _given_dimensions(dimensions)
    if not spec and not given:
        raise ToolError(('This run does not build from the project\'s saved part spec (it can be an earlier drawing\'s)' if project and not use
                         else 'This project has no part spec') + ' (the drawing\'s dimensions as a checked list, made by the drawing reader or a person), '
                        'so draft_validate checks only the dimensions you list, and none were given.',
                        hint='List the drawing\'s dimensions: draft_validate(dimensions=["slot width = 10 at 30, 20, 15 along x"]): the value, a point inside the feature (mm) and the axis to measure along.')
    report = validator.against_spec(spec, solids=part_tools._draft_solids(context), given=given)
    advice = ('Every dimension measured matches.' if report['verdict'] == 'pass' else
              'Fix the mismatches (change the size or place in the sketch or feature that makes them), then validate again.' if report['verdict'] == 'fail'
              else 'Nothing could be measured.')
    if report['verdict'] == 'fail' and spec and context.state.get('spec_loop'):   # the spec is a reading too (spec_loop.py, the user 2026-12-11)
        advice = ('For each mismatch decide first: is the part wrong, or the spec? If the part does not follow the spec, fix the sketch or feature '
                  'that makes it. If the spec may be misread (look at that view with view_drawing: the size does not add up with the ones beside '
                  'it, or rests on an assumption), call spec_reread(about, question) before you change the part. Then validate again.')
    return result({'verdict': report['verdict'], 'summary': report['summary'],
                   'checked_against': ' and '.join(part for part in ('the project part spec' if spec else '', 'the dimensions you listed' if given else '') if part),
                   'mismatches': [{key: row.get(key) for key in ('name', 'expected', 'measured', 'note') if row.get(key)} for row in report['mismatches']][:12],
                   'matched': [row['name'] for row in report['rows'] if row['ok']][:30], 'unchecked': report['unchecked'][:10], 'advice': advice})


COMMAND_HELP = {}   # drawing commands describe themselves in drawing_draft.COMMANDS


def register_tools():
    register(Tool('draft.open', 'Open a draft', 'Open a model as a draft to change. Nothing is saved: the draft lives only in this conversation. Call this before any other draft tool.',
                  (Param('source_path', 'string', 'The model, relative to the library, such as User Library/Project/Model.mt'),), _open, access='propose',
                  returns='{source_path, revision, steps, modules, parameters}', example='draft_open(source_path="User Library/Project/Model.mt")'))
    register(Tool('draft.insert', 'Add a module', 'Add a module (one use of a library class) to the draft, setting its inputs. Values are MT expressions: 2 m, 45 deg, inputs.width, or another module output such as base.solid. The compiler checks the result; if it fails nothing changes and you get the reason.',
                  (Param('class', 'string', 'The full class name, such as Geometry.Solids.Box'), Param('bindings', 'object', 'Input name to MT expression, for example {"sizeX": "2 m"}', False, default={}),
                   Param('name', 'string', 'A name for the new module (optional)', False), Param('after', 'string', 'Place it after this module (optional)', False)),
                  lambda context, **kw: _insert(context, kw['class'], kw['bindings'], kw['name'], kw['after']), access='propose', returns='{modules, applied}',
                  aliases=(('class_name', 'class'), ('cls', 'class'), ('type', 'class'), ('module', 'name'), ('inputs', 'bindings'), ('values', 'bindings'), ('params', 'bindings')),
                  example='draft_insert(class="Geometry.Solids.Box", bindings={"sizeX": "40 mm", "sizeY": "20 mm", "sizeZ": "10 mm"}, name="block")'))
    register(Tool('draft.apply', 'Apply a command', 'Apply any of the Studio editing commands to the draft: module.edit (change or remove input bindings), module.rename, module.delete (bridge: true deletes a feature in the middle of the tree on its own, the next feature then works on the solid it worked on), module.suppress, module.unsuppress, parameter.add, parameter.edit, parameter.set, module.insert and more. The same commands the buttons run. Several changes at once: give steps instead, a list of {command, params}; they are applied in order and kept only if every one of them builds (draft_undo still takes them back one at a time).' + _command_forms(),
                  (Param('command', 'string', 'The command id, such as parameter.set (leave it out when you give steps)', False, default=''), Param('params', 'object', 'The command parameters, for example {"values": {"width": "40 mm"}}', False, default={}),
                   Param('steps', 'array', 'Several commands in one call, in order: [{"command": "parameter.add", "params": {"name": "width", "default": "40 mm"}}, ...]', False, default=[], items='object')),
                  _apply_any, access='propose', returns='{modules, parameters, applied}',
                  aliases=(('cmd', 'command'), ('parameters', 'params'), ('args', 'params')),
                  example='draft_apply(command="module.delete", params={"name": "block"})'))
    register(Tool('draft.set_input', 'Change a module input', 'Change one input of one module in the draft: for example module base, input sizeZ, value 15 mm. Use this to change a size, a distance or an angle that is written inside a module (draft_state lists the modules). To change a named model parameter use draft_set_parameter instead.',
                  (Param('module', 'string', 'The module name, such as base'), Param('input', 'string', 'The input name, such as sizeZ'), Param('value', 'value', 'An MT expression with a unit, such as 15 mm or 0.2 m or 45 deg; for a list input (sketch entities, dimensions, targets) a JSON array such as ["rectangle r O 20mm 10mm"], never an MT list inside a string')),
                  lambda context, module, input, value: _set_input(context, module, input, value), access='propose', returns='{modules, applied}',
                  aliases=(('name', 'module'), ('module_name', 'module'), ('input_name', 'input'), ('property', 'input'), ('key', 'input'), ('val', 'value')),
                  example='draft_set_input(module="base", input="sizeZ", value="15 mm")'))
    register(Tool('draft.set_parameter', 'Change a model parameter', 'Change the value of a named parameter of the model, for example width to 80 mm. Parameters are listed by draft_state. To change a size written inside a module use draft_set_input instead.',
                  (Param('name', 'string', 'The parameter name, such as width'), Param('value', 'string', 'An MT expression with a unit, such as 80 mm')),
                  lambda context, name, value: _apply(context, 'parameter.set', {'values': {name: value}}), access='propose', returns='{parameters, applied}',
                  aliases=(('parameter', 'name'), ('param', 'name')), example='draft_set_parameter(name="width", value="80 mm")'))
    register(Tool('draft.try_input', 'Try a module input change', 'Find out what changing one input of one module would do to every requirement, without keeping it: the draft stays as it was. Use it to choose between values, then make the change you want with draft_set_input.',
                  (Param('module', 'string', 'The module name, such as base'), Param('input', 'string', 'The input name, such as sizeZ'), Param('value', 'string', 'An MT expression with a unit, such as 15 mm')),
                  lambda context, module, input, value: _try(context, 'module.edit', {'name': module, 'bindings': {input: value}}), access='propose', returns='{tried, improves, breaks, verdicts, advice}', example='draft_try_input(module="base", input="sizeZ", value="15 mm")'))
    register(Tool('draft.try_parameter', 'Try a parameter change', 'Find out what changing a named model parameter would do to every requirement, without keeping it: the draft stays as it was. Then make the change you want with draft_set_parameter.',
                  (Param('name', 'string', 'The parameter name, such as width'), Param('value', 'string', 'An MT expression with a unit, such as 80 mm')),
                  lambda context, name, value: _try(context, 'parameter.set', {'values': {name: value}}), access='propose', returns='{tried, improves, breaks, verdicts, advice}', example='draft_try_parameter(name="width", value="80 mm")'))
    register(Tool('draft.flex', 'Flex a parameter', 'The flex check: set a parameter to nearby values (10 % down and up, or the values given), rebuild each on a copy and compare with the draft: it holds when the model still builds with the same bodies, holes, faces and edges. The draft is not changed. Use it after a sketch or feature to see that it keeps its intent when a size changes.',
                  (Param('name', 'string', 'The parameter name, such as width'), Param('values', 'array', 'Values to try instead of 10 % either way, such as ["45 mm", "60 mm"] (optional)', False, default=[])),
                  lambda context, name, values=None: _flex(context, name, values), access='propose', returns='{holds, tries: [{value, holds, note, volume}], advice, restored}',
                  aliases=(('parameter', 'name'), ('param', 'name')), example='draft_flex(name="width")'))
    register(Tool('draft.undo', 'Undo the last step', 'Take back the last command applied to the draft.', (), _undo, access='propose', returns='{undone}'))
    register(Tool('draft.state', 'Show the draft', 'The draft as it is: its modules (name and class) and parameters, and how many steps were applied.', (), _state_tool, access='propose', returns='{modules, parameters, steps}'))
    register(Tool('draft.read', 'Read the draft source', 'Exact numbered lines of the draft\'s MT source, without reading the whole file: every line about one module (module), a line range (lines "40-90"), what uses a parameter, module or value (users_of), or what a module or value is built from (inputs_of). component reads a part file of an assembly instead (its module name, class or library path; read-only), with the same options. Find before you read: draft_state or an outline -> locate -> read the exact lines -> edit -> check.',
                  (Param('module', 'string', 'A module name', False), Param('lines', 'string', 'A line range, "start-end"', False),
                   Param('users_of', 'string', 'A parameter, module or value: the lines that use it', False),
                   Param('inputs_of', 'string', 'A module or value: the lines it is built from', False),
                   Param('component', 'string', 'A component of the assembly to read instead (module name, class or library path)', False)),
                  _read_tool, access='propose', returns='{lines, total_lines, cut, note, users | inputs, file}',
                  aliases=(('name', 'module'), ('range', 'lines'), ('uses', 'inputs_of'), ('used_by', 'users_of'), ('part', 'component')),
                  example='draft_read(users_of="width")'))
    register(Tool('draft.verify', 'Check the draft against the brief', 'Measure the draft against its project brief and return a verdict for every requirement. Use it after changes to see whether they helped.',
                  (), _verify, access='propose', returns='{summary, verdicts}'))
    register(Tool('eval.list', 'List the measurements', 'The evaluators that can measure a model (mass and size, interference, stability, fastener fit, material cost...), what each reports, how much to trust it and roughly how long it takes. With a draft open: the few that fit it first, with why, and the rest by name. Start with the cheapest that can answer.',
                  (Param('all', 'boolean', 'Every evaluator in full, also with a draft open', False, default=False),), _eval_list, returns='{open, fits: [{evaluator, why}], does_not_fit, others} or {evaluators: [{id, reports, fidelity, seconds, args}]}', example='eval_list(all=true)'))
    register(Tool('draft.measure', 'Measure the draft', 'Measure the draft with one evaluator and get values with units, uncertainty and status. A failed or unavailable measurement gives no number. Use eval_list to choose.',
                  (Param('evaluator', 'string', 'The evaluator id, such as geometry.mass'), Param('args', 'object', 'Its arguments (optional)', False, default={})), _measure, access='propose', returns='{results: [{quantity, value, unit, low, high, status}]}', example='draft_measure(evaluator="geometry.mass")'))
    register(Tool('draft.validate', 'Check against the drawing', 'Measure the draft against the drawing dimension by dimension, with no model: every size of the project\'s part spec '
                  '(a slot\'s width, a block\'s length, a hole\'s diameter and depth, the overall size) and any dimensions you list. Returns "N of M dimensions match", '
                  'each mismatch with the drawing\'s value and the part\'s, and what could not be checked. Call it before finishing a part built from a drawing.',
                  (Param('dimensions', 'array', 'Dimensions to check besides the spec\'s (optional): "name = value at x, y, z along x|y|z", the point inside the '
                         'feature (or the gap) in mm, such as ["slot width = 10 at 30, 20, 15 along x"]', False, default=[]),),
                  lambda context, dimensions=None: _validate(context, dimensions), access='propose',
                  returns='{verdict, summary, mismatches: [{name, expected, measured, note}], matched, unchecked, advice}',
                  aliases=(('dims', 'dimensions'), ('checks', 'dimensions')), example='draft_validate(dimensions=["slot width = 10 at 30, 20, 15 along x"])'))
    register(Tool('draft.proposal', 'Make the proposal', 'The proposal for a person to review: the edit script (every command applied, in the app\'s words) and the model-level diff.', (), _proposal, access='propose', returns='{script, diff}'))


register_tools()


# ---- the language writes the tool surface ----------------------------------------------------------------------------------------

def function_name(qualified: str) -> str:
    return 'insert__' + re.sub(r'[^A-Za-z0-9]', '_', qualified)


def class_schema(item: mtlib.MtClass) -> dict:
    """One class as a typed function schema, written from its declaration alone."""
    properties, required = {}, []
    for row in item.inputs:
        bits = [row['type'] or 'value'] + ([f'unit {row["unit"]}'] if row['unit'] else []) + ([f'default {row["default"]}'] if row['default'] else []) + ([f'range {row["domain"]}'] if row['domain'] else [])
        properties[row['name']] = {'type': 'string', 'description': f'An MT expression ({", ".join(bits)}). For example 2 m, 45 deg, inputs.width, or a module output such as base.solid.'}
        if row['required']:
            required.append(row['name'])
    properties['name'] = {'type': 'string', 'description': 'A name for the new module (optional).'}
    return {'type': 'function', 'function': {'name': function_name(item.qualified_name), 'description': f'Add a {item.name} to the draft. {item.summary}'.strip(),
                                             'parameters': {'type': 'object', 'properties': properties, 'required': required}}}


def class_schemas(library: mtlib.MtLibrary, classes: list[str]) -> list[dict]:
    return [class_schema(item) for name in classes if (item := library.resolve(name)[0])]


def workspace_classes(workspace: str, library: mtlib.MtLibrary | None = None) -> list[str]:
    """The classes behind the buttons of one workspace (Design, Fabricate, Production...), read from the command map."""
    found = []
    for row in ribbon.read_commands():
        if workspace.lower() in [name.lower() for name in row['workspaces']] and row['class'] and row['class'] not in found and (library is None or library.resolve(row['class'])[0]):
            found.append(row['class'])
    return found


def class_call(context: ToolContext, name: str, arguments: dict) -> dict:
    """Run a call to a generated class function (`insert__Geometry_Solids_Box`) on the open draft."""
    library = context.get('library')
    qualified = next((item.qualified_name for item in library.classes() if function_name(item.qualified_name) == name), None)
    if not qualified:
        raise ToolError(f'There is no class function {name!r}.')
    arguments = dict(arguments or {})
    label = arguments.pop('name', None)
    return _insert(context, qualified, arguments, label, None)
