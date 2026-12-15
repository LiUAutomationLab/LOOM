import React, { useState } from 'react';

// Make a size of a part an input of it (audit DM-133): a section of PartWorkPanel.jsx. The server writes both files: mtstudio/studio/part_inputs.py.
export default function PartSizeInput({ name, sizes = [], file = '', busy, onMake }) {
  const [chosen, setChosen] = useState(''), [word, setWord] = useState(''), [value, setValue] = useState('');
  const row = sizes.find(item => `${item.step}.${item.field}` === chosen);
  if (!sizes.length) return <p className="dialog-hint">{name} has no sizes of its own.</p>;
  return <form onSubmit={event => { event.preventDefault(); onMake({ name, step: row.step, field: row.field, ...(row.input ? {} : { as: word.trim() }), ...(value.trim() ? { value: value.trim() } : {}) }); }}>
    <label>Size <select autoFocus value={chosen} onChange={event => setChosen(event.target.value)}><option value="">choose a size</option>
      {sizes.map(item => <option key={`${item.step}.${item.field}`} value={`${item.step}.${item.field}`}>{`${item.step}.${item.field} = ${item.input || item.text}`}</option>)}</select></label>
    {row && !row.input && <label>Name <input value={word} spellCheck={false} placeholder="depth" onChange={event => setWord(event.target.value)} /></label>}
    <label>Value here <input value={value} spellCheck={false} placeholder="25 mm or plate.width" onChange={event => setValue(event.target.value)} /></label>
    <p className="dialog-hint">{`${file.split('/').pop()} is changed and saved. Undo does not reach it. Other places that use the part keep their size.`}</p>
    <div className="row-actions"><button type="submit" className="button primary" disabled={busy || !row}>Make input</button></div>
  </form>;
}
