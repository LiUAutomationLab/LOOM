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
    'note': ('NOTE', 'narr', 'note', None, _LINES['paragraph'].format('Write here.')),
    'manual': ('MAN', 'proc', 'procedure', None, _sections(('1 Purpose', 'Say what this manual is for, and who reads it.'))
               + '\n    procedure "2 Steps" {\n      step 1 "Write the first step.";\n    }'),
    'list': ('LIST', 'list', 'dataset', None, '    table T-1 "Items" {\n      columns "Item", "Quantity", "Remark";\n      row "First item", 1, "Write here";\n    }'),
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


def start(root: Path, project: str, kind: str, title: str, about: str | None = None) -> dict:
    """Start a draft of one type in `<project>/Documents/`. `about` is the class name of the model it is for, such as CoolantPump.CoverJoint."""
    if kind not in STARTERS:
        raise ValueError(f'A new document is one of: {", ".join(STARTERS)}.')
    title = ' '.join(str(title or '').split())
    if not title:
        raise ValueError('Give the document a title.')
    if about and not re.fullmatch(r'[A-Za-z_]\w*(\.\w+)*', about):
        raise ValueError('A document is about a model, named as Project.Model.')
    prefix, profile, genre, of_type, body = STARTERS[kind]
    folder, base = Path(root).resolve() / library.USER / str(project) / 'Documents', file_name(title)
    beside = {path.stem.lower() for path in folder.glob('*.mt')} if folder.is_dir() else set()
    name = next(found for found in (base, *(f'{base}{n}' for n in range(2, 1000))) if found.lower() not in beside)
    said = json.dumps(title, ensure_ascii=False)
    body = body.replace('{now}', datetime.now().astimezone().isoformat(timespec='seconds')).replace('{title}', said)
    lines = ['role Document', f'id "{next_number(root, project, prefix)}"', f'title {said}', 'revision A', 'status draft', f'date "{date.today().isoformat()}"', f'profile {profile}', f'genre {genre}', 'origin internal',
             *([f'documentType "{of_type}"'] if of_type else [])]
    source = '\n'.join([f'MT {name} {{', '  descriptor {', *(f'    {line};' for line in lines), '  }', *([f'  about {{ object {about}; level type; }}'] if about else []),
                        '  document {', body, '  }', '}', ''])
    return library.new_document_from_source(root, project, name, source)
