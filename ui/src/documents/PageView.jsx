import React, { useEffect, useState } from 'react';
import { shownSize, shownText, useSizes } from './sizes.js';
import { Paperclip } from 'lucide-react';
import { api } from '../model.js';
import { HeadingText, LanguageSwitch, useLanguage } from './Languages.jsx';
import { pressable } from './keyboard.js';
import { figureWhy, paperOf, requirementText, sender } from './pageKinds.js';
import { tableLayout, tableNotes } from './tableLayout.js';
import { pageWords } from './pageWords.js';
import { usePick } from './TableStructure.jsx';
import './pageView.css';
import { reveal } from '../reveal.js';

// Page view: the document as a person reads it on paper, with none of the workspace's marks (anchors, review states, confidence). The same
// units as Tagged view, so the two can never say different things; only the paper and the letters differ (pageKinds.js). Words that are not
// in the document are not added: what it does not state is left out of the page.
const conditions = unit => (unit.applies || []).map(row => row.text).join(' and ');

// The {values} of a sentence filled in, by the expression each holds, so a translation that puts them in another order still gets each one right
// {#T-1} in a text is a reference (DOC-086): "Table 1" in the page's words, a footnote's number raised
const referenceText = (value, w) => value.kind === 'footnote' ? <sup className="dc-mark">{value.number}</sup>
  : value.number && ['table', 'figure', 'equation'].includes(value.kind) ? `${w(value.kind)} ${value.number}` : value.text;
function filled(text, values, w, mode = '') {
  const byExpression = new Map(values.map(value => [value.expression, value]));
  let index = 0;
  return text.split(/(\{[^{}]+\})/).map((part, key) => <React.Fragment key={key}>{/^\{[^{}]+\}$/.test(part)
    ? (value => value?.pending ? <span className="pg-pending" title={value.note}>…</span> : value?.reference && value.resolved ? referenceText(value, w) : shownText(value, mode) ?? part)(byExpression.get(part.slice(1, -1)) || values[index++]) : part}</React.Fragment>);
}

function Words({ unit }) {   // text with its {values} filled in from the model; in both languages the second line is filled too (DOC-050)
  const lang = useLanguage(), mode = useSizes();
  if (!unit.text_values?.length) return <>{lang.node(unit.text)}</>;
  const second = lang.second(unit.text);
  return <>{filled(lang.main(unit.text), unit.text_values, pageWords(lang.code), mode)}{second && <small className="dc-tr">{filled(second, unit.text_values, pageWords(lang.otherCode), mode)}</small>}</>;
}

// "when ..." and "default" change what a sentence means, so the page prints them
function Holds({ unit }) {
  const w = pageWords(useLanguage().code), when = conditions(unit);
  if (!when && !unit.default) return null;
  return <span className="pg-holds"> {when && `${w('appliesWhen')}: ${when}.`}{unit.default && ` ${w('usedWhenNothingElse')}`}</span>;
}

const cellOf = cell => !cell ? '' : cell.value ? cell.value.text : cell.text || (cell.quantity ? `${cell.quantity.value} ${cell.quantity.unit}`.trim() : '');   // as written: 15.0 stays 15.0

// A cell that names a document, a rule or a part leads to it (mtstudio/documents/cell_links.py finds the names; the text stays as it was written).
function Named({ text, hits, open }) {
  const lang = useLanguage(), words = lang.main(text), second = lang.second(text), parts = [];
  let from = 0;
  for (const hit of hits) {
    const at = words.indexOf(hit.text, from);
    if (at < 0) continue;   // the same name with a second place to go to, or a translation that leaves it out
    const same = hits.filter(row => row.text === hit.text), broken = hit.status === 'dangling';
    parts.push(words.slice(from, at), <button key={at} type="button" className={`pg-link ${broken ? 'broken' : ''}`} aria-disabled={broken || undefined} title={broken ? hit.note : [...new Set(same.map(row => `${row.target.ref}: ${row.target.title}`))].join('\n')}
      onClick={event => { event.stopPropagation(); if (!broken) open(hit.target.path, 'read', hit.target.anchor); }}>{hit.text}</button>);
    from = at + hit.text.length;
  }
  return <>{parts}{words.slice(from)}{second && <small className="dc-tr">{second}</small>}</>;
}

// Row by row: a table without axes, or one where a cell has two values and each holds in its own situation (tableLayout gives null). The situation and the footnotes are printed, as they change what a value means.
function Rows({ unit, links, choose }) {
  const lang = useLanguage(), w = pageWords(lang.code), mode = useSizes(), { setPick } = usePick();
  const pickCell = (row, column) => event => { event.stopPropagation(); setPick({ anchor: unit.anchor, row, column }); choose?.(); };   // a cell on the paper says what it is made of, as in Tagged (R2-U08)
  const columnUnit = index => unit.column_units?.[index] ? shownSize(1, unit.column_units[index], mode)[1] : '';   // a length column in the chosen unit (DOC-090)
  const sized = (cell, index) => {   // a length cell in the chosen unit; null when it stays as written
    if (!mode || !cell.quantity) return null;
    const [value, to] = shownSize(cell.quantity.value, cell.quantity.unit || unit.column_units?.[index], mode);
    return value === cell.quantity.value ? null : cell.quantity.unit ? `${value} ${to}` : String(value);
  };
  const heading = (column, index) => !unit.axes?.length && unit.column_units?.[index] ? <>{lang.node(unit.column_names[index])} <span className="dc-unit">[{columnUnit(index)}]</span></> : <HeadingText text={column} />;   // a translation names the column without its unit
  const rows = unit.rows || [], held = rows.some(row => row.applies?.length), notes = tableNotes(unit).filter(note => note.kind === 'mark');
  return <><table><thead><tr>{(unit.columns || []).map((column, index) => <th key={index} className={rows.every(row => row.cells[index]?.quantity) ? 'num' : ''}>{heading(column, index)}</th>)}{held && <th>{w('appliesWhen')}</th>}</tr></thead>
    <tbody>{rows.map((row, at) => <tr key={at}>{row.cells.map((cell, index) => <td key={index} onClick={pickCell(at, index)} {...pressable(pickCell(at, index), undefined)} className={`${cell.quantity || cell.value ? 'num' : ''} ${/^\S{1,14}$/.test(cellOf(cell)) ? 'whole' : ''}`}>{sized(cell, index) ?? (cell.text && !cell.value ? <Named text={cellOf(cell)} hits={links.found.filter(hit => hit.anchor === unit.anchor && hit.row === at && hit.column === index)} open={links.open} /> : cellOf(cell))}
      {index === row.cells.length - 1 && (row.marks || []).map(marker => <sup key={marker} className="dc-mark">{marker}</sup>)}</td>)}{held && <td>{conditions(row)}</td>}</tr>)}</tbody></table>
    {notes.map(note => <div key={note.label} className="pg-note"><sup className="dc-mark">{note.label}</sup> {lang.node(note.plain || note.text)}</div>)}</>;
}

function Table({ unit, number, merged: Merged, links, choose }) {
  const lang = useLanguage(), w = pageWords(lang.code);
  return <figure className="pg-table" data-anchor={unit.anchor} data-figure={/^#/.test(unit.from || '') ? unit.from.slice(1) : undefined}>
    <figcaption>{number && `${w('table')} ${number}. `}{lang.node(unit.title)}<Holds unit={unit} /></figcaption>
    {unit.parts_list && !unit.parts_list.resolved ? <div className="pg-nofigure">{unit.parts_list.note}</div>
      : tableLayout(unit) ? <Merged unit={unit} select={() => choose?.()} /> : <Rows unit={unit} links={links} choose={choose} />}
  </figure>;
}

// The picture of a figure, or its sketch drawn by the server with the letters a table explains (mtstudio/documents/figures.py)
// The server draws from the saved file, so it is asked again each time the document is saved (`saved.hash`, DOC-056); a figure only in unsaved text cannot be drawn yet.
function Figure({ unit, path, number, place, saved }) {
  const lang = useLanguage(), w = pageWords(lang.code);
  const [shown, setShown] = useState(null);
  const query = new URLSearchParams({ path, anchor: unit.anchor, ...(saved?.hash ? { hash: saved.hash } : {}) });   // the hash also keeps a picture of an earlier save out of the browser's cache
  useEffect(() => {
    let live = true;
    setShown(null);
    if (unit.from) api(`/api/docs/figure?${query}`).then(found => live && setShown(found)).catch(error => live && setShown({ kind: 'none', why: figureWhy(error.message, saved?.unsaved) }));
    return () => { live = false; };
  }, [path, unit.anchor, unit.from, saved?.hash, saved?.unsaved]);   // eslint-disable-line react-hooks/exhaustive-deps
  const title = lang.main(unit.title);
  return <figure className="pg-figure" {...place}>
    {shown?.kind === 'sketch' ? <div className="pg-drawn" role="img" aria-label={title} dangerouslySetInnerHTML={{ __html: shown.svg }} />
      : shown?.kind === 'picture' ? <div className="pg-drawn"><img src={`/api/docs/picture?${query}`} alt={title} /></div>
        : <div className="pg-nofigure">{unit.from ? shown?.why || '' : w('notInFile')}</div>}
    <figcaption>{number && `${w('figure')} ${number}. `}{lang.node(unit.title)}</figcaption></figure>;
}

// A letter is one name in two places: pointing at A in a figure marks the A column (or row) of the tables drawn from it, and the other way round.
const nameOf = cell => (cell?.firstChild?.textContent || '').replace(/\s*[[(][^\])]*[\])]\s*$/, '').trim();
function markLetter(event) {
  const page = event.currentTarget, inFigure = event.target.closest('[data-letter]'), table = event.target.closest('[data-figure]');
  page.querySelectorAll('.pg-lit').forEach(node => node.classList.remove('pg-lit'));
  const cell = table && event.target.closest('th, td');
  if (!inFigure && !cell) return;
  const figure = inFigure ? inFigure.closest('[data-anchor]').dataset.anchor : table.dataset.figure;
  const drawn = [...page.querySelectorAll(`.pg-figure[data-anchor="${CSS.escape(figure)}"] [data-letter]`)];
  const candidates = inFigure ? [inFigure.dataset.letter] : [nameOf(cell), nameOf(cell.closest('table').querySelectorAll('thead tr:last-child th')[cell.cellIndex]), nameOf(cell.parentElement.cells[0])];
  const letter = candidates.find(name => name && drawn.some(node => node.dataset.letter === name));
  if (!letter) return;
  drawn.filter(node => node.dataset.letter === letter).forEach(node => node.classList.add('pg-lit'));
  page.querySelectorAll(`[data-figure="${CSS.escape(figure)}"] table`).forEach(sheet => sheet.querySelectorAll('tr').forEach(row => {
    const heads = [...sheet.querySelectorAll('thead tr:last-child th')], column = heads.findIndex(head => nameOf(head) === letter);
    if (column >= 0 && row.cells.length === heads.length) row.cells[column].classList.add('pg-lit');
    else if (nameOf(row.cells[0]) === letter) [...row.cells].forEach(one => one.classList.add('pg-lit'));
  }));
}

function Block({ unit, depth, page }) {
  const lang = useLanguage(), w = pageWords(lang.code), mode = useSizes(), size = (value, units) => shownSize(value, units, mode);
  const open = event => { event.stopPropagation(); page.choose(unit); };
  const holds = ['section', 'clause', 'procedure', 'message', 'table', 'figure'].includes(unit.kind);   // what holds other units (or a table) is a group, so what is inside keeps its own meaning
  const place = { 'data-anchor': unit.anchor, 'data-line': unit.locator?.mt_line, 'aria-current': page.chosen(unit) || undefined, onClick: open, ...pressable(open, holds ? 'group' : 'button'),
    'aria-label': holds && unit.title ? lang.main(unit.title) : undefined };
  const inside = (unit.children || []).map((child, index) => <Block key={index} unit={child} depth={depth + 1} page={page} />);
  if (['section', 'clause', 'procedure'].includes(unit.kind)) { const Heading = `h${Math.min(6, depth + 2)}`; return <section {...place}><Heading>{lang.node(unit.title)}</Heading>{conditions(unit) && <p><Holds unit={unit} /></p>}{inside}</section>; }
  if (unit.kind === 'list') return <ol data-anchor={unit.anchor}>{(unit.children || []).map((child, index) => <li key={index} data-anchor={child.anchor} aria-current={page.chosen(child) || undefined} onClick={event => { event.stopPropagation(); page.choose(child); }}><span {...pressable(event => { event.stopPropagation(); page.choose(child); })}><Words unit={child} /></span></li>)}</ol>;   // the item stays a list item; the words inside are what a key chooses (R2-U45)
  if (unit.kind === 'message') return <Message unit={unit} place={place}>{inside}</Message>;
  if (unit.kind === 'table') return <div {...place}><Table unit={unit} number={numberOf(unit.anchor, page.tables, 'T')} merged={page.merged} links={page.links} choose={() => page.choose(unit)} /></div>;
  if (unit.kind === 'figure') return <Figure unit={unit} path={page.path} saved={page.saved} number={numberOf(unit.anchor, page.figures, 'F')} place={place} />;
  if (unit.kind === 'requirement') return <p {...place}>{unit.anchor && <b className="pg-id">{unit.anchor}</b>}<Verdict row={page.verdicts?.[unit.anchor]} />{requirementText(unit, lang.main(unit.title), w, size)}{lang.second(unit.title) && !unit.statement && <small className="dc-tr">{requirementText(unit, lang.second(unit.title), pageWords(lang.otherCode), size)}</small>}<Holds unit={unit} />{unit.when && <span className="pg-holds"> {w('restsOn')} {unit.when}.</span>}{unit.rationale && <span className="pg-holds"> {unit.rationale}</span>}</p>;   // the id and the assumption it rests on, so a printed specification can be cited (DOC-043)
  if (unit.kind === 'parameter_value') return <p {...place}>{lang.node(unit.title)}: {String(unit.expression ?? '').replace(/^"(.*)"$/, '$1')}<Holds unit={unit} /></p>;
  if (unit.kind === 'decision') return <div {...place}><p>{lang.node(unit.text)}<Holds unit={unit} /></p>
    {page.paper !== 'mail' && unit.act?.authority && <p className="pg-act">{[`${w.state(unit.state)} ${w('by')} ${unit.act.authority}`, unit.act.signed && `${w('signed')} ${w.date(unit.act.signed)}`, unit.act.effective && `${w('inForceFrom')} ${w.date(unit.act.effective)}`].filter(Boolean).join(', ')}</p>}</div>;
  if (unit.kind === 'equation') return <p className="pg-equation" {...place}><span><Words unit={unit} /></span>{numberOf(unit.anchor, page.equations, 'E') ? <span className="pg-eqno">({numberOf(unit.anchor, page.equations, 'E')})</span> : null}</p>;
  if (unit.kind === 'quote') return <blockquote className="pg-quote" {...place}><Words unit={unit} />{unit.source && <footer>{unit.source}</footer>}</blockquote>;
  if (unit.kind === 'footnote') return null;   // printed at the foot of the page (Footnotes), cited by its number
  if (unit.kind === 'pagebreak') return <div className="pg-pagebreak" data-anchor={unit.anchor} data-line={unit.locator?.mt_line} aria-hidden="true" />;   // a mark for paper, not a stop for the keyboard (R2-U19)
  if (unit.kind === 'titlepage') { const d = page.descriptor || {};   // a cover page from the descriptor, then a new page on paper (DOC-087)
    return <div className="pg-cover" {...place}><p className="pg-cover-title">{lang.node(d.title) || d.title}</p>{unit.text && <p className="pg-cover-line"><Words unit={unit} /></p>}
      <dl>{[['number', d.id], ['revision', d.revision], ['status', d.status && w.status(d.status)], ['date', d.date && w.date(d.date)], ['issuer', d.issuer]].filter(([, value]) => value).map(([key, value]) => <React.Fragment key={key}><dt>{w(key)}</dt><dd>{value}</dd></React.Fragment>)}</dl></div>; }
  if (unit.kind === 'code') return <figure className="pg-code" {...place}>{unit.language && <figcaption>{unit.language}</figcaption>}<pre><code>{unit.text}</code></pre></figure>;   // shown as written (DOC-089)
  if (unit.kind === 'contents') return <Contents blocks={page.blocks} page={page} w={w} place={place} />;
  if (unit.kind === 'attachment') return <p className="pg-file" {...place}><Paperclip size={14} aria-hidden="true" /> {unit.text}</p>;
  if (unit.kind === 'procedure_step') return <p className="pg-step" {...place}><b>{unit.anchor}.</b><span><Words unit={unit} /></span></p>;
  if (['note', 'caution', 'warning'].includes(unit.kind)) return <p className={`pg-${unit.kind}`} {...place}>{page.paper === 'sheet' ? null : <b>{w(unit.kind)}: </b>}<Words unit={unit} /></p>;
  if (unit.statementType === 'assumption' && unit.anchor) return <p {...place}><b className="pg-id">{unit.anchor}</b><Words unit={unit} /></p>;
  return <p {...place}><Words unit={unit} /></p>;
}

function Message({ unit, place, children }) {
  const w = pageWords(useLanguage().code), from = sender(unit.header?.from), to = sender(unit.header?.to);
  return <section className="pg-message" {...place}>
    <header><i aria-hidden="true">{from.letters}</i><div><b>{from.name}</b>{from.mail && <span> {from.mail}</span>}{unit.header?.to && <small>{w('to')} {to.name}</small>}</div>
      {unit.header?.date && <time dateTime={unit.header.date}>{w.date(unit.header.date)}</time>}</header>
    {children}</section>;
}

// The revision history and who signed the document (DOC-088), at the end of a report or standard as on paper
function History({ doc, w }) {
  const rows = doc.document.revisions || [], approvals = doc.document.approvals || [];
  if (!rows.length && !approvals.length) return null;
  return <section className="pg-history">
    {rows.length > 0 && <><h2>{w('history')}</h2><table><thead><tr><th>{w('revision')}</th><th>{w('date')}</th><th>{w('change')}</th><th>{w('name')}</th></tr></thead>
      <tbody>{rows.map(row => <tr key={row.revision}><td>{row.revision}</td><td>{w.date(row.date)}</td><td>{row.change}</td><td>{row.by}</td></tr>)}</tbody></table></>}
    {approvals.length > 0 && <><h2>{w('approvals')}</h2><dl className="pg-approvals">{approvals.map((row, index) => <div key={index}><dt>{w(row.role)}</dt><dd>{row.name}{row.date && <small> {w.date(row.date)}</small>}</dd></div>)}</dl></>}
  </section>;
}

// The table of contents (DOC-087): the sections two levels down, then the tables and the figures with the numbers the page prints
function Contents({ blocks, page, w, place }) {
  const lang = useLanguage(), heads = [];
  const walk = (rows, depth) => rows.forEach(unit => { if (['section', 'clause', 'procedure'].includes(unit.kind)) { heads.push({ unit, depth }); if (depth < 1) walk(unit.children || [], depth + 1); } });
  walk(blocks, 0);
  const named = (kind, all, letter) => all.map(anchor => { const unit = page.find(anchor); return { anchor, text: `${w(kind)} ${numberOf(anchor, all, letter)}. ${lang.main(unit?.title || '')}` }; });
  const tables = named('table', page.tables, 'T'), figures = named('figure', page.figures, 'F');
  return <nav className="pg-contents" {...place} aria-label={w('contents')}><h2>{w('contents')}</h2>
    <ol>{heads.map(({ unit, depth }) => <li key={unit.anchor} className={depth ? 'sub' : ''}><GoTo anchor={unit.anchor} page={page}>{lang.main(unit.title)}</GoTo></li>)}</ol>
    {tables.length > 0 && <><h3>{w('tables')}</h3><ul>{tables.map(row => <li key={row.anchor}><GoTo anchor={row.anchor} page={page}>{row.text}</GoTo></li>)}</ul></>}
    {figures.length > 0 && <><h3>{w('figures')}</h3><ul>{figures.map(row => <li key={row.anchor}><GoTo anchor={row.anchor} page={page}>{row.text}</GoTo></li>)}</ul></>}
  </nav>;
}

// An entry of the contents: a click goes to its place on the page and chooses it (R2-U34)
function GoTo({ anchor, page, children }) {
  const go = event => {
    event.stopPropagation();
    const unit = page.find(anchor);
    if (unit) page.choose(unit);
    reveal(event.currentTarget.closest('.pg')?.querySelector(`[data-anchor="${CSS.escape(anchor)}"]`), { block: 'start', behavior: 'smooth' });
  };
  return <button type="button" className="pg-goto" onClick={go}>{children}</button>;
}

// After Check, a requirement shows how it did (R2-U12): on screen only, the printed page stays clean
function Verdict({ row }) {
  if (!row?.verdict) return null;
  const said = { pass: ['✓', 'Passes'], fail: ['✗', 'Fails'], uncertain: ['?', 'Uncertain'], unknown: ['?', 'Cannot check'], unchecked: ['–', 'Not checked'], waived: ['~', 'Waived'] }[row.verdict] || ['?', row.verdict];
  return <span className={`pg-verdict pg-verdict-${row.verdict}`} role="img" aria-label={said[1]} title={[said[1], row.value != null && `${row.value} ${row.unit || ''}`].filter(Boolean).join(': ')}>{said[0]}</span>;
}

// The footnotes (DOC-089), numbered in the order they are written, at the foot of the page
function Footnotes({ units }) {
  const notes = units.filter(unit => unit.kind === 'footnote');
  if (!notes.length) return null;
  return <ol className="pg-footnotes">{notes.map(unit => <li key={unit.anchor} data-anchor={unit.anchor}><Words unit={unit} /></li>)}</ol>;
}

const flat = blocks => blocks.flatMap(unit => [unit, ...flat(unit.children || [])]);
const anchorsOf = (blocks, kind) => blocks.flatMap(unit => [...(unit.kind === kind ? [unit.anchor] : []), ...anchorsOf(unit.children || [], kind)]);
// "according to table 4" must find Table 4: the number in T-4 is the document's own. A table beside those with another name (a formula, E-1) has no number; a document with no such names is counted.
const numberOf = (anchor, all, letter) => { const own = name => new RegExp(`^${letter}-(\\d+)$`).exec(name)?.[1]; return all.some(own) ? own(anchor) : all.indexOf(anchor) + 1; };
const facts = rows => rows.filter(([, value]) => value);

// The names in the cells of the saved document; a page without them is still a page
function useCellLinks(doc) {
  const [found, setFound] = useState([]), tables = anchorsOf(doc.document.blocks, 'table').length > 0;
  useEffect(() => {
    let live = true;
    setFound([]);
    if (tables) api(`/api/docs/cells?${new URLSearchParams({ path: doc.path })}`).then(result => live && setFound(result.cells)).catch(() => {});
    return () => { live = false; };
  }, [doc.path, doc.content_hash, tables]);   // eslint-disable-line react-hooks/exhaustive-deps -- the saved file, not each keystroke of the preview (R2-U42)
  return found;
}

export default function PageView({ doc, choose, chosen, merged, open, verdicts, saved = { hash: doc.content_hash || '', unsaved: false } }) {
  const lang = useLanguage(), w = pageWords(lang.code), d = doc.document.descriptor, paper = paperOf(d), blocks = doc.document.blocks;
  const links = { found: useCellLinks(doc), open };
  const all = flat(blocks), find = anchor => all.find(unit => unit.anchor === anchor);
  const page = { paper, choose, chosen, merged, links, tables: anchorsOf(blocks, 'table'), figures: anchorsOf(blocks, 'figure'), equations: anchorsOf(blocks, 'equation'), verdicts, path: doc.path, saved, blocks, find, descriptor: d };
  const title = lang.node(d.title || doc.document.name), summary = doc.document.summary;
  const body = blocks.map((unit, index) => <Block key={index} unit={unit} depth={0} page={page} />);
  const revision = d.revision && d.revision !== 'snapshot' ? d.revision : '';
  const label = [d.id, revision && `${w('revisionWord')} ${revision}`].filter(Boolean).join(' ');
  const feet = <><Footnotes units={all} /><History doc={doc} w={w} /></>;   // on every paper, not only A4 (R2-U11)
  if (paper === 'mail') return <article className="pg pg-mail"><LanguageSwitch /><h1>{title}</h1>{summary && <p className="pg-summary">{lang.node(summary)}</p>}{body}{feet}</article>;
  if (paper === 'note') return <article className="pg pg-notebook"><LanguageSwitch /><h1>{title}</h1>{summary && <p className="pg-summary">{lang.node(summary)}</p>}{body}{feet}</article>;
  if (paper === 'sheet') return <article className="pg pg-sheet"><div className="pg-frame"><LanguageSwitch />
    <div className="pg-notes">{body}{feet}</div>
    <dl className="pg-titleblock">{facts([['title', title], ['owner', d.issuer], ['number', d.id], ['revision', revision], ['date', w.date(d.date)], ['status', w.status(d.status)], ['size', 'A3']]).map(([name, value]) =>
      <div key={name} className={name === 'title' ? 'wide' : ''}><dt>{w(name)}</dt><dd>{value}</dd></div>)}</dl></div></article>;
  const standard = paper === 'standard', cover = blocks.some(unit => unit.kind === 'titlepage');   // a title page is the head: the title is not printed twice, wherever it is written (R2-U36)
  return <article className={`pg pg-a4 ${standard ? 'pg-standard' : 'pg-report'}`} onMouseOver={markLetter} onFocus={markLetter}><LanguageSwitch />
    {standard ? <>{!cover && <div className="pg-running"><span>{label}</span><span>{d.issuer}</span></div>}{!cover && <h1>{title}</h1>}
      {!cover && (d.date || d.status) && <p className="pg-issue">{[w.status(d.status), w.date(d.date)].filter(Boolean).join(', ')}</p>}</>
      : cover ? null : <header className="pg-head">{d.issuer && <small>{d.issuer}</small>}<h1>{title}</h1>
        <dl>{facts([['number', d.id], ['revision', revision], ['date', w.date(d.date)], ['status', w.status(d.status)]]).map(([name, value]) => <div key={name}><dt>{w(name)}</dt><dd>{value}</dd></div>)}</dl></header>}
    {summary && <p className="pg-summary">{lang.node(summary)}</p>}
    {body}
    <Footnotes units={all} />
    <History doc={doc} w={w} />
    <footer>{label}</footer></article>;
}
