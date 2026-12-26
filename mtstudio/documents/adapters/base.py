"""The adapter contract: how one kind of file or source becomes MT units (docs/architecture/MT_DOCUMENTS.md §14).

An adapter knows one format and nothing else. It reads raw bytes and describes what is in them as an *outline*: the container
fields the format itself carries and an ordered tree of blocks (sections, paragraphs, tables, messages, attachments), each with
the place it came from. It never writes MT and never runs anything it reads. The renderer turns an outline into an MT document;
the interpreter may add *proposed* requirements and decisions on top; `verify` can always check a unit against the raw file.

    accepts        extensions it reads
    profile        the profile its documents get (norm, proc, narr, form, conv, list, ...)
    probe(raw)     cheap: can I read this, and what is it?
    describe(raw)  the container fields the format carries (id, title, revision, status, date, issuer)
    translate(raw) an Outline: blocks with locators, confidence and review state, and what it could not read
    haystack(raw)  the text a quote is searched in (so verify needs no model)
    verify(unit,raw) does the unit's quote occur in the raw? (generic: uses haystack)
    locate(locator) a person-readable place in the raw
    identity(raw)  a stable key when several raw files belong to one document (a mail thread), else None
    extend(...)    add a new raw file to an existing document (a message to a thread); only for adapters with an identity
    write_back     optional, access class `act`, not built

A new format is a new subclass registered in `registry`; nothing else changes.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class Raw:
    """A file as it arrived, and where it came from. `origin` holds system, uri, id, revision, retrieved and rights when known."""
    name: str
    data: bytes
    origin: dict = field(default_factory=dict)

    def text(self) -> str:
        try:
            return self.data.decode('utf-8-sig')
        except UnicodeDecodeError:
            return self.data.decode('latin-1')


@dataclass
class Outline:
    """What an adapter read. `blocks` are dicts with a `kind`; see render.py for the kinds."""
    container: dict
    blocks: list
    skipped: dict = field(default_factory=dict)     # what could not be read, as counts: {'images': 2}
    notes: list = field(default_factory=list)       # plain sentences for the person who imports: "the id was guessed from the file name"
    attachments: list = field(default_factory=list)  # [{'name', 'data', 'type'}] stored beside the document
    source: dict = field(default_factory=dict)       # extra fields for the document's source section (key, system, uri, ...)
    summary: str = ''


_EMPHASIS = re.compile(r'[*_`]+')
_SPACE = re.compile(r'\s+')


def split_lines(text: str) -> list[str]:
    """The lines of a file: split at \\n, \\r\\n and \\r only. str.splitlines also splits at U+2028, U+0085 and form feeds,
    which a heading or a paragraph may hold (DOC-096)."""
    return re.split(r'\r\n|\r|\n', text or '')


def normalise(text: str) -> str:
    """Text as compared by verify: no markdown emphasis marks, one space between words."""
    return _SPACE.sub(' ', _EMPHASIS.sub('', text or '')).strip()


class Adapter:
    id = 'adapter'
    label = ''
    accepts: tuple = ()
    profile = 'narr'
    genre = 'description'
    level = 2          # how far translate takes a document: 0 record, 2 structured (1 and 3 come from use and from interpretation)
    description = ''
    pipeline = ''      # the name written in a document's `extraction pipeline`; the adapter id when empty
    raw_dir = ''       # a folder beside the document where its raw files go (mail keeps its messages in `messages`)

    def probe(self, raw: Raw) -> dict:
        return {'ok': bool(raw.data), 'kind': self.id}

    def describe(self, raw: Raw) -> dict:
        raise NotImplementedError

    def translate(self, raw: Raw) -> Outline:
        raise NotImplementedError

    def haystack(self, raw: Raw) -> str:
        return normalise(raw.text())

    def verify(self, unit: dict, raw: Raw) -> bool | None:
        """Does the unit's text occur in the raw file? True or False; None when the raw file cannot be searched (a record, a scan).

        The unit is a parsed unit or an outline block. A requirement or decision is checked by the sentence it quotes (`statement`,
        else `text`); a table by every cell of every row; anything else by its `text`.
        """
        hay = self.haystack(raw)
        if not hay:
            return None
        if unit.get('kind') == 'table':
            cells = [cell.get('text', '') if isinstance(cell, dict) else str(cell) for row in unit.get('rows') or [] for cell in row.get('cells', [])]
            wanted = [normalise(cell) for cell in cells if normalise(cell)]
        else:
            wanted = [normalise(unit.get('statement') or unit.get('text') or '')]
        return bool(wanted[0]) and all(part in hay for part in wanted) if wanted else None

    def locate(self, locator: dict) -> str:
        return ', '.join(f'{key} {value}' for key, value in (locator or {}).items() if key != 'mt_line')

    def identity(self, raw: Raw) -> str | None:
        return None

    def extend(self, source: str, outline: Outline, raw: Raw) -> str:
        raise ValueError(f'{self.label or self.id} documents are not extended with more files.')

    def info(self) -> dict:
        return {'id': self.id, 'label': self.label or self.id, 'accepts': list(self.accepts), 'profile': self.profile, 'genre': self.genre, 'level': self.level,
                'description': self.description}
