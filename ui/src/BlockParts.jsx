// Make parts from the layout (SK-137): a block of a sketch in the assembly becomes a part file, and every copy of it carries the part.
import React, { useState } from 'react';

const partName = block => block.charAt(0).toUpperCase() + block.slice(1);

export default function BlockParts({ rows, busy, onMake }) {
  const ready = rows.filter(row => row.without.length);
  const [chosen, setChosen] = useState(0), [name, setName] = useState(null), [height, setHeight] = useState('10');
  const row = ready[Math.min(chosen, ready.length - 1)];
  if (!row) return <p className="dialog-hint">{rows.length ? 'Every copy of the blocks here has its part, or no copy is drawn yet.' : 'This sketch has no block. Edit it, select the lines of a part, and choose Make block.'}</p>;
  const shown = name ?? partName(row.block);
  return <form onSubmit={event => { event.preventDefault(); onMake({ sketch: row.sketch, block: row.block, name: shown.trim(), height }); }}>
    <p className="dialog-hint">The part starts with the outline of the block. It stands on each copy and follows the sketch.</p>
    <label>Block <select value={ready.indexOf(row)} onChange={event => { setChosen(Number(event.target.value)); setName(null); }}>{ready.map((item, at) => <option key={`${item.sketch}.${item.block}`} value={at}>{item.block} of {item.sketch}</option>)}</select></label>
    <p className="dialog-hint">On {row.without.join(', ')}.</p>
    <label>Name <input autoFocus value={shown} onChange={event => setName(event.target.value)} /></label>
    <label>Height <input inputMode="decimal" value={height} onChange={event => setHeight(event.target.value)} /> mm</label>
    <div className="row-actions"><button type="submit" className="button primary" disabled={busy || !shown.trim()}>Make</button></div>
  </form>;
}
