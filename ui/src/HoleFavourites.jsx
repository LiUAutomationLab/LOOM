import React, { useState } from 'react';
import { applyFavourite, readFavourites, removeFavourite, saveFavourite } from './holeFavourites.js';
import { t } from './i18n/index.js';

// The Favourites row of a Hole Wizard panel (Audit PF-006, round 3): pick a saved hole to apply it, save the one in the panel under a name, or
// remove the one picked. holeFavourites.js keeps the list.
export default function HoleFavourites({ values, onValues }) {
  const [list, setList] = useState(() => readFavourites()), [chosen, setChosen] = useState(''), [naming, setNaming] = useState(null);
  const pick = name => { setChosen(name); const favourite = list.find(row => row.name === name); if (favourite) onValues(previous => applyFavourite(previous, favourite)); };
  const save = () => { const name = String(naming || '').trim(); if (!name) return; setList(saveFavourite(name, values)); setChosen(name); setNaming(null); };
  return <div className="step-row inline hole-favourites" data-step="favourites">
    <div className="step-head static"><span className="step-dot">★</span><span className="step-name">{t('Favourites')}</span>
      {naming === null ? <>
        <select aria-label={t('Favourite hole')} value={chosen} onChange={event => pick(event.target.value)} title={t('Apply a saved hole: its type, size and depths')}>
          <option value="">{list.length ? t('Apply a favourite…') : t('No favourites yet')}</option>
          {list.map(row => <option key={row.name} value={row.name}>{row.name}</option>)}
        </select>
        <button type="button" className="module-word" title={t('Save this hole\'s type, size and depths as a favourite')} onClick={() => setNaming(chosen || '')}>{t('Save')}</button>
        {chosen && <button type="button" className="module-word" title={t('Remove this favourite')} onClick={() => { setList(removeFavourite(chosen)); setChosen(''); }}>{t('Remove')}</button>}
      </> : <>
        <input aria-label={t('Favourite name')} autoFocus value={naming} placeholder={t('Name, e.g. M6 tapped 12 deep')} onChange={event => setNaming(event.target.value)}
          onKeyDown={event => { event.stopPropagation(); if (event.key === 'Enter') { event.preventDefault(); save(); } else if (event.key === 'Escape') setNaming(null); }} />
        <button type="button" className="module-word" onClick={save}>OK</button>
        <button type="button" className="module-word" onClick={() => setNaming(null)}>{t('Cancel')}</button>
      </>}
    </div>
  </div>;
}
