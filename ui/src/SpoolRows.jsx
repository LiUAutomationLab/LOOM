// Browser > Spools: each spool of the pipe lines with its pieces. A click selects them in the 3D view.
import React, { useState } from 'react';
import { ChevronDown, ChevronRight } from 'lucide-react';
import { t } from './i18n/index.js';

const ONE_LINE = { overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', minWidth: 0 };      // the names are long (a flange with its holes); the whole name is in the hint

export default function SpoolRows({ spools, onSelect, unfolded = false }) {
  const [open, setOpen] = useState(() => new Set());
  const flip = name => setOpen(current => { const next = new Set(current); if (!next.delete(name)) next.add(name); return next; });
  return spools.map(({ spool, pieces }) => {
    const shown = unfolded || open.has(spool);
    return <React.Fragment key={spool}>
      <div className="browser-row">
        <button type="button" className="icon-button" aria-expanded={shown} aria-label={`${shown ? 'Fold' : 'Unfold'} ${spool}`} onClick={() => flip(spool)}>{shown ? <ChevronDown size={13} /> : <ChevronRight size={13} />}</button>
        <button type="button" className="browser-origin-name" title={t('Select the pieces of {spool}', { spool: spool })} onClick={() => onSelect?.(pieces.map(piece => piece.id))}>{spool}</button><small>{pieces.length}</small>
      </div>
      {shown && pieces.map(piece => <div className="browser-row" key={piece.id} style={{ paddingLeft: 50 }}>
        <button type="button" className="browser-origin-name" style={{ minWidth: 0 }} title={piece.name} onClick={() => onSelect?.([piece.id])}><span style={ONE_LINE}>{piece.name}</span></button><small style={{ whiteSpace: 'nowrap' }}>{spool}</small>
      </div>)}
    </React.Fragment>;
  });
}
