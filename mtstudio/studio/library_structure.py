"""A project as its main assembly is put together, read from the code, without a build (/api/library/structure). The knowledge graph draws it (AssemblyTreeView.jsx).

    structure(root, project) -> {
      'main':    path of the main model, or None,
      'parts':   {path: {'name', 'kind': 'assembly' | 'welded' | 'part', 'uses': [{'path', 'count'}]}},   each file once; a tree to any depth can be drawn from it
      'missing': {path: [class names that are not there]},
      'unused':  [path],      the project's models the main one never uses
    }

`count` is how many of a part ONE of its assembly holds. A part file named once can stand in the model four times (one leg, four joints), so the count
follows the part's bodies through the steps to the outputs. What the code does not say for certain (a pattern, a loop over a computed list, a
branch) is None, and counted(root, project) builds the model and counts what is there."""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

_NAME = r'[A-Za-z_]\w*'
_MODULE = re.compile(rf'^module\s+({_NAME}(?:\.{_NAME})+)(?:\s*<[^>]*>)?\s+({_NAME})\s*(?:\((.*)\))?$', re.S)
_INLINE = re.compile(rf'(?:^|,)\s*({_NAME})\s*:(?!:)')
_BIND = re.compile(rf'^({_NAME})\.({_NAME})\s*=(?!=)\s*(.+)$', re.S)
_LET = re.compile(rf'^let\s+.*?({_NAME})\s*=(?!=)\s*(.+)$', re.S)
_APPEND = re.compile(rf'^append\s+(.+?)\s+to\s+({_NAME})$', re.S)
_LOOP = re.compile(rf'\bfor\s+each\s+({_NAME})\s+in\s+(.+)$', re.S)
_OUTPUT = re.compile(r'^output\s+(?:List<\s*)?(?:Solid|Component)\b.*?\bsource\s+(.+)$', re.S)
_READ = re.compile(rf'(?<![\w.])(?:(?:steps|algorithm)\.)?({_NAME})((?:\.{_NAME}|\[[^\[\]]*\])*)')
# the inputs through which a body goes on to be the step's result; a tool, a parent and a target frame are only looked at
_BODY = {'solid', 'solids', 'body', 'bodies', 'parts', 'component', 'components', 'base', 'items'}
_COPIES = re.compile(r'Pattern|Mirror|PlaceSolids|Array')
# steps that read a body and give another one, or none: a screw in a hole of the fork, a frame on it, a weld between two tubes
_LOOKS = re.compile(r'^Geometry\.(?:Hardware|Points|Planes|Curves|Sketches|Profiles|Surfaces)\.|\.(?:JointOrigin|JointPosition|OriginPoint|ContactSet|MotionTrace|MotionLink)$|Weld(?!ment|ed)|Bead')
_STEPS, _OUTPUTS = {'steps', 'algorithm'}, {'outputs', 'methodSignature'}      # and their names before 2026


def _bare(text: str) -> str:
    """The code without comments, its texts emptied: a brace or a name in a text is no code."""
    return re.sub(r'//[^\n]*|/\*.*?(?:\*/|$)|"(?:\\.|[^"\\\n])*"', lambda found: '""' if found[0][0] == '"' else ' ', text, flags=re.S)


def _items(text: str) -> int | None:
    """How many times `for each x in <text>` runs, when the text says it: range(4), [-1, 1]."""
    text = text.strip()
    found = re.fullmatch(r'range\(\s*(\d+)\s*\)', text)
    if found:
        return int(found[1])
    if not re.fullmatch(r'\[.*\]', text, re.S):
        return None
    depth, count = 0, 1 if text[1:-1].strip() else 0
    for char in text[1:-1].rstrip().rstrip(','):
        depth += {'(': 1, '[': 1, ')': -1, ']': -1}.get(char, 0)
        count += char == ',' and depth == 0
    return count


class _Code:
    """One file's steps: what is declared, in which block, and which body each step takes in."""

    def __init__(self, source: str):
        self.times = {}         # block number -> how often it runs in the block around it (None: the code does not say)
        self.nodes = []         # (name, blocks it is in, class or '')
        self.copying = set()    # the nodes told to leave the first one where it is (MoveCopy: copy, count)
        self.reads = []         # (index of the node that takes the body, or -1 for the outputs, blocks, the text it reads)
        self._walk(_bare(source))

    def _walk(self, code: str) -> None:
        stack, start, number, section = [], 0, 0, []
        for found in re.finditer(r'[{};]', code):
            text, start = code[start:found.start()].strip(), found.end()
            if found[0] == '{':
                number += 1
                loop = _LOOP.search(text)
                inside = bool(_STEPS & set(section))
                stack.append(number)
                section.append(text.split()[0] if text else '')
                if loop:
                    self.times[number] = _items(loop[2])
                    self.nodes.append((loop[1], tuple(stack), ''))
                    self.reads.append((len(self.nodes) - 1, tuple(stack[:-1]), loop[2]))      # each item once, however many turns that makes
                else:
                    self.times[number] = None if inside else 1      # a branch: taken or not
            elif found[0] == '}':
                if stack:
                    stack.pop()
                    section.pop()
            elif _STEPS & set(section):
                self._statement(text, tuple(stack))
            elif _OUTPUTS & set(section) and (made := _OUTPUT.match(text)):
                self.reads.append((-1, (), made[1]))

    def _statement(self, text: str, blocks: tuple) -> None:
        if made := _MODULE.match(text):
            self.nodes.append((made[2], blocks, made[1]))
            marks = list(_INLINE.finditer(made[3] or ''))
            for place, mark in enumerate(marks):      # Component c(solids: [leg.solid], name: "Leg")
                if mark[1] in {'copy', 'count'}:
                    self.copying.add(len(self.nodes) - 1)
                if mark[1] in _BODY:
                    self.reads.append((len(self.nodes) - 1, blocks, made[3][mark.end():marks[place + 1].start() if place + 1 < len(marks) else None]))
        elif made := _BIND.match(text):
            at = self.find(made[1], blocks)
            if at is not None and made[2] in {'copy', 'count'} and made[3].strip() not in ('false', '1'):
                self.copying.add(at)
            if at is not None and made[2] in _BODY:
                self.reads.append((at, blocks, made[3]))
        elif made := _LET.match(text):
            self.nodes.append((made[1], blocks, ''))
            self.reads.append((len(self.nodes) - 1, blocks, made[2]))
        elif made := _APPEND.match(text):
            at = self.find(made[2], blocks)
            if at is not None:
                self.reads.append((at, blocks, made[1]))

    def find(self, name: str, blocks: tuple) -> int | None:
        """The declaration a name means where it is read: the last one in a block around it."""
        seen = [at for at, (known, place, _) in enumerate(self.nodes) if known == name and blocks[:len(place)] == place]
        return max(seen, key=lambda at: (len(self.nodes[at][1]), at), default=None)

    def _runs(self, blocks: tuple) -> int | None:
        out = 1
        for block in blocks:
            if self.times[block] is None:
                return None
            out *= self.times[block]
        return out

    def counts(self) -> list[tuple[str, int | None]]:
        """[(class, how many of it the outputs hold)] for each module, as it is written. None: not certain."""
        users: dict[int, list] = {}
        for taker, blocks, text in self.reads:
            kind = self.nodes[taker][2] if taker >= 0 else ''
            if kind and (not kind.startswith('Geometry.') or _LOOKS.search(kind)):
                continue
            chooses = bool(re.search(r'\bif\b', text))      # let one = if closed then a.solid else b.solid
            for found in _READ.finditer(text):
                # an output is read after the steps are done: from every block
                at = self.find(found[1], blocks) if taker >= 0 else next((index for index in range(len(self.nodes) - 1, -1, -1) if self.nodes[index][0] == found[1]), None)
                if at is not None and at != taker:
                    users.setdefault(at, []).append((taker, blocks, found[2], chooses))
        known: dict[int, int | None] = {}

        def copies(at: int, seen: frozenset) -> int | None:
            """How many times one body of this step arrives in the outputs."""
            if at in known:
                return known[at]
            if at in seen:
                return None
            by_body: dict[str, list] = {}
            for taker, blocks, body, chooses in users.get(at, ()):
                if chooses:
                    by_body.setdefault(body, []).append(None)
                    continue
                if taker < 0:
                    by_body.setdefault(body, []).append(1)
                    continue
                if taker in self.copying or _COPIES.search(self.nodes[taker][2].rsplit('.', 1)[-1]):
                    by_body.setdefault(body, []).append(None)
                    continue
                place, shared = self.nodes[at][1], 0
                while shared < min(len(place), len(blocks)) and place[shared] == blocks[shared]:
                    shared += 1
                on, more = copies(taker, seen | {at}), self._runs(blocks[shared:])
                if more not in (0, 1) and re.search(r'\[\s*[A-Za-z_]', body):      # legs[i]: each turn takes another one
                    more = None
                by_body.setdefault(body, []).append(0 if on == 0 else None if on is None or more is None else on * more)
            sums = [None if None in rows else sum(rows) for rows in by_body.values()]
            # the two bodies of one part (.solids[0] and .solids[1], .barrel and .cap) are one part
            known[at] = None if None in sums else max(sums, default=0)
            return known[at]
        out = []
        for at, (_, blocks, kind) in enumerate(self.nodes):
            if kind:
                own, on = self._runs(blocks), copies(at, frozenset())
                out.append((kind, None if own is None or on is None else own * on))
        return out


@lru_cache(maxsize=1024)
def _counts(path: str, modified_ns: int, size: int) -> tuple:
    from mtstudio.language.mt_source_document import read_source
    return tuple(_Code(read_source(Path(path))).counts())


class _Reader:
    def __init__(self, root: Path):
        from mtstudio.studio.library_main import assemblies
        from mtstudio.studio.workspace_cache import library_files, qualified_name
        self.root = root
        self.every = [row[0] for row in library_files(root) if row[0].endswith('.mt') and row[0].startswith('User Library/')]
        self.by_name = {qualified_name(relative): relative for relative in self.every}
        self.found = assemblies(root, self.every)

    def uses(self, relative: str) -> tuple[list[dict], list[str]]:
        """(the library files one of this file holds, with how many of each; the classes of a project that are not there)"""
        from mtstudio.studio.model_files import VARIANT
        path = self.root / relative
        stat = path.stat()
        counts, missing = {}, []
        project = relative.split('/')[1]
        for kind, count in _counts(str(path), stat.st_mtime_ns, stat.st_size):
            name = VARIANT.sub('', kind)
            target = self.by_name.get(name)
            if target is None:
                if name.split('.')[0] == project and name not in missing:
                    missing.append(name)
                continue
            counts.setdefault(target, []).append(count)
        # in no output by the code: a cutter or a layout, or a way of writing this reader does not follow. Not certain either way.
        return [{'path': target, 'count': None if None in rows else sum(rows) or None} for target, rows in counts.items()], missing


def _models(reader: _Reader, project: str) -> list[str]:
    """The project's models: its drawings and documents are not parts."""
    from mtstudio.language.mt_source_document import read_source
    mine = [relative for relative in reader.every if relative.split('/')[1] == project]
    return [relative for relative in mine if not re.search(r'\bdescriptor\s*\{[^{}]*\brole\s+(?:Document|Declaration|Interface)\b', _bare(read_source(reader.root / relative)))]


def _item(reader: _Reader, relative: str) -> tuple[str, list[dict], list[str]]:
    """(what a file is in the tree, what one of it holds, the classes that are not there). An assembly holds its parts; a part is one item, whatever
    files it is drawn with. An assembly whose parts are all welded together is one item too, as in the parts list, and what it is made of can be shown.
    Another kind of item is told apart here, and has its look in ui/src/assemblyGraph.js."""
    from mtstudio.studio.component_marks import _marks_in
    uses, gone = reader.uses(relative)
    if relative not in reader.found:
        return 'part', [], gone
    return 'welded' if _marks_in(reader.root, relative)['welded'] else 'assembly', uses, gone


def structure(root, project: str) -> dict:
    from mtstudio.studio.library_main import main_models
    from mtstudio.studio.studio_server import project_folder
    root = Path(root).resolve()
    project_folder(root, project, existing=True)
    reader = _Reader(root)
    models = _models(reader, project)
    main = main_models(root, models, reader.found).get(project)
    parts, missing, queue, read = {}, {}, [main] if main else [], set()
    while queue:
        relative = queue.pop()
        if relative in parts:
            continue
        kind, uses, gone = _item(reader, relative)
        parts[relative] = {'name': Path(relative).stem, 'kind': kind, 'uses': uses}
        if gone:
            missing[relative] = gone
        queue += [row['path'] for row in parts[relative]['uses']]
    queue = list(parts)
    while queue:      # a file a part is drawn with (a rod it calls) is no component, but it is used
        relative = queue.pop()
        if relative not in read:
            read.add(relative)
            queue += [row['path'] for row in reader.uses(relative)[0]]
    return {'project': project, 'main': main, 'parts': parts, 'missing': missing, 'unused': [relative for relative in models if relative not in read] if main else models}


def counted(root, project: str) -> dict:
    """The structure with the counts of the built model where the code did not give one."""
    from mtstudio.studio.studio_server import read_source
    from mtstudio.studio.studio_library_workspace import evaluate_library_workspace
    found = structure(root, project)
    if not found['main']:
        return found
    root = Path(root).resolve()
    built = evaluate_library_workspace(root, {'source_path': found['main'], 'source': read_source(root / found['main'])})
    why = built.get('compilation_error') or built.get('evaluation_error')
    if why:
        raise ValueError(f'The model did not build, so its parts could not be counted: {why}')
    held = built_counts(root, (built.get('wireframe') or built.get('geometry') or {}).get('meshes') or [], found['main'])
    for relative, row in found['parts'].items():
        for use in row['uses']:
            if use['count'] is None:
                use['count'] = held.get((relative, use['path']))      # not in the bodies by its own name: still not known
    return {**found, 'counted': True}


def built_counts(root, meshes: list[dict], main: str) -> dict[tuple[str, str], int]:
    """{(assembly file, file it holds): how many one of the assembly holds} in a built model. Copies of one assembly that differ give the most."""
    from mtstudio.kernel.exchange_structure import _Reader as Levels
    levels, children = Levels(root), {}
    for mesh in meshes:
        chain = [link for link in reversed(mesh.get('mt_call_chain') or [])][1:]
        paths = {}
        for link in chain:
            path = str(link.get('source_path') or '')
            paths.setdefault(Path(path).stem, path)
        here, file = (), main
        for key, _, kind, part, *_ in levels.levels(mesh):
            path = paths.get(kind, '')
            if not path.startswith('User Library/'):
                break
            turns = children.setdefault((here, file), {}).setdefault(path, {}).setdefault(key[0], {})
            turns[key[1:]] = turns.get(key[1:], 0) + 1      # (mirrored, which copy)
            here, file = (*here, key), path
    out = {}
    for (_, file), kinds in children.items():
        for path, instances in kinds.items():
            # a copy has every body of the part again; a part with two equal bodies in it is still one
            number = sum(sum(bodies == max(turns.values()) for bodies in turns.values()) for turns in instances.values())
            out[file, path] = max(out.get((file, path), 0), number)
    return out
