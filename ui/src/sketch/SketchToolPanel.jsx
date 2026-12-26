// Audit SK-017 (2026-12-08): the sketch tool panel, docked at the left of the sketch view (beside the Browser when that is open at the left):
// the tool's name, its ways as small icon buttons, its options, and the Construction switch. The long text of each is its tooltip and its
// name for screen readers, so the panel stays narrow. Buttons take no focus on a click: the sketch keys (Enter to finish, Esc, letters for
// tools) go on working as before, and Enter does not press the last button clicked. What it shows is worked out in sketchToolPanel.js.
import React from 'react';
import { SquareDashed } from 'lucide-react';
import { CONSTRUCTION_TOOLS, TOOL_TITLES, shortLabel } from './sketchToolPanel.js';
import { t } from '../i18n/index.js';

// Small drawings for the ways of the drawing tools (16 x 16, the line colour): what the way asks for, a dot for each click.
const dot = (x, y) => <circle key={`${x},${y}`} cx={x} cy={y} r="1.6" fill="currentColor" stroke="none" />;
const ICONS = {
  rect: {
    corner: <><rect x="2.5" y="4" width="11" height="8" />{dot(2.5, 12)}{dot(13.5, 4)}</>,
    centre: <><rect x="2.5" y="4" width="11" height="8" />{dot(8, 8)}{dot(13.5, 4)}</>,
    three: <><path d="M2 10 L9 3 L14 8 L7 15 Z" />{dot(2, 10)}{dot(9, 3)}{dot(14, 8)}</>,
    round: <rect x="2.5" y="4" width="11" height="8" rx="3" />,
  },
  circle: {
    centre: <><circle cx="8" cy="8" r="5.5" />{dot(8, 8)}{dot(13.5, 8)}</>,
    three: <><circle cx="8" cy="8" r="5.5" />{dot(2.5, 8)}{dot(8, 2.5)}{dot(13.5, 8)}</>,
    two: <><circle cx="8" cy="8" r="5.5" />{dot(2.5, 8)}{dot(13.5, 8)}</>,
    tan2: <><circle cx="8" cy="9" r="4.5" /><path d="M1 4.5 H15 M1 13.5 H15" opacity=".6" /></>,
    tan3: <><circle cx="8" cy="10" r="3.4" /><path d="M8 1.5 L15 14.5 H1 Z" opacity=".6" /></>,
  },
  arc: {
    three: <><path d="M2.5 12 A6 6 0 0 1 13.5 12" />{dot(2.5, 12)}{dot(8, 6.6)}{dot(13.5, 12)}</>,
    centre: <><path d="M13.5 12 A5.5 5.5 0 0 0 8 6.5" /><path d="M8 12 L13.5 12" opacity=".6" />{dot(8, 12)}{dot(13.5, 12)}{dot(8, 6.5)}</>,
    tangent: <><path d="M1.5 12 H7 A4.5 4.5 0 0 0 11.5 7.5 V4" />{dot(7, 12)}</>,
  },
  slot: {
    straight: <><rect x="1.5" y="5" width="13" height="6" rx="3" />{dot(4.5, 8)}{dot(11.5, 8)}</>,
    centre: <><rect x="1.5" y="5" width="13" height="6" rx="3" />{dot(8, 8)}{dot(11.5, 8)}</>,
    overall: <><rect x="1.5" y="5" width="13" height="6" rx="3" />{dot(1.5, 8)}{dot(14.5, 8)}</>,
    arc: <><path d="M2 12 A7 7 0 0 1 14 12" strokeWidth="4.5" opacity=".35" /><path d="M2 12 A7 7 0 0 1 14 12" />{dot(8, 12)}</>,
    three: <><path d="M2 12 A7 7 0 0 1 14 12" strokeWidth="4.5" opacity=".35" /><path d="M2 12 A7 7 0 0 1 14 12" />{dot(2, 12)}{dot(8, 5)}{dot(14, 12)}</>,
  },
  line: {
    line: <><path d="M2.5 13 L13.5 3" />{dot(2.5, 13)}{dot(13.5, 3)}</>,
    midpoint: <><path d="M2.5 13 L13.5 3" />{dot(8, 8)}{dot(13.5, 3)}</>,
  },
  spline: {
    through: <><path d="M2 12 C5 2, 9 14, 14 4" />{dot(2, 12)}{dot(8, 8.4)}{dot(14, 4)}</>,
    control: <><path d="M2 12 L5 3 L11 13 L14 4" opacity=".5" strokeDasharray="1.5 1.5" /><path d="M2 12 C5 3, 11 13, 14 4" /></>,
    control5: <><path d="M2 12 L5 3 L11 13 L14 4" opacity=".5" strokeDasharray="1.5 1.5" /><path d="M2 12 C5 3, 11 13, 14 4" /><text x="9.5" y="6" fontSize="6" fill="currentColor" stroke="none">5</text></>,
  },
  polygonMode: {
    inscribed: <><circle cx="8" cy="8" r="6" opacity=".55" /><path d="M14 8 L11 13.2 L5 13.2 L2 8 L5 2.8 L11 2.8 Z" /></>,
    circumscribed: <><circle cx="8" cy="8" r="5.2" opacity=".55" /><path d="M14 8 L11 13.2 L5 13.2 L2 8 L5 2.8 L11 2.8 Z" /></>,
    edge: <><path d="M14 8 L11 13.2 L5 13.2 L2 8 L5 2.8 L11 2.8 Z" opacity=".55" /><path d="M5 13.2 L11 13.2" strokeWidth="2.2" />{dot(5, 13.2)}{dot(11, 13.2)}</>,
  },
};
export const hasIcon = (tool, id) => Boolean(ICONS[tool]?.[id]);
const Icon = ({ tool, id }) => <svg className="sk-way-icon" viewBox="0 0 16 16" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.3" strokeLinejoin="round" strokeLinecap="round" aria-hidden="true">{ICONS[tool][id]}</svg>;

const keepFocus = event => event.preventDefault();      // a click does not take the keys from the sketch

// One row of ways: radio buttons, an icon where there is one, else the short label. `long` (the full name) is the tooltip and the name read out.
function Ways({ tool, ways, value, label, onPick }) {
  return <div className="sk-kind sk-variants sk-ways" role="radiogroup" aria-label={label}>{ways.map(([id, long]) => {
    const on = value === id, icon = hasIcon(tool, id);
    return <button key={id} type="button" role="radio" aria-checked={on} className={`${on ? 'on' : ''}${icon ? ' sk-way-icon-button' : ''}`} title={long} aria-label={long}
      onMouseDown={keepFocus} onClick={() => onPick(id)}>{icon ? <Icon tool={tool} id={id} /> : shortLabel(tool, id, long)}</button>;
  })}</div>;
}

// `choices` the tool's ways ([id, long label], from the editor's list), `variants` what is picked, `onVariant(key, id)` picks one,
// `palette`/`setPalette` the remembered switches (trim options, Construction).
export default function SketchToolPanel({ tool, choices, polygonModes, variants, onVariant, palette, setPalette }) {
  const construction = CONSTRUCTION_TOOLS.includes(tool);
  return <section className="sk-tool-panel" aria-label={`${TOOL_TITLES[tool] || tool} options`} onPointerDown={event => event.stopPropagation()} onPointerUp={event => event.stopPropagation()}>
    <h3 className="sk-tool-title">{TOOL_TITLES[tool] || tool}</h3>
    {choices && <Ways tool={tool} ways={choices} value={variants[tool]} label={t('{tool} method', { tool: tool })} onPick={id => onVariant(tool, id)} />}
    {tool === 'polygon' && <>
      <Ways tool="polygonMode" ways={polygonModes} value={variants.polygonMode || 'inscribed'} label={t('polygon size')} onPick={id => onVariant('polygonMode', id)} />
      <label className="sk-tool-option" title={t('Any number of sides, 3 to 64')}>{t('Sides')} <input type="number" min="3" max="64" step="1" aria-label={t('polygon sides')}
        value={Number(variants.polygon || 6)} onChange={event => { const sides = Math.round(Number(event.target.value)); if (sides >= 3 && sides <= 64) onVariant('polygon', String(sides)); }} /></label>
    </>}
    {tool === 'trim' && <>
      <label className="sk-tool-option" title={t('The part that is cut away stays as construction geometry (Trim PropertyManager)')}><input type="checkbox" aria-label={t('Keep trimmed entities as construction geometry')} checked={!!palette.trimKeep} onChange={event => setPalette({ trimKeep: event.target.checked })} /> {t('Keep cut')}</label>
      <label className="sk-tool-option" title={t('Construction geometry is not trimmed')}><input type="checkbox" aria-label={t('Ignore trimming of construction geometry')} checked={!!palette.trimIgnore} onChange={event => setPalette({ trimIgnore: event.target.checked })} /> {t('Skip constr.')}</label>
    </>}
    {construction && <button type="button" className={`sk-tool-construction${palette.drawConstruction ? ' on' : ''}`} aria-pressed={Boolean(palette.drawConstruction)}
      title={t('Draw as construction (Shift+Q): the lines and curves this tool draws are dashed and Extrude leaves them out. (To switch shapes already drawn, select them and use Construction on the ribbon.)')}
      aria-label={t('Draw as construction')} onMouseDown={keepFocus} onClick={() => setPalette({ drawConstruction: !palette.drawConstruction })}><SquareDashed size={14} /> {t('Construction')}</button>}
  </section>;
}
