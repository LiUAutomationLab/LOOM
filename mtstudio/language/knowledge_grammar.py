"""The knowledge languages' statements, written once (user, 2026-12-10: one grammar table per language, like sketch_grammar.py).

Two small languages, one list each:
  FORMS        the `knowledge { }` section of a model or class: product knowledge (notes, flags, definitions, rationale, warnings ...),
               read by mtstudio/knowledge_objects/parser.py; a statement is `<kind> <id> ["statement"] [= value] <clauses> ;`.
  CLASS_FACTS  what a class says about itself for agents and the finder, in its `.knowledge` file (`knowledge <Class> { ... }`) or its
               about block: returns, effects, works, notFor, input meanings, input rules, mating facts, how it shows.
               Read by mtstudio/harness/class_facts.py (and studio/class_presentation.py for `shows`).
Each example is held to its reader by tests/test_mt_grammar.py; the design is in docs/architecture/MT_KNOWLEDGE_OBJECTS.md."""
from __future__ import annotations

from dataclasses import dataclass

from mtstudio.knowledge_objects import kinds as _kinds
from mtstudio.knowledge_objects.parser import CLAUSES, LINK_CLAUSES


@dataclass(frozen=True)
class Form:
    head: str
    pattern: str
    meaning: str
    example: str


F = Form
FORMS: list[Form] = [
    F('statement', '<kind> <id> ["<statement>"] [= <value>] <clauses> ;', 'one piece of product knowledge; the kinds are '
      + ', '.join(_kinds.STARTER) + ' (a project may declare more)', 'note PN-8 "Fastener installation per BST-4314.";'),
    F('know', 'know <id> <kind> ["<statement>"] <clauses> ;', 'the same, with the kind written after the id (any declared kind)',
      'know R-1 rationale "Wall 3 mm keeps the mass down.";'),
    F('notes', 'notes "<ID@REV>";', 'a shared set of notes held as a document, all of which apply', 'notes "BR-STANDARD-NOTES@C";'),
    F('definition', 'definition <name> = <value> [allowed <value>, ...] ;', 'a typed fact about the part (a definition or classification needs '
      'a value)', 'definition strengthCriticality = "Not Applicable" allowed "Applicable", "Not Applicable";'),
    # ---- clauses, after the statement
    F('onto', 'onto <name>[, <name>] | onto <step>.solid[<face selector>]', 'what the knowledge is on: a feature, a hole group, faces a '
      'selector names (a flag needs it)', 'flag FL-6 "Countersink fastener holes." onto Holes.Fastener;'),
    F('governedBy', ' | '.join(LINK_CLAUSES) + ' <reference>[, <reference>]', 'links to what governs, derives, relates to, supersedes or '
      'overrides it: another id or a "DOC@REV" string', 'note PN-9 "Seal per spec." governedBy "BST-4314@D";'),
    F('applies', 'applies when <Model>.<parameter> <op> <value> | applies when "<sentence>"', 'it holds only then; several may be written',
      'note PN-10 "Use a washer." applies when Plate.thickness < 2 mm;'),
    F('source', 'source ' + '|'.join(_kinds.HOW) + ' [author "<who>"] [recorded "<when>"] [transcript "<text>"]', 'how it came in and from whom',
      'note PN-11 "Deburr the slot." source spoken author "fitter" recorded "2026-12-10";'),
    F('review', 'review ' + '|'.join(_kinds.REVIEW) + ' | status ' + '|'.join(_kinds.STATUS), 'whether a person has checked it, and whether it '
      'is in force', 'note PN-12 "Imported note." review extracted status draft;'),
    F('category', 'category <word>[, <word>]', 'the questions it answers (safety, sealing, inspection ...)', 'warning W-1 "Sharp edges." category safety;'),
    F('set', 'set <field> <value>[, <field> <value>]', "values of the kind's own fields (a joint's standardPart, a warning's severity ...)",
      'warning W-2 "Heavy part: lift with two." set severity "caution";'),
    F('unresolved', 'unresolved "<what an importer could not carry over>"', 'what was lost on import, as text; several may be written',
      'note PN-13 "From the old system." unresolved "target face not found";'),
]

CLASS_FACTS: list[Form] = [
    F('summary', 'summary "<one sentence>";', 'what the class makes or does', 'summary "A box from three sizes.";'),
    F('useWhen', 'useWhen "<when to pick it>";', 'when a person or agent should pick this class', 'useWhen "a rectangular block or plate";'),
    F('aliases', 'aliases { "<other word>"; ... }', 'other words people use for it: the class finder reads them', 'aliases { "block"; "cuboid"; }'),
    F('concepts', 'concepts { <Concept.Name>; ... }', 'the concepts it belongs to', 'concepts { Geometry.Solid; }'),
    F('source', 'source "<who wrote these facts, and when>";', 'whether a person or a model drafted the facts', 'source "typed by a person, 2026-12-10";'),
    F('returns', 'returns "new|changed";', 'new: a body of its own; changed: the solid it is given, changed (not a cutter: use its output as the part)',
      'returns "changed";'),
    F('effects', 'effects "volume up|down|same|changes|positive[, bodies one|same|any][, holes more]";', 'what it does to the part, which '
      'the harness checks after the step', 'effects "volume down, bodies same, holes more";'),
    F('works', 'works "<how it works, in one line>";', 'its direction and way of working, for an agent choosing inputs',
      'works "cuts down from the top face at x, y";'),
    F('notFor', 'notFor "<when it is the wrong tool>: <what to use instead>";', 'a misuse and the class to use instead',
      'notFor "a STEP file: use ImportStep";'),
    F('input', 'input <name> "<what it means>";', 'what one input means', 'input z "the height of the top face at x, y";'),
    F('needs', 'needs "[<input>=<value>|always]: <input> [| <input>], ...";', 'inputs that must be given (when another has a value); a | b is a choice',
      'needs "direction=face: solid, at";'),
    F('atMostOne', 'atMostOne "<input>, <input>";', 'not both', 'atMostOne "radius, diameter";'),
    F('distinct', 'distinct "<input>, <input>";', 'not the same thing twice', 'distinct "target, tool";'),
    F('nonzero', 'nonzero "<input>, ...";', 'a number given must not be zero', 'nonzero "sizeX, sizeY, sizeZ";'),
    F('anyNonzero', 'anyNonzero "[<input>=<value>:] <input>, ...";', 'not all zero (defaults count)', 'anyNonzero "direction=vector: dx, dy, dz";'),
    F('leaves', 'leaves "<the motion a joint leaves free>";', 'for a joint: what it still lets move (skills/assembly-mating)',
      'leaves "a turn about the shared axis (angle)";'),
    F('frames', 'frames "<how its frames are given>";', 'for a joint: how its two frames are given', 'frames "a point (at) and an axis (nx, ny, nz)";'),
    F('shows', 'shows { kind <kind>; section <section>; [label "<text>";] [why "<reason>";] }', 'how the Browser shows the class, only where '
      'the worked-out way is wrong', 'shows { kind add; why "a weld adds material"; }'),
]


def knowledge_error(example: str) -> str:
    """'' when the knowledge section parser reads the statement, else its message."""
    from mtstudio.knowledge_objects.parser import parse_body
    try:
        parse_body(example, _kinds.kinds())
        return ''
    except Exception as exc:
        return str(exc)


def fact_error(form: Form) -> str:
    """'' when the class-fact readers take the example as the field it is, else what went wrong."""
    from mtstudio.harness import class_facts
    from mtstudio.studio import class_presentation
    text = 'knowledge Probe.Class {\n  ' + form.example + '\n}\n'
    if class_facts.unknown_fields(text):
        return f'not a known field: {class_facts.unknown_fields(text)}'
    if class_facts.field_names(class_facts.block(text)) != [form.head]:
        return f'read as {class_facts.field_names(class_facts.block(text))}, not {form.head}'
    if form.head == 'shows':
        try:
            return '' if class_presentation.declared(text) else 'shows read as nothing'
        except Exception as exc:
            return str(exc)
    if form.head in ('returns', 'effects', 'works', 'notFor', 'input', 'needs', 'atMostOne', 'distinct', 'nonzero', 'anyNonzero', 'leaves', 'frames'):
        facts = class_facts.parse(text)
        return '' if facts else 'the fact readers found nothing'
    if form.head == 'aliases':
        return '' if class_facts.aliases(text) else 'no aliases read'
    return ''


def coverage() -> dict:
    """Clause and field words that no form teaches (a test keeps both empty)."""
    from mtstudio.harness.class_facts import KNOWN_FIELDS
    taught = ' '.join(form.pattern for form in FORMS)
    return {'clauses': [word for word in CLAUSES if word not in taught],
            'fields': sorted(name for name in KNOWN_FIELDS - {'object', 'level', 'instanceOf'}      # a document's, taught in document_grammar
                             if name not in {form.head for form in CLASS_FACTS})}


def _rows(forms: list[Form]) -> list[str]:
    return ['| Form | Meaning | Example |', '|---|---|---|'] + [
        f"| `{form.pattern.replace('|', '&#124;')}` | {form.meaning.replace('|', '&#124;')} | `{form.example.replace('|', '&#124;')}` |" for form in forms]


def reference() -> str:
    """docs/architecture/MT_KNOWLEDGE_STATEMENTS.md, written by tools/gen_mt_statements.py."""
    return '\n'.join(['# MT knowledge: the statements', '',
                      'Generated from mtstudio/language/knowledge_grammar.py by tools/gen_mt_statements.py; every example is read by its reader '
                      '(tests/test_mt_grammar.py). The design: MT_KNOWLEDGE_OBJECTS.md.', '',
                      '## The knowledge { } section of a model (product knowledge)', ''] + _rows(FORMS)
                     + ['', '## Class facts (a class\'s .knowledge file or about block)', ''] + _rows(CLASS_FACTS)) + '\n'
