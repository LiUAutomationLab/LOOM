import React, { useEffect, useState } from 'react';
import { Bot, Box, Plus, Repeat, RotateCcw, Scissors, Snowflake, Square, X, ZoomIn } from 'lucide-react';
import { Card, Rows } from '../documents/Card.jsx';
import { AgentPanel, LayoutPanel } from './DrawingPanels.jsx';
import { DIRECTION_NAME, sheetField, viewsOf } from './drawingSource.js';
import { t } from '../i18n/index.js';

const SIZES = ['auto', 'A0', 'A1', 'A2', 'A3', 'A4'], SCALES = ['auto', '10:1', '5:1', '2:1', '1:1', '1:2', '1:5', '1:10', '1:20', '1:50', '1:100'];
const ICON = { section: Scissors, detail: ZoomIn };

function Choice({ label, value, options, names = {}, onChange }) {
  const all = options.includes(value) ? options : [value, ...options];
  return <select aria-label={label} value={value} onChange={event => onChange(event.target.value)}>{all.map(item => <option key={item} value={item}>{names[item] || item}</option>)}</select>;
}

function Tolerance({ value, onSave }) {   // written when the person leaves the field, not at every letter
  const [text, setText] = useState(value);
  useEffect(() => setText(value), [value]);
  const done = () => { if (text.trim() !== value) onSave(text.trim()); };
  return <input aria-label={t('General tolerance')} value={text} placeholder={t('ISO 2768-m')} onChange={event => setText(event.target.value)} onBlur={done} onKeyDown={event => { if (event.key === 'Enter') event.currentTarget.blur(); }} />;
}

const Millimetres = ({ label, value, set, min }) => <label><span>{label}</span><input type="number" step="any" min={min} required value={value} onChange={event => set(event.target.value)} /></label>;

function ViewForm({ kind, parents, drawing }) {
  const [parent, setParent] = useState(parents[0]?.id || ''), [axis, setAxis] = useState('x'), [at, setAt] = useState(''), [centre, setCentre] = useState(['', '', '']), [radius, setRadius] = useState('10');
  const add = event => { event.preventDefault(); if (kind === 'section') drawing.addSection(parent, axis, Number(at)); else drawing.addDetail(parent, centre.map(Number), Number(radius)); };
  return <form className="dr-form" onSubmit={add}>
    <b>{kind === 'section' ? t('New section') : t('New detail')}</b>
    <label><span>{t('In the view')}</span><select value={parent} onChange={event => setParent(event.target.value)}>{parents.map(row => <option key={row.id} value={row.id}>{row.name}</option>)}</select></label>
    {kind === 'section' ? <>
      <label><span>{t('Cut across')}</span><select value={axis} onChange={event => setAxis(event.target.value)}>{['x', 'y', 'z'].map(name => <option key={name}>{name}</option>)}</select></label>
      <Millimetres label={t('At, mm')} value={at} set={setAt} /></>
      : <>{['x', 'y', 'z'].map((name, index) => <Millimetres key={name} label={t('Centre {name}, mm', { name: name })} value={centre[index]} set={value => setCentre(now => now.map((old, place) => place === index ? value : old))} />)}
        <Millimetres label={t('Radius, mm')} value={radius} set={setRadius} min="0.001" /></>}
    <p className="dc-muted">{t('Positions are in the model\'s own coordinates.')}</p>
    <div className="dc-bar"><button type="submit" className="button">{t('Add')}</button><button type="button" className="button" onClick={() => drawing.setForm('')}>{t('Cancel')}</button></div></form>;
}

const day = text => text ? new Date(text).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' }) : '';
const times = row => `${row.quantity.replace(/^([xyz]) (-?[\d.]+)$/, '$2 mm along $1')}${row.count > 1 ? `, ${row.count} times` : ''} (${row.feature})`;

/** What differs between two sheets: a list of what came and what went. */
function Differences({ found }) {
  if (found.same) return <p className="dc-muted">{t('Nothing on the sheet differs.')}</p>;
  const rows = [...found.sheet.map(row => ['changed', `${row.name}: ${row.before} to ${row.after}`]), ...found.sizes.gone.map(row => ['gone', times(row)]), ...found.sizes.new.map(row => ['new', times(row)]),
    ...found.notes.gone.map(text => ['gone', text]), ...found.notes.new.map(text => ['new', text])];
  return <ul className="dr-changes">{rows.slice(0, 40).map(([kind, text], index) => <li key={index}><em className={kind}>{kind}</em><span>{text}</span></li>)}{rows.length > 40 && <li><span>and {rows.length - 40} more</span></li>}</ul>;
}

/** A released revision: who released it, whether the model has moved on since, and the way to change it, which is a new revision. */
function Released({ drawing, release, status }) {
  const [change, setChange] = useState(''), moved = release.model_changed || [], today = drawing.today;
  return <Card title={status === 'released' ? t('Released') : t('Released, now {status}', { status: status })} count={moved.length ? 'the model has changed' : 'as released'} tone={moved.length ? 'warn' : 'pass'}>
    <Rows rows={[['Released', day(release.released_at)], ['Approved by', release.approved_by], ['Model files', moved.length ? `${moved.length} changed since: ${moved.slice(0, 3).map(path => path.split('/').pop()).join(', ')}${moved.length > 3 ? ' and more' : ''}` : 'unchanged since']]} />
    <p className="dc-muted">{t('This is the sheet as it was released. It is kept with the drawing and is not drawn again.')}</p>
    {moved.length > 0 && <div className="dc-bar"><button type="button" className="button" disabled={Boolean(drawing.working)} onClick={drawing.compareToday}>{drawing.working === 'today' ? t('Comparing…') : t('What would differ today?')}</button></div>}
    {today && (today.available === false ? <p className="dc-bad">{today.reason}</p> : <Differences found={today} />)}
    {status === 'released' && <form className="dr-form" onSubmit={event => { event.preventDefault(); drawing.revise(change); }}>
      <label><span>{t('Change order')}</span><input value={change} placeholder={t('ECO-052, if there is one')} onChange={event => setChange(event.target.value)} /></label>
      <div className="dc-bar"><button type="submit" className="button" disabled={Boolean(drawing.working)}>{t('New revision')}</button></div></form>}</Card>;
}

/** The drawing's part of the Inspect tab: its sheet, its views and what the checks found. `row` is its line in the list of drawings. */
export default function DrawingCards({ drawing, text, row, openReview, units, choose, status }) {
  const { result, form } = drawing, sheet = result?.sheet, views = viewsOf(text), redraw = result?.redraw, problems = result?.problems || [], warnings = result?.warnings || [];
  const listed = new Set(views.map(view => view.id)), chosen = Object.keys(sheet?.views || {}).filter(id => !listed.has(id));   // views the program added by itself
  const parents = views.filter(view => view.kind === 'view' && !['iso', 'exploded'].includes(view.direction)), used = new Set(views.map(view => view.direction));
  const left = Object.keys(DIRECTION_NAME).filter(name => !used.has(name) && !(name === 'iso' && used.has('exploded')) && !(name === 'exploded' && used.has('iso')));
  const open = redraw ? redraw.items.filter(item => ['missing', 'hidden', 'unchecked', 'small'].includes(item.status)) : [];
  const release = result?.release, frozen = Boolean(release || row?.released), revisions = result?.revisions || [], changes = result?.changes;
  const auto = name => ({ auto: `Automatic${sheet?.[name] ? ` (${sheet[name]})` : ''}` });
  const mark = id => ({ onMouseEnter: () => drawing.setMarked(id), onMouseLeave: () => drawing.setMarked(null), onFocus: () => drawing.setMarked(id), onBlur: () => drawing.setMarked(null) });
  return <>
    {(problems.length > 0 || warnings.length > 0) && <Card title={t('About this sheet')} count={problems.length + warnings.length} tone={problems.length ? 'fail' : 'warn'}>
      {result.kept && <p className="dc-muted">{t('The sheet on screen is the last one that could be drawn.')}</p>}
      <ul className="dc-issues">{problems.map(said => <li key={said} className="error">{said}</li>)}{warnings.map(said => <li key={said} className="warning">{said}</li>)}</ul></Card>}
    {release && <Released drawing={drawing} release={release} status={status} />}
    {frozen && !release && result && <p className="dr-stale">{t('This revision is released. Changes to it cannot be saved: undo them and make a new revision.')}</p>}
    {row?.out_of_date && !frozen && <p className="dr-stale">{row.changed_parts?.length ? t('Saved after this drawing: {value}.', { value: row.changed_parts.join(', ') }) : t('The model was saved after this drawing.')} {t('Look at the sheet, then save the drawing.')}</p>}
    {changes && <Card title={t('Changed since {since}', { since: changes.since })} count={changes.same ? 'nothing' : ''}><Differences found={changes} /></Card>}
    {units.length > 0 && <Card title={t('Notes and limits')} count={units.length}><ul className="dr-lines">{units.map(unit => <li key={unit.anchor}><button type="button" onClick={() => choose(unit)}><em>{unit.anchor}</em><span>{unit.text || unit.title}</span></button></li>)}</ul></Card>}
    <fieldset className="dr-set" disabled={frozen}>
    <Card title={t('Sheet')}><Rows rows={[
      ['Size', <Choice key="size" label={t('Sheet size')} value={sheetField(text, 'size') || 'auto'} options={SIZES} names={auto('size')} onChange={value => drawing.set('size', value)} />],
      ['Scale', <Choice key="scale" label={t('Scale')} value={sheetField(text, 'scale') || 'auto'} options={SCALES} names={auto('scale_label')} onChange={value => drawing.set('scale', value)} />],
      ['Projection', <Choice key="projection" label={t('Projection')} value={sheetField(text, 'projection') || sheet?.projection || 'first'} options={['first', 'third']} names={{ first: 'First angle', third: 'Third angle' }} onChange={value => drawing.set('projection', value)} />],
      ['Hidden lines', <Choice key="hidden" label={t('Hidden lines')} value={sheetField(text, 'hidden') || 'on'} options={['on', 'off']} names={{ on: 'Shown', off: 'Left out' }} onChange={value => drawing.set('hidden', value)} />],
      ['Tolerance', <Tolerance key="tolerance" value={sheetField(text, 'generalTolerance')} onSave={value => drawing.set('generalTolerance', value)} />]]} /></Card>
    <Card title={t('Views')} count={views.length + chosen.length || ''}>
      <ul className="dr-views">{views.map(view => { const Icon = ICON[view.kind] || (['iso', 'exploded'].includes(view.direction) ? Box : Square);
        return <li key={view.statement} {...mark(view.id)}><Icon size={14} aria-hidden="true" /><span>{view.name}{view.note && <small>{view.kind === 'section' ? t('at {note}', { note: view.note }) : t('in {note}', { note: view.note })}</small>}</span><em>{view.id}</em>
          {view.direction !== 'front' && <button type="button" className="dc-icon" title={t('Take {name} off the sheet', { name: view.name })} aria-label={t('Take {name} off the sheet', { name: view.name })} onClick={() => { drawing.setMarked(null); drawing.remove(view.statement); }}><X size={13} /></button>}</li>; })}
        {chosen.map(id => <li key={id} {...mark(id)}><Square size={14} aria-hidden="true" /><span>{id}<small>{t('added automatically')}</small></span></li>)}</ul>
      {form ? <ViewForm key={form} kind={form} parents={parents} drawing={drawing} />
        : <div className="dc-bar">{left.length > 0 && <select aria-label={t('Add a view')} value="" onChange={event => drawing.addDirection(event.target.value)}><option value="" disabled>{t('Add a view')}</option>{left.map(name => <option key={name} value={name}>{DIRECTION_NAME[name]}</option>)}</select>}
          <button type="button" className="button" disabled={!parents.length} onClick={() => drawing.setForm('section')}><Plus size={13} /> {t('Section')}</button>
          <button type="button" className="button" disabled={!parents.length} onClick={() => drawing.setForm('detail')}><Plus size={13} /> {t('Detail')}</button>
          <button type="button" className="dc-icon" title={t('Put the four standard views back')} aria-label={t('Put the four standard views back')} onClick={drawing.standard}><RotateCcw size={14} /></button></div>}</Card>
    </fieldset>
    {revisions.length > 1 && <Card title={t('Revisions')} count={revisions.length}><Rows rows={revisions.map(item => [item.revision, [item.date, item.status, item.change && `changed by ${item.change}`, item.approved_by && `approved by ${item.approved_by}`].filter(Boolean).join(', ')])} /></Card>}
    <Card title={t('Can the part be made from it?')} count={redraw ? (redraw.passed ? 'yes' : `${open.length} open`) : ''} tone={redraw?.passed ? 'pass' : 'warn'}>
      <p className="dc-muted">{redraw ? redraw.summary : t('This is checked when the sheet is drawn.')}</p>
      {open.length > 0 && <ul className="dc-issues">{open.slice(0, 8).map((item, index) => <li key={index} className="warning">{item.role ? <button type="button" className="dr-find" title={t('Show it on the sheet')} onClick={() => drawing.pick(item.role)}>{item.feature} {item.quantity}</button> : `${item.feature} ${item.quantity}`}{item.detail ? `: ${item.detail}` : ''}</li>)}</ul>}
      <div className="dc-bar"><button type="button" className="button" onClick={openReview}>{t('Check and sign in Review')}</button></div></Card>
    {!frozen && <Card title={t('Layout and helpers')} open={false}><div className="dr-helpers">
      <LayoutPanel layout={result?.layout} critique={drawing.critique} asking={drawing.working === 'look'} onAsk={drawing.askModel} picked={drawing.picked} canApply onPick={drawing.pick} onApply={drawing.apply} />
      <AgentPanel proposals={drawing.proposals} trip={drawing.trip} onApply={drawing.apply} canApply />
      <div className="dc-bar">
        <button type="button" className="button" disabled={Boolean(drawing.working)} title={t('A local model proposes changes; only those that improve the sheet are offered')} onClick={drawing.askAgents}><Bot size={14} /> {drawing.working === 'agents' ? t('Working…') : t('Ask for proposals')}</button>
        <button type="button" className="button" disabled={Boolean(drawing.working)} title={t('The part is rebuilt from the sheet\'s sizes alone and compared with the model')} onClick={drawing.roundTrip}><Repeat size={14} /> {drawing.working === 'trip' ? t('Working…') : t('Rebuild from the sheet')}</button>
        <button type="button" className="button" disabled={Boolean(drawing.working)} title={t('Write the views, sizes and breaks the program chose into the code, so the sheet stays as it is')} onClick={drawing.bake}><Snowflake size={14} /> {t('Fix the choices')}</button></div></div></Card>}
  </>;
}
