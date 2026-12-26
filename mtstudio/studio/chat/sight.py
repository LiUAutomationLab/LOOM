"""The Chat's eyes and how-to notes: the view tools (docs/harness/24) and the skills (`skills/`), as the other agents have them.

    view tools   view_look, view_move, view_pick, view_from_window on the open model (the unsaved draft included). The facts go back as
                 the tool result; the picture goes to a model that reads images, as one message that only the newest picture stays in.
                 With Follow agent on, the person's window shows each view the Chat takes. Nothing is changed.
    skills       the skill whose `when` words fit the question has its how-to (and first example, when short) put in the instructions:
                 on a change turn (with model-editing), on a /<skill> turn, and when a new part is planned (`build_notes`, the part spec's
                 prompt in chat/guided.py), so a build or change gets its skill without the person typing /<skill>. Every change and build
                 turn also carries the short form of working-with-the-designer (`short_form`), inside NOTES_CAP.
    look after   when a proposed change builds and the request is about shape, position, side or direction (`wants_look_after`), the
                 Chat takes one view of the built proposed source (never the open model, never written to disk; `look_after`), framed on
                 what changed, and the model says in one line what it saw; it may fix a wrong side or place once (request 40, agent.py).
                 MT_CHAT_LOOK_AFTER=auto (default) or off.

Both are offered only when the question calls for them: a model given every tool for every question is confused by them.
"""
from __future__ import annotations

import os
import re
from types import SimpleNamespace

VIEW_TOOLS = {'view_look': 'view.look', 'view_move': 'view.move', 'view_pick': 'view.pick', 'view_from_window': 'view.from_window', 'view_compare_outline': 'view.compare_outline',
              'view_select': 'view.select', 'view_person_selection': 'view.person_selection'}   # select faces and read the person's selection, as design agents do (TL-014)
LABELS = {'view_look': 'Looking at the model', 'view_move': 'Moving the view', 'view_pick': 'Picking in the view',
          'view_from_window': 'Looking at your view', 'view_compare_outline': 'Comparing with the picture',
          'view_select': 'Selecting in the view', 'view_person_selection': 'Reading your selection'}
LEFT_OUT = {'source_path', 'width', 'height', 'paths', 'section_flip'}   # the Chat looks at the open model only, at one picture size
LOOK_WORDS = re.compile(r'\b(look|looks|looking|picture|visib\w+|view|cut ?away|section view|cross[- ]section|inside|which side|which way|'
                        r'wrong side|do you see|can you see|what you see|i am looking|i\'m looking|this face|this edge|this side|show me the|'
                        r'(left|right|top|bottom|front|back|rear|upper|lower|under) ?side|on (the )?(top|bottom|left|right|front|back)|underneath|facing|'
                        r'opposite|other end|far end|near end|either end|each end|next to|beside|in the middle|centre of|center of|where is|where are)\b', re.I)   # placement words (2026-12-07): "another hole at the opposite end" placed the hole by numbers alone
# a change that places, moves or turns something (request 40): with LOOK_WORDS, the requests whose result is looked at after it builds.
# Plain value edits ("make it 30 mm", "2 mm thicker") match neither and stay fast.
PLACE_WORDS = re.compile(r'\b(move|moved|moving|rotate|rotated|turn it|turn the|flip|flipped|mirror|mirrored|reverse|reversed|upside down|'
                         r'position|positioned|place it|place the|put it|direction|orientation|orient|align|aligned|shift|pointing|towards|'
                         r'wrong way|wrong place|round the other way|other way round)\b', re.I)
LOOK_AFTER_SKILL = 'check-by-looking'   # its `when` words (which way round, path direction ...) are placement cues too
SKILL_NOTES = os.environ.get('MT_CHAT_SKILL_NOTES', 'short')   # a change turn's skill notes: 'short' (CS-019) or 'full' (the whole how-to in the prompt)
NOTES_CAP = 9000   # characters of skill text in the instructions: model-editing and the part's own skill both fit an edit turn

PROMPT = """
You can look at the open model with view_look, then view_move and view_pick. Look when the question is about shape, position,
side or direction; say what you saw using the names and numbers the tool returned. The pictures show the model as it is now,
not a change you propose. Each view you take is also shown in the person's 3D view while you answer (the window follows your
camera, highlights and sections), so when they ask you to turn, zoom or show something, do it with view_move: do not tell them you
cannot move their view. To keep their view following you after this answer, they turn on Follow agent (the eye button in the 3D
view's toolbar). The view tools never change the model: turning the part itself in the file is a change you propose."""
NO_PICTURE = ' You cannot see images: use the facts view_look returns (bodies in view, paths, sizes), and do not describe a picture.'


_FOUND: dict = {}   # (root, project) -> (signature, skills found): the skill folders, read once until a file in them changes


def _signature(root, project) -> tuple:
    """Every file under the folders skills are read from, with its time and size: a skill added, removed or edited changes it."""
    import os
    from mtstudio.harness import skills
    folders = [skills.project_root(root, project) if root is not None else None, *skills._plugin_folders(root), skills.STANDARD]
    rows = []
    for folder in folders:
        if folder is None or not os.path.isdir(folder):
            rows.append((str(folder), None))
            continue
        for path, _, names in os.walk(folder):
            for name in names:
                try:
                    stat = os.stat(os.path.join(path, name))
                except OSError:
                    continue
                rows.append((os.path.join(path, name), stat.st_mtime_ns, stat.st_size))
    return tuple(rows)


def discover(root, project):
    """skills.discover, kept while the skill folders are unchanged: a turn asked for it 4 to 6 times, 70 ms each (audit CS-025)."""
    from mtstudio.harness import skills
    key = (str(root), str(project or ''))
    signature = _signature(root, project)
    held = _FOUND.get(key)
    if held is not None and held[0] == signature:
        return held[1]
    found = skills.discover(root, project)
    if len(_FOUND) > 16:
        _FOUND.clear()
    _FOUND[key] = (signature, found)
    return found


def contracts() -> dict:
    from mtstudio.harness import select_tools, tools, view_tools   # noqa: F401  (importing registers them; select_tools: view.select, view.person_selection)
    rows = {}
    for row in tools.schemas(ids=list(VIEW_TOOLS.values())):
        spec = row['function']
        properties = {key: value for key, value in spec['parameters']['properties'].items() if key not in LEFT_OUT}
        rows[spec['name']] = {'label': LABELS[spec['name']], 'description': spec['description'], 'requires': [],
                              'parameters': {'type': 'object', 'properties': properties,
                                             'required': [key for key in spec['parameters']['required'] if key in properties]}}
    return rows


class Eyes:
    """The view state of one chat turn: the last picture's camera, so view_move and view_pick work from it."""

    def __init__(self, root, chat_context: dict):
        self.root, self.chat_context, self.tool_context, self.picture = root, chat_context, None, None

    def _context(self):
        if self.tool_context is None:
            from mtstudio.harness.tools import ToolContext
            context = ToolContext(self.root, project=self.chat_context.get('project'), allow=('read',))
            source = self.chat_context.get('source') or ''
            context.state['draft'] = SimpleNamespace(source_path=self.chat_context['source_path'], source=source, revision=hash(source))
            context.state['client_name'] = 'Chat'
            self.tool_context = context
        return self.tool_context

    def run(self, name: str, arguments: dict) -> dict:
        """The tool's facts. The picture, if the tool drew one, is kept in `self.picture` (a data URL) and not in the result."""
        from mtstudio.harness import select_tools, tools, view_tools   # noqa: F401
        try:
            data = dict(tools.call(VIEW_TOOLS[name], self._context(), arguments)['data'])
        except tools.ToolError as error:
            raise ValueError(f'{error} {getattr(error, "hint", "")}'.strip()) from None
        except Exception as error:   # noqa: BLE001  (a model that does not build must not end the turn)
            raise ValueError(f'The view could not be drawn: {error}'[:400]) from None
        image = data.pop('image', None)
        if image:
            self.picture = f'data:{image["mime"]};base64,{image["base64"]}'
        return data

    def take(self) -> str | None:
        picture, self.picture = self.picture, None
        return picture


# ---- the look after a change (request 40) -------------------------------------------------------------------------------------------
def look_after_setting(value=None) -> str:
    """'auto' (look after a placement change) or 'off', from the value given or MT_CHAT_LOOK_AFTER."""
    import os
    text = str(os.environ.get('MT_CHAT_LOOK_AFTER', '') if value is None else value).strip().lower()
    return 'off' if text in {'off', '0', 'false', 'no', 'never', 'none'} else 'auto'


def wants_look_after(root, project, question: str, skill=None) -> bool:
    """Is the request about shape, position, side or direction, so that its built result is worth one look? Placement and looking words,
    a looking skill routed for it, or the words of check-by-looking. "make it 30 mm" is none of these."""
    question = question or ''
    if LOOK_WORDS.search(question) or PLACE_WORDS.search(question) or looks(skill):
        return True
    from mtstudio.harness import skills
    try:
        found, _ = discover(root, project)
        cue = found.get(LOOK_AFTER_SKILL)
        return bool(cue) and skills.score(cue, question) > 0
    except Exception:   # noqa: BLE001  (a broken skills folder never stops a chat)
        return False


MODULE_LINE = re.compile(r'^\s*module\s+[\w.]+(?:<[^>]*>)?\s+(\w+)\s*;')
SET_LINE = re.compile(r'^\s*(\w+)\.\w+\s*=')


def changed_names(before: str, after: str) -> list:
    """The modules a change added or set, from the lines it brought in (in order, each once)."""
    import difflib
    names = []
    old, new = (before or '').replace('\r\n', '\n').splitlines(), (after or '').replace('\r\n', '\n').splitlines()
    for line in difflib.unified_diff(old, new, lineterm='', n=0):
        if not line.startswith('+') or line.startswith('+++'):
            continue
        for part in line[1:].split(';'):
            found = MODULE_LINE.match(part + ';') or SET_LINE.match(part)
            if found and found.group(1) not in names and found.group(1) not in {'inputs', 'outputs'}:
                names.append(found.group(1))
    return names


def _made_by(mesh: dict) -> set:
    """The module names a body's build went through (its producer and call chain)."""
    words = [str(mesh.get('geometry_id') or ''), str(mesh.get('producer_method_instance_id') or '')]
    for row in (mesh.get('mt_call_chain') or (mesh.get('provenance') or {}).get('mt_call_chain') or []):
        if isinstance(row, dict):
            words.append(str(row.get('instance_path') or ''))
    return {part for word in words for part in word.split('.') if part}


def look_after(root, context: dict, proposed_source: str, names=()) -> dict:
    """One view of the proposed source, built in memory as a draft of the open file's path (the file is never read for it or written):
    framed on the bodies the changed modules made when they can be told apart, else the whole model from iso.
    {'facts': what the view shows (bodies with their boxes in mm, paths, camera), 'picture': data URL or None, 'framed_on': [...]}."""
    from mtstudio.harness import view_render, view_tools
    eyes = Eyes(root, {'project': context.get('project'), 'source_path': context['source_path'], 'source': proposed_source})
    try:
        state = view_tools._scene(eyes._context(), '')
    except Exception as error:   # noqa: BLE001
        raise ValueError(f'The result could not be drawn: {error}'[:400]) from None
    wanted = set(names or ())
    bodies = state['scene']['bodies']
    chosen = [view_render.name_of(m) for m in bodies if wanted & _made_by(m)]
    chosen += [str(p.get('id')) for p in state['scene']['paths'] if p.get('id') and wanted & set(str(p['id']).split('.'))]
    chosen = list(dict.fromkeys(name for name in chosen if name))
    framed = chosen if chosen and len(chosen) < len(bodies) + len(state['scene']['paths']) else []
    arguments = {'side': 'iso', **({'fit': ','.join(framed), 'highlight': ','.join(n for n in framed if n in view_render.names(state['scene'])['bodies']),
                                    'zoom': 0.8} if framed else {})}
    facts = eyes.run('view_look', arguments)
    facts['bodies'] = [{'body': view_render.name_of(m), 'box_mm': [round(v * 1000, 2) for v in m['bounds']]}
                       for m in bodies[:16] if isinstance(m.get('bounds'), (list, tuple)) and len(m['bounds']) == 6]
    facts['changed_modules'] = list(names or ())[:12]
    facts['framed_on'] = framed
    return {'facts': facts, 'picture': eyes.take(), 'framed_on': framed}


def skill_for(root, project, question: str):
    """The best skill for the question, or None. A broken skills folder never stops a chat."""
    return skills_for(root, project, question)[0]


def skills_for(root, project, question: str, edit: bool = False):
    """(skill, also): the skill for the question and, on an edit turn, a second one. An edit turn always carries model-editing, whatever
    its words (2026-12-07: "add another hole at the opposite end" matched no skill, and the Chat wrote a copied primitive cut that would
    have replaced the part by the hole's plug): the skill the question's own words match leads ("round the edges": solid-fillet-edges)
    with model-editing second; with no such skill, model-editing leads with part-modelling second."""
    from mtstudio.harness import skills
    try:
        found, _ = discover(root, project)
        picked = [skill for skill, _ in skills.match(question or '', found, limit=8)]
    except Exception:   # noqa: BLE001
        return None, None
    if edit and 'model-editing' in found:
        own = [skill for skill in picked if skill.name != 'model-editing' and skills.score(skill, question or '') > 0]   # matched by its own words
        if own:
            return own[0], found['model-editing']
        return found['model-editing'], found.get('part-modelling')
    return (picked[0] if picked else None), None


def named(root, project, name):
    """The skill the person named (/<skill> <task> in the Chat), or None when there is none of that name."""
    if not name:
        return None
    from mtstudio.harness import skills
    try:
        found, _ = discover(root, project)
    except Exception:   # noqa: BLE001
        return None
    return found.get(str(name))


def short_form(root, project) -> str:
    """The few lines of working-with-the-designer for every change and build turn ('' when that skill or its short form is missing)."""
    from mtstudio.harness import skills
    try:
        found, _ = discover(root, project)
    except Exception:   # noqa: BLE001  (a broken skills folder never stops a chat)
        return ''
    return skills.short_form(found)


def build_notes(root, project, question: str) -> str:
    """For planning a new part (the part spec, chat/guided.py): the short form, then the method sections of the skill the request's words
    fit, while they fit NOTES_CAP. No worked example: the spec is JSON, not MT, and an MT example there is copied as MT."""
    short = short_form(root, project)
    skill, _ = skills_for(root, project, question)
    text = f'\n\n{short}' if short else ''
    if skill is None:
        return text
    head = (f'\n\nHow an engineer builds this kind of part (skill "{skill.name}"): use it to choose the features, their order, the planes '
            f'and which sizes are given or assumed. Tools and MT syntax it names do not apply here: still answer with the spec JSON.\n')
    if len(text) + len(head) >= NOTES_CAP:
        return text
    text += head
    for section in re.split(r'\n(?=#{1,3} )', skill.body.strip()):
        if len(text) + len(section) + 2 > NOTES_CAP:
            continue
        text += section.strip() + '\n\n'
    return text.rstrip()


def looks(skill) -> bool:
    return bool(skill) and any(tool.startswith('view.') for tool in skill.tools)


def notes_short(skill, also=None, short: str = '') -> str:
    """A change turn's skill notes in their short form (audit CS-019): the short form of working-with-the-designer and one line per skill
    (name and description); the bodies and worked examples come with read_skill when the model asks. The whole notes were up to 9,000
    characters of the change prompt on every call of the turn."""
    lead = f'\n\n{short}' if short else ''
    lines = [f'- {row.name}: {row.description}' for row in (skill, also) if row is not None and (row is skill or row.name != skill.name)]
    return (lead + '\n\nSkills for this change (their how-to and a worked example come with read_skill and the name: read one before writing '
            'a change of a kind you are unsure of):\n' + '\n'.join(lines))


def notes(skill, question: str = '', also=None, short: str = '') -> str:
    """The skill's how-to for the instructions, with the worked example nearest the question when it fits, then (an edit turn) the
    sections of the part's own skill while they fit NOTES_CAP. `short` (the short form of working-with-the-designer) goes first, inside
    the cap."""
    from mtstudio.harness import skills
    lead = f'\n\n{short}' if short else ''
    text = (lead + f'\n\nHow-to notes for this kind of task (skill "{skill.name}"). A tool they name that you are not offered does not apply '
            f'here, and a change is still written the way these instructions say.\n{skill.body.strip()}')[:NOTES_CAP]
    chosen = skills.best_example(skill, question)
    if chosen is not None:
        example = f'\n\nA worked example ({chosen.name}):\n{chosen.text()}'
        if len(text) + len(example) <= NOTES_CAP:
            text += example
    if also is not None and also.name != skill.name:
        head = f'\n\nFor this kind of part (skill "{also.name}"):\n'
        if len(text) + len(head) < NOTES_CAP:
            text += head
            for section in re.split(r'\n(?=#{1,3} )', also.body.strip()):
                if len(text) + len(section) + 2 > NOTES_CAP:
                    continue
                text += section.strip() + '\n\n'
    return text.rstrip()
