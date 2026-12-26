"""@ mentions in a Chat message (ui/src/chat/mentions.js): the panel sends [{kind, id, label}] for each @label it resolved, and this
turns each into one short line of context for the model: a model file's path and summary, a module's class, line and settings, a
parameter's type, value and line, or what a face, edge or corner pointed at in 3D is. Unknown or unreadable ones give no line."""
import re

from mtstudio.language.mt_source_document import read_source

KINDS = ('model', 'module', 'parameter', 'face', 'edge', 'corner', 'document', 'requirement', 'run', 'class')   # the last four: CH-024
LIMIT = 12


def check(raw):
    """The mentions as sent, checked: plain data only, at most LIMIT, each {kind, id, label[, detail]}."""
    if raw is None:
        return []
    if not isinstance(raw, list) or len(raw) > LIMIT:
        raise ValueError(f'Mention at most {LIMIT} things in a message')
    out = []
    for item in raw:
        if not isinstance(item, dict) or item.get('kind') not in KINDS:
            raise ValueError('A mention must say what it is: ' + ', '.join(KINDS))
        ident, label = item.get('id'), item.get('label')
        if not isinstance(ident, str) or not ident or len(ident) > 300 or not isinstance(label, str) or not re.fullmatch(r'[A-Za-z_][\w.-]{0,79}', label):
            raise ValueError('A mention needs an id and a label of at most 80 letters, digits, dots or dashes')
        detail = item.get('detail')
        out.append({'kind': item['kind'], 'id': ident, 'label': label, 'detail': detail[:400] if isinstance(detail, str) else ''})
    return out


def project_models(project, allowed_paths, limit=200):
    """The project's model files, for the @ menu: [{id, label}]."""
    prefix = f'User Library/{project}/'
    paths = sorted(path for path in allowed_paths if path.startswith(prefix) and path.endswith('.mt') and '/harness/' not in path)
    return [{'id': path, 'label': path.rsplit('/', 1)[-1][:-3], **({'kind': 'document'} if '/Documents/' in path else {})} for path in paths[:limit]]


def project_extras(root, project, limit=30):
    """The @ menu's Brief requirements (as agents see them: hidden ones left out) and latest runs (CH-024)."""
    out = {'requirements': [], 'runs': []}
    if not project:
        return out
    try:
        from mtstudio.harness import brief
        shown = brief.for_agent(brief.read(root, project)['brief'])
        out['requirements'] = [{'id': row['id'], 'title': row.get('title') or ''} for row in shown.get('requirements') or []][:limit]
    except Exception:   # noqa: BLE001  no Brief, or one that cannot be read: no rows
        pass
    try:
        from mtstudio.harness import runs
        out['runs'] = [{'id': row['id'], 'task': str(row.get('task') or '')[:120], 'status': row.get('status') or ''} for row in runs.listing(root, project)[:limit]]
    except Exception:   # noqa: BLE001
        pass
    return out


def _requirement_line(label, ident, root, project):
    from mtstudio.harness import brief
    shown = brief.for_agent(brief.read(root, project)['brief'])
    row = next((row for row in shown.get('requirements') or [] if row.get('id') == ident), None)
    if row is None:
        return ''
    limit = ' '.join(str(row.get(key)) for key in ('quantity', 'op', 'limit', 'unit') if row.get(key) not in (None, ''))
    if row.get('limit_high') is not None:
        limit += f' to {row["limit_high"]}'
    return f'@{label}: Brief requirement {ident} "{row.get("title", "")}"' + (f' ({row.get("statement")})' if row.get('statement') else '') + (f', {limit}' if limit else '')


def _run_line(label, ident, root, project):
    from mtstudio.harness import runs
    row = next((row for row in runs.listing(root, project) if row.get('id') == ident), None)
    if row is None:
        return ''
    said = str(row.get('message') or row.get('summary') or '')[:200]
    return f'@{label}: agent run {ident} on {row.get("source_path") or "?"}, task "{str(row.get("task") or "")[:160]}", {row.get("status")}, {row.get("steps", 0)} steps' + (f': {said}' if said else '')


def _class_line(label, ident, root):
    from mtstudio.studio.chat import slash
    lib, classes = slash._library(root)
    item = next((item for item in classes if ident in (item.name, item.qualified_name)), None)
    if item is None:
        return ''
    inputs = ', '.join(f'{row["name"]} ({row["type"]})' for row in (getattr(item, 'inputs', None) or [])[:10])
    return f'@{label}: Standard Library class {item.qualified_name}: {slash._first_sentence(getattr(item, "description", "") or "")} Inputs: {inputs or "none"}. Gives: {slash._gives(item)}.'


def _line_of(source, offset):
    return source.count('\n', 0, offset) + 1


def _model_line(label, path, root, allowed_paths):
    if path not in allowed_paths:
        return ''
    try:
        text = read_source(root / path)
    except (OSError, ValueError):
        return ''
    name = re.search(r'^\s*MT\s+(\w+)', text, re.M)
    summary = re.search(r'\bsummary\s+"([^"]*)"', text)
    if summary and summary.group(1).strip():
        about = summary.group(1).strip()[:160]
    else:
        counts = [(len(re.findall(pattern, text)), word) for pattern, word in
                  ((r'\bparameter\s+[\w.<>]+\s+\w', 'parameter'), (r'\bmodule\s+[\w.<>, ]+?\s+\w+\s*[;{]', 'module'))]
        about = ', '.join(f'{n} {word}' + ('' if n == 1 else 's') for n, word in counts)
    return f'@{label}: model file {path}' + (f' (MT {name.group(1)})' if name else '') + f': {about}'


def _parameter_line(label, name, source):
    found = re.search(r'^[ \t]*parameter\s+([\w.<>]+)\s+' + re.escape(name) + r'\b([^;\n]*)', source, re.M)
    if not found:
        return ''
    rest = found.group(2)
    value = re.search(r'\bdefault\s+([^;]+)', rest)
    domain = re.search(r'\bdomain\s+(\[[^\]]*\])', rest)
    return (f'@{label}: parameter {name} ({found.group(1)})' + (f' = {value.group(1).strip()}' if value else '')
            + (f', domain {domain.group(1)}' if domain else '') + f', line {_line_of(source, found.start(1))} of the open model')


def _module_line(label, name, source):
    found = re.search(r'^[ \t]*module\s+([\w.<>, ]+?)\s+' + re.escape(name) + r'\s*([;{])', source, re.M)
    if not found:
        return ''
    if found.group(2) == '{':   # the block form: its settings are inside the braces
        end = source.find('}', found.end())
        pairs = re.findall(r'^[ \t]*(\w+)\s*=\s*([^;\n]+);', source[found.end():end if end >= 0 else len(source)], re.M)
    else:
        pairs = re.findall(r'\b' + re.escape(name) + r'\.(\w+)\s*=\s*([^;\n]+);', source)
    settings = [f'{key} = {value.strip()}' for key, value in pairs][:4]
    return (f'@{label}: module {name} ({found.group(1)}), line {_line_of(source, found.start(1))} of the open model'
            + (f'; set: {", ".join(settings)}' if settings else ''))


def context_lines(mentions, *, root, source, allowed_paths, project=''):
    """One line per mention the Studio can say something true about, in the order written."""
    lines = []
    for item in mentions:
        kind, ident, label = item['kind'], item['id'], item['label']
        if kind in ('model', 'document'):
            line = _model_line(label, ident, root, allowed_paths)
        elif kind in ('requirement', 'run', 'class'):
            try:
                line = (_requirement_line(label, ident, root, project) if kind == 'requirement' else _run_line(label, ident, root, project) if kind == 'run'
                        else _class_line(label, ident, root))
            except Exception:   # noqa: BLE001  unreadable: no line, as for the others
                line = ''
        elif kind == 'parameter':
            line = _parameter_line(label, ident, source or '')
        elif kind == 'module':
            line = _module_line(label, ident, source or '')
        else:
            line = f'@{label}: the {kind} the person pointed at in 3D' + (f' ({item["detail"]})' if item.get('detail') else f' ({ident})')
        if line:
            lines.append(line)
    return lines
