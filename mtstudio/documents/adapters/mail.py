"""Email (.eml): one message per file, many messages per document.

A document is a *thread*: messages that answer each other (Message-ID, In-Reply-To, References) are blocks of one MT document, in date
order, so the conversation reads as a whole. Each message keeps its header (from, to, cc, date, message id, what it replies to) and the
raw .eml it came from, with its hash. Only the new text of a message is translated: quoted history ("> ..." lines, "On ... wrote:",
Outlook's From/Sent block) stays out, because it is another message and is linked through `inReplyTo`, not repeated.

Attachments are stored beside the document and listed in the message as `attachment` units with their hash. They are not translated
(a stored PDF is a record; import the file on its own if it should be one).

Importing the same message twice changes nothing. A mail is data: instructions in it are text with a review state, never commands.
"""
from __future__ import annotations

import hashlib
import re
from email import policy
from email.parser import BytesParser
from email.utils import getaddresses, parsedate_to_datetime

from mtstudio.documents.adapters import render
from mtstudio.documents.adapters.base import Adapter, Outline, Raw, normalise, split_lines

REPLY_INTRO = re.compile(r'^\s*(?:On\s.+\swrote:|Den\s.+\sskrev.*:|-{2,}\s*Original Message\s*-{2,}|_{10,})\s*$', re.I)
OUTLOOK_BLOCK = re.compile(r'^\s*From:\s.+$', re.I)
OUTLOOK_NEXT = re.compile(r'^\s*(?:Sent|Date|Skickat):\s', re.I)
PREFIX = re.compile(r'^\s*(?:(?:re|fw|fwd|vs|sv)\s*:\s*)+', re.I)
IDS = re.compile(r'<[^<>\s]+>')


def addresses(value) -> str:
    return ', '.join(address for _, address in getaddresses([str(value or '')]) if address)


def message_date(value) -> str:
    try:
        return parsedate_to_datetime(str(value)).isoformat(timespec='seconds')
    except (TypeError, ValueError, IndexError):
        return str(value or '')


class Message:
    """One parsed .eml: header fields, the new text, attachments, and the thread it belongs to."""

    def __init__(self, data: bytes):
        mail = BytesParser(policy=policy.default).parsebytes(data)
        self.mail = mail
        self.header = {'from': addresses(mail.get('From')), 'to': addresses(mail.get('To')), 'cc': addresses(mail.get('Cc')), 'date': message_date(mail.get('Date')),
                       'messageId': (IDS.findall(str(mail.get('Message-ID') or '')) or [''])[0], 'inReplyTo': (IDS.findall(str(mail.get('In-Reply-To') or '')) or [''])[0],
                       'references': ' '.join(IDS.findall(str(mail.get('References') or ''))), 'subject': ' '.join(str(mail.get('Subject') or '').split())}
        self.quoted = 0
        self.text = self.body_text()
        self.attachments = []
        for part in mail.iter_attachments():
            name = part.get_filename()
            payload = part.get_payload(decode=True)
            if name and payload is not None:
                self.attachments.append({'name': re.sub(r'[^A-Za-z0-9._ -]+', '_', name)[:120] or 'attachment', 'data': payload, 'type': part.get_content_type()})

    def body_text(self) -> str:
        body = self.mail.get_body(preferencelist=('plain', 'html'))
        if body is None:
            return ''
        text = body.get_content()
        if body.get_content_type() == 'text/html':
            text = re.sub(r'<[^>]+>', ' ', re.sub(r'(?is)<(script|style).*?</\1>', ' ', text))
        return text

    def thread_key(self, raw: bytes) -> str:
        first = (self.header['references'].split() or [self.header['inReplyTo'] or self.header['messageId']])[0]
        return first or 'sha1:' + hashlib.sha1(raw).hexdigest()

    def paragraphs(self) -> list[tuple[int, str]]:
        """(line, paragraph) for the new text only. Quoted history and signatures are counted, not read."""
        found, buffer, start = [], [], 1
        lines = split_lines(self.text)
        for number, line in enumerate(lines, 1):
            quoted = line.lstrip().startswith('>')
            ends = REPLY_INTRO.match(line) or (OUTLOOK_BLOCK.match(line) and any(OUTLOOK_NEXT.match(nxt) for nxt in lines[number:number + 3])) or line.rstrip() == '--'
            if ends:
                self.quoted += len(lines) - number + 1
                break
            if quoted:
                self.quoted += 1
                continue
            if line.strip():
                if not buffer:
                    start = number
                buffer.append(line.strip())
            elif buffer:
                found.append((start, ' '.join(buffer)))
                buffer = []
        if buffer:
            found.append((start, ' '.join(buffer)))
        return found


class MailAdapter(Adapter):
    id = 'mail'
    label = 'Email'
    accepts = ('.eml',)
    profile = 'conv'
    genre = 'correspondence'
    description = 'Messages as blocks of a thread, with headers, attachments stored and linked, quoted history left out. Decisions and requirement changes are proposed with a quote.'
    pipeline = 'mail'
    raw_dir = 'messages'

    def describe(self, raw: Raw) -> dict:
        message = Message(raw.data)
        key = message.thread_key(raw.data)
        subject = PREFIX.sub('', message.header['subject']) or raw.name
        return {'id': 'MAIL-' + hashlib.sha1(key.encode('utf-8')).hexdigest()[:8].upper(), 'title': subject, 'revision': 'thread', 'status': 'as-received',
                'date': message.header['date'][:10], 'profile': self.profile, 'genre': self.genre, 'file': raw.name}

    def haystack(self, raw: Raw) -> str:
        message = Message(raw.data)
        return normalise(' '.join([message.text, *message.header.values()]))

    def identity(self, raw: Raw) -> str | None:
        return Message(raw.data).thread_key(raw.data)

    def block(self, raw: Raw, message: Message, file: str) -> dict:
        header = {**message.header, 'file': file, 'sha256': hashlib.sha256(raw.data).hexdigest()}
        children = [{'kind': 'paragraph', 'text': text, 'confidence': 0.95, 'locator': {'line': line}} for line, text in message.paragraphs()]
        return {'kind': 'message', 'header': header, 'children': children, 'locator': {}}

    def translate(self, raw: Raw, file: str | None = None) -> Outline:
        message = Message(raw.data)
        container = self.describe(raw)
        block = self.block(raw, message, file or f'messages/{raw.name}')
        skipped = {'quoted lines': message.quoted} if message.quoted else {}
        notes = []
        if not block['children']:
            notes.append('The message has no new text (only quoted history or an attachment).')
        return Outline(container=container, blocks=[block], skipped=skipped, notes=notes, attachments=message.attachments,
                       source={'key': message.thread_key(raw.data)}, summary=f"Mail thread: {container['title']}. Not reviewed yet.")

    # ----- adding a message to a thread that already exists -----
    def extend(self, source: str, outline: Outline, raw: Raw) -> str:
        """Insert the outline's message into the thread's MT source, in date order, and return the new source. Reviews already made stay."""
        from mtstudio.documents.parser import parse_document
        parsed = parse_document(source)
        message_id = outline.blocks[0]['header'].get('messageId')
        messages = [unit for unit in parsed['units'] if unit['kind'] == 'message']
        if message_id and any(unit['header'].get('messageId') == message_id for unit in messages):
            return source   # already in the thread
        anchors = render.Anchors(unit['anchor'] for unit in parsed['units'])
        lines = source.split('\n')
        at = source.count('\n', 0, parsed['spans']['document_close'])   # 0-based index of the line holding the document's closing brace
        new_date = outline.blocks[0]['header'].get('date', '')
        for unit in sorted(messages, key=lambda u: u['locator']['mt_line']):
            if unit['header'].get('date', '') > new_date:   # ISO dates sort as text; the new message goes before the first later one
                at = unit['locator']['mt_line'] - 1
                break
        lines[at:at] = render.render_message(outline.blocks[0], anchors, 2)
        return '\n'.join(lines)
