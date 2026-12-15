import React, { useEffect, useMemo, useState } from 'react';
import { escCloses } from './dialogEscape.js';
import { Check, Columns2, LayoutGrid, Play, X } from 'lucide-react';
import InfoTip from './InfoTip.jsx';
import { applyRequest, cardFrame, keepGallery, keptGallery, compareLine, differenceNote, galleryCards, pickCard, sharedFrame } from './variantGallery.js';
import { variantPicture } from './variantPicture.js';
import { sweepRange, sweepValues, unitOf } from './sweepValues.js';

// Explore > Gallery: the model's variants side by side as pictures with their figures: one value of a swept parameter each, or each saved
// configuration. Pick two and Compare in 3D shows the second solid over the first as a ghost in the 3D view (the Optimise preview,
// mt-design-preview). Nothing in the model changes; Done puts the 3D view back.
const MAX = 12;   // a picture each costs a rebuild and a render: a gallery is a handful, a long range is what Sweep's chart is for

export default function VariantGallery({ parameters = [], configs = [], configsInFile = false, tools, onClose, onError }) {
  const swept = parameters.filter(row => row.default);
  const before = useMemo(() => keptGallery(tools.path, tools.currentSource?.()), []);   // the last gallery of this model, if it has not changed since
  const [source, setSource] = useState(before?.from || (configs.length >= 2 ? 'configs' : 'sweep'));
  const [sweep, setSweep] = useState(() => before?.sweep || ({ parameter: swept[0]?.name || '', ...sweepRange(swept[0]?.default), steps: '6' }));
  const [result, setResult] = useState(before?.result || null), [busy, setBusy] = useState(false), [error, setError] = useState('');
  const [picked, setPicked] = useState([]), [comparing, setComparing] = useState(null);
  const cards = useMemo(() => galleryCards(result), [result]);
  const pictures = useMemo(() => { const frame = sharedFrame(cards); return Object.fromEntries(cards.map(card => [card.key, card.ok ? variantPicture(card.meshes, cardFrame(card, frame)) : null])); }, [cards]);
  useEffect(() => () => window.dispatchEvent(new CustomEvent('mt-design-preview', { detail: null })), []);   // closing puts the model back
  const current = swept.find(row => row.name === sweep.parameter);

  const build = async event => {
    event?.preventDefault();
    setError(''); setPicked([]);
    let params;
    if (source === 'configs') {
      if (configs.length < 2) { setError('Save two or more configurations first (Parameters > Configurations).'); return; }
      params = { sets: configs.slice(0, MAX).map(config => ({ name: config.name, configuration: config.name, values: config.values || {} })), meshes: true };   // a configuration saved in the file is built whole: values, suppressions, materials
    } else {
      const made = sweepValues(sweep.from, sweep.to, Math.min(Number(sweep.steps) || 0, MAX), unitOf(current?.default));
      if (made.error) { setError(made.error); return; }
      params = { parameter: sweep.parameter, values: made.values, meshes: true };
    }
    setBusy(true);
    try { const built = await tools.sweep(params); setResult(built); keepGallery(tools.path, tools.currentSource?.(), { from: source, sweep, result: built }); } catch (failure) { onError?.(failure.message || String(failure)); } finally { setBusy(false); }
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
      setComparing(current => {
        if (current !== pair) return current;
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
  const done = () => { window.dispatchEvent(new CustomEvent('mt-design-preview', { detail: null })); onClose(); };

  if (comparing) return <div className="gallery-compare-bar" role="region" aria-label="Comparing variants">
    <Columns2 size={16} />
    <span><b>{comparing.second.title}</b> (solid) over <b>{comparing.first.title}</b> (ghost){compareLine(comparing.first, comparing.second).length ? ` · ${compareLine(comparing.first, comparing.second).join(' · ')}` : ''}</span>
    <small className="gallery-difference">{differenceNote(comparing.found)}</small>
    <button type="button" className="button" onClick={() => { window.dispatchEvent(new CustomEvent('mt-design-preview', { detail: null })); setComparing(null); }}><LayoutGrid size={14} />Back to the gallery</button>
    <button type="button" className="button primary" onClick={done}>Done</button>
  </div>;

  return <div className="modal-backdrop" onKeyDown={escCloses}><section className="modal variant-gallery" role="dialog" aria-modal="true" aria-labelledby="gallery-title">
    <div className="modal-heading"><h2 id="gallery-title"><LayoutGrid size={16} /> Variant gallery</h2><button type="button" className="icon-button" title="Close" aria-label="Close the gallery" onClick={done}><X size={16} /></button></div>
    <div className="modal-body">
      <div className="gallery-source" role="radiogroup" aria-label="Variants from">
        <button type="button" role="radio" aria-checked={source === 'sweep'} className={source === 'sweep' ? 'active' : ''} onClick={() => { setSource('sweep'); setResult(null); }}>One parameter, several values</button>
        <button type="button" role="radio" aria-checked={source === 'configs'} className={source === 'configs' ? 'active' : ''} onClick={() => { setSource('configs'); setResult(null); }}>Saved configurations ({configs.length})</button>
      </div>
      {source === 'sweep' ? <form className="sweep-form" onSubmit={build}>
        <label>Parameter<select aria-label="Gallery parameter" value={sweep.parameter} onChange={event => setSweep({ ...sweep, parameter: event.target.value, ...sweepRange(swept.find(row => row.name === event.target.value)?.default) })}>{swept.map(row => <option key={row.name}>{row.name}</option>)}</select></label>
        <label>From<input aria-label="Gallery from" value={sweep.from} onChange={event => setSweep({ ...sweep, from: event.target.value })} /></label>
        <label>To<input aria-label="Gallery to" value={sweep.to} onChange={event => setSweep({ ...sweep, to: event.target.value })} /></label>
        <label>Variants<input aria-label="Gallery variants" type="number" min="2" max={MAX} value={sweep.steps} onChange={event => setSweep({ ...sweep, steps: event.target.value })} /></label>
        <button className="button primary" disabled={busy || !sweep.parameter}><Play size={14} />{busy ? 'Building…' : 'Build the gallery'}</button>
      </form> : <div className="sweep-form"><span className="dialog-hint">{configs.length >= 2 ? `${Math.min(configs.length, MAX)} saved configurations` : <>Save two configurations first. <InfoTip about="configurations">You make them in Parameters &gt; Configurations.</InfoTip></>}</span>
        <button type="button" className="button primary" disabled={busy || configs.length < 2} onClick={build}><Play size={14} />{busy ? 'Building…' : 'Build the gallery'}</button></div>}
      {error && <p role="alert" className="three-group-error">{error}</p>}
      {!cards.length && !busy && <p className="dialog-hint">The model does not change. <InfoTip about="the gallery">Each variant is rebuilt and drawn from the same angle at the same scale, with its volume, mass and size.</InfoTip></p>}
      {cards.length > 0 && <ul className="gallery-grid">{cards.map(card => {
        const on = picked.indexOf(card.key);
        return <li key={card.key} className="gallery-cell"><button type="button" className={`gallery-card ${card.ok ? '' : 'failed'} ${on >= 0 ? 'picked' : ''}`} aria-pressed={on >= 0} disabled={!card.ok} title={card.ok ? 'Pick it to compare' : card.error} onClick={() => setPicked(current => pickCard(current, card))}>
          <span className="gallery-picture">{pictures[card.key] ? <img src={pictures[card.key]} alt={`${card.title}`} /> : card.ok ? <span className="dialog-hint">No picture</span> : <X size={28} />}</span>
          {on >= 0 && <span className="gallery-badge">{on === 0 ? 'A' : 'B'}</span>}
          <b>{card.title}</b>
          {card.ok ? card.figures.map(item => <small key={item.id}>{item.label}: {item.text}</small>) : <small className="three-group-error">{card.error}</small>}
        </button>{applyRequest(card, configsInFile) && <button type="button" className="button gallery-apply" disabled={busy} title="Make this variant the model (Undo takes it back)" onClick={() => apply(card)}>Apply</button>}</li>;
      })}</ul>}
    </div>
    <div className="modal-actions">
      <span className="dialog-hint">{picked.length < 2 ? `Pick two to compare in 3D (${picked.length} of 2)` : 'B is drawn over A, which is shown as a ghost'}</span>
      <button type="button" className="button" onClick={done}>Close</button>
      <button type="button" className="button primary" disabled={picked.length < 2} onClick={compare}><Check size={14} />Compare in 3D</button>
    </div>
  </section></div>;
}
