import React, { useEffect, useState } from 'react';
import { driverChoices } from './couplingDrivers.js';

// Under a coupling's driver input: "Driven by [joint]" (Audit AS-019). Choosing a joint writes inputs.<its parameter> into the input.
export default function CouplingDriver({ port, type, value, self, onCommand, onChoose }) {
  const [joints, setJoints] = useState(null);
  useEffect(() => {
    let live = true;
    Promise.resolve(onCommand?.('position.list', {})).then(found => { if (live) setJoints(found?.joints || []); }).catch(() => { if (live) setJoints([]); });
    return () => { live = false; };
  }, [onCommand]);
  if (!joints) return null;
  const choices = driverChoices(joints, type, self);
  if (!choices.length) return <small className="step-hint">No joint is driven by a parameter yet: bind a joint&apos;s {type === 'Length' ? 'offset' : 'angle'} to a parameter, then choose it here.</small>;
  const current = String(value ?? '').trim();
  return <label className="mf-driver">Driven by<select aria-label={`${port}: driven by joint`} value={choices.some(choice => choice.value === current) ? current : ''} onChange={event => event.target.value && onChoose(event.target.value)}>
    <option value="">Choose the driver joint…</option>
    {choices.map(choice => <option key={choice.value} value={choice.value}>{choice.label}</option>)}</select></label>;
}
