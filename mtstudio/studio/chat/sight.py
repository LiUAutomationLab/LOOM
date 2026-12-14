"""The Chat's eyes and how-to notes: the view tools (docs/harness/24) and the skills (`skills/`), as the other agents have them.

    view tools   view_look, view_move, view_pick, view_from_window on the open model (the unsaved draft included). The facts go back as
                 the tool result; the picture goes to a model that reads images, as one message that only the newest picture stays in.
                 With Follow agent on, the person's window shows each view the Chat takes. Nothing is changed.
    skills       the skill whose `when` words fit the question has its how-to (and first example, when short) put in the instructions.

Both are offered only when the question calls for them: a model given every tool for every question is confused by them.
"""
from __future__ import annotations

import re
from types import SimpleNamespace

VIEW_TOOLS = {'view_look': 'view.look', 'view_move': 'view.move', 'view_pick': 'view.pick', 'view_from_window': 'view.from_window'}
LABELS = {'view_look': 'Looking at the model', 'view_move': 'Moving the view', 'view_pick': 'Picking in the view',
          'view_from_window': 'Looking at your view'}
LEFT_OUT = {'source_path', 'width', 'height', 'paths', 'section_flip'}   # the Chat looks at the open model only, at one picture size
LOOK_WORDS = re.compile(r'\b(look|looks|looking|picture|visib\w+|view|cut ?away|section view|cross[- ]section|inside|which side|which way|'
                        r'wrong side|do you see|can you see|what you see|i am looking|i\'m looking|this face|this edge|this side|show me the|'
                        r'(left|right|top|bottom|front|back|rear|upper|lower|under) ?side|on (the )?(top|bottom|left|right|front|back)|underneath|facing|'
                        r'opposite|other end|far end|near end|either end|each end|next to|beside|in the middle|centre of|center of|where is|where are)\b', re.I)   # placement words (2026-12-07): "another hole at the opposite end" placed the hole by numbers alone
NOTES_CAP = 9000   # characters of skill text in the instructions: model-editing and the part's own skill both fit an edit turn

PROMPT = """
You can look at the open model with view_look, then view_move and view_pick. Look when the question is about shape, position,
side or direction; say what you saw using the names and numbers the tool returned. The pictures show the model as it is now,
not a change you propose. Each view you take is also shown in the person's 3D view while you answer (the window follows your
camera, highlights and sections), so when they ask you to turn, zoom or show something, do it with view_move: do not tell them you
cannot move their view. To keep their view following you after this answer, they turn on Follow agent (the eye button in the 3D
view's toolbar). The view tools never change the model: turning the part itself in the file is a change you propose."""
NO_PICTURE = ' You cannot see images: use the facts view_look returns (bodies in view, paths, sizes), and do not describe a picture.'


def contracts() -> dict:
    from mtstudio.harness import tools, view_tools   # noqa: F401  (importing view_tools registers them)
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
        from mtstudio.harness import tools, view_tools   # noqa: F401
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
        found, _ = skills.discover(root, project)
        picked = [skill for skill, _ in skills.match(question or '', found, limit=8)]
    except Exception:   # noqa: BLE001
        return None, None
    if edit and 'model-editing' in found:
        own = [skill for skill in picked if skill.name != 'model-editing' and skills.score(skill, question or '') > 0]   # matched by its own words
        if own:
            return own[0], found['model-editing']
        return found['model-editing'], found.get('part-modelling')
    return (picked[0] if picked else None), None


def looks(skill) -> bool:
    return bool(skill) and any(tool.startswith('view.') for tool in skill.tools)


def notes(skill, question: str = '', also=None) -> str:
    """The skill's how-to for the instructions, with the worked example nearest the question when it fits, then (an edit turn) the
    sections of the part's own skill while they fit NOTES_CAP."""
    from mtstudio.harness import skills
    text = (f'\n\nHow-to notes for this kind of task (skill "{skill.name}"). A tool they name that you are not offered does not apply '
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
