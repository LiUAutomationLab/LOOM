import React from 'react';
import InfoTip from './InfoTip.jsx';
import { t } from './i18n/index.js';

// The timeline editor of a motion study (Audit AS-027 round 3): one track per joint, its keys as "step: value" pairs; jointTimeline.js reads them.
export default function JointTimeline({ joints = [], rows, setRows, steps }) {
  const free = joints.filter(joint => !rows.some(row => row.parameter === joint.name));
  return <fieldset className="joint-timeline">
    <legend>{t('Timeline: several joints at once')}</legend>
    {rows.map((row, index) => <div className="row-actions" key={index}>
      <label>{t('Joint')}<select aria-label={`Track ${index + 1} joint`} value={row.parameter} onChange={event => setRows(rows.map((r, i) => i === index ? { ...r, parameter: event.target.value } : r))}>
        {joints.map(joint => <option key={joint.name} value={joint.name}>{joint.name}{joint.unit ? ` (${joint.unit})` : ''}</option>)}
      </select></label>
      <label>{t('Keys (step: value)')}<input aria-label={`Track ${index + 1} keys`} value={row.text} placeholder={`1: 0, ${steps}: 90`}
        onChange={event => setRows(rows.map((r, i) => i === index ? { ...r, text: event.target.value } : r))} /></label>
      <button type="button" className="button" onClick={() => setRows(rows.filter((_, i) => i !== index))}>{t('Remove track')}</button>
    </div>)}
    <button type="button" className="button" disabled={!free.length} onClick={() => setRows([...rows, { parameter: free[0]?.name || '', text: `1: ${free[0]?.value ?? 0}, ${steps}: ${free[0]?.value ?? 0}` }])}>{t('Add track')}</button>
    {rows.length > 0 && <small> {t('Tracks replace Range and keys.')} <InfoTip about="tracks">{t('The study runs the tracks and leaves out Range and keys above. A joint without a track holds still.')}</InfoTip></small>}
  </fieldset>;
}
