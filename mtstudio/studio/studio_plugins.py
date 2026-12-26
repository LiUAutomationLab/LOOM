"""Plugins: a folder that adds ribbon buttons, MT library classes, commands and agent skills to LOOM, without running any code of its own.

    plugins/<folder>/
        plugin.json          the manifest (below)
        classes/**.mt        MT classes; installed as Standard Library/Plugins/<Name>/..., so they are the classes Plugins.<Name>.<Class>
        checks/*.mt          models that must build before the plugin is enabled (named in `checks`)
        skills/<name>/       agent skills (SKILL.md and examples), offered to Studio's agents while the plugin is on
        agents/<name>.md     design agents, in the format of <project>/harness/agents/<name>.md (harness/agents.py); offered on Proposals as
                             <plugin>:<name>, labelled with the plugin's name
        commands/<name>.md   Chat slash commands (prompt files, the format of <project>/harness/commands/*.md); plugin_command_dirs gives the folders
        CONTEXT.md           standing notes added to the agents' project block while the plugin is on (capped at MAX_CONTEXT characters)
        README.md            for people

    {"id": "mt.brackets", "name": "Brackets", "version": "1.0.0", "description": "...", "author": "...",
     "needs": ["library.classes", "ribbon", "model.edit", "agent.skills"],
     "classes": "classes", "skills": "skills",
     "ribbon":   [{"tab": "Brackets", "workspace": "design", "panel": "Create",
                   "buttons": [{"label": "L bracket", "class": "Plugins.Brackets.LBracket", "icon": "CornerDownRight", "tip": "..."},
                               {"label": "Bracket pair", "command": "bracket-pair", "icon": "Copy"}]}],
     "commands": [{"id": "bracket-pair", "label": "...", "description": "...", "inputs": [{"name": "span", "default": "200 mm"}],
                   "steps": [{"command": "module.insert", "params": {"class": "Plugins.Brackets.LBracket", "name": "{name}A"}}]}],
     "checks":   [{"model": "checks/OneBracket.mt", "expect": {"solids": 1}}],
     "agents": "agents", "prompts": "commands", "context": "CONTEXT.md",
     "mcp":      {"plm": {"label": "PLM", "url": "http://127.0.0.1:8123/mcp", "allow": ["find_part"]}}}

`commands` is the list of step commands above; the folder of prompt commands is `prompts` (a string `commands` is read as that folder too).
`mcp` only suggests servers: the Plugins/MCP page shows them with Add, and nothing is started until a person adds one to a project's
harness/mcp.json (harness/mcp_client.py).

Why no code: a plugin can then do nothing the app's own buttons cannot. A class is MT, which the compiler checks; a command is a list of the
Studio's own editing commands (`studio_commands`) with `{input}` placeholders, run through the same command layer, so it is checked step by
step and an agent can draft it like any other command. Code plugins (importers, kernel operations) are for later, in a sandbox.

**A person decides.** Plugins are found in `plugins/` at the repository root and in `plugins/` beside the library, and are all off until a
person enables one. Enabling first checks it: the manifest, that `needs` declares everything the plugin does (`library.classes` for
classes, `ribbon` for buttons, `model.edit` for commands, `agent.skills` for skills), that every class parses and is named after its file,
that commands use only the editing commands below, that every button points at a class or command that exists, and that every check model
builds and makes what it expects. Only then are its classes installed and its commands registered. The state is kept in
`output/plugins/state.json` beside the library, with a fingerprint of the folder: a plugin whose files changed since it was checked is not
loaded at start until a person enables it again.

Commands are registered as `plugin.<name>.<id>` (plugin.brackets.bracket-pair).
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import threading
from datetime import datetime, timezone
from pathlib import Path
from mtstudio.language.path_scope import mt_files

REPO = Path(__file__).resolve().parents[2]
MANIFEST = 'plugin.json'
ID = re.compile(r'^[a-z][a-z0-9]*(\.[a-z][a-z0-9-]*)+$')
NAME = re.compile(r'^[A-Z][A-Za-z0-9]{1,40}$')
COMMAND_ID = re.compile(r'^[a-z][a-z0-9-]{0,40}$')
INPUT = re.compile(r'^[A-Za-z_][A-Za-z0-9_]{0,40}$')
PLACEHOLDER = re.compile(r'\{([A-Za-z_][A-Za-z0-9_]*)\}')
NEEDS = {
    'library.classes': 'adds MT classes to the Standard Library (under Plugins/<Name>)',
    'ribbon': 'adds buttons to the ribbon',
    'model.edit': 'adds commands that change the open model (with the Studio\'s own editing commands)',
    'agent.skills': 'adds skills that Studio\'s agents may read',
    'automations': 'offers automation workflows (checks, and commands that only ever propose a change) that a person switches on per project',
    'agent.definitions': 'adds design agents offered on Proposals',
    'chat.commands': 'adds Chat slash commands (prompt files)',
    'agent.context': 'adds standing notes to the instructions Studio\'s agents read',
    'mcp.suggest': 'suggests MCP servers, which a person may add to a project (nothing is started by the plugin)',
}
MAX_CONTEXT, MAX_CONTEXT_ALL = 1500, 4000   # characters of one plugin's CONTEXT.md, and of all of them together, in a model's instructions
STEP_COMMANDS = {'module.insert', 'module.edit', 'module.rename', 'module.delete', 'module.suppress', 'module.unsuppress',
                 'parameter.add', 'parameter.edit', 'parameter.set', 'sketch.commit'}
WORKSPACES = {'design', 'analysis', 'review', 'documents', 'exchange', 'learn', 'simulation', 'production', 'robotics', 'optimise', 'agentic'}
WORKSPACE_MOVED = {'explore': 'review', 'lighting': 'review'}   # Explore became Review > What if (2026-12-18), Lighting Review > View > Light (2026-12-19): a plugin tab naming either still loads, in Review
WORKSPACE_MOVED['exchange'] = 'design'   # Exchange was dissolved (2026-12-19): Import and Export are in the File menu and Design > Insert
INSTALLED = '.plugin-installed.json'
HELD = '.mt-held'
MAX_FILES, MAX_BYTES = 400, 4_000_000
_LOCK = threading.RLock()
_REGISTERED: dict[str, str] = {}   # command key -> plugin id


class PluginError(ValueError):
    def __init__(self, problems):
        problems = [problems] if isinstance(problems, str) else list(problems)
        super().__init__('; '.join(problems))
        self.problems = problems


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


# ----- where plugins are ---------------------------------------------------------------------------------------------------------
def folders(root) -> list[Path]:
    """The folders plugins are found in: the repository's own (shipped examples) and the one beside the library (a person's)."""
    found = []
    for base in (REPO / 'plugins', Path(root).resolve().parent / 'plugins'):
        if base.is_dir() and base.resolve() not in [item.resolve() for item in found]:
            found.append(base)
    return found


def state_path(root) -> Path:
    return Path(root).resolve().parent / 'output' / 'plugins' / 'state.json'


def read_state(root) -> dict:
    file = state_path(root)
    try:
        value = json.loads(file.read_text(encoding='utf-8')) if file.is_file() else {}
    except (OSError, ValueError):
        value = {}
    return value if isinstance(value, dict) else {}


def _write_state(root, state: dict) -> None:
    file = state_path(root)
    file.parent.mkdir(parents=True, exist_ok=True)
    temporary = file.with_suffix('.tmp')
    temporary.write_text(json.dumps(state, indent=2), encoding='utf-8')
    temporary.replace(file)


def fingerprint(folder: Path) -> str:
    """Of every file in the plugin folder, names and bytes: a changed plugin must be checked again."""
    digest = hashlib.sha1()
    for file in sorted(path for path in Path(folder).rglob('*') if path.is_file()):
        digest.update(file.relative_to(folder).as_posix().encode('utf-8') + b'\0' + file.read_bytes() + b'\0')
    return digest.hexdigest()[:16]


# ----- reading a plugin ----------------------------------------------------------------------------------------------------------
def _inside(folder: Path, relative) -> Path:
    if not isinstance(relative, str) or not relative.strip():
        raise PluginError(f'{relative!r} is not a path inside the plugin.')
    path = (folder / relative).resolve()
    if path != folder.resolve() and folder.resolve() not in path.parents:
        raise PluginError(f'{relative} is outside the plugin folder.')
    return path


def read_manifest(folder: Path) -> dict:
    """The manifest, cleaned, or PluginError listing every problem found (not only the first)."""
    folder = Path(folder)
    file = folder / MANIFEST
    try:
        raw = json.loads(file.read_text(encoding='utf-8'))
    except FileNotFoundError:
        raise PluginError(f'{folder.name} has no {MANIFEST}.') from None
    except (OSError, ValueError) as error:
        raise PluginError(f'{folder.name}/{MANIFEST} is not readable JSON: {error}') from None
    if not isinstance(raw, dict):
        raise PluginError(f'{folder.name}/{MANIFEST} must be a JSON object.')
    problems = []
    plugin_id, name = raw.get('id'), raw.get('name')
    if not isinstance(plugin_id, str) or not ID.fullmatch(plugin_id):
        problems.append('id must be lower case and dotted, such as mt.brackets.')
    if not isinstance(name, str) or not NAME.fullmatch(name):
        problems.append('name must be one word starting with a capital letter (it becomes the class namespace Plugins.<Name>).')
    version = raw.get('version')
    if not isinstance(version, str) or not re.fullmatch(r'\d+\.\d+\.\d+', version):
        problems.append('version must be like 1.0.0.')
    needs = raw.get('needs', [])
    if not isinstance(needs, list) or any(item not in NEEDS for item in needs):
        problems.append('needs lists what the plugin does, from: ' + ', '.join(NEEDS) + '.')
        needs = [item for item in needs if item in NEEDS] if isinstance(needs, list) else []
    prompts = raw.get('prompts') or (raw.get('commands') if isinstance(raw.get('commands'), str) else '')   # a string `commands` is the prompt folder
    manifest = {'id': plugin_id, 'name': name, 'version': version, 'description': str(raw.get('description') or '')[:600], 'author': str(raw.get('author') or '')[:120],
                'needs': list(dict.fromkeys(needs)), 'classes': raw.get('classes') or '', 'skills': raw.get('skills') or '', 'ribbon': [], 'commands': [], 'checks': [], 'automations': [],
                'agents': raw.get('agents') or '', 'prompts': prompts, 'context': raw.get('context') or '', 'mcp': {}, 'folder': str(folder)}
    for key in ('classes', 'skills', 'agents', 'prompts', 'context'):
        if manifest[key]:
            try:
                path = _inside(folder, manifest[key])
                if key == 'context' and not (path.is_file() and path.suffix.lower() == '.md'):
                    problems.append(f'context: there is no markdown file {manifest[key]}.')
                elif key != 'context' and not path.is_dir():
                    problems.append(f'{key}: there is no folder {manifest[key]}.')
            except PluginError as error:
                problems.append(f'{key}: {error}')
    suggested = raw.get('mcp') or {}
    if not isinstance(suggested, dict):
        problems.append('mcp is an object of server id to {command or url, allow, label}.')
        suggested = {}
    from mtstudio.harness import mcp_client
    for server_id, entry in suggested.items():
        try:
            manifest['mcp'][server_id] = mcp_client.clean_server(server_id, entry)
        except ValueError as error:
            problems.append(f'MCP server {server_id}: {error}')
    commands = raw.get('commands', [])
    if isinstance(commands, str):
        commands = []
    if not isinstance(commands, list):
        problems.append('commands must be a list.')
        commands = []
    for index, command in enumerate(commands, 1):
        if not isinstance(command, dict) or not COMMAND_ID.fullmatch(str(command.get('id', ''))):
            problems.append(f'Command {index} needs an id in lower case with dashes, such as bracket-pair.')
            continue
        inputs = command.get('inputs', [])
        if not isinstance(inputs, list) or any(not isinstance(item, dict) or not INPUT.fullmatch(str(item.get('name', ''))) for item in inputs):
            problems.append(f'Command {command["id"]}: inputs is a list of {{name, description?, default?}}.')
            inputs = []
        steps = command.get('steps', [])
        if not isinstance(steps, list) or not steps:
            problems.append(f'Command {command["id"]} has no steps.')
            steps = []
        names = {item['name'] for item in inputs}
        for number, step in enumerate(steps, 1):
            if not isinstance(step, dict) or step.get('command') not in STEP_COMMANDS:
                problems.append(f'Command {command["id"]} step {number}: the command is one of ' + ', '.join(sorted(STEP_COMMANDS)) + '.')
                continue
            if not isinstance(step.get('params', {}), dict):
                problems.append(f'Command {command["id"]} step {number}: params must be an object.')
                continue
            unknown = sorted(set(PLACEHOLDER.findall(json.dumps(step.get('params', {})))) - names)
            if unknown:
                problems.append(f'Command {command["id"]} step {number} uses {", ".join("{" + item + "}" for item in unknown)}, which are not among its inputs.')
        manifest['commands'].append({'id': command['id'], 'label': str(command.get('label') or command['id'])[:60], 'description': str(command.get('description') or '')[:400],
                                     'inputs': [{'name': item['name'], 'description': str(item.get('description') or '')[:200], 'default': str(item.get('default') if item.get('default') is not None else '')} for item in inputs],
                                     'steps': [{'command': step['command'], 'params': step.get('params', {})} for step in steps if isinstance(step, dict)]})
    ribbon = raw.get('ribbon', [])
    if not isinstance(ribbon, list):
        problems.append('ribbon must be a list of tabs.')
        ribbon = []
    command_ids = {command['id'] for command in manifest['commands']}
    for index, tab in enumerate(ribbon, 1):
        if not isinstance(tab, dict) or not str(tab.get('tab') or '').strip():
            problems.append(f'Ribbon entry {index} needs a tab name.')
            continue
        if tab.get('workspace') in WORKSPACE_MOVED:
            tab['workspace'] = WORKSPACE_MOVED[tab['workspace']]
        if tab.get('workspace', 'design') not in WORKSPACES:
            problems.append(f'Ribbon tab {tab["tab"]}: workspace is one of ' + ', '.join(sorted(WORKSPACES)) + '.')
        buttons = []
        for button in tab.get('buttons', []) if isinstance(tab.get('buttons'), list) else []:
            if not isinstance(button, dict) or not str(button.get('label') or '').strip() or bool(button.get('class')) == bool(button.get('command')):
                problems.append(f'Ribbon tab {tab["tab"]}: each button has a label and either a class or a command.')
                continue
            if button.get('command') and button['command'] not in command_ids:
                problems.append(f'Button {button["label"]}: there is no command {button["command"]} in this plugin.')
            buttons.append({key: str(button[key])[:200] for key in ('label', 'class', 'command', 'icon', 'tip', 'key') if button.get(key)})
        if not buttons:
            problems.append(f'Ribbon tab {tab["tab"]} has no buttons.')
        manifest['ribbon'].append({'tab': str(tab['tab'])[:40], 'workspace': tab.get('workspace', 'design'), 'panel': str(tab.get('panel') or 'Plugin')[:40], 'buttons': buttons})
    checks = raw.get('checks', [])
    for index, check in enumerate(checks if isinstance(checks, list) else [], 1):
        if not isinstance(check, dict) or not str(check.get('model', '')).endswith('.mt'):
            problems.append(f'Check {index} needs a model (a .mt file in the plugin).')
            continue
        try:
            if not _inside(folder, check['model']).is_file():
                problems.append(f'Check {index}: there is no file {check["model"]}.')
        except PluginError as error:
            problems.append(f'Check {index}: {error}')
        expect = check.get('expect', {})
        manifest['checks'].append({'model': check['model'], 'expect': expect if isinstance(expect, dict) else {}})
    automations = raw.get('automations', [])
    if not isinstance(automations, list):
        problems.append('automations must be a list.')
        automations = []
    from mtstudio.harness import automations as workflows   # the same workflow shape a person writes on the Automations page
    for index, row in enumerate(automations, 1):
        if isinstance(row, dict) and isinstance(row.get('steps'), list) and isinstance(name, str):   # the plugin's own command ids become their registered keys
            row = {**row, 'steps': [{**step, 'command': command_key({'name': name}, step['command'])} if isinstance(step, dict) and step.get('command') in command_ids else step for step in row['steps']]}
        try:
            workflow = workflows.clean_workflow({**row, 'enabled': False} if isinstance(row, dict) else row)
        except ValueError as error:
            problems.append(f'Automation {index}: {error}')
            continue
        if workflow['trigger'] == 'schedule' or workflow['model']:
            problems.append(f'Automation {workflow["id"]}: a plugin\'s automation works on any model of a project, so it is triggered by a save or by Run now and names no model.')
            continue
        manifest['automations'].append(workflow)
    declared = set(manifest['needs'])
    does = {'library.classes': bool(manifest['classes']), 'ribbon': bool(manifest['ribbon']), 'model.edit': bool(manifest['commands']), 'agent.skills': bool(manifest['skills']),
            'automations': bool(manifest['automations']), 'agent.definitions': bool(manifest['agents']), 'chat.commands': bool(manifest['prompts']),
            'agent.context': bool(manifest['context']), 'mcp.suggest': bool(manifest['mcp'])}
    for need, used in does.items():
        if used and need not in declared:
            problems.append(f'It {NEEDS[need]} but does not say so: add "{need}" to needs.')
    if problems:
        raise PluginError(problems)
    return manifest


def discover(root) -> list[dict]:
    """Every plugin found, with its state: {id, name, ..., enabled, status, problems}. A broken plugin is listed with its problems, never loaded."""
    state = read_state(root)
    rows, seen = [], set()
    for base in folders(root):
        for folder in sorted(path for path in base.iterdir() if path.is_dir() and not path.name.startswith(('.', '_'))):
            try:
                manifest = read_manifest(folder)
            except PluginError as error:
                rows.append({'id': '', 'name': folder.name, 'folder': str(folder), 'enabled': False, 'status': 'broken', 'problems': error.problems})
                continue
            if manifest['id'] in seen:
                rows.append({**manifest, 'enabled': False, 'status': 'broken', 'problems': [f'Another plugin already has the id {manifest["id"]}.']})
                continue
            seen.add(manifest['id'])
            saved = state.get(manifest['id'], {})
            changed = bool(saved.get('enabled')) and saved.get('fingerprint') != fingerprint(folder)
            if changed and manifest['id'] in _REGISTERED.values():   # shown as off, so it is off: its commands stop now, its classes go (PG-033)
                unregister_commands(manifest['id'])
                try:
                    uninstall(root, manifest['name'])
                except Exception:   # noqa: BLE001  a class folder in use is taken out at the next start
                    pass
            rows.append({**manifest, 'enabled': bool(saved.get('enabled')) and not changed, 'status': 'changed' if changed else 'on' if saved.get('enabled') else 'off',
                         'problems': ['Its files changed since a person enabled it: check and enable it again.'] if changed else [],
                         'enabled_by': saved.get('by', ''), 'enabled_at': saved.get('at', ''), 'checks_passed': saved.get('checks', [])})
    return rows


def find(root, plugin_id: str) -> dict:
    for row in discover(root):
        if row['id'] == plugin_id:
            return row
    raise PluginError(f'There is no plugin {plugin_id!r}.')


# ----- installing classes ---------------------------------------------------------------------------------------------------------
def target_folder(root, name: str) -> Path:
    return Path(root).resolve() / 'Standard Library' / 'Plugins' / name


def _class_files(manifest: dict) -> list[Path]:
    if not manifest['classes']:
        return []
    folder = _inside(Path(manifest['folder']), manifest['classes'])
    files = sorted(mt_files(folder))
    if len(files) > MAX_FILES or sum(file.stat().st_size for file in files) > MAX_BYTES:
        raise PluginError(f'More than {MAX_FILES} classes or {MAX_BYTES // 1_000_000} MB: too large for a plugin.')
    return files


def check_classes(manifest: dict) -> list[str]:
    """Problems with the plugin's classes: each must parse and be named after its file."""
    from mtstudio.language.mt_descriptor import parse_descriptor
    problems = []
    for file in _class_files(manifest):
        text = file.read_text(encoding='utf-8-sig')
        declared = re.match(r'\s*MT\s+([A-Za-z_]\w*)', text)
        if not declared or declared.group(1) != file.stem:
            problems.append(f'{file.name}: the class must be named {file.stem} (MT {file.stem} {{ ... }}).')
            continue
        try:
            parse_descriptor(text)
        except Exception as error:   # the parser's own reason, whatever its type
            problems.append(f'{file.name}: {error}')
    return problems


def install(root, manifest: dict) -> list[str]:
    """Copy the classes into Standard Library/Plugins/<Name>, recording what was written; returns the installed paths (library-relative)."""
    target = target_folder(root, manifest['name'])
    record = target / INSTALLED
    if target.exists() and not record.is_file():
        raise PluginError(f'Standard Library/Plugins/{manifest["name"]} exists and was not made by a plugin: it is left alone. Rename the plugin.')
    if record.is_file():
        try:
            owner = json.loads(record.read_text(encoding='utf-8')).get('plugin')
        except ValueError:
            owner = None
        if owner != manifest['id']:
            raise PluginError(f'Standard Library/Plugins/{manifest["name"]} belongs to another plugin ({owner}).')
        uninstall(root, manifest['name'])
    source = _inside(Path(manifest['folder']), manifest['classes']) if manifest['classes'] else None
    written = []
    for file in _class_files(manifest):
        destination = target / file.relative_to(source)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(file, destination)
        written.append(destination.relative_to(Path(root).resolve()).as_posix())
    if written:
        record.write_text(json.dumps({'plugin': manifest['id'], 'version': manifest['version'], 'files': written, 'at': now()}, indent=2), encoding='utf-8')
    # the class catalogue is keyed on the library's .mt files (studio_commands._library_signature), so it sees these at once
    return written


def uninstall(root, name: str) -> list[str]:
    """Remove the classes a plugin installed (only the files its record lists), and the folders left empty."""
    target = target_folder(root, name)
    record = target / INSTALLED
    if not record.is_file():
        return []
    try:
        files = json.loads(record.read_text(encoding='utf-8')).get('files', [])
    except ValueError:
        files = []
    removed, base = [], Path(root).resolve()
    for relative in files:
        path = (base / relative).resolve()
        if target.resolve() in path.parents and path.is_file():
            path.unlink()
            removed.append(relative)
    record.unlink(missing_ok=True)
    for folder in sorted((path for path in target.rglob('*') if path.is_dir()), key=lambda path: len(path.parts), reverse=True):
        if not any(folder.iterdir()):
            folder.rmdir()
    for folder in (target, target.parent):   # results held for builds of these classes (held_results) go with them
        if folder.is_dir() and all(item.name == HELD for item in folder.iterdir()):
            shutil.rmtree(folder / HELD, ignore_errors=True)
            if not any(folder.iterdir()):
                folder.rmdir()
    return removed


# ----- checks ----------------------------------------------------------------------------------------------------------------------
def run_checks(root, manifest: dict) -> list[dict]:
    """Build each check model with the plugin's classes installed; [{model, ok, solids, note}]."""
    from mtstudio.harness.draft import Draft
    rows = []
    for check in manifest['checks']:
        file = _inside(Path(manifest['folder']), check['model'])
        place = Path(root).resolve() / 'Standard Library' / 'Plugins' / manifest['name'] / 'Checks' / file.name   # the build reads models inside the library only: there for the build, then removed
        try:
            place.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(file, place)
            meshes, warnings = Draft(root, place.relative_to(Path(root).resolve()).as_posix()).context().built()
            solids = sum(1 for mesh in meshes if isinstance(mesh, dict) and str(mesh.get('kind', '')).endswith('solid'))
            want = check['expect'].get('solids')
            ok = bool(meshes) and (want is None or solids == want)
            note = '' if ok else f'made {solids} solids, expected {want}' if meshes else 'built nothing' + (f': {warnings[0]}' if warnings else '')
        except Exception as error:   # a build error is the check failing, with the compiler's reason
            ok, solids, note = False, 0, f'{type(error).__name__}: {error}'[:300]
        finally:
            place.unlink(missing_ok=True)
            if place.parent.is_dir() and not any(place.parent.iterdir()):
                place.parent.rmdir()
        rows.append({'model': check['model'], 'ok': ok, 'solids': solids, 'note': note})
    return rows


def check(root, plugin_id: str) -> dict:
    """Everything enabling would check, without leaving anything installed: {ok, problems, checks}."""
    with _LOCK:
        row = find(root, plugin_id)
        if row['status'] == 'broken':
            return {'ok': False, 'problems': row['problems'], 'checks': []}
        problems = check_classes(row)
        if problems:
            return {'ok': False, 'problems': problems, 'checks': []}
        was_installed = (target_folder(root, row['name']) / INSTALLED).is_file()
        try:
            install(root, row)
            checks = run_checks(root, row)
        except PluginError as error:
            return {'ok': False, 'problems': error.problems, 'checks': []}
        finally:
            if not was_installed:
                uninstall(root, row['name'])
        failed = [f'{item["model"]}: {item["note"]}' for item in checks if not item['ok']]
        return {'ok': not failed, 'problems': failed, 'checks': checks}


# ----- enabling, loading ----------------------------------------------------------------------------------------------------------
def enable(root, plugin_id: str, by: str = 'person') -> dict:
    """Check, install and switch a plugin on. Refused (nothing installed) when a check fails."""
    with _LOCK:
        report = check(root, plugin_id)
        if not report['ok']:
            raise PluginError(report['problems'])
        row = find(root, plugin_id)
        install(root, row)
        register_commands(row)
        state = read_state(root)
        state[plugin_id] = {'enabled': True, 'fingerprint': fingerprint(Path(row['folder'])), 'version': row['version'], 'by': str(by or 'person')[:80], 'at': now(),
                            'checks': [item['model'] for item in report['checks']]}
        _write_state(root, state)
        return {**find(root, plugin_id), 'checks': report['checks']}


def disable(root, plugin_id: str) -> dict:
    with _LOCK:
        state = read_state(root)
        rows = {row['id']: row for row in discover(root) if row['id']}
        row = rows.get(plugin_id)
        if row is None and plugin_id not in state:
            raise PluginError(f'There is no plugin {plugin_id!r}.')
        if row is not None:
            uninstall(root, row['name'])
        unregister_commands(plugin_id)
        state[plugin_id] = {**state.get(plugin_id, {}), 'enabled': False, 'at': now()}
        _write_state(root, state)
        return rows.get(plugin_id) and find(root, plugin_id) or {'id': plugin_id, 'enabled': False}


def load(root) -> dict:
    """At start: install and register every enabled plugin whose files are as a person checked them; take out the classes of any other.
    Returns {loaded: [ids], skipped: [{id, reason}]}."""
    loaded, skipped = [], []
    with _LOCK:
        for row in discover(root):
            if not row['id']:
                continue
            if row['enabled']:
                try:
                    install(root, row)
                    register_commands(row)
                    loaded.append(row['id'])
                except PluginError as error:
                    skipped.append({'id': row['id'], 'reason': str(error)})
            else:
                uninstall(root, row['name'])
                unregister_commands(row['id'])
                if row['status'] in {'changed', 'broken'}:
                    skipped.append({'id': row['id'], 'reason': '; '.join(row['problems'])})
    return {'loaded': loaded, 'skipped': skipped}


# ----- commands -------------------------------------------------------------------------------------------------------------------
def command_key(manifest: dict, command_id: str) -> str:
    return f'plugin.{manifest["name"].lower()}.{command_id}'


def _fill(value, values: dict):
    if isinstance(value, str):
        return PLACEHOLDER.sub(lambda found: str(values.get(found.group(1), found.group(0))), value)
    if isinstance(value, list):
        return [_fill(item, values) for item in value]
    if isinstance(value, dict):
        return {key: _fill(item, values) for key, item in value.items()}
    return value


def _runner(command: dict):
    def run(root, source: str, params: dict):
        from mtstudio.studio.studio_commands import COMMANDS
        values = {item['name']: item['default'] for item in command['inputs']}
        values.update({key: str(value) for key, value in (params or {}).items() if key in values})
        summaries = []
        for step in command['steps']:
            filled = _fill(step['params'], values)
            if step['command'] == 'module.insert':   # as the Studio's own Insert does: a solid it makes shows in 3D (a model output) unless the step says expose: false
                filled = {'expose': True, **filled}
            source, summary, _ = COMMANDS[step['command']][2](root, source, filled)
            summaries.append(summary)
        return source, f'{command["label"]}: ' + '; '.join(item for item in summaries if item), {}
    return run


def register_commands(manifest: dict) -> list[str]:
    from mtstudio.studio.studio_commands import COMMANDS
    keys = []
    for command in manifest['commands']:
        key = command_key(manifest, command['id'])
        owner = _REGISTERED.get(key)
        if key in COMMANDS and owner not in (None, manifest['id']):
            raise PluginError(f'The command {key} already belongs to {owner}.')
        if key in COMMANDS and owner is None:
            raise PluginError(f'The command {key} is one of the Studio\'s own.')
        params = '; '.join(f'{item["name"]}? (default {item["default"]})' if item['default'] else item['name'] for item in command['inputs'])
        COMMANDS[key] = (f'{command["label"]} (plugin {manifest["name"]}): {command["description"]}'.strip(), params, _runner(command))
        _REGISTERED[key] = manifest['id']
        keys.append(key)
    return keys


def unregister_commands(plugin_id: str) -> None:
    from mtstudio.studio.studio_commands import COMMANDS
    for key in [key for key, owner in _REGISTERED.items() if owner == plugin_id]:
        COMMANDS.pop(key, None)
        _REGISTERED.pop(key, None)


# ----- what the app reads -----------------------------------------------------------------------------------------------------------
def ribbon(root) -> list[dict]:
    """The ribbon tabs of the enabled plugins, for the UI: buttons carry `class` (insert it) or `command` (the registered command key)."""
    tabs = []
    for row in discover(root):
        if not row['enabled']:
            continue
        for tab in row['ribbon']:
            tabs.append({'plugin': row['id'], 'plugin_name': row['name'], 'id': f'plugin_{row["name"].lower()}_{re.sub(r"[^a-z0-9]+", "_", tab["tab"].lower())}',
                         'label': tab['tab'], 'workspace': tab['workspace'], 'panel': tab['panel'],
                         'buttons': [{**button, **(_command_button(row, button['command']) if button.get('command') else {})} for button in tab['buttons']]})
    return tabs


def _command_button(row: dict, command_id: str) -> dict:
    """A command button carries the registered key and the command's inputs (with defaults), so the ribbon can ask for them before it runs."""
    command = next((item for item in row.get('commands') or [] if item.get('id') == command_id), {})
    return {'command': command_key(row, command_id), 'inputs': command.get('inputs') or [], 'description': command.get('description') or ''}


def skill_folders(root) -> list[Path]:
    """The skills folders of the enabled plugins (skills.discover scans them after a project's own and before the Standard skills)."""
    if root is None:
        return []
    found = []
    for row in discover(root):
        if row['enabled'] and row['skills']:
            found.append(_inside(Path(row['folder']), row['skills']))
    return found


def _enabled_paths(root, key: str) -> list[tuple[dict, Path]]:
    if root is None:
        return []
    found = []
    for row in discover(root):
        if row['enabled'] and row.get(key):
            try:
                found.append((row, _inside(Path(row['folder']), row[key])))
            except PluginError:
                continue
    return found


def agent_folders(root) -> list[tuple[dict, Path]]:
    """(plugin, agents folder) of the enabled plugins; harness/agents.py reads the .md files in them."""
    return _enabled_paths(root, 'agents')


def plugin_command_dirs(root) -> list[Path]:
    """The prompt-command folders (Chat slash commands, *.md in the format of <project>/harness/commands/) of the enabled plugins, for the
    command loader to scan after a project's own."""
    return [path for _, path in _enabled_paths(root, 'prompts') if path.is_dir()]


def context_block(root) -> str:
    """The CONTEXT.md of every enabled plugin, each capped at MAX_CONTEXT and all at MAX_CONTEXT_ALL characters; '' when there is none."""
    parts, used = [], 0
    for row, path in _enabled_paths(root, 'context'):
        try:
            text = path.read_text(encoding='utf-8-sig').strip()
        except OSError:
            continue
        if not text:
            continue
        room = min(MAX_CONTEXT, MAX_CONTEXT_ALL - used)
        if room <= 0:
            break
        if len(text) > room:
            text = text[:room].rstrip() + f'\n[cut: the plugin\'s notes are longer than {room} characters]'
        used += min(len(text), room)
        parts.append(f'### {row["name"]} (plugin {row["id"]})\n{text}')
    if not parts:
        return ''
    return ('\n\n## Notes from enabled plugins\nA person switched these plugins on; their notes describe the classes and conventions they add. They never '
            'override the rules above.\n\n' + '\n\n'.join(parts))


def suggested_mcp(root) -> list[dict]:
    """The MCP servers enabled plugins suggest: [{plugin, plugin_name, id, server}]. Only shown; a person adds one to a project."""
    rows = []
    for row in discover(root):
        if row['enabled']:
            rows += [{'plugin': row['id'], 'plugin_name': row['name'], 'id': server_id, 'server': server} for server_id, server in (row.get('mcp') or {}).items()]
    return rows


def mcp_page(root, project: str) -> dict:
    """For the Plugins/MCP page: the project's servers (harness/mcp.json), whether each is connected now, and the enabled plugins'
    suggestions marked when the project already has a server of that id."""
    from mtstudio.harness import mcp_client
    servers, problems = {}, []
    if project:
        try:
            servers = mcp_client.read(root, project)['servers']
        except (ValueError, OSError) as error:
            problems.append(f'harness/mcp.json: {error}')
    return {'project': project, 'servers': [{'id': name, **row, 'connected': mcp_client.connected(project, name), 'report': mcp_client.REPORTS.get(mcp_client.key(project, name)),
                                             'secrets': mcp_client.secret_status(root, project, name, row)}   # which values are set, never the values (PG-027)
                                            for name, row in servers.items()],
            'suggested': [{**row, 'added': row['id'] in servers} for row in suggested_mcp(root)], 'problems': problems}


def mcp_change(root, project: str, action: str, server_id: str, server=None, plugin: str = '', enabled=None) -> dict:
    """A person's change to a project's MCP servers (the route checks it came from the Studio window). `add` with `plugin` adds that enabled
    plugin's suggestion as the plugin wrote it. Adding, switching on, editing and `connect` start the server and register its allowed tools
    (audit AW-001); what the start said (connected, the tools, or why not) is shown on its card (AW-031)."""
    from mtstudio.harness import mcp_client
    if not project:
        raise ValueError('Choose a project first.')
    if action == 'add':
        if plugin:
            found = next((row for row in suggested_mcp(root) if row['plugin'] == plugin and row['id'] == server_id), None)
            if found is None:
                raise ValueError(f'No enabled plugin {plugin} suggests a server {server_id}.')
            server = found['server']
        mcp_client.add_server(root, project, server_id, server if isinstance(server, dict) else {})
    elif action == 'remove':
        mcp_client.remove_server(root, project, server_id)
    elif action in ('enable', 'disable'):
        mcp_client.set_enabled(root, project, server_id, action == 'enable' if enabled is None else bool(enabled))
    elif action == 'edit':
        mcp_client.edit_server(root, project, server_id, server if isinstance(server, dict) else {})
    elif action == 'connect':
        if server_id not in mcp_client.read(root, project)['servers']:
            raise ValueError(f'There is no MCP server {server_id} in this project.')
        mcp_client.stop(server_id, project)   # connect again: a fresh start, its report replaces the last one
    elif action == 'secrets':   # values of its listed environment variables or headers, kept outside the project (PG-027)
        given = server if isinstance(server, dict) else {}
        mcp_client.set_secrets(root, project, server_id, given.get('env') or {}, given.get('headers') or {})
        mcp_client.stop(server_id, project)
        action = 'connect'
    elif action == 'allow':   # the tool ticks after Connect: the allow-list from what the server offers (PG-027)
        row = mcp_client.read(root, project)['servers'].get(server_id)
        if row is None:
            raise ValueError(f'There is no MCP server {server_id} in this project.')
        mcp_client.edit_server(root, project, server_id, {**row, 'allow': list((server or {}).get('allow') or [])})
        action = 'connect'
    else:
        raise ValueError('The action is add, edit, remove, enable, disable, connect, secrets or allow.')
    if action in ('add', 'enable', 'edit', 'connect'):
        mcp_client.load(root, project, only=server_id, take_over=True)   # a person asked for it: it may take the id over from another project. A server that will not start is reported on its card, never raised
    return mcp_page(root, project)


def _parts(row: dict) -> dict:
    """The class and skill names a plugin brings, for the page that shows what turning it on adds."""
    if row['status'] == 'broken' and not row.get('id'):
        return {'class_names': [], 'skill_names': [], 'agent_names': [], 'prompt_names': []}
    try:
        classes = [file.stem for file in _class_files(row)]
    except PluginError:
        classes = []
    try:
        skills = sorted(path.parent.name for path in _inside(Path(row['folder']), row['skills']).glob('*/SKILL.md')) if row.get('skills') else []
    except PluginError:
        skills = []
    names = {}
    for key in ('agents', 'prompts'):
        try:
            names[key] = sorted(path.stem for path in _inside(Path(row['folder']), row[key]).glob('*.md')) if row.get(key) else []
        except PluginError:
            names[key] = []
    return {'class_names': classes, 'skill_names': skills, 'agent_names': names['agents'], 'prompt_names': names['prompts']}


def listing(root) -> dict:
    """For the Plugins page: every plugin with its state, and what each need means."""
    return {'plugins': [{key: value for key, value in row.items() if key != 'folder'} | {'folder': Path(row['folder']).name} | _parts(row) for row in discover(root)],
            'needs': NEEDS, 'folders': [str(path) for path in folders(root)]}
