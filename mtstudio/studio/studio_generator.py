"""Carry an edit of a generated model file into the script that writes it.

A model file written by a script says so in its descriptor (`generatedBy "tools/models/gen_chess.py"`), and the next run of the script
writes the file again, so an edit saved only to the file is lost. Here the edit goes into the script instead:

1. `propose`: the lines the person changed (the saved file against their text) and the whole script go to the chat model (the one set in
   Preferences > Assistant), which answers with exact find-and-replace edits for the script. The edited script then runs on a scratch copy
   of the repository layout (tools/models/<script> under a temporary folder, so every path the script works out from its own place lands
   there), and what it writes is compared with the person's text: `matches` when the file it writes is theirs (both formatted alike). Any
   other file the change would alter is listed. Nothing in the library or the script is touched.
2. `keep`: writes the script text the person saw (refused if the script changed since) and runs the real script, which writes the files.

The model only proposes text; the scratch run is what says whether it does what the person did.
"""
from __future__ import annotations

import difflib
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from mtstudio.language.path_scope import mt_files
from mtstudio.studio.project_places import KNOWN

SCRIPTS = ('tools/models/',)   # where a generator may live: a descriptor cannot point the Studio at any other file
RUN_SECONDS = 300
WHOLE_SCRIPT = 60_000   # characters: a longer script (gen_bicycle.py is 120 000 and grows) goes to the model as the parts that bear on the change
SYSTEM = ('You change a Python script that writes MT model files, so that it writes a person\'s edit itself. You get the script and the lines '
          'the person changed in one file it writes (before and after). Find the code that writes those lines (a constant, a number, a format '
          'string, a list) and change it there, the smallest change that makes the script write exactly the new lines; change a named constant '
          'rather than a line of output when the value comes from one. Answer with JSON only: {"edits": [{"find": "exact text copied from the '
          'script, long enough to occur once", "replace": "the new text"}], "note": "one sentence: what you changed"}.')


def generated_by(text: str) -> str:
    """The script named in the file's descriptor, or ''."""
    descriptor = re.search(r'\bdescriptor\s*\{([^}]*)\}', re.sub(r'//[^\n]*', '', text or ''))
    found = re.search(r'\bgeneratedBy\s+"([^"]+)"', descriptor.group(1)) if descriptor else None
    return found.group(1) if found else ''


def _repo(root: Path) -> Path:
    return Path(root).resolve().parent


def _script(root: Path, name: str) -> Path:
    path = (_repo(root) / name).resolve()
    if not name.endswith('.py') or not any(str(path).replace('\\', '/').startswith(str((_repo(root) / folder).resolve()).replace('\\', '/')) for folder in SCRIPTS):
        raise ValueError(f'{name} is not a generator script of this repository (they live in tools/models)')
    if not path.is_file():
        raise ValueError(f'The script {name} named in the file is not there')
    return path


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode('utf-8')).hexdigest()[:16]


def _normal(text: str) -> str:
    """Both sides formatted alike: what the script writes is formatted; the person's text may not be."""
    from mtstudio.tooling.mt_format import format_source
    try:
        text = format_source(text)
    except Exception:   # noqa: BLE001  (text the formatter cannot read is compared as it is)
        pass
    return '\n'.join(line.rstrip() for line in text.replace('\r\n', '\n').strip().split('\n'))


def changed_lines(before: str, after: str, context: int = 2) -> str:
    """The person's change as a unified diff of the file (a few lines of context round each change)."""
    return ''.join(difflib.unified_diff(_normal(before).splitlines(True), _normal(after).splitlines(True), 'saved', 'edited', n=context))


def script_parts(script: str, change: str, source_path: str = '', limit: int = WHOLE_SCRIPT) -> str:
    """What the model reads of a script: all of it when it is short, else the lines that bear on the change, each with the lines round it, up to
    `limit` characters. A line counts by the names, words and numbers it shares with the changed lines, the rare ones most; the numbers count in
    millimetres and metres both (a script holds 8 where the file says 0.008 m). Gaps are marked, so nothing reads as one block that is not."""
    if len(script) <= limit:
        return script
    lines = script.split('\n')
    words = lambda text: set(re.findall(r'[A-Za-z_]\w{2,}|\d+(?:\.\d+)?', text))
    changed = '\n'.join(line[1:] for line in change.splitlines() if line[:1] in '+-' and not line.startswith(('+++', '---')))
    near = '\n'.join(line[1:] for line in change.splitlines() if line[:1] == ' ')
    wanted = {word: 3.0 for word in words(changed)}
    for word in list(wanted):      # stemBolt_12 is written by a loop over stemBolt; 0.008 m may be held as 8
        for other in ({re.sub(r'_?\d+$', '', word)} if word[0].isalpha() else {f'{float(word) * 1000:g}', f'{float(word) / 1000:g}', f'{float(word):g}'}):
            if len(other) > 2 or other[:1].isdigit():
                wanted.setdefault(other, 2.0)
    for word in words(near) | words(Path(source_path).stem):
        wanted.setdefault(word, 1.0)
    held = [words(line) | {re.sub(r'_?\d+$', '', word) for word in words(line)} for line in lines]
    count = {word: sum(word in row for row in held) for word in wanted}
    score = [sum(weight / count[word] for word, weight in wanted.items() if word in row) for row in held]
    kept, size = set(), 0
    for index in sorted(range(len(lines)), key=lambda i: -score[i]):
        if score[index] <= 0:
            break
        block = [i for i in range(max(0, index - 12), min(len(lines), index + 13)) if i not in kept]
        size += sum(len(lines[i]) + 1 for i in block)
        if size > limit and kept:
            break
        kept.update(block)
    out, last = [], -1
    for index in sorted(kept):
        if index != last + 1:
            out.append(f'# ... {index - last - 1} lines of the script left out here ...')
        out.append(lines[index])
        last = index
    return '\n'.join(out + ([f'# ... {len(lines) - last - 1} lines of the script left out here ...'] if last < len(lines) - 1 else []))


def apply_edits(script: str, edits: list) -> str:
    """The script with each {find, replace} made; a find that is not in the script exactly once is refused, naming it."""
    out = script
    for edit in edits:
        find, replace = str(edit.get('find') or ''), str(edit.get('replace') or '')
        if not find:
            raise ValueError('An edit has no text to find')
        count = out.count(find)
        if count != 1:
            raise ValueError(f'The text to find occurs {count} times in the script (it must occur once): {find[:120]!r}')
        out = out.replace(find, replace)
    return out


def _json(text: str) -> dict:
    text = re.sub(r'```(?:json)?', '', text or '')
    start, end = text.find('{'), text.rfind('}')
    if start == -1 or end <= start:
        raise ValueError('The model gave no JSON')
    return json.loads(text[start:end + 1])


def _ask(client, script_name: str, script: str, change: str, problem: str = '') -> dict:
    user = (f'The script {script_name}' + (' (it is long: these are the parts that bear on the change; only edit lines you can see)' if '\n# ... ' in script or script.startswith('# ... ') else '')
            + f':\n```python\n{script}\n```\n\nThe person changed these lines of a file it writes:\n```diff\n{change}```\n'
            + (f'\nYour last answer could not be used: {problem}\nAnswer again.' if problem else ''))
    if hasattr(client, 'answer'):   # an OllamaClient-like client (the bench's and the tests')
        return _json(client.answer([{'role': 'system', 'content': SYSTEM}, {'role': 'user', 'content': user}], {'type': 'object'})['content'])
    reply = client.invoke([('system', SYSTEM), ('human', user)])   # the chat's own LangChain model
    return _json(getattr(reply, 'content', reply) if isinstance(getattr(reply, 'content', None), str) else str(getattr(reply, 'content', reply)))


def chat_client(root: Path):
    """The model set in Preferences > Assistant (or .env), as the Chat uses it."""
    from mtstudio.studio.chat.service import ModelConfig
    config = ModelConfig.load(root)
    problem = config.problem()
    if problem:
        raise ValueError(problem)
    return config.create()


def _junction(link: Path, target: Path) -> None:
    """The library's Standard Library inside the scratch copy, for a script that builds what it writes."""
    try:
        os.symlink(target, link, target_is_directory=True)
    except OSError:
        if os.name == 'nt':
            subprocess.run(['cmd', '/c', 'mklink', '/J', str(link), str(target)], capture_output=True, check=False)


def scratch_run(root: Path, script_name: str, script_text: str) -> dict:
    """Run a script text on a scratch copy of the layout; {relative path under model_library: text} of every .mt it wrote, and its output."""
    repo = _repo(root)
    folder = Path(tempfile.mkdtemp(prefix='mt-generator-'))
    try:
        target = folder / script_name
        target.parent.mkdir(parents=True)
        target.write_text(script_text, encoding='utf-8', newline='\n')
        library = folder / 'model_library'
        (library / 'User Library').mkdir(parents=True)
        if (Path(root).resolve() / 'Standard Library').is_dir():
            _junction(library / 'Standard Library', Path(root).resolve() / 'Standard Library')
        source = Path(root).resolve() / 'User Library'
        for project in source.iterdir():   # the project folders a script writes into (it may only make the files)
            if project.is_dir():
                (library / 'User Library' / project.name).mkdir(exist_ok=True)
                for place in KNOWN:
                    if (project / place).is_dir():
                        (library / 'User Library' / project.name / place).mkdir(parents=True, exist_ok=True)
        environment = {key: value for key, value in os.environ.items() if not key.endswith('_OUT')}   # CHESS_OUT, BIKE_OUT: write where the copy says
        environment['PYTHONPATH'] = os.pathsep.join([str(repo), str(repo / 'tools'), environment.get('PYTHONPATH', '')])
        done = subprocess.run([sys.executable, str(target)], cwd=str(folder), env=environment, capture_output=True, text=True, timeout=RUN_SECONDS)
        written = {}
        for path in mt_files((library / 'User Library')):
            written[path.relative_to(library).as_posix()] = path.read_text(encoding='utf-8-sig')
        return {'ok': done.returncode == 0, 'written': written, 'output': (done.stdout + done.stderr)[-1500:]}
    except subprocess.TimeoutExpired:
        return {'ok': False, 'written': {}, 'output': f'The script did not finish in {RUN_SECONDS} s'}
    finally:
        link = folder / 'model_library' / 'Standard Library'
        if link.exists() or link.is_symlink():   # unlink the junction first: rmtree must never follow it into the real library
            try:
                os.unlink(link) if link.is_symlink() else os.rmdir(link)
            except OSError:
                subprocess.run(['cmd', '/c', 'rmdir', str(link)], capture_output=True, check=False) if os.name == 'nt' else None
        if not (folder / 'model_library' / 'Standard Library').exists():
            shutil.rmtree(folder, ignore_errors=True)


def propose(root: Path, source_path: str, edited: str, client=None) -> dict:
    """The script change that carries the person's edit, checked by running it on a scratch copy. Changes nothing."""
    root = Path(root)
    saved = (root / source_path).read_text(encoding='utf-8-sig')
    name = generated_by(saved) or generated_by(edited)
    if not name:
        raise ValueError('This file is not written by a script')
    script_path = _script(root, name)
    script = script_path.read_text(encoding='utf-8')
    change = changed_lines(saved, edited)
    if not change:
        raise ValueError('Nothing changed: the text is the saved file')
    client = client or chat_client(root)
    problem, changed, note, shown = '', None, '', script_parts(script, change, source_path)
    for _ in range(2):   # one more try when the model's edits cannot be made
        try:
            answer = _ask(client, name, shown, change, problem)
            changed, note = apply_edits(script, answer.get('edits') or []), str(answer.get('note') or '')
            break
        except ValueError as error:
            problem = str(error)
    if changed is None:
        raise ValueError(f'The model could not say how to change {name}: {problem}')
    if changed == script:
        raise ValueError(f'The model changed nothing in {name}')
    # the script as it is and as changed, both on scratch copies: the person's change must be the change the script change makes. Compared
    # change to change, not file to file, so a file that already differs from what its script writes can still be carried.
    before, run = scratch_run(root, name, script), scratch_run(root, name, changed)
    relative = Path(source_path).as_posix()
    was, written = before['written'].get(relative), run['written'].get(relative)
    wanted = _changes(saved, edited)
    matches = written is not None and was is not None and _changes(was, written) == wanted
    # what keeping drops: the run of the real script writes every file again, so edits a file has that its script does not make are lost
    drops = []
    for path, text in sorted(before['written'].items()):
        current = root / path
        if current.is_file() and _normal(current.read_text(encoding='utf-8-sig')) != _normal(text):
            drops.append(path)
    others = sorted(path for path in run['written'] if path != relative and _normal(run['written'][path]) != _normal(before['written'].get(path, '')))
    return {'script': name, 'base': _digest(script), 'script_text': changed, 'note': note,
            'script_diff': ''.join(difflib.unified_diff(script.splitlines(True), changed.splitlines(True), name, name, n=2)),
            'ran': run['ok'], 'run_output': '' if run['ok'] else run['output'], 'matches': matches,
            'difference': '' if matches or written is None or was is None else changed_lines(was, written),   # what the script change does instead
            'other_files': others[:40],        # files the script change alters besides this one
            'drops_edits_in': drops[:40]}      # files whose own edits (not made by the script) keeping would overwrite


def _changes(before: str, after: str) -> list:
    """A change as the sorted removed and added lines (formatted, stripped): two changes match when they remove and add the same lines."""
    rows = [line for line in difflib.ndiff(_normal(before).splitlines(), _normal(after).splitlines()) if line[:2] in ('- ', '+ ')]
    return sorted(line[0] + line[2:].strip() for line in rows)


def keep(root: Path, script_name: str, script_text: str, base: str) -> dict:
    """Write the script the person approved and run it for real: it writes the files."""
    root = Path(root)
    script_path = _script(root, script_name)
    if _digest(script_path.read_text(encoding='utf-8')) != base:
        raise ValueError(f'{script_name} changed since the proposal: propose again')
    script_path.write_text(script_text, encoding='utf-8', newline='\n')
    environment = {key: value for key, value in os.environ.items() if not key.endswith('_OUT')}
    environment['PYTHONPATH'] = os.pathsep.join([str(_repo(root)), str(_repo(root) / 'tools'), environment.get('PYTHONPATH', '')])
    done = subprocess.run([sys.executable, str(script_path)], cwd=str(_repo(root)), env=environment, capture_output=True, text=True, timeout=RUN_SECONDS)
    if done.returncode != 0:
        raise ValueError(f'The script was changed but its run failed:\n{(done.stdout + done.stderr)[-1200:]}')
    return {'script': script_name, 'ran': True, 'output': (done.stdout + done.stderr)[-600:]}
