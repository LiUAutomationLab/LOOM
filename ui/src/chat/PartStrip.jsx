import React, { useEffect, useRef, useState } from 'react';
import { Boxes, Check, Clock, PencilLine, X } from 'lucide-react';
import { api } from '../model.js';
import { ASSEMBLY, canShow, drawnOf, liveProduct, partTitle, realParts } from './livePart.js';
import { t } from '../i18n/index.js';
import { reveal } from '../reveal.js';

/* The parts of a product while an agent builds it, under the assembly's 3D view (the user's pick of three layouts, 2026-12-17): a click shows a part
   or the assembly large; "Follow the agent" goes with the part it is drawing. */
const WORD = { 'to build': 'Waiting', building: 'Drawing now', built: 'Saved', done: 'In the assembly' };
const pictures = new Map();   // project/name/size -> the server's picture of the saved file

function usePicture(project, row) {
  const ready = ['done', 'built'].includes(row.state), key = `${project}/${row.name}/${row.size}`, [, again] = useState(0);
  useEffect(() => {
    if (!ready || !project || pictures.has(key)) return;
    pictures.set(key, '');
    api('/api/harness/live/picture', { method: 'POST', body: JSON.stringify({ project, name: row.name }) })
      .then(found => { pictures.set(key, found.picture || ''); again(n => n + 1); }).catch(() => pictures.delete(key));
  }, [ready, key]);
  return ready ? pictures.get(key) || '' : '';
}

function Tile({ product, row, shown, onPick }) {
  const picture = usePicture(product.project, row), tile = useRef(null), drawing = drawnOf(product, row.name);
  const state = drawing ? 'building' : row.state, Icon = state === 'building' ? PencilLine : state === 'to build' ? Clock : Check;
  useEffect(() => { if (shown) reveal(tile.current, { block: 'nearest', inline: 'nearest' }); }, [shown]);
  const ready = canShow(product, row.name);
  return <button ref={tile} type="button" className="part-tile" data-state={state} aria-pressed={shown} aria-disabled={!ready} onClick={() => ready && onPick(row.name)}
    title={ready ? `Show ${row.name}${row.size ? ` (${row.size})` : ''}` : t('{name} is not started yet', { name: row.name })}>
    <span className="part-tile-picture">{picture ? <img src={picture} alt="" /> : <Icon size={18} aria-hidden="true" />}</span>
    <b>{row.name}{row.count > 1 ? ` × ${row.count}` : ''}</b><small>{drawing?.by ? t('Agent {by} draws', { by: drawing.by }) : row.form && state === 'done' ? t('Outer shape') : WORD[state] || ''}</small>
  </button>;
}

// home: the assembly's path. Once the build has ended (product.finished) the strip stays to look at the parts, until the person closes it (CH-016).
export default function PartStrip({ product, shown, following, onPick, onFollow, home = '' }) {
  const done = realParts(product.parts).filter(row => row.state === 'done').length, agents = product.drawing.filter(row => row.by).length;
  if (product.finished) return <section className="part-strip part-strip-finished" aria-label={t('The parts of the last build')}>
    <header><b>{shown === ASSEMBLY ? t('The last build') : shown}</b><span>{t('{done} of {length} in the assembly · the build has ended', { done: done, length: realParts(product.parts).length })}</span>
      <button type="button" className="mtc-icon" aria-label={t('Close the parts strip')} title={t('Close the parts strip')} onClick={() => liveProduct(home, null)}><X size={14} /></button></header>
    <div className="part-tiles">
      <button type="button" className="part-tile" aria-pressed={shown === ASSEMBLY} onClick={() => onPick(ASSEMBLY)} title={t('Show the assembly')}>
        <span className="part-tile-picture"><Boxes size={18} aria-hidden="true" /></span><b>{t('Assembly')}</b><small>{t('As built')}</small></button>
      {product.parts.map(row => <Tile key={row.name} product={product} row={row} shown={shown === row.name} onPick={onPick} />)}
    </div>
  </section>;
  return <section className="part-strip" aria-label={t('The parts being built')}>
    <header><span className="chat-live-dot" aria-hidden="true" /><b role="status">{partTitle(product, shown)}</b><span>{done} of {realParts(product.parts).length} {t('in the assembly')}{agents > 1 && t(', {agents} agents drawing', { agents: agents })}</span>
      <label><input type="checkbox" checked={following} onChange={event => onFollow(event.target.checked)} /> {agents > 1 ? t('Follow the agents') : t('Follow the agent')}</label></header>
    <div className="part-tiles">
      <button type="button" className="part-tile" aria-pressed={shown === ASSEMBLY} onClick={() => onPick(ASSEMBLY)} title={t('Show the assembly so far')}>
        <span className="part-tile-picture"><Boxes size={18} aria-hidden="true" /></span><b>{t('Assembly')}</b><small>{t('So far')}</small></button>
      {product.parts.map(row => <Tile key={row.name} product={product} row={row} shown={shown === row.name} onPick={onPick} />)}
    </div>
  </section>;
}
