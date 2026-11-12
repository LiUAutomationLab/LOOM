import React, { useState } from 'react';

export default function ReplacementConfiguration({ authoredSlots, response, ready, locked, onEdit }) {
  const [editError, setEditError] = useState('');

  async function replace(slot, implementation) {
    setEditError('');
    try {
      await onEdit(slot, implementation);
    } catch (error) {
      setEditError(error.message);
    }
  }

  const slots = response?.slots ?? Object.keys(authoredSlots).sort().map(name => {
    const { contract, selected, default: defaultClass } = authoredSlots[name];
    return { name, interface: contract, selected, default: defaultClass, options: [{ class: selected }] };
  });
  return <fieldset className="replacement-configuration">
    <legend>Replaceable components</legend>
    {ready && !response && <small role="status">Loading compatible MT classes…</small>}
    {ready && response?.error && <p role="alert">{response.error}</p>}
    {response?.slots && !slots.length && <small>No indexed replaceable components.</small>}
    {slots.map(slot => {
      const selected = slot.options.find(option => option.class === slot.selected);
      return <label className="replacement-slot" key={slot.name}>
        <strong>{slot.name}</strong>
        <small>{slot.interface}</small>
        <select aria-label={'Replacement for ' + slot.name} value={slot.selected}
          disabled={!ready || !response?.slots || locked || !onEdit || !slot.options.some(option => option.class !== slot.selected)}
          onChange={event => replace(slot.name, event.target.value)}>
          {!selected && <option value={slot.selected} disabled>{slot.selected}</option>}
          {slot.options.map(option => <option value={option.class} key={option.class}>
            {option.class}{option.class === slot.default ? ' (default)' : ''}
          </option>)}
        </select>
        {response?.slots && !slot.options.some(option => option.class !== slot.selected) && <small>No compatible alternatives in scope.</small>}
      </label>;
    })}
    {editError && <p role="alert">{editError}</p>}
  </fieldset>;
}
