// Edit in context (audit AS-025, 2026-12-08): a component's right-click > Edit in context. The other parts fade (contextFade.js), the panel lists
// the component's geometric inputs with the part each one reads (its external references), and Pick then a click on another part offers what
// that part can give the input (its outputs of the type, its placed solid, or the clicked point): the chosen one is written as the binding
// (`fill.inside = cup.inside`, one undo step), so the part follows the other when it changes. Break takes a reference out (the input's default
// comes back). The server reads it all: mtstudio/studio/edit_in_context.py (context.inputs, context.pick).
import React, { useCallback, useEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import { Crosshair, Link2Off, X } from 'lucide-react';
import InfoTip from './InfoTip.jsx';
import { t } from './i18n/index.js';
import { useFloatingPanel } from './floatingPanel.jsx';

const fire = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));

/** What the row of an input says it reads: "reads cup" / "its own value" / "not given". */
export function referenceWords(row) {
  if (row.reads) return `reads ${row.reads}`;
  if (row.binding) return 'given here';
  return row.required ? 'not given yet' : 'its default';
}

/** The event that starts editing a component in context (the Browser's menu sends it, the panel listens). */
export const startEditInContext = name => fire('mt-edit-in-context', { name });

export default function EditInContext({ tools }) {
  const float = useFloatingPanel('edit-in-context');   // moved by its header, folded to it (floatingPanel.jsx)
  const [name, setName] = useState('');
  const [found, setFound] = useState(null), [error, setError] = useState('');
  const [picking, setPicking] = useState(''), [offer, setOffer] = useState(null), [busy, setBusy] = useState(false);
  useEffect(() => {
    const open = event => { setName(event.detail?.name || ''); setOffer(null); setPicking(''); setError(''); };
    window.addEventListener('mt-edit-in-context', open);
    return () => window.removeEventListener('mt-edit-in-context', open);
  }, []);
  const close = useCallback(() => {
    setName(''); setFound(null); setOffer(null); setPicking('');
    if (tools?.activeComponent) tools.setActiveComponent('');
  }, [tools]);
  useEffect(() => { close(); }, [tools?.path]);   // eslint-disable-line react-hooks/exhaustive-deps -- another file: the mode ends
  useEffect(() => {   // the inputs, read again after every change of the model (a binding just written)
    if (!name || !tools) return undefined;
    let alive = true;
    tools.run('context.inputs', { name }).then(result => { if (alive) { setFound(result); setError(''); } })
      .catch(failure => { if (alive) { setError(failure.message); setFound(null); } });
    return () => { alive = false; };
  }, [name, tools, tools?.modules]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {   // the other parts faded while the mode is on; a grouping Component is also activated, so new features go inside it
    if (!name || !found) { fire('mt-context-fade', null); return undefined; }
    fire('mt-context-fade', { keep: found.keep });
    if (found.class === 'Geometry.Assembly.Component' && tools?.activeComponent !== name) tools?.setActiveComponent(name);
    return () => fire('mt-context-fade', null);
  }, [name, found]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {   // Pick: the next click on a part in the 3D view
    if (!picking || !name) return undefined;
    const picked = event => {
      const detail = event.detail || {};
      setPicking('');
      if (!detail.objectId) { setError('Click a face or an edge of another part'); return; }
      setBusy(true);
      tools.run('context.pick', { name, input: picking, mesh: detail.objectId, point: detail.point, direction: detail.direction })
        .then(result => { setError(''); if (result.candidates.length === 1) write(picking, result.candidates[0].text); else setOffer(result); })
        .catch(failure => setError(failure.message)).finally(() => setBusy(false));
    };
    window.addEventListener('mt-point-picked', picked);
    fire('mt-pick-points', { active: true });
    return () => { window.removeEventListener('mt-point-picked', picked); fire('mt-pick-points', { active: false, close: true }); };
  }, [picking, name]);   // eslint-disable-line react-hooks/exhaustive-deps
  const write = (input, text) => {
    setBusy(true); setOffer(null);
    tools.run('module.edit', { name, bindings: { [input]: text } }).catch(failure => setError(failure.message)).finally(() => setBusy(false));
  };
  if (!name) return null;
  return createPortal(<div ref={float.ref} style={float.style} className={`edit-in-context ${float.className}`} role="dialog" aria-label={t('Editing {name} in context', { name: name })}>
    <div className="edit-in-context-head" {...float.grip}><strong>{t('Editing {name} in context', { name: name })}</strong>
      {float.foldButton}<button type="button" className="icon-button" title={t('Done: back to the assembly')} aria-label={t('Done editing in context')} onClick={close}><X size={14} /></button></div>
    <p className="dialog-hint">{t('Press Pick, then click another part.')} <InfoTip about={t('editing in context')}>{t('The other parts are faded. What you click becomes the input, and {name} follows it when it changes.', { name: name })}</InfoTip></p>
    {error && <p role="alert" className="three-group-error">{error}</p>}
    {found && (found.inputs.length ? <table className="parameter-table"><tbody>{found.inputs.map(row => <tr key={row.name}>
      <td title={row.type}>{row.name}</td>
      <td className="used-by" title={row.binding || row.default || ''}>{row.binding ? <code>{row.binding}</code> : <em>{referenceWords(row)}</em>}</td>
      <td className="row-actions">
        <button type="button" className={`button ${picking === row.name ? 'primary' : ''}`} disabled={busy} aria-pressed={picking === row.name}
          title={t('Pick {name} ({type}) on another part', { name: row.name, type: row.type })} onClick={() => { setOffer(null); setPicking(picking === row.name ? '' : row.name); }}><Crosshair size={13} />{picking === row.name ? t('Click a part…') : t('Pick')}</button>
        {row.reads && <button type="button" className="button" disabled={busy || row.required} title={row.required ? t('{name} must be given: pick another part instead', { name: row.name }) : t('Break the reference to {reads}: {name} goes back to its default', { reads: row.reads, name: row.name })}
          onClick={() => write(row.name, null)}><Link2Off size={13} />{t('Break')}</button>}
      </td></tr>)}</tbody></table>
      : <p className="dialog-hint">{t('{name} has no inputs another part can give: it is drawn on its own.', { name: name })}</p>)}
    {offer && <div className="edit-in-context-offer" role="group" aria-label={t('What {part} gives {input}', { part: offer.part, input: offer.input })}>
      <span className="dialog-hint">{t('{part} gives {input}:', { part: offer.part, input: offer.input })}</span>
      {offer.candidates.map(row => <button type="button" key={row.text} className="button" disabled={busy} title={row.text} onClick={() => write(offer.input, row.text)}>{row.label}</button>)}
    </div>}
    {found?.references?.length > 0 && <p className="dialog-hint">{t('External references:')} {found.references.map(row => `${row.name} ← ${row.reads}`).join(', ')}</p>}
    <div className="row-actions"><button type="button" className="button primary" onClick={close}>{t('Done')}</button></div>
  </div>, document.body);
}
