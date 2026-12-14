"""Reach: bring a document in from a declared source (docs/architecture/MT_DOCUMENTS.md §14.2, §16.1).

There is one list of places the program may read from: the project's declared sources (`harness/sources.json`: an id, an address, a trust level, a licence) and the
guarded fetch that reads them (harness/webdata.py: only the declared host, no redirects off it, no private addresses, a size limit). This module adds nothing to that. It
takes what the guarded fetch returned, picks the adapter by what came back (a CSV table, a saved web page, a ReqIF export, plain text), and imports it like a dropped file,
with where it came from written in the document's source section: the system (`web`), the address, when it was read and the licence of the source.

What was fetched is data. It is translated by an adapter, never run, and any sentence in it that says shall or must is only *proposed* as a requirement for a person to review.
"""
from __future__ import annotations

import re
from pathlib import Path

from mtstudio.documents import importer
from mtstudio.harness import tools, webdata

BY_TYPE = {'text/csv': '.csv', 'application/csv': '.csv', 'text/tab-separated-values': '.tsv', 'text/html': '.html', 'application/xhtml+xml': '.html', 'text/plain': '.txt', 'text/markdown': '.md'}


def _extension(fetched: dict) -> str:
    kind = fetched['content_type']
    if kind in BY_TYPE:
        return BY_TYPE[kind]
    head = fetched['body'][:4000].decode('utf-8', errors='replace').lower()
    if kind in {'application/xml', 'text/xml'} and '<req-if' in head:
        return '.reqif'
    return '.txt'   # JSON and other XML: kept as readable text, not interpreted


def import_mcp(context, tool: str, arguments: dict | None, name: str) -> dict:
    """Import what an MCP tool returns (a mail account, a PLM, a tracker: whatever a person allowed in `harness/mcp.json`) as a document of the project.

    Only a tool the program has registered from an allowed server can be named, and it runs through the same envelope as any `reach` tool (so a run without that access
    class cannot call it). The text it returns is data. The adapter is chosen by the name given (`export.csv`, `page.html`, `notes.md`); a name with no extension is text.
    """
    if not tool.startswith('mcp.') or tool not in tools.REGISTRY:
        raise ValueError(f'{tool!r} is not an MCP tool of this project. Allowed ones: {", ".join(sorted(key for key in tools.REGISTRY if key.startswith("mcp."))) or "none"}.')
    if not context.project:
        raise ValueError('Importing from a server needs a project: the document is kept in that project.')
    envelope = tools.call(tool, context, arguments or {})
    if not envelope['ok']:
        raise ValueError(envelope['error'])
    text = envelope['data'].get('text') or ''
    if not text.strip():
        raise ValueError('The tool returned no text to import.')
    filename = re.sub(r'[^A-Za-z0-9._-]+', '_', name or '').strip('_') or tool.replace('.', '_')
    if not Path(filename).suffix:
        filename += '.txt'
    server_id = tool.split('.')[1]
    document = importer.import_file(context.root, filename, text.encode('utf-8'), project=context.project, origin='external', info={'system': f'mcp:{server_id}', 'uri': f'{tool}'})
    return {'document': document.get('reference') or document.get('path'), 'path': document.get('path'), 'tool': tool, 'characters': len(text), 'untrusted': True,
            'note': 'A server returns a limited amount of text; a longer document is cut at that limit.'}


def fetch_import(root: Path, project: str, source_id: str, path: str = '', *, client=None) -> dict:
    """Read `path` from the declared source `source_id` of the project and import it into the project's documents. Returns the document's summary and where it came from."""
    sources = webdata.read(root, project)['sources']
    if source_id not in sources:
        raise ValueError(f'There is no declared source {source_id!r}. Declared: {", ".join(sorted(sources)) or "none"}. A person declares sources for the project.')
    row = {**sources[source_id], 'id': source_id}
    fetched = webdata.fetch(row, path or '', client=client)
    stem = re.sub(r'[^A-Za-z0-9]+', '_', (path or '/').split('?')[0].rstrip('/').rsplit('/', 1)[-1]).strip('_') or source_id
    filename = stem + _extension(fetched)
    document = importer.import_file(root, filename, fetched['body'], project=project, origin='external',
                                    info={'system': 'web', 'uri': fetched['url'], 'rights': row.get('licence') or ''})
    return {'document': document.get('reference') or document.get('path'), 'path': document.get('path'), 'url': fetched['url'], 'retrieved': fetched['retrieved'], 'sha256': fetched['sha256'],
            'trust': fetched['trust'], 'adapter': filename.rsplit('.', 1)[-1], 'untrusted': True}
