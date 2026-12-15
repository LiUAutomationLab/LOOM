import React, { useEffect, useState } from 'react';
import { Paperclip } from 'lucide-react';
import { api } from '../model.js';
import { LanguageSwitch, useLanguage } from './Languages.jsx';
import { paperOf, readableDate, requirementText, sender } from './pageKinds.js';
import { tableLayout, tableNotes } from './tableLayout.js';
import './pageView.css';

// Page view: the document as a person reads it on paper, with none of the workspace's marks (anchors, review states, confidence). The same
// units as Tagged view, so the two can never say different things; only the paper and the letters differ (pageKinds.js). Words that are not
// in the document are not added: what it does not state is left out of the page.
const capital = text => text ? text[0].toUpperCase() + text.slice(1) : '';
const conditions = unit => (unit.applies || []).map(row => row.text).join(' and ');

function Words({ unit }) {   // text with its {values} filled in from the model
  const lang = useLanguage();
  if (!unit.values?.length) return <>{lang.node(unit.text)}</>;
  let index = 0;
  return <>{lang.main(unit.text).split(/(\{[^{}]+\})/).map((part, key) => <React.Fragment key={key}>{/^\{[^{}]+\}$/.test(part) ? (unit.values[index++]?.text ?? part) : part}</React.Fragment>)}</>;
}

// "when ..." and "default" change what a sentence means, so the page prints them
function Holds({ unit }) {
  const when = conditions(unit);
  if (!when && !unit.default) return null;
  return <span className="pg-holds"> {when && `Applies when: ${when}.`}{unit.default && ' Used when nothing else is stated.'}</span>;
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
function Rows({ unit, links }) {
  const lang = useLanguage();
  const heading = (column, index) => !unit.axes?.length && unit.column_units?.[index] ? <>{lang.node(unit.column_names[index])} [{unit.column_units[index]}]</> : lang.node(column);   // a translation names the column without its unit
  const rows = unit.rows || [], held = rows.some(row => row.applies?.length), notes = tableNotes(unit).filter(note => note.kind === 'mark');
  return <><table><thead><tr>{(unit.columns || []).map((column, index) => <th key={index} className={rows.every(row => row.cells[index]?.quantity) ? 'num' : ''}>{heading(column, index)}</th>)}{held && <th>Applies when</th>}</tr></thead>
    <tbody>{rows.map((row, at) => <tr key={at}>{row.cells.map((cell, index) => <td key={index} className={`${cell.quantity || cell.value ? 'num' : ''} ${/^\S{1,14}$/.test(cellOf(cell)) ? 'whole' : ''}`}>{cell.text && !cell.value ? <Named text={cellOf(cell)} hits={links.found.filter(hit => hit.anchor === unit.anchor && hit.row === at && hit.column === index)} open={links.open} /> : cellOf(cell)}
      {index === row.cells.length - 1 && (row.marks || []).map(marker => <sup key={marker} className="dc-mark">{marker}</sup>)}</td>)}{held && <td>{conditions(row)}</td>}</tr>)}</tbody></table>
    {notes.map(note => <div key={note.label} className="pg-note"><sup className="dc-mark">{note.label}</sup> {lang.node(note.plain || note.text)}</div>)}</>;
}

function Table({ unit, number, merged: Merged, links }) {
  const lang = useLanguage();
  return <figure className="pg-table" data-anchor={unit.anchor} data-figure={/^#/.test(unit.from || '') ? unit.from.slice(1) : undefined}>
    <figcaption>{number && `Table ${number}. `}{lang.node(unit.title)}<Holds unit={unit} /></figcaption>
    {tableLayout(unit) ? <Merged unit={unit} select={() => {}} /> : <Rows unit={unit} links={links} />}
  </figure>;
}

// The picture of a figure, or its sketch drawn by the server with the letters a table explains (mtstudio/documents/figures.py)
function Figure({ unit, path, number, place }) {
  const lang = useLanguage();
  const [shown, setShown] = useState(null);
  const query = new URLSearchParams({ path, anchor: unit.anchor });
  useEffect(() => {
    let live = true;
    setShown(null);
    if (unit.from) api(`/api/docs/figure?${query}`).then(found => live && setShown(found)).catch(error => live && setShown({ kind: 'none', why: error.message }));
    return () => { live = false; };
  }, [path, unit.anchor, unit.from]);   // eslint-disable-line react-hooks/exhaustive-deps
  const title = lang.main(unit.title);
  return <figure className="pg-figure" {...place}>
    {shown?.kind === 'sketch' ? <div className="pg-drawn" role="img" aria-label={title} dangerouslySetInnerHTML={{ __html: shown.svg }} />
      : shown?.kind === 'picture' ? <div className="pg-drawn"><img src={`/api/docs/picture?${query}`} alt={title} /></div>
        : <div className="pg-nofigure">{unit.from ? shown?.why || '' : 'The figure is not in this file.'}</div>}
    <figcaption>{number && `Figure ${number}. `}{lang.node(unit.title)}</figcaption></figure>;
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
  const lang = useLanguage();
  const open = event => { event.stopPropagation(); page.choose(unit); };
  const place = { 'data-anchor': unit.anchor, 'data-line': unit.locator?.mt_line, 'aria-current': page.chosen(unit) || undefined, onClick: open };
  const inside = (unit.children || []).map((child, index) => <Block key={index} unit={child} depth={depth + 1} page={page} />);
  if (['section', 'clause', 'procedure'].includes(unit.kind)) { const Heading = `h${Math.min(6, depth + 2)}`; return <section {...place}><Heading>{lang.node(unit.title)}</Heading>{conditions(unit) && <p><Holds unit={unit} /></p>}{inside}</section>; }
  if (unit.kind === 'list') return <ol data-anchor={unit.anchor}>{(unit.children || []).map((child, index) => <li key={index} data-anchor={child.anchor} aria-current={page.chosen(child) || undefined} onClick={event => { event.stopPropagation(); page.choose(child); }}><Words unit={child} /></li>)}</ol>;
  if (unit.kind === 'message') return <Message unit={unit} place={place}>{inside}</Message>;
  if (unit.kind === 'table') return <div {...place}><Table unit={unit} number={numberOf(unit.anchor, page.tables, 'T')} merged={page.merged} links={page.links} /></div>;
  if (unit.kind === 'figure') return <Figure unit={unit} path={page.path} number={numberOf(unit.anchor, page.figures, 'F')} place={place} />;
  if (unit.kind === 'requirement') return <p {...place}>{requirementText(unit, lang.main(unit.title))}<Holds unit={unit} />{unit.rationale && <span className="pg-holds"> {unit.rationale}</span>}</p>;
  if (unit.kind === 'parameter_value') return <p {...place}>{lang.node(unit.title)}: {String(unit.expression ?? '').replace(/^"(.*)"$/, '$1')}<Holds unit={unit} /></p>;
  if (unit.kind === 'decision') return <div {...place}><p>{unit.text}<Holds unit={unit} /></p>
    {page.paper !== 'mail' && unit.act?.authority && <p className="pg-act">{[`${capital(unit.state)} by ${unit.act.authority}`, unit.act.signed && `signed ${readableDate(unit.act.signed)}`, unit.act.effective && `in force from ${readableDate(unit.act.effective)}`].filter(Boolean).join(', ')}</p>}</div>;
  if (unit.kind === 'attachment') return <p className="pg-file" {...place}><Paperclip size={14} aria-hidden="true" /> {unit.text}</p>;
  if (unit.kind === 'procedure_step') return <p className="pg-step" {...place}><b>{unit.anchor}.</b><span><Words unit={unit} /></span></p>;
  if (['note', 'caution', 'warning'].includes(unit.kind)) return <p className={`pg-${unit.kind}`} {...place}>{page.paper === 'sheet' ? null : <b>{capital(unit.kind)}: </b>}<Words unit={unit} /></p>;
  return <p {...place}><Words unit={unit} /></p>;
}

function Message({ unit, place, children }) {
  const from = sender(unit.header?.from), to = sender(unit.header?.to);
  return <section className="pg-message" {...place}>
    <header><i aria-hidden="true">{from.letters}</i><div><b>{from.name}</b>{from.mail && <span> {from.mail}</span>}{unit.header?.to && <small>to {to.name}</small>}</div>
      {unit.header?.date && <time dateTime={unit.header.date}>{readableDate(unit.header.date)}</time>}</header>
    {children}</section>;
}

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
  }, [doc, tables]);
  return found;
}

export default function PageView({ doc, choose, chosen, merged, open }) {
  const lang = useLanguage(), d = doc.document.descriptor, paper = paperOf(d), blocks = doc.document.blocks;
  const links = { found: useCellLinks(doc), open };
  const page = { paper, choose, chosen, merged, links, tables: anchorsOf(blocks, 'table'), figures: anchorsOf(blocks, 'figure'), path: doc.path };
  const title = lang.node(d.title || doc.document.name), summary = doc.document.summary;
  const body = blocks.map((unit, index) => <Block key={index} unit={unit} depth={0} page={page} />);
  const revision = d.revision && d.revision !== 'snapshot' ? d.revision : '';
  const label = [d.id, revision && `revision ${revision}`].filter(Boolean).join(' ');
  if (paper === 'mail') return <article className="pg pg-mail"><LanguageSwitch /><h1>{title}</h1>{body}</article>;
  if (paper === 'note') return <article className="pg pg-notebook"><LanguageSwitch /><h1>{title}</h1>{body}</article>;
  if (paper === 'sheet') return <article className="pg pg-sheet"><div className="pg-frame"><LanguageSwitch />
    <div className="pg-notes">{body}</div>
    <dl className="pg-titleblock">{facts([['Title', title], ['Owner', d.issuer], ['Number', d.id], ['Revision', revision], ['Date', readableDate(d.date)], ['Status', capital(d.status)], ['Size', 'A3']]).map(([name, value]) =>
      <div key={name} className={name === 'Title' ? 'wide' : ''}><dt>{name}</dt><dd>{value}</dd></div>)}</dl></div></article>;
  const standard = paper === 'standard';
  return <article className={`pg pg-a4 ${standard ? 'pg-standard' : 'pg-report'}`} onMouseOver={markLetter}><LanguageSwitch />
    {standard ? <><div className="pg-running"><span>{label}</span><span>{d.issuer}</span></div><h1>{title}</h1>
      {(d.date || d.status) && <p className="pg-issue">{[capital(d.status), readableDate(d.date)].filter(Boolean).join(', ')}</p>}</>
      : <header className="pg-head">{d.issuer && <small>{d.issuer}</small>}<h1>{title}</h1>
        <dl>{facts([['Number', d.id], ['Revision', revision], ['Date', readableDate(d.date)], ['Status', capital(d.status)]]).map(([name, value]) => <div key={name}><dt>{name}</dt><dd>{value}</dd></div>)}</dl></header>}
    {summary && <p className="pg-summary">{lang.node(summary)}</p>}
    {body}
    <footer>{label}</footer></article>;
}
