import React, { useEffect, useState } from 'react';
import { api } from './model.js';

export default function ReplacementConfiguration({ sourcePath, source, ready, locked, onEdit }) {
  const [response, setResponse] = useState(null);
  const [editError, setEditError] = useState('');
  const current = response?.sourcePath === sourcePath && response.source === source;
  useEffect(() => {
    if (!ready) return;
    const controller = new AbortController();
    api('/api/knowledge/replacements', {
      method: 'POST', signal: controller.signal,
      body: JSON.stringify({ source_path: sourcePath, source })
    }).then(result => {
      if (!controller.signal.aborted) setResponse({ sourcePath, source, slots: result.slots });
    }).catch(error => {
      if (!controller.signal.aborted) setResponse({ sourcePath, source, error: error.message });
    });
    return () => controller.abort();
  }, [sourcePath, source, ready]);

  async function replace(slot, implementation) {
    setEditError('');
    try {
      await onEdit(slot, implementation);
    } catch (error) {
      setEditError(error.message);
    }
  }

  const slots = response?.sourcePath === sourcePath ? response.slots || [] : [];
  return <fieldset className="replacement-configuration">
    <legend>Replaceable components</legend>
    {ready && !current && <small role="status">Loading compatible MT classes…</small>}
    {ready && current && response.error && <p role="alert">{response.error}</p>}
    {current && !response.error && !slots.length && <small>No indexed replaceable components.</small>}
    {slots.map(slot => {
      const selected = slot.options.find(option => option.class === slot.selected);
      return <label className="replacement-slot" key={slot.name}>
        <strong>{slot.name}</strong>
        <small>{slot.interface}</small>
        <select aria-label={'Replacement for ' + slot.name} value={slot.selected}
          disabled={!ready || !current || locked || !onEdit || !slot.options.some(option => option.class !== slot.selected)}
          onChange={event => replace(slot.name, event.target.value)}>
          {!selected && <option value={slot.selected} disabled>{slot.selected}</option>}
          {slot.options.map(option => <option value={option.class} key={option.class}>
            {option.class}{option.class === slot.default ? ' (default)' : ''}
          </option>)}
        </select>
        {current && !slot.options.some(option => option.class !== slot.selected) && <small>No compatible alternatives in scope.</small>}
      </label>;
    })}
    {editError && <p role="alert">{editError}</p>}
  </fieldset>;
}
