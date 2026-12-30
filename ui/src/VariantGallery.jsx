import React, { useEffect, useMemo, useRef, useState } from 'react';
import { escCloses } from './dialogEscape.js';
import { BookmarkPlus, Check, Columns2, ImageDown, LayoutGrid, LineChart, Play, Square, TriangleAlert, X } from 'lucide-react';
import InfoTip from './InfoTip.jsx';
import SweepChart from './SweepChart.jsx';
import SweepMeasurePicker from './SweepMeasurePicker.jsx';
import { handedDesigns, applyRequest, buildOneByOne, cardFrame, configurationFrom, keepGallery, keptGallery, compareLine, differenceNote, galleryCards, pickCard, sharedFrame, sortCards } from './variantGallery.js';
import { variantPicture } from './variantPicture.js';
import { briefBroken, briefLines, sweepRange, sweepValues, unitOf, withBriefMeasures } from './sweepValues.js';
import { useBriefLimits } from './briefLimits.js';
import SweepFitted, { checkRows } from './SweepFitted.jsx';
import { useDisplayUnits } from './documentSettings.js';
import { checkRules } from './p6/configTools.js';
import { t } from './i18n/index.js';

// Review > Gallery (also a page of the Parameters window): the model's variants side by side as pictures with their figures: one value of a
// swept parameter each, or each saved configuration. Pick two and Compare in 3D shows the second solid over the first as a ghost in the 3D
// view (the Optimise preview, mt-design-preview). Nothing in the model changes; Done puts the 3D view back. Variants are built one at a time,
// so each card shows as it lands and Stop ends the run (audit EXP-021).
const MAX = 12;   // a picture each costs a rebuild and a render: a gallery is a handful, a long range is what Sweep's chart is for
const VIEWS = [['iso', 'Iso'], ['front', 'Front'], ['right', 'Right'], ['top', 'Top']];
const SORTS = [['', 'As built'], ['volume', 'Volume'], ['mass', 'Mass'], ['size', 'Largest size']];

const startSweep = parameter => ({ parameter: parameter?.name || '', ...sweepRange(parameter?.default, { domain: parameter?.domain, type: parameter?.type }), steps: '6' });

export default function VariantGallery({ parameters = [], configs = [], configsInFile = false, rules = [], tools, onClose, onError, embedded = false, initial = null, onComparing }) {
  const display = useDisplayUnits();
  const swept = parameters.filter(row => row.default);
  const before = useMemo(() => keptGallery(tools.path, tools.currentSource?.()), []);   // the last gallery of this model, if it has not changed since
  const designs = useMemo(() => handedDesigns(initial, MAX), [initial]);
  const [source, setSource] = useState(designs.length ? 'values' : initial?.source === 'configs' ? 'configs' : before?.from && before.from !== 'values' ? before.from : configs.length >= 2 ? 'configs' : 'sweep');
  const [sweep, setSweep] = useState(() => before?.sweep || startSweep(swept[0]));
  const [touched, setTouched] = useState(Boolean(before?.sweep));
  const [chosen, setChosen] = useState(() => initial?.names || before?.chosen || configs.slice(0, MAX).map(config => config.name));
  const [extra, setExtra] = useState(before?.extra || []);
  const [result, setResult] = useState(designs.length ? null : before?.result || null), [busy, setBusy] = useState(false), [error, setError] = useState(''), [note, setNote] = useState('');
  const [progress, setProgress] = useState(null), stop = useRef(false);
  const brief = useBriefLimits(tools), asked = withBriefMeasures(extra, brief.limits);   // the Brief's measures are taken too: a card says which requirement it misses (EXP-052)
  const [picked, setPicked] = useState([]), [comparing, setComparing] = useState(null);
  const [view, setView] = useState('iso'), [sortBy, setSortBy] = useState(''), [hideFailed, setHideFailed] = useState(false), [asChart, setAsChart] = useState(false);
  const current = swept.find(row => row.name === sweep.parameter);
  // The parameter list may arrive after the window opened, and a value may change while it is open (Drive joints): the range follows until
  // the person types in it (EXP-006).
  useEffect(() => {
    if (touched) return;
    const row = swept.find(item => item.name === sweep.parameter) || swept[0];
    const next = startSweep(row);
    if (next.parameter !== sweep.parameter || next.from !== sweep.from || next.to !== sweep.to) setSweep(previous => ({ ...next, steps: previous.steps }));
  }, [parameters]);   // eslint-disable-line react-hooks/exhaustive-deps
  const cards = useMemo(() => galleryCards(result, display, current?.default), [result, display, current?.default]);
  const shown = useMemo(() => sortCards(hideFailed ? cards.filter(card => card.ok || card.pending) : cards, sortBy === 'size' ? 'size' : sortBy), [cards, sortBy, hideFailed]);
  const pictures = useMemo(() => { const frame = sharedFrame(cards); return Object.fromEntries(cards.map(card => [card.key, card.ok ? variantPicture(card.meshes, cardFrame(card, frame), undefined, view) : null])); }, [cards, view]);
  const broken = card => {
    if (!card.ok || !rules.length) return [];
    const config = card.variant.configuration ? configs.find(row => row.name === card.variant.configuration) || { values: card.variant.values } : { values: card.variant.values };
    return checkRules(rules, config, parameters).filter(row => !row.ok);
  };
  useEffect(() => () => { stop.current = true; window.dispatchEvent(new CustomEvent('mt-design-preview', { detail: null })); }, []);   // closing stops a run and puts the model back
  useEffect(() => { onComparing?.(Boolean(comparing)); }, [comparing]);   // eslint-disable-line react-hooks/exhaustive-deps

  const build = async event => {
    event?.preventDefault();
    setError(''); setNote(''); setPicked([]);
    let params;
    if (source === 'values') {   // designs handed over by another page (Optimise > Show in gallery): plain parameter values, each built as its own set
      if (designs.length < 1) { setError('No designs were handed over.'); return; }
      params = { sets: designs.map(row => ({ name: row.label, values: row.values })), meshes: true };
    } else if (source === 'configs') {
      const sets = configs.filter(config => chosen.includes(config.name)).slice(0, MAX);
      if (sets.length < 2) { setError(configs.length < 2 ? 'Save two or more configurations first (Parameters > Configurations).' : 'Choose two or more configurations.'); return; }
      params = { sets: sets.map(config => ({ name: config.name, configuration: config.name, values: config.values || {} })), meshes: true };   // a configuration saved in the file is built whole: values, suppressions, materials
    } else {
      const asked = Number(sweep.steps) || 0;
      const made = sweepValues(sweep.from, sweep.to, Math.min(asked, MAX), unitOf(current?.default), { integer: current?.type === 'Integer' });
      if (made.error) { setError(made.error.replace('Steps', 'Variants')); return; }
      setNote([asked > MAX ? `At most ${MAX} variants: ${MAX} are built. Sweep charts a longer range.` : '', made.note || ''].filter(Boolean).join(' '));
      params = { parameter: sweep.parameter, values: made.values, meshes: true };
    }
    if (asked.length) params.measures = asked.map(item => item.id);
    stop.current = false;
    setBusy(true);
    const total = (params.sets || params.values).length;
    setProgress({ done: 0, total });
    try {
      const built = await buildOneByOne(tools.sweep, params, { onRow: (sofar, done) => { setResult(sofar); setProgress({ done, total }); }, stopped: () => stop.current });
      setResult(built);
      if (!built.stopped) keepGallery(tools.path, tools.currentSource?.(), { from: source, sweep, chosen, extra, result: built });
    } catch (failure) { setError(failure.message || String(failure)); onError?.(failure.message || String(failure)); } finally { setBusy(false); setProgress(null); }
  };
  const compare = () => {
    const [first, second] = picked.map(key => cards.find(card => card.key === key));
    if (!first || !second) return;
    const detail = { label: `${second.title} over ${first.title}`, meshes: second.meshes, baseline: first.meshes };
    window.dispatchEvent(new CustomEvent('mt-design-preview', { detail }));
    const pair = { first, second, found: undefined };
    setComparing(pair);
    // then the exact material removed (red) and added (green), as Optimise's compare shows it; drawn when it comes, if this pair is still shown
    (async () => {
      let found;
      try { found = (await tools.variantDifference({ a: first.variant, b: second.variant }))?.difference || null; } catch (failure) { found = { exact: false, why: failure.message || String(failure) }; }
      setComparing(currentPair => {
        if (currentPair !== pair) return currentPair;
        if (found?.exact) window.dispatchEvent(new CustomEvent('mt-design-preview', { detail: { ...detail, difference: found } }));
        return { ...pair, found };
      });
    })();
  };
  // Apply: the card's variant becomes the model (one step in the draft, so Undo takes it back); the gallery closes on the changed model.
  const apply = async card => {
    const request = applyRequest(card, configsInFile);
    if (!request) return;
    setBusy(true);
    try { await tools.run(request.command, request.params); done(); } catch (failure) { onError?.(failure.message || String(failure)); } finally { setBusy(false); }
  };
  // Save as configuration: the card's value kept as a named configuration of the file, next to the others (EXP-053).
  const keep = async card => {
    const made = configurationFrom(card, parameters, configs);
    if (!made) return;
    setBusy(true);
    try { await tools.run('configuration.save', { rows: made.rows }); /* rules stay as they are */ setNote(`Saved as the configuration "${made.name}".`); }
    catch (failure) { setError(failure.message || String(failure)); } finally { setBusy(false); }
  };
  const sheet = () => savePictureSheet(shown.filter(card => pictures[card.key]), pictures, `${String(tools.path || 'model').split('/').pop().replace(/\.mt$/, '')}_gallery.png`);
  const done = () => { stop.current = true; window.dispatchEvent(new CustomEvent('mt-design-preview', { detail: null })); onClose?.(); };
  const back = () => { window.dispatchEvent(new CustomEvent('mt-design-preview', { detail: null })); setComparing(null); };

  if (comparing) {
    const changes = compareLine(comparing.first, comparing.second);
    return <div className="gallery-compare-bar" role="region" aria-label={t('Comparing variants')}>
      <Columns2 size={16} />
      <span className="gallery-compare-text"><b>{comparing.second.title}</b> {t('(solid) over')} <b>{comparing.first.title}</b> {t('(ghost)')}{changes.length ? <> · {changes[0]}{changes.length > 1 && <details className="gallery-compare-more"><summary>{changes.length - 1} more</summary>{changes.slice(1).map(line => <div key={line}>{line}</div>)}</details>}</> : ''}
        <small className="gallery-difference">{differenceNote(comparing.found)}</small></span>
      <button type="button" className="button" onClick={back}><LayoutGrid size={14} />{t('Back to the gallery')}</button>
      <button type="button" className="button primary" onClick={done}>{t('Done')}</button>
    </div>;
  }

  // Designs handed over (Optimise > Show in gallery) are built at once: the person asked to see them.
  useEffect(() => { if (designs.length) build(); }, [designs]);   // eslint-disable-line react-hooks/exhaustive-deps
  const sweepCard = sweep.from === '' || sweep.to === '';
  const body = <>
    <div className="gallery-source" role="radiogroup" aria-label={t('Variants from')}>
      {designs.length > 0 && <button type="button" role="radio" aria-checked={source === 'values'} className={source === 'values' ? 'active' : ''} disabled={busy} onClick={() => { setSource('values'); setResult(null); }}>{t('Chosen designs ({length})', { length: designs.length })}</button>}
      <button type="button" role="radio" aria-checked={source === 'sweep'} className={source === 'sweep' ? 'active' : ''} disabled={busy} onClick={() => { setSource('sweep'); setResult(null); }}>{t('One parameter, several values')}</button>
      <button type="button" role="radio" aria-checked={source === 'configs'} className={source === 'configs' ? 'active' : ''} disabled={busy} onClick={() => { setSource('configs'); setResult(null); }}>{t('Saved configurations ({length})', { length: configs.length })}</button>
    </div>
    {source === 'sweep' ? <form className="sweep-form" onSubmit={build}>
      <label>{t('Parameter')}<select aria-label={t('Gallery parameter')} value={sweep.parameter} disabled={busy} onChange={event => { setTouched(false); setSweep({ ...startSweep(swept.find(row => row.name === event.target.value)), steps: sweep.steps }); }}>{swept.map(row => <option key={row.name}>{row.name}</option>)}</select></label>
      <label>{t('From')}<input aria-label={t('Gallery from')} value={sweep.from} disabled={busy} placeholder={current?.domain?.[0] || ''} onChange={event => { setTouched(true); setSweep({ ...sweep, from: event.target.value }); }} /></label>
      <label>{t('To')}<input aria-label={t('Gallery to')} value={sweep.to} disabled={busy} placeholder={current?.domain?.[1] || ''} onChange={event => { setTouched(true); setSweep({ ...sweep, to: event.target.value }); }} /></label>
      <label>{t('Variants')}<input aria-label={t('Gallery variants')} type="number" min="2" max={MAX} value={sweep.steps} disabled={busy} onChange={event => { setTouched(true); setSweep({ ...sweep, steps: event.target.value }); }} /></label>
      <BuildButton busy={busy} disabled={!sweep.parameter || sweepCard} onStop={() => { stop.current = true; }} label={t('Build the gallery')} />
      {!busy && sweepCard && sweep.parameter && <small className="dialog-hint">{current?.default ? t('{name} is {default}: type a From and To.', { name: current.name, default: current.default }) : t('Type a From and To.')}</small>}
    </form> : source === 'values' ? <div className="sweep-form">
      <span className="gallery-chips" role="list" aria-label={t('Designs to show')}>{designs.map(row => <span key={row.label} role="listitem" className="pw-chip" title={Object.entries(row.values).map(([name, value]) => `${name} = ${value}`).join('\n')}>{row.label}</span>)}</span>
      <BuildButton busy={busy} disabled={!designs.length} onStop={() => { stop.current = true; }} label={t('Build {length}', { length: designs.length })} onClick={build} />
    </div> : <div className="sweep-form">
      {configs.length >= 2 ? <span className="gallery-chips" role="group" aria-label={t('Configurations to show')}>{configs.map(config => <button type="button" key={config.name} className="pw-chip" aria-pressed={chosen.includes(config.name)} disabled={busy}
        onClick={() => setChosen(chosen.includes(config.name) ? chosen.filter(name => name !== config.name) : [...chosen, config.name])}><Check size={12} />{config.name}</button>)}</span>
        : <span className="dialog-hint">{t('Save two configurations first.')} <InfoTip about="configurations">You make them in Parameters &gt; Configurations.</InfoTip></span>}
      <BuildButton busy={busy} disabled={configs.length < 2 || chosen.length < 2} onStop={() => { stop.current = true; }} label={t('Build {value}', { value: Math.min(chosen.length, MAX) })} onClick={build} />
    </div>}
    <div className="gallery-tools">
      <SweepMeasurePicker tools={tools} value={extra} onChange={setExtra} disabled={busy} />
      {cards.length > 0 && <>
        <label>{t('Sort')}<select aria-label={t('Sort the cards')} value={sortBy} onChange={event => setSortBy(event.target.value)}>{SORTS.map(([id, label]) => <option key={id} value={id}>{label}</option>)}{extra.map(item => <option key={item.id} value={item.id}>{item.label}</option>)}</select></label>
        <label>{t('View')}<select aria-label={t('Picture view')} value={view} onChange={event => setView(event.target.value)}>{VIEWS.map(([id, label]) => <option key={id} value={id}>{label}</option>)}</select></label>
        <label className="gallery-check"><input type="checkbox" checked={hideFailed} onChange={event => setHideFailed(event.target.checked)} />{t('Hide failed')}</label>
        {result?.rows && <button type="button" className="button" aria-pressed={asChart} onClick={() => setAsChart(!asChart)}><LineChart size={14} />{asChart ? t('Pictures') : t('Chart')}</button>}
        <button type="button" className="button" title={t('Download the pictures and figures as one PNG')} disabled={busy || !Object.values(pictures).some(Boolean)} onClick={sheet}><ImageDown size={14} />{t('Picture sheet')}</button>
      </>}
    </div>
    {progress && <div className="sweep-progress" role="status"><span style={{ width: `${(100 * progress.done) / Math.max(1, progress.total)}%` }} /><small>{t('{done} of {total} built', { done: progress.done, total: progress.total })}</small></div>}
    {result?.stopped && <p className="dialog-hint" role="status">{t('Stopped: {length} of the variants were built.', { length: cards.length })}</p>}
    {error && <p role="alert" className="three-group-error">{error}</p>}
    {note && <p className="dialog-hint" role="status">{note}</p>}
    {!cards.length && !busy && <p className="dialog-hint">{t('The model does not change.')} <InfoTip about={t('the gallery')}>{t('Each variant is rebuilt and drawn from the same angle at the same scale, with its volume, mass and size.')}</InfoTip></p>}
    {asChart && result?.rows ? <SweepChart rows={result.rows.filter(row => !row.pending)} parameter={result.parameter} current={current?.default} extra={asked} display={display} limits={briefLines(brief.limits, display)} />
      : shown.length > 0 && <ul className="gallery-grid">{shown.map(card => {
        const on = picked.indexOf(card.key), failing = broken(card), misses = briefBroken(card, brief.limits), keeps = configurationFrom(card, parameters, configs);
        return <li key={card.key} className="gallery-cell"><button type="button" className={`gallery-card ${card.ok ? '' : card.pending ? 'pending' : card.refused ? 'refused' : 'failed'} ${on >= 0 ? 'picked' : ''} ${card.now ? 'now' : ''} ${failing.length ? 'breaks' : ''}`} aria-pressed={on >= 0} disabled={!card.ok} title={card.ok ? t('Pick it to compare') : card.error} onClick={() => setPicked(currentPicks => pickCard(currentPicks, card))}>
          <span className="gallery-picture">{card.pending ? <span className="dialog-hint">{busy ? t('Waiting…') : t('Not built')}</span> : pictures[card.key] ? <img src={pictures[card.key]} alt={`${card.title}`} /> : card.ok ? <span className="dialog-hint">{t('No picture')}</span> : <X size={28} />}</span>
          {on >= 0 && <span className="gallery-badge">{on === 0 ? 'A' : 'B'}</span>}
          <b>{card.title}{card.now ? ' · now' : ''}</b>
          {card.ok ? <>{card.figures.map(item => <small key={item.id}>{item.label}: {item.text}</small>)}
            {asked.map(item => card.measures[item.id] && <small key={item.id}>{item.label}: {Number.isFinite(card.measures[item.id].value) ? `${Number(card.measures[item.id].value.toPrecision(4))} ${card.measures[item.id].unit || ''}` : card.measures[item.id].error || card.measures[item.id].status}</small>)}
            {card.warnings.length > 0 && <small className="gallery-warn" title={card.warnings.join('\n')}><TriangleAlert size={11} /> {card.warnings.length === 1 ? t('a warning') : t('{length} warnings', { length: card.warnings.length })}</small>}
            {failing.length > 0 && <small className="gallery-warn" title={failing.map(row => row.rule).join('\n')}><TriangleAlert size={11} /> breaks {failing[0].rule}</small>}
            {misses.length > 0 && <small className="gallery-warn" title={misses.map(item => `${item.id} ${item.title}: ${item.op} ${item.limit} ${item.unit}`).join('\n')}><TriangleAlert size={11} /> misses {misses.map(item => item.id).join(', ')}</small>}</>
            : !card.pending && <small className={card.refused ? 'dialog-hint' : 'three-group-error'}>{card.error}</small>}
        </button>{(applyRequest(card, configsInFile) || keeps) && <span className="gallery-actions">
          {keeps && <button type="button" className="button gallery-apply" disabled={busy} title={t('Keep this value as the configuration "{name}"', { name: keeps.name })} onClick={() => keep(card)}><BookmarkPlus size={12} />{t('Save')}</button>}
          {applyRequest(card, configsInFile) && <button type="button" className="button gallery-apply" disabled={busy} title={t('Make this variant the model (Undo takes it back)')} onClick={() => apply(card)}>{t('Apply')}</button>}</span>}</li>;
      })}</ul>}
    {result && !busy && (() => {
      const raw = result.sets || result.rows || [], items = cards.map((card, index) => ({ ...raw[index], ...card, mass: raw[index]?.mass, volume: raw[index]?.volume })).filter(card => !card.pending);
      return <SweepFitted tools={tools} rows={checkRows(items)} names={items.map(card => card.title)} limits={brief.limits} measures={asked.map(item => item.id)} />;
    })()}
  </>;
  const foot = <>
    <span className="dialog-hint">{picked.length < 2 ? t('Pick two to compare in 3D ({length} of 2)', { length: picked.length }) : t('B is drawn over A, which is shown as a ghost')}</span>
    {!embedded && <button type="button" className="button" onClick={done}>{t('Close')}</button>}
    <button type="button" className="button primary" disabled={picked.length < 2} onClick={compare}><Check size={14} />{t('Compare in 3D')}</button>
  </>;
  if (embedded) return <div className="variant-gallery embedded">{body}<div className="pw-bar gallery-foot">{foot}</div></div>;
  return <div className="modal-backdrop" onKeyDown={escCloses}><section className="modal variant-gallery" role="dialog" aria-modal="true" aria-labelledby="gallery-title">
    <div className="modal-heading"><h2 id="gallery-title"><LayoutGrid size={16} /> {t('Variant gallery')}</h2><button type="button" className="icon-button" title={t('Close')} aria-label={t('Close the gallery')} onClick={done}><X size={16} /></button></div>
    <div className="modal-body">{body}</div>
    <div className="modal-actions">{foot}</div>
  </section></div>;
}

function BuildButton({ busy, disabled, onStop, label, onClick }) {
  if (busy) return <button type="button" className="button" onClick={onStop}><Square size={13} />{t('Stop')}</button>;
  return <button type={onClick ? 'button' : 'submit'} className="button primary" disabled={disabled} onClick={onClick}><Play size={14} />{label}</button>;
}

// One PNG with every picture and its title and figures, four to a row (EXP-055).
function savePictureSheet(cards, pictures, name) {
  if (!cards.length) return;
  const cell = 240, high = 300, columns = Math.min(4, cards.length), rows = Math.ceil(cards.length / columns);
  const canvas = document.createElement('canvas');
  canvas.width = columns * cell; canvas.height = rows * high;
  const draw = canvas.getContext('2d');
  draw.fillStyle = '#ffffff'; draw.fillRect(0, 0, canvas.width, canvas.height);
  Promise.all(cards.map(card => new Promise(resolve => { const image = new Image(); image.onload = () => resolve(image); image.onerror = () => resolve(null); image.src = pictures[card.key]; }))).then(images => {
    cards.forEach((card, index) => {
      const x = (index % columns) * cell, y = Math.floor(index / columns) * high;
      if (images[index]) draw.drawImage(images[index], x + 10, y + 6, cell - 20, cell - 20);
      draw.fillStyle = '#1c2026'; draw.font = 'bold 13px Segoe UI, sans-serif'; draw.fillText(card.title, x + 10, y + cell, cell - 20);
      draw.font = '11px Segoe UI, sans-serif';
      card.figures.forEach((item, line) => draw.fillText(`${item.label}: ${item.text}`, x + 10, y + cell + 16 + line * 14, cell - 20));
    });
    const link = document.createElement('a');
    link.href = canvas.toDataURL('image/png'); link.download = name; link.click();
  });
}
