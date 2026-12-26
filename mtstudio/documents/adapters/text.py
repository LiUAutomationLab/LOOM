"""Plain text: blank lines separate paragraphs and nothing else is read into it (a `#` is a character, not a heading)."""
from __future__ import annotations

from pathlib import Path

from mtstudio.documents.adapters.base import Adapter, Outline, Raw, split_lines
from mtstudio.documents.adapters.markdown import guess_id


class TextAdapter(Adapter):
    id = 'text'
    label = 'Plain text'
    accepts = ('.txt', '.text')
    profile = 'narr'
    genre = 'description'
    description = 'Paragraphs only. Sentences that say shall, must or should are proposed as requirements.'
    pipeline = 'text'

    def describe(self, raw: Raw) -> dict:
        identifier, guessed = guess_id(raw.name)
        return {'id': identifier, 'title': Path(raw.name).stem, 'revision': 'snapshot', 'status': 'as-received', 'date': '', 'profile': self.profile, 'genre': self.genre,
                'file': raw.name, 'id_guessed': guessed}

    def translate(self, raw: Raw) -> Outline:
        container = self.describe(raw)
        notes = [f"The document id {container['id']!r} was guessed from the file name; change it in Write if it is wrong."] if container.pop('id_guessed') else []
        blocks, buffer, start = [], [], 1
        for number, line in enumerate(split_lines(raw.text()), 1):
            if line.strip():
                if not buffer:
                    start = number
                buffer.append(line.strip())
            elif buffer:
                blocks.append({'kind': 'paragraph', 'text': ' '.join(buffer), 'confidence': 0.9, 'locator': {'line': start}})
                buffer = []
        if buffer:
            blocks.append({'kind': 'paragraph', 'text': ' '.join(buffer), 'confidence': 0.9, 'locator': {'line': start}})
        return Outline(container=container, blocks=blocks, notes=notes)
