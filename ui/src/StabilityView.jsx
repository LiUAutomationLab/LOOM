import React from 'react';
import InfoTip from './InfoTip.jsx';
import { stabilityDrawing, stabilityRows, stabilityVerdict } from './inspectReport.js';
import './stability.css';
import { t } from './i18n/index.js';

/** Inspect > Stability: whether the model stands on the ground under its own weight and how far it would tip, with a top-down drawing. */
export default function StabilityView({ report, units, decimals, angles = 'deg', mass = 'kg', display = null }) {
  const drawing = stabilityDrawing(report), verdict = stabilityVerdict(report, units, decimals, angles, display), good = report.supported !== false && report.inside;
  return <div className="stability">
    <p className={`stability-verdict ${good ? 'good' : 'bad'}`} role="status"><strong>{good ? t('Stable') : report.supported === false ? t('Cannot stand') : t('Unstable')}</strong>{verdict}</p>
    <div className="stability-body">
      {drawing && <figure>
        <svg viewBox={`0 0 ${drawing.size} ${drawing.size}`} role="img" aria-label={t('Top view: the footprint on the ground, the centre of mass and the weakest edge')}>
          <polygon points={drawing.polygon.map(p => p.join(',')).join(' ')} className="stability-footprint" />
          {drawing.critical && <line x1={drawing.critical[0][0]} y1={drawing.critical[0][1]} x2={drawing.critical[1][0]} y2={drawing.critical[1][1]} className="stability-edge" />}
          <g className={good ? 'stability-com' : 'stability-com out'}><circle cx={drawing.centre[0]} cy={drawing.centre[1]} r="6" /><path d={`M${drawing.centre[0] - 11},${drawing.centre[1]}h22M${drawing.centre[0]},${drawing.centre[1] - 11}v22`} /></g>
        </svg>
        <figcaption><span className="swatch com" /> {t('centre of mass')} <span className="swatch edge" /> {t('weakest edge')} <span className="swatch foot" /> {t('footprint (+Y up)')}</figcaption>
      </figure>}
      <table className="parameter-table"><tbody>{stabilityRows(report, units, decimals, angles, mass, display).map(([label, value]) => <tr key={label}><td>{label}</td><td><code>{value}</code></td></tr>)}</tbody></table>
    </div>
    {report.notes?.map(note => <p key={note} className="dialog-hint">{note}</p>)}
    <p className="dialog-hint">{t('Statics only')} <InfoTip about={t('the check')}>{t('A rigid body on a flat floor, with no friction, sliding or flexing. The centre of mass counts every part that has a material.')}</InfoTip></p>
  </div>;
}
