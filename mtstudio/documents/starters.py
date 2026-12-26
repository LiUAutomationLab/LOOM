"""The first text of a new document, one for each type a person can start from the Documents workspace or the Library (ui/src/documents/newDocument.js
lists the same types). Ordinary MT that the parser already reads: a type only chooses the descriptor and the first sections."""
from __future__ import annotations

import json
import re
import unicodedata
from datetime import date, datetime
from pathlib import Path

from mtstudio.documents import library

_LINES = {'section': '    section "{0}" {{\n      paragraph "{1}";\n    }}', 'paragraph': '    paragraph "{0}";'}


def _sections(*rows) -> str:
    return '\n'.join(_LINES['section'].format(*row) for row in rows)


# type: (number prefix, profile, genre, document type or None, the body)
STARTERS = {
    'standard': ('STD', 'norm', 'specification', 'Documents.Types.Standards.CompanyStandard', _sections(('1 Scope', 'Say what this standard covers, and what it does not.'))
                 + '\n    section "2 Requirements" {\n      requirement R-2.1 shall "Write the first requirement" { verify review; }\n    }'),
    'specification': ('SPEC', 'norm', 'specification', None, _sections(('1 Scope', 'Say what this specification covers.'))
                      + '\n    section "2 Requirements" {\n      requirement R-2.1 should "Write the first requirement" { verify review; }\n    }'),
    'report': ('TR', 'narr', 'report', 'Documents.Types.Verification.TestReport', _sections(
        ('1 Items tested', 'Say what was tested: the part, its revision and how many.'), ('2 Method', 'Say how it was tested, and under what conditions.'), ('3 Results', 'Write the results here.'))),
    'change': ('ECO', 'form', 'request', 'Documents.Types.Change.ChangeOrder', _sections(
        ('1 Change', 'Say what changes, and why.'), ('2 Decision', 'Say who decided what, and from which serial or date it holds.'))),
    'email': ('MAIL', 'conv', 'correspondence', 'Documents.Types.Correspondence.MailThread',
              '    message M-1 from "sender@example.com" to "reader@example.com" date "{now}" subject {title} {\n      paragraph "Write or paste the message here.";\n    }'),
    'note': ('NOTE', 'narr', 'description', None, _LINES['paragraph'].format('Write here.')),
    'manual': ('MAN', 'proc', 'procedure', None, _sections(('1 Purpose', 'Say what this manual is for, and who reads it.'))
               + '\n    procedure "2 Steps" {\n      step 1 "Write the first step.";\n    }'),
    'list': ('LIST', 'list', 'dataset', None, '    table T-1 "Items" {\n      columns "Item", "Quantity", "Remark";\n      row "First item", 1, "Write here";\n    }'),
    # the common engineering documents (DOC-084)
    'testplan': ('TP', 'proc', 'plan', 'Documents.Types.Verification.TestProcedure', _sections(
        ('1 Purpose', 'Say what the test shows, and which requirements it verifies.'), ('2 Setup', 'Say what is needed: the rig, the instruments and their calibration.'))
        + '\n    procedure "3 Steps" {\n      step 1 "Write the first step.";\n    }\n    section "4 Pass criteria" {\n'
        '      requirement R-4.1 shall "Write what must hold for the test to pass" { verify test; }\n    }'),
    'inspection': ('FAI', 'form', 'record', 'Documents.Types.Verification.FirstArticleInspection', _sections(
        ('1 Part', 'Say which part was inspected: its drawing, revision and serial.'))
        + '\n    table T-1 "Characteristics" {\n      columns "No", "Characteristic", "Nominal [mm]", "Tolerance [mm]", "Measured [mm]", "Result";\n'
        '      row 1, "Write the first size", 10, "+/- 0.1", "", "";\n    }\n' + _sections(('2 Result', 'Say whether the part passes, and what does not.'))),
    'review': ('DR', 'narr', 'record', None, _sections(
        ('1 Scope', 'Say what was reviewed, at which revision, and against what.'), ('2 Present', 'Say who took part.'))
        + '\n    table T-1 "Findings" {\n      columns "No", "Finding", "Action", "Owner", "Due";\n      row 1, "Write the first finding", "", "", "";\n    }\n'
        + _sections(('3 Decision', 'Say whether the design may go on, and on what conditions.'))),
    'fmea': ('FMEA', 'worksheet', 'dataset', 'Documents.Types.Analysis.DesignFMEA',
             '    table T-1 "Failure modes" {\n      columns "Item", "Failure mode", "Effect", "S", "Cause", "O", "Prevention", "Detection", "D", "RPN";\n'
             '      row "Write the item", "How it fails", "What that does", 5, "Why", 3, "What prevents it", "What finds it", 4, 60;\n    }'),
    'datasheet': ('DS', 'list', 'dataset', 'Documents.Types.Design.SupplierDatasheet',
                  '    table T-1 "Properties" {\n      columns "Property", "Value", "Unit", "Condition";\n      row "Write the first property", "", "", "";\n    }'),
}


def file_name(title: str) -> str:
    """"Cover joint: torque test" as a file and class name, CoverJointTorqueTest."""
    plain = unicodedata.normalize('NFKD', title).encode('ascii', 'ignore').decode()
    name = ''.join(word[0].upper() + word[1:] for word in re.findall(r'[A-Za-z0-9]+', plain))[:56]
    return name if name and name[0].isalpha() else f'Document{name}'


def next_number(root: Path, project: str, prefix: str) -> str:
    """The number after the highest one with this prefix in the project: TR-209 after TR-208."""
    taken = [re.fullmatch(rf'{prefix}-(\d{{1,6}})', str(row.get('id') or '')) for row in library.listing(root, project)['documents'] if row.get('project') == project]
    digits = [match[1] for match in taken if match]
    top = max(digits, key=int, default='000')
    return f'{prefix}-{int(top) + 1:0{max(3, len(top))}d}'


def _items_tested(root: Path, project: str, about: str) -> str:
    """The first section of a report about a model: the part by name with its mass and material as {values} the page fills in from
    the model, and the newest shot of it from the project's Presentations as a figure."""
    name = about.split('.')[-1]
    lines = ['    section "1 Items tested" {', f'      paragraph "The part tested is {name}: mass {{mass}}, material {{material}}.";',
             '      paragraph "Say its revision or serial, and how many were tested.";']
    folder = Path(root) / library.USER / project / 'Presentations'
    shots = sorted((path for path in folder.rglob('*.png') if path.stem.startswith(name) or path.parent.name.startswith(name)),   # Presentations keeps <list>/<shot>.png (R2-P17)
                   key=lambda path: path.stat().st_mtime, reverse=True) if folder.is_dir() else []
    if shots:
        lines.append(f'      figure F-1 "{name}" from "../Presentations/{shots[0].relative_to(folder).as_posix()}";')
    return '\n'.join([*lines, '    }'])


def _title(title) -> str:
    """A title on one line, at most 200 characters (R2-F23)."""
    title = ' '.join(str(title or '').split())
    if not title:
        raise ValueError('Give the document a title.')
    if len(title) > 200:
        raise ValueError(f'A title is at most 200 characters; this one has {len(title)}. Put the rest in the summary.')
    return title


def _check_about(root: Path, project: str, about: str | None) -> None:
    """`about` names a model the project has (R2-F24): a typo is said now, not found later as a dangling link."""
    if not about:
        return
    if not re.fullmatch(r'[A-Za-z_]\w*(\.\w+)*', about):
        raise ValueError('A document is about a model, named as Project.Model.')
    from mtstudio.documents import links
    names = {Path(model).stem for model in links.index_for(root, project).models}
    stem = about.split('.')[-1]
    if names and stem not in names:
        raise ValueError(f'{project} has no model {stem}. Its models: {", ".join(sorted(names)[:12])}.')


def _one_at_a_time(make):
    """New documents of one project are made one after another: two at once never get the same number (R2-P40)."""
    import functools

    @functools.wraps(make)
    def made(root, project, *args, **kwargs):
        with library.named_lock(f'new-document|{Path(root).resolve()}|{project}'):
            return make(root, project, *args, **kwargs)
    return made


@_one_at_a_time
def start(root: Path, project: str, kind: str, title: str, about: str | None = None) -> dict:
    """Start a draft of one type in `<project>/Documents/`. `about` is the class name of the model it is for, such as CoolantPump.CoverJoint."""
    if kind not in STARTERS:
        raise ValueError(f'A new document is one of: {", ".join(STARTERS)}.')
    title = _title(title)
    _check_about(root, project, about)
    prefix, profile, genre, of_type, body = STARTERS[kind]
    folder, base = Path(root).resolve() / library.USER / str(project) / 'Documents', file_name(title)
    beside = {path.stem.lower() for path in folder.glob('*.mt')} if folder.is_dir() else set()
    name = next(found for found in (base, *(f'{base}{n}' for n in range(2, 1000))) if found.lower() not in beside)
    said = json.dumps(title, ensure_ascii=False)
    body = body.replace('{now}', datetime.now().astimezone().isoformat(timespec='seconds')).replace('{title}', said)
    if kind == 'report' and about:   # what was tested, filled in from the model and kept up to date by it (DOC-085)
        body = _items_tested(root, project, about) + body[body.index('\n    section "2 Method"'):]
    lines = ['role Document', f'id "{next_number(root, project, prefix)}"', f'title {said}', 'revision A', 'status draft', f'date "{date.today().isoformat()}"', f'profile {profile}', f'genre {genre}', 'origin internal',
             *([f'documentType "{of_type}"'] if of_type else [])]
    source = '\n'.join([f'MT {name} {{', '  descriptor {', *(f'    {line};' for line in lines), '  }', *([f'  about {{ object {about}; level type; }}'] if about else []),
                        '  document {', body, '  }', '}', ''])
    return library.new_document_from_source(root, project, name, source)


# ----- templates: ordinary documents kept to start new ones from (DOC-083) -----

def _template_folders(root: Path, project: str | None) -> list[tuple[str, Path]]:
    root = Path(root).resolve()
    rows = [('shared', root / library.STANDARDS / library.TEMPLATES)]
    if project and project in library._projects(root):
        rows.insert(0, ('project', root / library.USER / project / 'Documents' / library.TEMPLATES))
    return rows


def templates(root: Path, project: str | None) -> list[dict]:
    """The templates a new document can start from: the project's (<project>/Documents/Templates) and the shared ones (Standards/Templates)."""
    from mtstudio.documents.parser import DocumentError, parse_document
    found = []
    for group, folder in _template_folders(root, project):
        if not folder.is_dir():
            continue
        for path in sorted(folder.glob('*.mt'), key=lambda path: path.name.casefold()):
            try:
                descriptor = parse_document(path.read_text(encoding='utf-8-sig'))['descriptor']
            except (OSError, UnicodeError, DocumentError) as error:   # listed with why, so a person sees the template is broken (R2-P01, R2-P43)
                found.append({'path': path.relative_to(Path(root).resolve()).as_posix(), 'group': group, 'title': path.stem, 'error': f'{path.name} does not read: {error}'})
                continue
            found.append({'path': path.relative_to(Path(root).resolve()).as_posix(), 'group': group, 'title': descriptor.get('title') or path.stem,
                          'profile': descriptor.get('profile'), 'genre': descriptor.get('genre'), 'documentType': descriptor.get('documentType')})
    return found


@_one_at_a_time
def from_template(root: Path, project: str, template: str, title: str, about: str | None = None) -> dict:
    """A new draft in <project>/Documents from a template: its text, with a new number, title, date, revision A, status draft and model."""
    from mtstudio.documents.parser import parse_document
    if not any(row['path'] == template for row in templates(root, project)):
        raise ValueError('Choose a template of this project or of the Standards.')
    title = _title(title)
    _check_about(root, project, about)
    from mtstudio.documents.requirements import drop_descriptor, drop_section, set_descriptor
    source = library.safe_path(root, template).read_text(encoding='utf-8-sig')
    parsed = parse_document(source)
    prefix = (re.match(r'[A-Z]{2,6}', str(parsed['descriptor'].get('id') or '')) or [None])[0] or 'DOC'
    for section in ('revisions', 'approvals', 'source'):   # a new draft has no history, no sign-offs and no raw file of its own (R2-P05, R2-P19)
        source = drop_section(source, section)
    for key in ('supersedes', 'contentAuthority'):
        source = drop_descriptor(source, key)
    for key, value in (('id', json.dumps(next_number(root, project, prefix))), ('title', json.dumps(title, ensure_ascii=False)), ('revision', 'A'),
                       ('status', 'draft'), ('date', json.dumps(date.today().isoformat()))):
        source = set_descriptor(source, key, value)
    about_at = parse_document(source)['spans'].get('sections', {}).get('about')
    if about_at:   # the template's model belongs to where it was made: the chosen one replaces it, or it goes (R2-U06, R2-P32)
        part = source[about_at[0]:about_at[1]]
        if about and re.search(r'\bobject\s+[A-Za-z_][\w.]*', part):
            part = re.sub(r'\bobject\s+[A-Za-z_][\w.]*', f'object {about}', part, count=1)
            source = source[:about_at[0]] + part + source[about_at[1]:]
        else:
            source = drop_section(source, 'about')
            about_at = None
    if about and not about_at:
        document_at = parse_document(source)['spans']['sections']['document'][0]
        line_start = source.rfind('\n', 0, document_at) + 1
        indent = source[line_start:document_at] if not source[line_start:document_at].strip() else '  '
        source = source[:line_start] + f'{indent}about {{ object {about}; level type; }}\n' + source[line_start:]
    folder, base = Path(root).resolve() / library.USER / str(project) / 'Documents', file_name(title)
    beside = {path.stem.lower() for path in folder.glob('*.mt')} if folder.is_dir() else set()
    name = next(found for found in (base, *(f'{base}{n}' for n in range(2, 1000))) if found.lower() not in beside)
    return library.new_document_from_source(root, project, name, source)


def save_as_template(root: Path, relative: str, shared: bool = False) -> dict:
    """Keep a copy of a document as a template of its project (or, `shared`, of the Standards). Nothing in the copy changes; a new
    document from it gets its own number, title and date."""
    from mtstudio.documents.parser import parse_document
    path = library.safe_path(root, relative)
    source = path.read_text(encoding='utf-8-sig')
    parse_document(source)
    project = library.project_of(relative)
    if not shared and not project:
        raise ValueError('A document of the Standards is kept as a shared template.')
    folder = (library.STANDARDS if shared else f'{library.USER}/{project}/Documents') + '/' + library.TEMPLATES
    target = f'{folder}/{path.name}'
    with library.locked(root, target):   # checked and written as one step: two saves never overwrite each other (R2-P39)
        if (Path(root).resolve() / target).exists():
            raise ValueError(f'{target} already exists: rename the document or delete the old template first.')
        library.replace_text(library.safe_path(root, target, must_exist=False), source)
    return {'template': target}

