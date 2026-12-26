"""The Studio's side of the Documents workspace: the register, one document, search, import, review, write, and the Brief link.

Every change here is made by a person from the Studio window (the server checks the Studio's own header). Agents will reach the
reading functions through their own tools later; they never mark a unit reviewed, release a document or agree to a requirement.
"""
from __future__ import annotations

import base64
import json
import binascii
from pathlib import Path

from mtstudio.documents import cite_file as cite_file_module
from mtstudio.documents import applicability, packs, bind, compare, evidence, importer, library, links, lookup, requirements, search
from mtstudio.documents.adapters import registry
from mtstudio.harness import doc_tools


def listing(root: Path, project: str | None) -> dict:
    return library.listing(root, project or None)


def read(root: Path, path: str) -> dict:
    return library.read(root, path)


def figure(root: Path, path: str, anchor: str) -> dict:
    from mtstudio.documents import figures
    return figures.show(root, path or '', anchor or '')


def find(root: Path, query: str, project: str | None, kind: str | None) -> dict:
    return search.search(root, query, project=project or None, kind=kind or None)


def links_of(root: Path, path: str, anchor: str | None) -> dict:
    """What a document or one of its units points at, and what points at it; the resolver's answer for the Links tab."""
    library.safe_path(root, path)
    index = links.index_for(root, library.project_of(path))
    anchor = anchor or None
    return {'path': path, 'anchor': anchor, 'outgoing': [doc_tools._brief_link(row) for row in index.outgoing(path, anchor)],
            'backlinks': [doc_tools._brief_link(row) for row in index.backlinks(path, anchor)], 'issues': index.issues(path)}


def cells_of(root: Path, path: str) -> dict:
    """Where the names in the cells of a document's tables lead, for the page."""
    from mtstudio.documents import cell_links
    library.safe_path(root, path)
    return {'path': path, 'cells': cell_links.of_document(links.index_for(root, library.project_of(path)), path)}


def conflicts(root: Path, path: str | None, project: str | None) -> dict:
    index = links.index_for(root, library.project_of(path) if path else (project or None))
    ref = index.docs[path]['ref'] if path and path in index.docs else None
    report = compare.conflicts(index, ref=ref)
    shown = report['conflicts'][:CONFLICT_LIMIT]   # a large library has thousands of possible pairs; the worst come first
    return {'path': path, 'statements': report['statements'], 'count': len(report['conflicts']), 'conflicts': [{k: row[k] for k in ('kind', 'possible', 'quantity', 'message')} | {'a': row['a'], 'b': row['b']} for row in shown]}


CONFLICT_LIMIT = 200


def lookup_table(root: Path, ref: str, where: dict | str | None, column: str | None, project: str | None) -> dict:
    """A lookup in a table, for the Library's look-up panel; the same function the doc.lookup tool calls."""
    index = links.index_for(root, project or None)
    if isinstance(where, str):
        try:
            where = json.loads(where or '{}')
        except ValueError:
            where = 'bad'
    if where is not None and not isinstance(where, dict):
        raise ValueError('where is the row to find, as JSON such as {"Size": "M8"}.')   # not the JSON reader's own words (R2-F40)
    try:
        return lookup.lookup(index, ref, where or {}, column or None)
    except lookup.LookupError_ as error:
        raise ValueError(str(error)) from error


def knowledge_tables(root: Path, project: str | None) -> dict:
    """The tables of the library as entries of the knowledge graph, and which models use them (table level; the cells are not nodes)."""
    from mtstudio.documents import table_links
    return table_links.knowledge(links.index_for(root, project or None))


def table_card_of(root: Path, path: str, anchor: str, project: str | None) -> dict:
    """The card of one table, for the knowledge graph's inspector; the same text as the doc.table_card tool."""
    from mtstudio.documents import table_card
    library.safe_path(root, path)
    index = links.index_for(root, project or library.project_of(path))
    doc = index.docs.get(path)
    if doc is None:
        raise ValueError(f'{path} is not a document of this library.')
    return {'card': table_card.card(index, f'{doc["ref"]}#{anchor}')}


def table_graph_of(root: Path, path: str, anchor: str, detail: str | None, project: str | None) -> dict:
    """The graph of one table (nodes and edges derived from its MT source), for the structure view; the same function as the doc.table_graph tool."""
    from mtstudio.documents import table_graph
    library.safe_path(root, path)
    index = links.index_for(root, project or library.project_of(path))
    doc = index.docs.get(path)
    if doc is None:
        raise ValueError(f'{path} is not a document of this library.')
    return table_graph.table_graph(index, f'{doc["ref"]}#{anchor}', detail or 'values')


def applicable(root: Path, path: str, anchor: str | None, project: str | None) -> dict:
    """Which units of a document apply (or whether one does), judged by the harness; the same function as the doc.applicable tool."""
    library.safe_path(root, path)
    index = links.index_for(root, project or library.project_of(path))
    if path not in index.docs:
        raise ValueError(f'{path} cannot be read.')
    return applicability.report(root, index, path, anchor or None)


def answer_applies(root: Path, payload: dict) -> dict:
    """A person answers a sentence condition (yes or no); recorded in the project's evidence ledger."""
    row = applicability.answer(root, payload.get('project'), payload.get('document') or '', payload.get('anchor') or '', payload.get('number') or 0, payload.get('answer') or '', payload.get('by'))
    return {'ledger': row['id'], 'answer': row['value']}


def closure_of(root: Path, path: str | None, project: str | None) -> dict:
    """What a document requires (with `path`), and the wanted documents of the library either way."""
    index = links.index_for(root, project or (library.project_of(path) if path else None))
    out = {'wanted': index.wanted()}
    if path:
        library.safe_path(root, path)
        if path not in index.docs:
            raise ValueError(f'{path} cannot be read.')
        out['closure'] = index.closure(path)
    return out


def models_of(root: Path, project: str) -> dict:
    """The models of a project with their parameters and current values: what a cited value can be bound to."""
    index = links.index_for(root, project)
    rows = []
    for model in index.models:
        names = links._element_names(root, model)
        values = library.model_parameters(root, model)
        rows.append({'model': model, 'name': Path(model).stem, 'parameters': [{'name': name, 'value': values.get(name, {}).get('value'), 'unit': values.get(name, {}).get('unit', '')}
                                                                               for name, row in names.items() if row['kind'] == 'parameter']})
    return {'project': project, 'models': [row for row in rows if row['parameters']]}


def countersign(root: Path, payload: dict) -> dict:
    """A second person signs off a review (not the reviewer, and only while the unit is unchanged)."""
    row = evidence.countersign(root, payload.get('project') or library.project_of(payload.get('path') or ''), payload.get('path') or '', payload.get('anchor') or '', payload.get('by') or '')
    return {'ledger': row['id'], 'signed_off_by': row['provenance']['by']}


def compile_pack(root: Path, payload: dict) -> dict:
    """A person compiles the reviewed rows of a table into a spec pack the geometry reads."""
    return packs.compile_and_write(root, payload.get('ref') or '', allow_unreviewed=bool(payload.get('allow_unreviewed')), require_signoff=bool(payload.get('require_signoff')), allow_conditional=bool(payload.get('allow_conditional')), project=payload.get('project'))


def bind_value(root: Path, payload: dict) -> dict:
    """A person binds a cited cell to a parameter: the same function as the doc.bind tool, without the proposal mark."""
    return bind.bind(root, payload.get('project'), payload.get('ref') or '', payload.get('element') or '', proposed=False, by=payload.get('by'))


def adapters() -> dict:
    return {'adapters': registry.catalog()}


def import_file(root: Path, payload: dict) -> dict:
    try:
        data = base64.b64decode(payload.get('content_base64') or '', validate=True)
    except (binascii.Error, ValueError) as error:
        raise ValueError('The file content is not valid base64.') from error
    project = payload.get('project') or None
    if payload.get('shared'):
        project = None
    return importer.import_file(root, payload.get('filename') or '', data, project=project, origin=payload.get('origin') or 'external')


def trial(root: Path, payload: dict) -> dict:
    """Try a file in the Agentic workspace: its MT file, counted against the original. Nothing is written, and the library is not read. With `claude` (a model
    name) the words of the file go to Anthropic, and Claude finds the statements: only the button in the page sends it."""
    from mtstudio.documents import statement_agent, trial as trial_module   # reads PDFs, so it is loaded only when someone tries a file
    try:
        data = base64.b64decode(payload.get('content_base64') or '', validate=True)
    except (binascii.Error, ValueError) as error:
        raise ValueError('The file content is not valid base64.') from error
    source = payload.get('source')
    if source is not None and (not isinstance(source, str) or len(source) > 1_900_000):
        raise ValueError('A document source is text of at most 1.9 MB.')
    model = payload.get('claude')
    if model is not None and (not isinstance(model, str) or source is not None):
        raise ValueError('Claude reads the file itself, not a corrected text.')
    result = trial_module.run(payload.get('filename') or '', data, source, statement_agent.claude(root, model) if model else None, model or '')
    return {**result, 'claude': statement_agent.ready(root)}


def save(root: Path, payload: dict) -> dict:
    from mtstudio.studio.studio_drawings import is_drawing, save_drawing
    if isinstance(payload.get('source'), str) and is_drawing(payload['source']):      # a drawing has its own rules for a release (studio_drawing_release.py)
        library.safe_path(root, payload.get('path'))
        save_drawing(root, payload['path'], payload['source'], payload.get('content_hash'))
        return library.read(root, payload['path'])
    source = payload.get('source')
    if isinstance(source, str):   # a person's save: a descriptor with no title, or status approved, is said before it is written, not found later
        from mtstudio.documents.parser import DocumentError, descriptor_issues, parse_document
        try:
            wrong = descriptor_issues(parse_document(source)['descriptor'])
        except DocumentError:
            wrong = []   # write_source reports the parse error itself
        if wrong:
            raise ValueError('Not saved: ' + ' '.join(wrong))
    if not payload.get('content_hash'):   # without it a save would go over whatever is on disk unseen (R2-F21)
        raise ValueError('Not saved: the save names no version of the file (content_hash). Read the document again and save.')
    return library.write_source(root, payload.get('path'), source, expected_hash=payload.get('content_hash'), seen=True)


def preview(root: Path, payload: dict) -> dict:
    """The document as unsaved text reads, for the page beside the code. Nothing is written."""
    source = payload.get('source')
    if not isinstance(source, str) or len(source) > 1_900_000:
        raise ValueError('A document source is text of at most 1.9 MB.')
    return library.read(root, payload.get('path'), source)


def review(root: Path, payload: dict) -> dict:
    """One line, or with an `anchor` a whole unit (a table and all its waiting rows). Either is recorded in the project's evidence ledger when a project is named."""
    project = payload.get('project') or library.project_of(payload.get('path') or '')
    if payload.get('anchor'):
        return evidence.review_unit(root, project, payload.get('path'), payload['anchor'], payload.get('state'), payload.get('by'))
    return evidence.review_line(root, project, payload.get('path'), payload.get('line'), payload.get('state'), payload.get('by'), payload.get('content_hash'))


def new_document(root: Path, payload: dict) -> dict:
    """A new document in `<project>/Documents/`: the specification template, or with `source` that text (File > New MT file > Document,
    whose starter the person may have edited in the dialog), or with `kind` the first text of that type (documents/starters.py)."""
    if payload.get('template'):   # a template of the project or the Standards (DOC-083)
        from mtstudio.documents import starters
        return starters.from_template(root, payload.get('project'), payload['template'], payload.get('title'), payload.get('about') or None)
    if payload.get('kind') is not None:
        from mtstudio.documents import starters
        return starters.start(root, payload.get('project'), payload['kind'], payload.get('title'), payload.get('about') or None)
    if payload.get('source') is not None:
        return library.new_document_from_source(root, payload.get('project'), payload.get('name'), payload['source'])
    return library.new_specification(root, payload.get('project'), payload.get('name'), subject=payload.get('subject') or None)


def move_document(root: Path, payload: dict) -> dict:
    """Rename or move a document within its project (DOC-011); who cites it is shown first."""
    return library.move_document(root, payload.get('path'), payload.get('to'), confirmed=payload.get('confirmed') is True)


def save_template(root: Path, payload: dict) -> dict:
    """Keep a copy of a document as a template (DOC-083)."""
    from mtstudio.documents import starters
    return starters.save_as_template(root, payload.get('path'), shared=payload.get('shared') is True)


def delete_document(root: Path, payload: dict) -> dict:
    """Move a document to its project's .trash (DOC-011); who cites it is shown first."""
    return library.delete_document(root, payload.get('path'), confirmed=payload.get('confirmed') is True)


def check(root: Path, payload: dict) -> dict:
    return requirements.check(root, payload.get('path'))


def to_brief(root: Path, payload: dict) -> dict:
    return requirements.import_to_brief(root, payload.get('path'))


def publish(root: Path, payload: dict) -> dict:
    return requirements.publish(root, payload.get('path'))


def revise(root: Path, payload: dict) -> dict:
    """The next revision of a document as a new draft (R2-F07)."""
    return requirements.revise(root, payload.get('path'), payload.get('change') or '')


def trash(root: Path, payload: dict) -> dict:
    """What is in a project's trash (R2-F27)."""
    return {'trash': library.trash_of(root, None if payload.get('shared') else payload.get('project'))}


def restore(root: Path, payload: dict) -> dict:
    """A document back from the trash (R2-F27)."""
    return library.restore_document(root, payload.get('trash'))


def attach(root: Path, payload: dict) -> dict:
    """A record of a document that stays where it is: its address and what it is, with no copy (docs/architecture/MT_DOCUMENTS.md §14.3)."""
    return importer.attach_link(root, None if payload.get('shared') else (payload.get('project') or None), uri=payload.get('uri') or '', title=payload.get('title') or '',
                                system=payload.get('system') or '', origin=payload.get('origin') or 'external', identifier=payload.get('id') or '', revision=payload.get('revision') or 'snapshot',
                                rights=payload.get('rights') or '')


def cite_file(root: Path, payload: dict) -> dict:
    """A person cites a place in the stored file (a page and the line printed there): the unit is written with its locator."""
    return cite_file_module.cite(root, payload.get('path'), payload.get('page'), payload.get('quote'), kind=payload.get('kind') or 'paragraph', expected_hash=payload.get('content_hash'))


def measure(root: Path, payload: dict) -> dict:
    """Build the models a document's values come from (mass, size, the parts list) and keep what they give until each model changes.
    `models`: paths of models in the document's project (read()['measure_needed']). Nothing is written to the document."""
    from mtstudio.documents import model_values
    path = payload.get('path') or ''
    library.safe_path(root, path)
    project = library.project_of(path)
    models = payload.get('models')
    if not isinstance(models, list) or not models or len(models) > 8 or not all(isinstance(model, str) for model in models):
        raise ValueError('Name the models to measure (at most 8).')
    errors, done = [], []
    for model in models:
        file = library.safe_path(root, model)
        if library.project_of(model) != project or file.suffix != '.mt' or library.is_document_file(file):
            raise ValueError(f'{model} is not a model of this document\'s project.')
        found = model_values.measure(root, model)
        (errors.append(found['error']) if found.get('error') else done.append(model))
    return {'path': path, 'measured': done, 'errors': errors}


def export_document(root: Path, payload: dict) -> dict:
    """The saved document as a file to download: Markdown, HTML, Word or PDF (documents/export.py), sent as base64 in the reply."""
    from mtstudio.documents import export
    made = export.export(root, payload.get('path') or '', str(payload.get('format') or ''))
    return {'filename': made['filename'], 'type': made['type'], 'data': base64.b64encode(made['data']).decode('ascii'), 'bytes': len(made['data'])}


def pictures(root: Path, payload: dict) -> dict:
    """The pictures a figure of the document can show (its Figures folder, the project's Presentations shots)."""
    from mtstudio.documents import figures
    return figures.choices(root, payload.get('path') or '')


def keep_picture(root: Path, payload: dict) -> dict:
    """A picture uploaded, or the 3D view, kept in the document's Figures folder for a figure to show."""
    from mtstudio.documents import figures
    return figures.keep_picture(root, payload.get('path') or '', payload.get('name') or 'picture', payload.get('data'))


POST = {'/api/docs/revise': revise, '/api/docs/trash': trash, '/api/docs/restore': restore, '/api/docs/pictures': pictures, '/api/docs/keep-picture': keep_picture, '/api/docs/export': export_document, '/api/docs/measure': measure, '/api/docs/cite-file': cite_file, '/api/docs/import': import_file, '/api/docs/trial': trial, '/api/docs/save': save, '/api/docs/preview': preview, '/api/docs/review': review, '/api/docs/new': new_document, '/api/docs/move': move_document, '/api/docs/delete': delete_document, '/api/docs/save-template': save_template,
        '/api/docs/check': check, '/api/docs/to-brief': to_brief, '/api/docs/publish': publish, '/api/docs/attach': attach, '/api/docs/bind': bind_value, '/api/docs/applies-answer': answer_applies, '/api/docs/compile-pack': compile_pack, '/api/docs/countersign': countersign}
