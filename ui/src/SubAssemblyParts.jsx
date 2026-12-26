import React, { useState } from 'react';
import { ChevronDown, ChevronRight, CornerLeftUp } from 'lucide-react';
import { t } from './i18n/index.js';

// Under a sub-assembly's Components row: a fold that lists the parts it holds (its `parts` port, HA-07), read only. They are made and mated in
// the sub-assembly's own file; here the sub-assembly is one unit, so the list names them and does nothing else.
export default function SubAssemblyParts({ name, parts, onMoveOut = null }) {
  const [open, setOpen] = useState(false);
  const words = `${parts.length} part${parts.length === 1 ? '' : 's'}`;
  return <div className="browser-subassembly">
    <button type="button" className="browser-row browser-action browser-subassembly-toggle" aria-expanded={open}
      title={`${open ? 'Hide' : 'Show'} the parts in ${name}. They are edited in its own file.`} onClick={() => setOpen(!open)}>
      {open ? <ChevronDown size={11} /> : <ChevronRight size={11} />}<span>{t('{words} in {name}', { words: words, name: name })}</span></button>
    {open && <div className="browser-nested">{parts.map(part =>
      <div className="browser-row browser-muted browser-subassembly-part" key={part} title={t('{part}: a part of {name}, read only here', { part: part, name: name })}><span>{part}</span>
        {onMoveOut && <button type="button" className="icon-button" title={t('Move {part} up into this assembly, with its mates', { part: part })} aria-label={t('Move {part} out of {name}', { part: part, name: name })} onClick={() => onMoveOut(part)}><CornerLeftUp size={12} /></button>}</div>)}</div>}
  </div>;
}
