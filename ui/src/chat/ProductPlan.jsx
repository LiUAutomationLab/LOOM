import React, { useState } from 'react';
import { ChevronRight, TriangleAlert } from 'lucide-react';
import { stateIcon } from './Working.jsx';
import { partPath, realParts } from './livePart.js';
import { t } from '../i18n/index.js';

/* The plan of a product of many parts (harness/product_tools.py) on the live card: every part with what it has and where it stands, read from
   the files and the assembly. Before the person agrees it is open in full, since that is what they are asked about; then it is one line
   that says how many are in and which is being built. The line stays at the top of the Chat while the build scrolls under it; a click opens the list. */
const ICON = { 'to build': 'pending', building: 'running', built: 'running', done: 'done' };
const WORD = { 'to build': '', building: 'being built', built: 'saved, not in the assembly yet', done: '' };

export const planTitle = plan => {
  const parts = realParts(plan.parts), done = parts.filter(row => row.state === 'done').length, all = parts.length;
  return plan.approved ? `${plan.product}: ${done} of ${all} parts in` : `Plan for ${plan.product}: ${all} different parts`;
};
/** Parts under the group they were planned in, groups in the order they first come; one unnamed group when there are none. */
export const planGroups = parts => parts.reduce((groups, row) => {
  const name = row.group || '', found = groups.find(group => group.name === name);
  if (found) found.rows.push(row); else groups.push({ name, rows: [row] });
  return groups;
}, []);

const Fold = ({ title, rows }) => rows.length > 0 && <details className="chat-plan-more"><summary>{title}</summary><ul>{rows.map((row, at) => <li key={at}>{row}</li>)}</ul></details>;

export default function ProductPlan({ plan, project }) {
  const [shown, setShown] = useState({}), [folded, setFolded] = useState(true);
  if (!plan?.parts?.length) return null;
  const open = row => window.dispatchEvent(new CustomEvent('mt-open-model', { detail: { path: row.path || partPath(project, row.name) } }));
  const apart = (plan.checks || []).filter(row => !row.agrees);
  const now = plan.parts.filter(row => row.state === 'building').map(row => row.name).join(', ');
  if (folded && plan.approved) return <section className="chat-plan is-folded" aria-label={planTitle(plan)}>
    <button type="button" className="chat-plan-row chat-plan-title" aria-expanded={false} title={t('Show the parts')} onClick={() => setFolded(false)}>
      <span>{planTitle(plan)}</span>{now && <span className="chat-plan-size">{now}</span>}<ChevronRight size={12} aria-hidden="true" /></button></section>;
  return <section className="chat-plan" aria-label={planTitle(plan)}>
    {plan.approved ? <button type="button" className="chat-plan-row chat-plan-title" aria-expanded title={t('Fold to one line')} onClick={() => setFolded(true)}>
      <span>{planTitle(plan)}</span><ChevronRight size={12} className="is-open" aria-hidden="true" /></button> : <p className="chat-plan-title">{planTitle(plan)}</p>}
    {planGroups(plan.parts).map(group => <React.Fragment key={group.name}>
      {group.name && <p className="chat-plan-group">{group.name}</p>}
      <ol className="chat-plan-parts">{group.rows.map(row => {
        const has = row.has || [], wide = shown[row.name] ?? !plan.approved;
        return <li key={row.name} data-state={row.state}>
          <button type="button" className="chat-plan-row" aria-expanded={wide} title={wide ? t('Hide what it has') : t('Show what it has')} onClick={() => setShown(now => ({ ...now, [row.name]: !wide }))}>
            <span className="chat-plan-icon">{stateIcon(ICON[row.state] || 'pending')}</span><b>{row.name}</b>{row.count > 1 && <span>× {row.count}</span>}{row.made && <span className="chat-plan-made">{t(row.made)}</span>}
            <span className="chat-plan-size">{row.size || (row.existing ? t('your file') : row.form && row.state === 'to build' ? t('outer shape') : WORD[row.state])}</span><ChevronRight size={12} className={wide ? 'is-open' : ''} aria-hidden="true" />
          </button>
          {wide && <p className="chat-plan-what">{row.form && 'The outer shape the parts are cut from; not a part itself. '}{row.what}{has.length > 0 && <> {t('With:')} {has.join(', ')}.</>}
            {row.left_out && <> {t('Saved with this reason:')} {row.left_out}</>}
            {row.state === 'done' && <> <button type="button" className="mtc-link-btn" onClick={() => open(row)}>{t('Open its file')}</button></>}</p>}
        </li>;
      })}</ol>
    </React.Fragment>)}
    {apart.map(row => <p key={row.text} className="chat-plan-apart"><TriangleAlert size={12} aria-hidden="true" /> {t('Does not agree:')} {row.text}, {row.one} against {row.other}</p>)}
    <Fold title={t('Shared sizes ({length})', { length: plan.sizes.length })} rows={plan.sizes.map(row => `${row.name}: ${row.text}`)} />
    <Fold title={t('Places ({length})', { length: plan.places.length })} rows={plan.places.map(row => `${row.name}: ${row.text}`)} />
    <Fold title={t('What joins what ({length})', { length: plan.joins.length })} rows={plan.joins.map(row => `${row.part} ${row.how} ${row.to}`)} />
    <Fold title={t('Decided for you ({length})', { length: plan.assumed.length })} rows={plan.assumed} />
  </section>;
}
