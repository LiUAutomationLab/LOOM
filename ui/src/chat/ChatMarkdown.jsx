import React, { Suspense, lazy, useState } from 'react';
import { ArrowDown, ArrowUp, ArrowUpRight, Check, Copy, Download, FileText } from 'lucide-react';
import { isGap } from './documentSources.js';
import { looksLikeMt, parseBlocks, plainText, sortRows, tableCsv } from './chatMarkdown.js';
import MtCode from '../MtCode.jsx';
import { t } from '../i18n/index.js';

const MermaidView = lazy(() => import('../agentic/MermaidView.jsx'));   // a ```mermaid block in a reply is drawn, with its text below

// `links` makes an answer's references live: cite(numbers, key) draws a citation [2] of the turn's tool results, code(text, key) a module name
// of the open file as a link (null when it is not one), link(part, key, label) an address of its own (null for an ordinary web link). Without them a citation stays the text it was written as.
// A library file named in an answer (`User Library/Table/TableAssembly.mt`) opens that file; a web link opens in the browser, never in the app.
const LIBRARY_FILE = /^(?:User|Standard) Library\/[^\n`]+\.mt$/;
const openFile = path => window.dispatchEvent(new CustomEvent('mt-open-model', { detail: { path } }));
const refBefore = (parts, i) => { let at = i - 1; while (at >= 0 && parts[at].t === 'text' && !parts[at].v.trim()) at--; return parts[at]?.t === 'ref' ? parts[at].v : ''; };   // two lines of one document side by side: the second chip leaves its name out
// A bold that opens a line and has words after it is a lead-in ("**Grid:** two grooves..."): coloured as a heading. CSS :first-child cannot tell, as it
// skips the text before an element: a bold size in the middle of a sentence came out orange like a warning (2026-12-22).
const leadIn = parts => parts[0]?.t === 'bold' && parts.slice(1).some(part => part.t !== 'text' || part.v.trim());
const inline = (parts, key = '', links = null, lead = false) => parts.map((part, i) => part.t === 'bold' ? <strong key={key + i} className={lead && i === 0 && leadIn(parts) ? 'mtc-lead' : undefined}>{inline(part.children, `${key}${i}.`, links)}</strong>
  : part.t === 'italic' ? <em key={key + i}>{inline(part.children, `${key}${i}.`, links)}</em>
  : part.t === 'link' ? links?.link?.(part, key + i, inline(part.children, `${key}${i}.`, links)) || <a key={key + i} className="chat-link" href={part.href} target="_blank" rel="noopener noreferrer" title={part.href}>{inline(part.children, `${key}${i}.`, links)}<ArrowUpRight size={11} aria-hidden="true" /></a>
  : part.t === 'code' && LIBRARY_FILE.test(part.v) ? <button key={key + i} type="button" className="chat-file-link" title={t('Open {v}', { v: part.v })} onClick={() => openFile(part.v)}>
      <FileText size={12} aria-hidden="true" /><code>{part.v.split('/').pop()}</code></button>
  : part.t === 'code' ? (links?.code?.(part.v, key + i) || <code key={key + i}>{part.v}</code>)
  : part.t === 'cite' ? (links?.cite?.(part.v, key + i) || <React.Fragment key={key + i}>[{part.v.join(', ')}]</React.Fragment>)
  : part.t === 'ref' ? (links?.ref?.(part.v, key + i, refBefore(parts, i)) || <React.Fragment key={key + i}>[{part.v}]</React.Fragment>)
  : <React.Fragment key={key + i}>{part.v}</React.Fragment>);

/** A small copy button with a tick for a moment after. */
export function CopyText({ text, label = 'Copy', className = 'chat-md-tool' }) {
  const [done, setDone] = useState(false);
  return <button type="button" className={className} title={done ? t('Copied') : label} aria-label={label}
    onClick={() => navigator.clipboard?.writeText(text).then(() => { setDone(true); window.setTimeout(() => setDone(false), 1400); }).catch(() => {})}>
    {done ? <Check size={13} /> : <Copy size={13} />}<span>{done ? t('Copied') : label}</span></button>;
}

/** A fenced block with a header: its language and Copy, as in other chats. */
function CodeBlock({ language, text, children }) {
  return <div className="chat-code">
    <div className="chat-code-head"><span>{language || 'text'}</span><CopyText text={text} /></div>
    {children || <pre><code>{text}</code></pre>}
  </div>;
}

/** A table: click a column head to sort it (numbers as numbers), Copy as CSV or save it. */
function Table({ block, links }) {
  const [sort, setSort] = useState(null);   // { column, down }
  const rows = sort ? sortRows(block.rows, sort.column, sort.down) : block.rows;
  const csv = tableCsv(block);
  const save = () => {
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv' }));
    link.download = 'table.csv'; link.click();
    window.setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  };
  return <div className="chat-table-wrap">
    <div className="chat-table" role="region" tabIndex={0} aria-label={t('Table')}><table><thead><tr>{block.head.map((cell, j) =>
      <th key={j} style={{ textAlign: block.align[j] }} aria-sort={sort?.column === j ? (sort.down ? 'descending' : 'ascending') : 'none'}>
        <button type="button" title={t('Sort by this column')} onClick={() => setSort(current => current?.column === j ? (current.down ? null : { column: j, down: true }) : { column: j, down: false })}>
          {inline(cell, '', links)}{sort?.column === j && (sort.down ? <ArrowDown size={11} /> : <ArrowUp size={11} />)}</button></th>)}</tr></thead>
      <tbody>{rows.map((row, r) => <tr key={r}>{row.map((cell, j) => <td key={j} style={{ textAlign: block.align[j] }}>{inline(cell, `${r}.${j}.`, links)}</td>)}</tr>)}</tbody></table></div>
    <div className="chat-table-tools"><CopyText text={csv} label={t('Copy as CSV')} /><button type="button" className="chat-md-tool" title={t('Save as a CSV file')} onClick={save}><Download size={13} /><span>CSV</span></button></div>
  </div>;
}

/** An assistant reply as formatted text. Built from React elements, never from HTML, so nothing the model writes can run. */
export default function ChatMarkdown({ text, links }) {
  return <div className="chat-md">{parseBlocks(text).map((block, i) => {
    if (block.type === 'code' && block.language === 'mermaid') return <div key={i} className="chat-mermaid">
      <Suspense fallback={<pre><code>{block.text}</code></pre>}><MermaidView text={block.text} /></Suspense>
      <details><summary>{t('Mermaid text')}</summary><pre><code>{block.text}</code></pre></details></div>;
    if (block.type === 'code' && (/^mt$/i.test(block.language || '') || looksLikeMt(block.language, block.text))) return <CodeBlock key={i} language="MT" text={block.text}><MtCode text={block.text} /></CodeBlock>;
    if (block.type === 'code') return <CodeBlock key={i} language={block.language} text={block.text} />;
    if (block.type === 'table') return <Table key={i} block={block} links={links} />;
    if (block.type === 'heading') return <h4 key={i}>{inline(block.inlines, '', links)}</h4>;
    if (block.type === 'quote') return <blockquote key={i}>{block.lines.map((line, j) => <p key={j}>{inline(line, `${j}.`, links)}</p>)}</blockquote>;
    if (block.type === 'ul') return <ul key={i}>{block.items.map((item, j) => <li key={j}>{inline(item, `${j}.`, links, true)}</li>)}</ul>;
    if (block.type === 'ol') return <ol key={i} start={block.start}>{block.items.map((item, j) => <li key={j}>{inline(item, `${j}.`, links, true)}</li>)}</ol>;
    return <p key={i} className={links?.gap && isGap(plainText(block.lines[0])) ? 'mtc-gap' : undefined}>{block.lines.map((line, j) => <React.Fragment key={j}>{j > 0 && <br />}{inline(line, `${j}.`, links, true)}</React.Fragment>)}</p>;
  })}</div>;
}

export { plainText };
