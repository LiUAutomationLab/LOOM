"""The fallback for any file nothing reads yet: keep it, and write a record of it (level 0).

A PDF standard, a datasheet, a drawing, a measurement file: the project stores the file with its hash and gets an MT document that
says what it is, where it came from and under which rights, with no units. Units appear when someone cites a place in the file
(page and quoted line, sheet and cell). That is how a document is translated as far as it is used, and no further.

`verify` returns None for a record: the file cannot be searched here, so a citation from it is shown as not machine-checked.
"""
from __future__ import annotations

import re
from pathlib import Path

from mtstudio.documents.adapters.base import Adapter, Outline, Raw
from mtstudio.documents.adapters.markdown import guess_id

KINDS = {'.pdf': 'a PDF', '.docx': 'a Word document', '.xlsx': 'a spreadsheet', '.csv': 'a table of values', '.pptx': 'a presentation', '.msg': 'an Outlook message',
         '.png': 'an image', '.jpg': 'an image', '.jpeg': 'an image', '.step': 'a STEP model', '.stp': 'a STEP model', '.dxf': 'a drawing exchange file', '.xml': 'an XML file',
         '.json': 'a JSON file', '.zip': 'an archive', '.reqif': 'a ReqIF file'}


class RecordAdapter(Adapter):
    id = 'record'
    label = 'Record only'
    accepts = ()
    profile = 'narr'
    genre = 'description'
    level = 0
    description = 'Any other file is stored with its hash and described by a record; units come from citing places in it.'
    pipeline = 'record'

    def describe(self, raw: Raw) -> dict:
        identifier, guessed = guess_id(raw.name)
        return {'id': identifier, 'title': re.sub(r'[_]+', ' ', Path(raw.name).stem), 'revision': 'snapshot', 'status': 'as-received', 'date': '', 'profile': self.profile,
                'genre': self.genre, 'file': raw.name, 'id_guessed': guessed}

    def haystack(self, raw: Raw) -> str:
        return ''

    def translate(self, raw: Raw) -> Outline:
        container = self.describe(raw)
        kind = KINDS.get(Path(raw.name).suffix.lower(), 'a file')
        notes = [f'{raw.name} is {kind}: it is stored as a record. Cite the places you use from it.']
        if container.pop('id_guessed'):
            notes.append(f"The document id {container['id']!r} was guessed from the file name; change it in Write if it is wrong.")
        return Outline(container=container, blocks=[], notes=notes, summary=f'{container["title"]}: {kind}, stored as received; no content has been translated.')
