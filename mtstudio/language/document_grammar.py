"""The document language's statements, written once (user, 2026-12-10: one grammar table per language, like sketch_grammar.py).

A document is an .mt file whose descriptor says `role Document` (mtstudio/documents/parser.py). A drawing is a document of profile
draw, with its own blocks (sheet, part, views, notes) read by mt_drawing.py: those forms are the second list here, DRAWING_FORMS,
the way the 3D sketch forms are a second list in sketch_grammar.py.

Each form says where it is written (`place`) so the tests put its example there and hold it to the real parser:
    file      a section of the file, beside descriptor            document  a block inside document { }
    words     words that may follow a block, before its ;        table     a line inside a table's { }
              (which block takes which word: parser.BLOCK_WORDS, printed by block_words())
    drawing   a block of a drawing                                views     a line inside a drawing's views { }
The prose (why, and what each part means in depth) stays in docs/architecture/MT_DOCUMENT_GRAMMAR.md; the forms are here."""
from __future__ import annotations

import re
from dataclasses import dataclass

from mtstudio.documents import parser as _doc
from mtstudio.language.mt_drawing import AUTO_OPTIONS, DIRECTIONS


@dataclass(frozen=True)
class Form:
    head: str
    place: str
    pattern: str
    meaning: str
    example: str


F = Form
FORMS: list[Form] = [
    # ---- the file
    F('descriptor', 'file', 'descriptor { role Document; id "<id>"; title "<text>"; revision <R>; status <status>; profile <profile>; [genre <genre>;] '
      '[origin <origin>;] [date "<yyyy-mm-dd>";] [supersedes "<ID@REV>";] [documentType "Documents.Types.<...>";] }',
      'what the document is; id, title, profile and status are required. status: ' + ', '.join(_doc.STATUSES) + '; profile: '
      + ', '.join(_doc.PROFILES) + '; genre: ' + ', '.join(_doc.GENRES) + '; origin: ' + ', '.join(_doc.ORIGINS),
      'descriptor { role Document; id "PP-SPEC-001"; title "Paper plane specification"; revision A; status draft; profile norm; genre specification; }'),
    F('about', 'file', 'about { object <Model>; level type|individual; [instanceOf <Model>;] }', 'the object the document is about: a design '
      '(type) or one built unit (individual)', 'about { object PaperPlane; level type; }'),
    F('requires', 'file', 'requires { "<ID>[@REV]"; ... }', 'the documents this one cannot be applied without (its normative references)',
      'requires { "ISO 273"; "ISO 4762@B"; }'),
    F('languages', 'file', 'languages { written <code>; show <code>; <code> { "<label>" = "<translation>"; } }', 'translations of labels; '
      'without it a document is in one language', 'languages { written en; show sv; sv { "Scope" = "Omfattning"; } }'),
    F('revisions', 'file', 'revisions { <rev> "<YYYY-MM-DD>" "<what changed>" [by "<name>"]; ... }', 'the revision history, oldest first; '
      'its last row is the revision the descriptor says', 'revisions { A "2026-11-12" "First issue" by "Ann Berg"; }'),
    F('approvals', 'file', 'approvals { prepared|reviewed|checked|approved "<name>" ["<YYYY-MM-DD>"]; ... }', 'who signed the document '
      'for what', 'approvals { prepared "Ann Berg" "2026-11-12"; approved "Cia Lund"; }'),
    # ---- blocks inside document { }
    F('section', 'document', 'section|clause|procedure ["<anchor>"] "<title>" { <blocks> }', 'a part of the document holding blocks; a clause '
      'or procedure may have an anchor first', 'section "1 Scope" { paragraph "What the dart must achieve."; }'),
    F('paragraph', 'document', 'paragraph|note|caution|warning "<text>";', 'a sentence or more of text, plain or as a note, caution or warning',
      'warning "Keep fingers clear of the fold.";'),
    F('list', 'document', 'list { item "<text>"; ... }', 'a list of items', 'list { item "Fold the nose."; item "Fold the wings."; }'),
    F('step', 'document', 'step <n> "<text>" [controls <Model>.<parameter>];', 'one step of a procedure, and the model parameter it sets',
      'step 2 "Fold the nose." controls PaperPlane.noseFold;'),
    F('requirement', 'document', 'requirement <ID> shall|should|may "<title>" : <Model>.<parameter> <op> <value>;', 'a requirement in one line: '
      'a comparison the harness measures. shall/must, should and may/can are the modalities',
      'requirement R-2.1 shall "Span limit" : PaperPlane.span <= 0.3 m;'),
    F('requirement', 'document', 'requirement <ID> shall "<title>" { check <quantity> <op> <value> by <evaluator>; [rationale "<text>";] '
      '[verify <method>;] [derivedFrom "<ID#anchor>";] }', 'a requirement with its check, reason and how it is verified (' + ', '.join(_doc.VERIFY_METHODS)
      + '); one without a check is never reported as passed',
      'requirement R-3.1 shall "Light" { check mass <= 6 g by geometry.mass; rationale "It must glide."; verify analysis; }'),
    F('assumption', 'document', 'assumption <ID> "<text>";', 'something taken as true, which other units may hold under (when <ID>)',
      'assumption A-1 "Paper of 80 g/m2.";'),
    F('value', 'document', 'value <ID> computed|nominal|cited|measured|asserted "<title>" <number> [<unit>] [from "<ID#T-1[...]>"] '
      '[binds <Model>.<parameter>];', 'a value with where it comes from and the model parameter it feeds',
      'value V-1 cited "Clearance M5" 5.5 mm from "ISO-273#T-1[M5, medium]" binds PaperPlane.holeD;'),
    F('table', 'document', 'table <ID> "<title>" { columns "<heading [unit]>", ...; row <cell>, ...; }', 'a table of rows; a unit at the end of '
      'a heading is the unit of its bare-number cells', 'table T-1 "Sizes" { columns "Size", "Clearance [mm]"; row "M5", 5.5; }'),
    F('table', 'document', 'table <ID> "<title>" (<Axis> = <member>, ...; ...) -> "<output [unit]>" { <cells> }', 'a table as a function: '
      'its inputs (axes and their members) and what a cell holds; the body holds only cells, a view, checks and a read block',
      'table T-2 "Torque" (Material = Steel, Aluminium; Size = M5, M6) -> "Torque [Nm]" { Steel.M5 = 3.4; Steel.M6 = 5.9; '
      'Aluminium.M5 = 2.0; Aluminium.M6 = 3.5; }'),
    F('figure', 'document', 'figure <ID> "<title>" from drawing(<Model>);', 'a figure drawn from a model', 'figure F-1 "Three view" from drawing(PaperPlane);'),
    F('message', 'document', 'message <ID> from "<address>" to "<address>" date "<iso time>" [subject "<text>"] { <blocks> }',
      'a mail or message, its header and what it says', 'message M-1 from "a@x.com" to "b@x.com" date "2026-11-04T10:00:00+01:00" '
      'subject "Mass" { paragraph "Can we go to 7 g?"; }'),
    F('decision', 'document', 'decision <ID> proposed|accepted|rejected "<text>" [quotes <message>] [limit <op> <value>] [authority "<who>"] '
      '[signed "<date>"] [effective "<date>"] [recorded "<date>"];', 'a decision and its state; an act may say who and when',
      'decision D-1 accepted "We accept up to 7 g." limit <= 7 g authority "Change board" signed "2026-10-10";'),
    F('identity', 'document', 'identity <ID> candidate|resolved|rejected "<name>" same "<other name>" [basis "<how it is known>"] '
      '[authority "<who>"];', 'whether two names mean the same thing; resolved and rejected say their basis',
      'identity I-1 resolved "CL-4 plate" same "CL4-P02" basis "same drawing number";'),
    F('attachment', 'document', 'attachment <ID> "<name>" file "<path>" [type "<mime>"] [bytes <n>] [sha256 "<hash>"];', 'a file the document '
      'carries', 'attachment F-9 "drawing.pdf" file "attachments/drawing.pdf" type "application/pdf";'),
    F('equation', 'document', 'equation [<ID>] "<formula>";', 'a formula as written; with an id (E-1) it is numbered and can be cited',
      'equation E-1 "F = m * a";'),
    F('quote', 'document', 'quote "<words>" [source "<where they come from>"];', 'words taken as they were written elsewhere',
      'quote "Bolts shall be tightened dry." source "ISO 898-1, 9.2";'),
    F('footnote', 'document', 'footnote <ID> "<text>";', 'a note at the foot of the page; the text cites it as {#<ID>} and shows its number',
      'footnote N-1 "Measured at 20 °C.";'),
    F('contents', 'document', 'contents;', 'the table of contents: sections, tables and figures with their numbers', 'contents;'),
    F('pagebreak', 'document', 'pagebreak;', 'on paper, what follows starts on a new page', 'pagebreak;'),
    F('titlepage', 'document', 'titlepage ["<line under the title>"];', 'a cover page from the descriptor (title, id, revision, status, date, owner), then a new page',
      'titlepage "For the design review board";'),
    F('code', 'document', 'code [<ID>] "<lines>" [language "<language>"];', 'code or a command shown as written; the quotes may hold several lines',
      'code "python -m mtstudio.studio.studio_server --port 3031" language "shell";'),
    F('{#id}', 'document', '"... {#<ID>} ..."', 'a reference inside text: {#T-1} prints Table 1, {#F-2} Figure 2, {#4.2} the clause, '
      '{#N-1} the footnote number; it follows a renumbering', 'paragraph "The loads are in {#T-1}.";'),
    # ---- words after a block (before its semicolon)
    F('at', 'words', 'at page <n> [line <n>] | at sheet "<name>" cell "<A1>" | ...', 'where the block came from in the raw file (also bbox, '
      'message, paragraph)', 'paragraph "Text read from page 2." at page 2 line 14;'),
    F('confidence', 'words', 'confidence <0..1> review ' + '|'.join(_doc.REVIEW_STATES), 'how sure an extraction is, and whether a person '
      'has checked it', 'paragraph "Read by a model." confidence 0.5 review extracted;'),
    F('applies', 'words', 'applies when <Model>.<parameter> <op> <value> | applies when "<sentence>"', 'the block holds only then; a comparison '
      'is judged against the model, a sentence is answered by a person', 'paragraph "Use a washer." applies when PaperPlane.span > 0.2 m;'),
    F('about', 'words', 'about "<name>"[, "<name>"]', 'the thing this one statement, table or figure is about, when it is not the whole document\'s: a part number of a '
      'parts list, a document or a place in one, a model or its parameter. A name nothing in the project has is reported',
      'decision D-2 rejected "Use 20 Nm." about "P-118";'),
    F('derivedFrom', 'words', 'derivedFrom "<ID[@REV]#anchor>" (after a requirement) | from|verifies "<ID[@REV]#anchor>" (after a value)',
      'a reference to another document (a string, since # is not an MT token); a paragraph takes none',
      'requirement R-4 shall "Span" : PaperPlane.span <= 0.3 m derivedFrom "STD-1#4.1";'),
    F('default', 'words', 'default', 'on a requirement or value: it holds only where nothing more specific is stated',
      'requirement R-9 shall "Mass" : PaperPlane.mass <= 7 g default;'),
    # ---- inside a table's { }
    F('axis', 'table', 'axis <Name> <member>, ...;', 'a dimension of the table and its members, in printed order (the short form)',
      'axis Size M5, M6;'),
    F('values', 'table', 'values "<output [unit]>", ...;', 'what a cell holds', 'values "Torque [Nm]";'),
    F('cell', 'table', '<member>.<member> = <value> [mark <m> "<footnote>"];', 'one cell: a member of each axis in axis order joined by dots; '
      '* is every member of that axis', 'Steel.* = 3.4;'),
    F('rest', 'table', 'rest = "<symbol>" means none|forbidden|discouraged;', 'every combination no line states, and what its symbol means',
      'rest = "-" means none;'),
    F('grid', 'table', 'grid { <member>: <value>, ...; ... }', 'two axes, every cell stated: a line for each member of the first axis',
      'grid { Steel: 3.4, 5.9; Aluminium: 2.0, 3.5; }'),
    F('view', 'table', 'view across <Axis>, ... [down <Axis>, ...];', 'how the table is drawn: which axes become column headings',
      'view across Size;'),
    F('look', 'table', 'look grid | look line groups heavy | look shade groups alternate soft | look text heading caps;', 'how the lines, '
      'shading and text are drawn', 'look grid;'),
    F('check', 'table', 'check <member>.<member> expect <value>;', 'a lookup the table must keep answering (doc.table_check runs it)',
      'check Steel.M5 expect 3.4;'),
    F('read', 'table', 'read { key "<Axis>"; absent "<symbol>" = none; mark "<m>" on "<column>" = "<text>"; between interpolate "<Axis>"; }',
      'how the table is read, only where it differs from the default', 'read { between interpolate "Size"; }'),
]

DRAWING_FORMS: list[Form] = [
    F('sheet', 'drawing', 'sheet { size auto|A0..A4|A..E; standard ISO|ASME; projection first|third; scale auto|<n:m>; template <name>; units mm; '
      'generalTolerance "<text>"; hidden on|off; }', 'the sheet the views are laid out on',
      'sheet { size A3; standard ISO; projection first; scale 1:2; units mm; hidden on; }'),
    F('part', 'drawing', 'part { material from subject|"<text>"; mass from subject|<value>; [number "<n>";] [finish "<text>";] [after "<step>";] }',
      'the title-block facts of the part; after: draw the model as it stood after that step (welded, machined)', 'part { material "Steel S235"; mass from subject; }'),
    F('views', 'drawing', 'views { <view lines> } | views { standard; }', 'the views of the sheet, one line each (the forms below); '
      'standard (or an empty sheet) lets the drawing pick them', 'views { view V1 front; view V2 top; view V3 iso; }'),
    F('annotations', 'drawing', 'annotations { dimensions auto|overall|none; dimension <Id> between <part>.<role> and <part>.<role>; '
      'ordinates on|off; interfaces on|off; geometry on|off|auto; sequence on|off; welds on|off; inspection on|off; bom on|off|parts|components; '
      'dim <Id> between <point> and <point> [in <view>] [along x|y|z]; radius|diameter|chamfer <Id> at <point> [in <view>]; datum <Letter> at <point> [in <view>]; '
      'finish "Ra 0.8" at <point> [in <view>]; gdt <characteristic> <length> [diameter] [M|L] [to <Letters>] at <point> [in <view>]; leader "<text>" at <point> [in <view>]; hole|balloon <Id> at <point> [in <view>]; edge "-0.3" at <point> [in <view>]; }',
      'what is written on the views and which tables the sheet carries', 'annotations { dimensions overall; bom parts; }'),
    F('notes', 'drawing', 'notes { note "<text>"; ... }', 'the notes printed on the sheet', 'notes { note "Break all sharp edges."; }'),
    F('view', 'views', 'view <Id> <direction> [projectedFrom <Id>] [scale <n:m>] [at (<x>, <y>)] [hidden on|off] [label "<text>"]',
      'a view of the subject looking from a direction (' + ', '.join(DIRECTIONS) + '); a sheet needs a front view, and each direction is '
      'drawn once; only an iso or exploded view keeps its own scale', 'view V5 back'),
    F('section', 'views', 'section <Letter> of <Id> at x|y|z <length>', 'a section through a view: the cutting plane across an axis at a '
      'coordinate (mm, model coordinates)', 'section A of V1 at x 30 mm'),
    F('detail', 'views', 'detail <Letter> of <Id> at (<x>, <y>, <z>) radius <length> [scale <n:m>]', 'an enlarged circle of a view around a point',
      'detail B of V1 at (30 mm, 12 mm, 5 mm) radius 6 mm scale 5:1'),
    F('auxiliary', 'views', 'auxiliary <Letter> of <Id> normal (<x>, <y>, <z>)', 'a view looking along a direction no standard view has (a slanted face)',
      'auxiliary C of V1 normal (0, 1, 1)'),
    F('broken', 'views', 'broken x|y|z from <length> to <length>', 'a stretch left out of every view that shows the axis (a long part)',
      'broken x from 40 mm to 160 mm'),
    F('auto', 'views', ' | '.join(AUTO_OPTIONS) + ' auto|none', 'whether the drawing adds that kind of view itself', 'sections none'),
]
HAND_FORMS = tuple(form.example for form in DRAWING_FORMS if form.place == 'views' and form.head != 'auto')   # what views.add takes

# Block keywords written inside another form's pattern rather than as a head of their own.
PART_OF = {'clause': 'section', 'procedure': 'section', 'note': 'paragraph', 'caution': 'paragraph', 'warning': 'paragraph', 'item': 'list'}

_PROBE = '''MT Probe {
  descriptor { role Document; id "PROBE-1"; title "Probe"; revision A; status draft; profile norm; genre specification; }
  about { object PaperPlane; level type; }
  document {
    table T-9 "Probe table" { axis Material Steel, Aluminium; axis Size M5, M6; values "Torque [Nm]"; BODY }
    BLOCK
  }
}'''
_TABLE_FILL = 'Steel.M5 = 3.4; Steel.M6 = 5.9; Aluminium.M5 = 2.0; Aluminium.M6 = 3.5;'


def placed(form: Form) -> str:
    """The form's example inside a document the parser reads."""
    if form.place == 'file':
        section = form.example.split('{', 1)[0].strip()
        if section in ('descriptor', 'about'):
            return re.sub(r'\n  ' + section + r' \{[^\n]*\}', '\n  ' + form.example, _PROBE, count=1).replace('BODY', _TABLE_FILL).replace('BLOCK', '')
        return _PROBE.replace('  document {', '  ' + form.example + '\n  document {').replace('BODY', _TABLE_FILL).replace('BLOCK', '')
    if form.place == 'table':
        if form.head in ('axis', 'values'):
            return _PROBE.replace('    table T-9', '    table T-8 "Probe two" { axis Material Steel; ' + (form.example if form.head == 'axis' else 'axis Size M5, M6;')
                                  + (' values "Torque [Nm]";' if form.head == 'axis' else ' ' + form.example) + ' Steel.* = 1; }\n    table T-9').replace('BODY', _TABLE_FILL).replace('BLOCK', '')
        body = form.example if form.head in ('grid', 'cell', 'rest') else _TABLE_FILL + ' ' + form.example
        return _PROBE.replace('BODY', body).replace('BLOCK', '')
    return _PROBE.replace('BODY', _TABLE_FILL).replace('BLOCK', form.example)


def parse_error(form: Form) -> str:
    """'' when the real parser reads the form's example where the form is written, else the parser's message."""
    from mtstudio.language import mt_drawing
    try:
        if form.place in ('drawing', 'views'):
            source = mt_drawing.new_drawing_source('User Library/T/P.mt')
            if form.place == 'views':
                source = source.replace('view V4 iso; }', f'view V4 iso; {form.example}; }}')
            else:
                source = re.sub(r'\n  ' + form.head + r' \{[^\n]*\}', '\n  ' + form.example, source, count=1)
                if form.head not in source.split('{', 1)[1]:
                    source = source.replace('\n  views {', '\n  ' + form.example + '\n  views {')
            problems = mt_drawing.parse_drawing(source)['problems']
            return '; '.join(problems)
        _doc.parse_document(placed(form))
        return ''
    except Exception as exc:          # the parser's own message is the answer
        return str(exc)


def forms_for(head: str) -> list[Form]:
    return [form for form in FORMS + DRAWING_FORMS if form.head == head or PART_OF.get(head) == form.head]


def _rows(forms: list[Form]) -> list[str]:
    return ['| Form | Where | Meaning | Example |', '|---|---|---|---|'] + [
        f"| `{form.pattern.replace('|', '&#124;')}` | {form.place} | {form.meaning.replace('|', '&#124;')} | `{form.example.replace('|', '&#124;')}` |" for form in forms]


def block_words() -> list[str]:
    """Which words each block takes, from the table the parser reads with (parser.BLOCK_WORDS): not every word follows every block."""
    words = sorted({word for allowed in _doc.BLOCK_WORDS.values() for word in allowed})
    blocks: dict = {}
    for block, allowed in _doc.BLOCK_WORDS.items():
        blocks.setdefault(tuple(sorted(allowed)), []).append(block)
    return ['| Blocks | ' + ' | '.join(f'`{word}`' for word in words) + ' |', '|---|' + '---|' * len(words)] + [
        f"| {', '.join(names)} | " + ' | '.join('yes' if word in allowed else '' for word in words) + ' |' for allowed, names in blocks.items()]


def reference() -> str:
    """docs/architecture/MT_DOCUMENT_STATEMENTS.md, written by tools/gen_mt_statements.py."""
    return '\n'.join(['# MT documents and drawings: the statements', '',
                      'Generated from mtstudio/language/document_grammar.py by tools/gen_mt_statements.py; every example is read by the parser '
                      '(tests/test_mt_grammar.py). Why and how in depth: MT_DOCUMENT_GRAMMAR.md and MT_DRAWINGS.md.', '',
                      '## Documents', ''] + _rows(FORMS) + ['', '## Words after each block', '',
                      'A word not marked for a block is refused there. A table row and a table statement take at, confidence, review, applies, mark and means.', ''] + block_words()
                     + ['', '## Drawings (a document of profile draw)', ''] + _rows(DRAWING_FORMS)) + '\n'
