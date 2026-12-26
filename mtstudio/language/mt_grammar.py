"""The MT model language's statements, written once as data: where each form stands, how it is written, what it means and a line
that the parser reads (user, 2026-12-10: "one grammar table like sketch_grammar.py" for models and assemblies).

The sketch language has mtstudio/kernel/sketch_grammar.py; this is the same idea for the language a model, a class or an assembly is
written in. The parser (mt_descriptor.py) stays the one judge of what is valid: this table holds no second parser. Each form carries
an example, and `parses(form)` puts it in a minimal file where it belongs and asks the parser (tests/test_mt_grammar.py holds every
example to that, and every keyword of mt_lexicon.KEYWORDS to a form or a stated reason).

Readers:
- mt_reference (harness/reference_tools.py) gives a model the exact form and an example of a statement instead of a guess;
- `check(text, section)` says whether a line the parser refuses is near a form, and writes the form and its example in the answer;
- docs/architecture/MT_STATEMENTS.md is written from `reference()` (tools/gen_mt_statements.py).

What a module takes (its inputs, types, defaults, ranges) is not here: that is each class's own contract (harness/class_schema.py,
read from the class file and its .knowledge file). Assemblies are written with the same statements; their vocabulary is the classes
under Geometry.Assembly, so the assembly forms below are the usual statements with a pointer to their class.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

SECTIONS = ('file', 'descriptor', 'naturalLanguage', 'methodSignature', 'configuration', 'algorithm', 'expression', 'assembly')


@dataclass(frozen=True)
class Form:
    head: str          # the word a line starts with ('binding' for name.port = ...), the key models and the editor look it up by
    section: str       # where it is written (SECTIONS); 'expression' is a value on the right of =, 'assembly' an idiom of the steps
    pattern: str       # how it is written: literal words and punctuation, <slot> for what you fill in, [ ] optional, | a choice
    meaning: str       # one line, said to people and models
    example: str       # a line written in the form, which the parser reads where the form stands
    see: str = ''      # where more is: a class (mt_describe_class), a doc section, a module


FORMS: list[Form] = [
    # ---- the file --------------------------------------------------------------------------------------------------------------
    Form('MT', 'file', 'MT <Name> [extends <Class>] { <sections> }', 'a model or class file: its name, the class it extends if any, '
         'then its sections in order (descriptor, about, outputs, parameters, steps)',
         'MT Bracket {\n  descriptor { version "0.1"; }\n  steps { }\n}', 'docs/architecture/MT_GRAMMAR.md#file'),
    Form('use', 'file', 'use <Namespace>.*; | use <Class>;', 'before MT: lets the file name classes by their short name: '
         'every class of a Standard Library folder (.*), or one class by its full name (the way for a class of your own)',
         'use Geometry.Solids.*;\nMT Bracket {\n  steps { }\n}'),
    # ---- descriptor ------------------------------------------------------------------------------------------------------------
    Form('version', 'descriptor', 'version "<text>";', 'the file\'s version', 'version "0.1";'),
    Form('usage', 'descriptor', 'usage Template | Instance;', 'Template: a class others use; Instance: a model built as it is', 'usage Instance;'),
    Form('role', 'descriptor', 'role Part | Assembly | Document | Declaration | Interface;', 'what kind of file this is '
         '(a statement of intent, the build does not need it)', 'role Assembly;', 'docs/architecture/MT_GRAMMAR.md#the-role-line'),
    Form('skeleton', 'descriptor', 'skeleton true;', 'a part of planes and sketches other parts are placed on: an assembly shows it and does not count it', 'skeleton true;',
         'mtstudio/studio/layout_parts.py'),
    # ---- about -------------------------------------------------------------------------------------------------------
    Form('summary', 'naturalLanguage', 'summary "<text>";', 'what the model or class is, in a sentence or two', 'summary "An L bracket with two holes.";'),
    Form('useWhen', 'naturalLanguage', 'useWhen "<text>";', 'when to pick this class (the class finder reads it)', 'useWhen "Use it to hold a shelf.";'),
    # ---- outputs -------------------------------------------------------------------------------------------------------
    Form('output', 'methodSignature', 'output <Type> <name> [source <reference>];', 'what the model gives out: a type, a name, and the '
         'module port it comes from (source steps.<module>.<port>)', 'output Solid plate source steps.base.solid;'),
    Form('value', 'methodSignature', 'value <Type> <name> [source <reference>] [optional];', 'an input of a class written in its '
         'signature, not as a parameter', 'value Length width;'),
    Form('input', 'methodSignature', 'input <Type> <name> cardinality [<m>, <n> | *];', 'an input that takes several items, with how many',
         'input Solid parts cardinality [1, *];'),
    # ---- configuration ---------------------------------------------------------------------------------------------------------
    Form('parameter', 'configuration', 'parameter <Type> <name> [domain [<low>, <high>]] [tolerance "<text>"] default <expression> | required | optional;',
         'a named value a person or an agent may change (a global variable): its type, its range and its default',
         'parameter Length height domain [10 mm, 200 mm] default 40 mm;'),
    Form('parameter', 'configuration', 'parameter Length <name> tolerance "<text>" default <expression>;',
         'a size with a tolerance: an ISO 286 class (H7, g6), +/-0.1, +0.2 -0.1, 59.9..60.1, min, max or basic. The drawing, the stack-up and the STEP file read it',
         'parameter Length bore tolerance "H7" default 20 mm;'),
    Form('parameter', 'configuration', 'parameter <Type> <name> required unless <other>;', 'required unless the other input is bound',
         'parameter Solid solid required unless solids;'),
    Form('parameter', 'configuration', 'parameter Integer <name> [domain [<low>, <high>]] default <whole number>;',
         'a count (teeth, holes, copies): an Integer parameter; a sketch pattern reads it through the sketch\'s counts list (%0)',
         'parameter Integer teeth domain [2, 200] default 10;', 'docs/architecture/MT_SKETCH_LANGUAGE.md'),
    # ---- algorithm -------------------------------------------------------------------------------------------------------------
    Form('module', 'algorithm', 'module <Class> <name>;', 'a step: one use of a class, named so other steps can read its outputs '
         '(<name>.<port>)', 'module Geometry.Solids.Box plate;', 'mt_describe_class <Class>'),
    Form('module', 'algorithm', 'module <Class> <name>(<input>: <expression>, ...);', 'a step with its inputs written on the same line '
         '(the same as one binding per input)', 'module Geometry.Solids.Box plate(corner: [0, 0, 0] mm, sizeX: 40 mm, sizeY: 20 mm, sizeZ: 5 mm);'),
    Form('binding', 'algorithm', '<module>.<input> = <expression>;', 'give one input of a step its value; an input not bound takes the '
         'class default', 'base.sizeX = 40 mm;'),
    Form('binding', 'algorithm', '<module>.placeDx | placeDy | placeDz | placeAngle = <expression>;', 'move what a step makes (its solids, '
         'and its points, planes and lines with them): turned placeAngle about world Z, then shifted (place bindings, any class with a Solid output)', 'base.placeDz = 5 mm;',
         'docs/architecture/MT_GRAMMAR.md#statements'),
    Form('let', 'algorithm', 'let <Type> <name> = <expression>;', 'a named value worked out once and read by name in the steps after; '
         'let lines run in the order they are written, so one may read only lets above it',
         'let Length half = inputs.width / 2;'),
    Form('check', 'algorithm', 'check <expression>;', 'a condition the model must meet; the build fails, saying so, when it is false',
         'check inputs.width > 10 mm;'),
    Form('check', 'algorithm', 'check <expression>, "<message>";', 'the same, with the words the build says when it is false',
         'check inputs.width > 10 mm, "the plate is too narrow for its hole";'),
    Form('for', 'algorithm', 'for each <name> in <expression> { <statements> }', 'repeat the statements for each item (range(n) for '
         'a count); modules made inside are one per pass', 'for each i in range(3) {\n  module Geometry.Solids.Box tile;\n  tile.corner = [i * 60 mm, 0 mm, 0 mm];\n  tile.sizeX = 10 mm + i * 5 mm;\n  tile.sizeY = 20 mm;\n  tile.sizeZ = 5 mm;\n}'),
    Form('if', 'algorithm', 'if <expression> { <statements> } [else { <statements> }]', 'statements that run only when the condition holds',
         'if inputs.width > 50 mm {\n  module Geometry.Solids.Box rib;\n  rib.corner = [0, 0, 0] mm;\n  rib.sizeX = 40 mm;\n  rib.sizeY = 5 mm;\n  rib.sizeZ = 20 mm;\n} else {\n  module Geometry.Solids.Box pad;\n  pad.corner = [0, 0, 0] mm;\n  pad.sizeX = 20 mm;\n  pad.sizeY = 20 mm;\n  pad.sizeZ = 5 mm;\n}'),
    Form('if', 'algorithm', 'if <expression> { <statements> } else if <expression> { <statements> } [else { <statements> }]', 'one of '
         'several cases: the first condition that holds runs', 'if inputs.width > 80 mm {\n  module Geometry.Solids.Box wide;\n  wide.corner = [0, 0, 0] mm;\n  wide.sizeX = 80 mm;\n  wide.sizeY = 5 mm;\n  wide.sizeZ = 20 mm;\n} else if inputs.width > 40 mm {\n  module Geometry.Solids.Box middle;\n  middle.corner = [0, 0, 0] mm;\n  middle.sizeX = 40 mm;\n  middle.sizeY = 5 mm;\n  middle.sizeZ = 20 mm;\n}'),
    Form('append', 'algorithm', 'append <expression> to <list name>;', 'add an item to a list made with let (inside a loop)',
         'let List<Solid> parts = [];\nfor each i in range(2) {\n  module Geometry.Solids.Box tile;\n  tile.corner = [i * 60 mm, 0 mm, 0 mm];\n  tile.sizeX = 40 mm;\n  tile.sizeY = 20 mm;\n  tile.sizeZ = 5 mm;\n  append tile.solid to parts;\n}'),
    Form('operation', 'file', 'steps { operation <kernelOperation>; [arguments { <input> = <expression>; }] }', 'the whole '
         'algorithm of a primitive class: the kernel operation it calls (library classes only)',
         'MT Block {\n  outputs { output Solid solid; }\n  parameters { parameter Point corner required; }\n'
         '  steps { operation box; }\n}'),
    # ---- expressions -----------------------------------------------------------------------------------------------------------
    Form('number', 'expression', '<number> [<unit>]', 'a value: a length with mm, cm, m, in or ft; an angle with deg or rad; a bare '
         'number is a count or a ratio (a length needs its unit)', '12.5 mm'),
    Form('inputs', 'expression', 'inputs.<parameter>', 'the value of a parameter', 'inputs.width'),
    Form('reference', 'expression', '<module>.<output>', 'an output of a step (a solid, a plane, a point, a profile)', 'base.solid'),
    Form('reference', 'expression', '<sketch>.points.<name> | .lines.<name> | .sizes.<name>', 'a point, a line or a named driven size of a sketch, by its name in the sketch; '
         'a name stays when a number in a list moves on. A sketch a part gives out (output Plane) is read as <part>.<output>.points.<name>', 'layout.points.pivot', 'mtstudio/language/mt_sketch_names.py'),
    Form('list', 'expression', '[<expression>, ...] [<unit>]', 'a list; a unit after it applies to every number in it', '[0, 10, 20] mm'),
    Form('list', 'expression', '[<name> = <expression>, ...]', 'a sketch\'s sizes by name: its statements use the name, a later entry can read an earlier one, '
         'and another step reads <sketch>.sizes.<name>', '[width = 80 mm, half = width / 2]', 'mtstudio/language/mt_named_sizes.py'),
    Form('list', 'expression', '[<expression> for <name> in <expression>]', 'a list made item by item', '[i * 10 mm for i in range(4)]'),
    Form('if', 'expression', 'if <condition> then <expression> else <expression>', 'one value or another', 'if inputs.width > 50 mm then 5 mm else 3 mm'),
    Form('call', 'expression', '<function>(<expression>, ...)', 'a function: sqrt, min, max, abs, sin, cos, range, count (how many in a list) ...; '
         'floor, ceil and round take a plain number and give a whole one: range(floor(inputs.width / (20 mm))), ceil(w / 1 mm) * 1 mm '
         '(mtstudio/language/mt_math.py)', 'max(inputs.width / 4, 3 mm)', 'mtstudio/language/mt_math.py'),
    Form('call', 'expression', 'concat(<expression>, ...) | flatten(<expression>)', 'lists joined into one, in order (a single value may stand in '
         'for a list of one); flatten makes a list of lists one list. + adds numbers and joins text, not lists', 'concat(frame.parts, [lid.solid], bolts)',
         'mtstudio/language/mt_compute.py'),
    Form('call', 'expression', 'solidsOf(<module>[, "<start>"[, "<start to leave out>"]])', 'every solid a module gives, each Solid and List<Solid> '
         'output in the order it declares them, as one list: an assembly\'s parts, or a product that is not an assembly. With names: only '
         'the outputs whose name starts so, and not those that start with the second', 'solidsOf(wingbeam, "", "Fastener")', 'mtstudio/language/mt_compute.py'),
    Form('comparison', 'expression', '<expression> == | != | < | <= | > | >= <expression>', 'true or false; both sides have the same unit, and values '
         'that agree to one part in 1e9 are equal (300 mm == 100 mm + 200 mm)', 'inputs.width >= 50 mm'),
    Form('arithmetic', 'expression', '<expression> + | - | * | / | % <expression>', 'arithmetic with units: + and - need the same '
         'dimension (w + 5 mm, not w + 5); * and / by a plain number keep it', '2 * inputs.margin + (inputs.count - 1) * inputs.pitch'),
    Form('text', 'expression', '"<text>"', 'text, such as a plane orientation or a material name', '"XY"'),
    # ---- assembly idioms (the same statements; the vocabulary is the classes) ---------------------------------------------------
    Form('component', 'assembly', 'module Geometry.Assembly.Component <name>; <name>.solids = [...]; <name>.name = "<text>";',
         'a part of an assembly: its solids and the name it is listed by (grounded = true for the one that stays put)',
         'module Geometry.Assembly.Component board;\nboard.solids = [base.solid];\nboard.name = "Board";\nboard.grounded = true;',
         'mt_describe_class Geometry.Assembly.Component'),
    Form('frame', 'assembly', 'module Geometry.Joints.JointOrigin <name>; <name>.solid = <part>.parts[0]; <name>.at = <point>; '
         '<name>.name = "<frame>";', 'a named frame on a part (a seat, a foot, a hole centre) that a joint mates to',
         'module Geometry.Joints.JointOrigin seat;\nseat.solid = board.parts[0];\nseat.at = corner.point;\nseat.name = "seat";',
         'mt_describe_class Geometry.Joints.JointOrigin'),
    # ---- mates as one line (mt_mate_lines.py) ------------------------------------------------------------------------------------
    Form('weld', 'assembly', 'weld <part> to <part> [size <length>] [process <text>] [as <name>];', 'two parts held together for good, with a fillet weld along every edge where they touch. It moves no part: the mates put them in place, before or after this line. The beads are <name>.beads, a list of solids, drawn when an output gives them', 'weld pin to base size 3 mm;'),
    Form('fix', 'assembly', 'fix <part>.<face> on | in <part>.<face> [turn <angle>] [by <length>] [flipped] [as <name>];', 'a part fastened to another one, face to face: on puts two flat faces against each other, in lines up two round ones. A face is named by its side (top, bottom, front, back, left, right, round, wall), with the step that made it when a side is not enough (bracket.rib.top), or by the name of a joint origin. After it the first part is where the mate puts it, wherever the file reads it', 'fix pin.bottom on base.top turn 90 deg;'),
    Form('fix', 'assembly', '<part>.<face> near (<x>, <y>, <z>)', 'which face or which point of it is meant, in the own coordinates of that part: when a name fits several faces, or the part must stand away from the middle of the face', 'fix pin.bottom on base.top near (10 mm, 5 mm, 4 mm);'),
    Form('hinge', 'assembly', 'hinge <part>.<face> in | on <part>.<face> [turn <angle>] [from <angle> to <angle>] [flipped] [as <name>];', 'a part that turns about the line through both faces; from and to are its stops. Give turn a parameter to drive it', 'hinge pin.round in base.hole turn inputs.open from 0 deg to 110 deg;'),
    Form('slide', 'assembly', 'slide <part>.<face> on | in <part>.<face> [along <edge> | x | y | z] [by <length>] [from <length> to <length>] [flipped] [as <name>];', 'a part that slides: on a flat face along an edge of it (base.edge(top, front)) or an axis, or in a round one along its line', 'slide pin.bottom on base.top along base.edge(top, front) by 20 mm from 0 mm to 60 mm;'),
    Form('mate', 'assembly', 'mate <part>.<face> on | in <part>.<face> [by <length>] [flipped] [as <name>];', 'two faces put together and no more: the part may still slide or turn. Several mates on one part hold together. on: flat against flat, by is the gap; in: round in round. The second face may be a plane or a line of the assembly', 'mate pin.bottom on base.top by 2 mm;\nmate pin.round in base.hole;'),
    Form('mate', 'assembly', 'mate <part>.<face> flush with | tangent to | parallel to | square to | at <angle> to <part>.<face> [flipped] [as <name>];', 'the other ways two faces meet: flush (facing the same way), touching a round face, parallel, at right angles, or at an angle', 'mate pin.top flush with base.top;'),
    Form('mate', 'assembly', 'module Geometry.Joints.OriginJoint <name>; <name>.solid = <frame module>.solid; <name>.origin = "<frame>"; '
         '<name>.parent = <frame module>.solid; <name>.parentOrigin = "<frame>";', 'one part\'s frame mated onto a frame of another, '
         'so it follows that part (skill assembly-mating; other joints: mt_reference topic="joint" kind="class")',
         'module Geometry.Joints.OriginJoint pinInHole;\npinInHole.solid = foot.solid;\npinInHole.origin = "foot";\n'
         'pinInHole.parent = seat.solid;\npinInHole.parentOrigin = "seat";', 'mt_describe_class Geometry.Joints.OriginJoint'),
    Form('place', 'assembly', '<module>.placeDx = ...; <module>.placeAngle = ...;', 'a part placed by moving it, without a mate',
         'cup.placeDx = 100 mm;\ncup.placeAngle = 90 deg;', 'docs/architecture/MT_GRAMMAR.md#statements'),
]

# Keywords of mt_lexicon.KEYWORDS that start no line of their own, each with where it is written (tests hold every keyword to a
# form head or a reason here, so a new word added to the lexicon cannot go untaught).
PART_OF = {
    'values': 'only in files from before 2026-12-14 (`values configuration;`); every parameter is an input', 'extends': 'MT <Name> extends <Class>', 'source': 'output ... source <reference>', 'optional': 'parameter ... optional',
    'required': 'parameter ... required', 'domain': 'parameter ... domain [low, high]', 'tolerance': 'parameter ... tolerance "<text>" default <expression>', 'default': 'parameter ... default <expression>',
    'cardinality': 'input ... cardinality [m, n]', 'each': 'for each', 'in': 'for each <name> in', 'to': 'append ... to',
    'then': 'if ... then ... else', 'else': 'if ... else', 'not': 'not <condition>', 'and': '<condition> and <condition>',
    'or': '<condition> or <condition>', 'arguments': 'operation ... arguments { }',
    'map': 'only in the older geometry block; in steps write for each', 'derived': 'a Declaration\'s parameters (checked, never built)',
    'expose': 'a Declaration\'s engineering block', 'require': 'a Declaration\'s engineering block', 'interface': 'a Declaration\'s engineering block',
    'as': 'a Declaration\'s engineering block', 'static': 'methodSignature of a class with a typed Method contract (rare)', 'place': 'the diagram section (mt_diagram_annotations.py)', 'copy': 'the diagram section',
    'chain': 'the diagram section',
}

BY_HEAD: dict[str, list[Form]] = {}
for _form in FORMS:
    BY_HEAD.setdefault(_form.head, []).append(_form)

_PROBE = '''MT GrammarProbe {{
  descriptor {{ {descriptor} }}
  about {{ {natural} }}
  outputs {{
    output Solid solid source steps.base.solid;
    {signature}
  }}
  parameters {{
    parameter Length width default 40 mm;
    parameter Length margin default 6 mm;
    parameter Length pitch default 8 mm;
    parameter Integer count default 10;
    {configuration}
  }}
  steps {{
    module Geometry.Solids.Box base;
    module Geometry.Solids.Box pin;
    module Kitchen.Cup cup;
    {algorithm}
  }}
}}
'''


def placed(text: str, section: str) -> str:
    """The text in a minimal file where its section stands (an expression as the value of a binding), for the parser to read."""
    if section == 'file':
        return text
    slots = {'descriptor': '', 'natural': '', 'signature': '', 'configuration': '', 'algorithm': ''}
    key = {'descriptor': 'descriptor', 'naturalLanguage': 'natural', 'methodSignature': 'signature', 'configuration': 'configuration',
           'algorithm': 'algorithm', 'assembly': 'algorithm', 'expression': 'algorithm'}[section]
    slots[key] = f'base.sizeX = {text};' if section == 'expression' else text
    return _PROBE.format(**slots)


def parse_error(text: str, section: str) -> str:
    """The parser's word on the text where it stands: '' when it reads it, else its message."""
    from mtstudio.language.mt_descriptor import DescriptorError, Parser
    whole = placed(text, section)
    try:
        Parser(whole).parse()
    except (DescriptorError, ValueError) as error:
        first = text.strip().splitlines()[0] if text.strip() else ''
        shift = whole[:whole.find(first)].count('\n') if first and section != 'file' and first in whole else 0   # the probe's lines before the text
        return re.sub(r'Line (\d+)', lambda found: f'Line {max(1, int(found.group(1)) - shift)}', str(error)) if shift else str(error)
    return ''


def parses(form: Form) -> bool:
    return not parse_error(form.example, form.section)


def head_of(text: str) -> str:
    """The form head a line is written in: its first word, or 'binding' for name.port = ..."""
    stripped = text.strip()
    if re.match(r'^[A-Za-z_]\w*\.[A-Za-z_]\w*\s*=', stripped):
        return 'binding'
    word = re.match(r'^[A-Za-z_]\w*', stripped)
    return word.group(0) if word else ''


def forms_for(head: str, section: str | None = None) -> list[Form]:
    return [form for form in BY_HEAD.get(head, []) if section is None or form.section == section or
            (section == 'algorithm' and form.section == 'assembly')]


def check(text: str, section: str = 'algorithm') -> dict:
    """Whether the parser reads the line where it stands; when it does not, the forms of its first word with an example each, so the
    answer says what to write instead of only "Unsupported MT token"."""
    error = parse_error(text, section)
    if not error:
        return {'ok': True}
    found, lines = re.search(r'Line (\d+)', error), text.strip().splitlines()
    refused = lines[int(found.group(1)) - 1] if found and 0 < int(found.group(1)) <= len(lines) else text   # the line the parser stopped on
    head = head_of(refused) or head_of(text)
    forms = forms_for(head, section) or forms_for(head) or [form for form in FORMS if form.section == section][:6]
    return {'ok': False, 'error': error, 'head': head,
            'forms': [{'pattern': form.pattern, 'meaning': form.meaning, 'example': form.example, 'section': form.section} for form in forms]}


def hint(text: str, section: str = 'algorithm') -> str:
    """check() as one sentence for an error message ('' when the line reads)."""
    answer = check(text, section)
    if answer['ok']:
        return ''
    return 'Write it as ' + '; or '.join(f'{row["pattern"]} (e.g. {row["example"].splitlines()[0]})' for row in answer['forms'][:3]) + '.'


def reference() -> str:
    """The forms as Markdown (docs/architecture/MT_STATEMENTS.md), section by section."""
    lines = ['# MT statements, form by form', '',
             'Written by tools/gen_mt_statements.py from mtstudio/language/mt_grammar.py; do not edit by hand. The full grammar (tokens,',
             'expressions, units, compatibility forms) is [MT_GRAMMAR.md](MT_GRAMMAR.md); every example below is read by the parser',
             '(tests/test_mt_grammar.py). What each class takes is its own contract: `mt_describe_class <Class>`.', '']
    for section in SECTIONS:
        rows = [form for form in FORMS if form.section == section]
        if not rows:
            continue
        lines += [f'## {section}', '', '| Form | Meaning | Example |', '|---|---|---|']
        for form in rows:
            example = form.example.replace('\n', ' ').replace('|', '\\|')
            lines.append(f'| `{form.pattern.replace("|", chr(92) + "|")}` | {form.meaning} | `{example}` |')
        lines.append('')
    return '\n'.join(lines)


def forms_text(head: str, limit: int = 3) -> str:
    forms = forms_for(head)[:limit]
    return '; or '.join(f'{form.pattern} (e.g. {form.example.splitlines()[0]})' for form in forms)


def explain(source: str, message: str) -> str:
    """For a parser error on a file: the form of the refused line's first word, with an example, so the message says what to write."""
    found = re.search(r'Line (\d+)', message)
    lines = source.splitlines()
    if not found or not 0 < int(found.group(1)) <= len(lines):
        return ''
    text = forms_text(head_of(lines[int(found.group(1)) - 1]))
    return f'Write it as {text}.' if text else ''
