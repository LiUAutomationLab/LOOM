import React, { useEffect, useState } from 'react';
import { Check, Loader2, Plug, RefreshCw, TriangleAlert, X } from 'lucide-react';
import { api } from './model.js';

// Preferences > Extend > Plugins: every plugin found (the repo's plugins/ and plugins/ beside the library), what the selected one adds, and
// switching it on or off. Switching on never happens straight from the toggle: the confirm sheet runs the plugin's checks first and offers
// Turn on only when they pass (studio_plugins.enable checks again on the server). Turning a plugin on or off changes the library's classes
// and the ribbon, so the app is told (mt-library-changed, mt-plugins-changed).
const STATUS = { on: 'On', off: 'Off', changed: 'Changed', broken: 'Broken' };
const NEED_SHORT = { 'library.classes': 'MT classes', ribbon: 'ribbon buttons', 'model.edit': 'model commands', 'agent.skills': 'agent skills' };
const when = text => { try { return new Date(text).toLocaleString(undefined, { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' }); } catch { return text; } };
const tell = () => { window.dispatchEvent(new Event('mt-library-changed')); window.dispatchEvent(new Event('mt-plugins-changed')); };
const checkText = check => [check.solids !== undefined ? `${check.solids} solid${check.solids === 1 ? '' : 's'}` : '', check.note || check.error || ''].filter(Boolean).join(', ');
const initial = name => (name || '?').trim()[0]?.toUpperCase() || '?';

function addsOf(plugin) {
  return {
    classes: (plugin.class_names || []).map(name => `Plugins.${plugin.name}.${name}`),
    ribbon: (plugin.ribbon || []).map(tab => `${tab.workspace[0].toUpperCase()}${tab.workspace.slice(1)} > ${tab.tab} tab: ${tab.buttons.map(button => button.label).join(', ')}`),
    commands: (plugin.commands || []).map(command => `${command.label || command.id} (${command.steps?.length || 0} step${command.steps?.length === 1 ? '' : 's'})`),
    skills: plugin.skill_names || [],
  };
}

function Sheet({ plugin, onClose, onDone }) {
  const [report, setReport] = useState(null), [busy, setBusy] = useState('check'), [problem, setProblem] = useState('');
  useEffect(() => {
    api('/api/plugins/check', { method: 'POST', body: JSON.stringify({ id: plugin.id }) })
      .then(setReport).catch(failure => setProblem(failure.message)).finally(() => setBusy(''));
  }, [plugin.id]);
  const turnOn = async () => {
    setBusy('enable'); setProblem('');
    try { await api('/api/plugins/enable', { method: 'POST', body: JSON.stringify({ id: plugin.id, by: 'you' }) }); tell(); onDone(); }
    catch (failure) { setProblem(failure.message); setBusy(''); }
  };
  const adds = addsOf(plugin), ok = report?.ok && !problem;
  return <div className="modal-backdrop plugin-sheet-backdrop" onMouseDown={event => { if (event.target === event.currentTarget) onClose(); }}>
    <div className="modal plugin-sheet" role="dialog" aria-modal="true" aria-label={`Turn on ${plugin.name}`}>
      <h4>{busy === 'check' || ok ? `Turn on ${plugin.name} ${plugin.version}?` : `${plugin.name} ${plugin.version} cannot be turned on`}</h4>
      <p className="dialog-hint">It will add:</p>
      <ul className="plugin-adds">
        {adds.classes.length > 0 && <li><b>MT classes</b> to the Standard Library: {adds.classes.join(', ')}</li>}
        {adds.ribbon.length > 0 && <li><b>Ribbon buttons</b>: {adds.ribbon.join('; ')}</li>}
        {adds.commands.length > 0 && <li><b>Model commands</b>: {adds.commands.join(', ')}</li>}
        {adds.skills.length > 0 && <li><b>Agent skills</b>: {adds.skills.join(', ')}, offered to Studio's agents</li>}
      </ul>
      <div className="plugin-checks" aria-live="polite">
        {busy === 'check' && <p className="plugin-check"><Loader2 size={13} className="spin" /> Running the plugin's checks…</p>}
        {report && <p className={`plugin-check ${report.problems.length && !report.checks.length ? 'no' : 'ok'}`}>{report.problems.length && !report.checks.length ? <X size={13} /> : <Check size={13} />} Manifest and classes {report.problems.length && !report.checks.length ? 'have problems' : 'read cleanly'}</p>}
        {(report?.checks || []).map(check => <p key={check.model} className={`plugin-check ${check.ok ? 'ok' : 'no'}`}>{check.ok ? <Check size={13} /> : <X size={13} />} {check.model} {check.ok ? 'builds' : 'failed'}: {checkText(check)}{check.ok ? ', as expected' : ''}</p>)}
        {(report && !report.ok ? report.problems : []).filter(text => !(report.checks || []).some(check => text.includes(check.model))).map(text => <p key={text} className="plugin-check no"><X size={13} /> {text}</p>)}
        {problem && <p className="plugin-check no" role="alert"><TriangleAlert size={13} /> {problem}</p>}
        {report && !ok && <p className="dialog-hint">Nothing was installed. Fix the plugin and run the checks again.</p>}
      </div>
      <div className="plugin-sheet-foot">
        <button type="button" className="button" onClick={onClose}>{report && !ok ? 'Close' : 'Cancel'}</button>
        {(busy === 'check' || ok || busy === 'enable') && <button type="button" className="button primary" disabled={!ok || busy !== ''} onClick={turnOn}>{busy === 'enable' ? 'Turning on…' : 'Turn on'}</button>}
      </div>
    </div>
  </div>;
}

export default function PluginsSettings({ onError }) {
  const [data, setData] = useState(null), [chosen, setChosen] = useState(''), [sheet, setSheet] = useState(null), [busy, setBusy] = useState(''), [checked, setChecked] = useState(null);
  const load = () => api('/api/plugins').then(value => { setData(value); setChosen(current => current || value.plugins[0]?.id || value.plugins[0]?.name || ''); }).catch(failure => onError?.(failure.message));
  useEffect(() => { load(); }, []);
  if (!data) return <p className="dialog-hint"><Loader2 size={13} className="spin" /> Looking for plugins…</p>;
  const keyOf = plugin => plugin.id || plugin.name;
  const plugin = data.plugins.find(item => keyOf(item) === chosen);
  const turnOff = async () => {
    setBusy('off');
    try { await api('/api/plugins/disable', { method: 'POST', body: JSON.stringify({ id: plugin.id }) }); tell(); await load(); }
    catch (failure) { onError?.(failure.message); } finally { setBusy(''); }
  };
  const runChecks = async () => {
    setBusy('check'); setChecked(null);
    try { setChecked(await api('/api/plugins/check', { method: 'POST', body: JSON.stringify({ id: plugin.id }) })); }
    catch (failure) { onError?.(failure.message); } finally { setBusy(''); }
  };
  const toggle = item => { setChosen(keyOf(item)); setChecked(null); if (!item.enabled && item.status !== 'broken') setSheet(item); };   // on: the details show Turn off (a switch never turns a plugin off by a stray click either)
  const adds = plugin ? addsOf(plugin) : null;
  return <div className="plugins-page">
    <div className="plugin-split">
      <section className="plugin-box" aria-label="Plugins found">
        <div className="plugin-box-head"><span>Found {data.plugins.length}</span><span>plugins/ and beside the library</span></div>
        {data.plugins.length === 0 && <p className="dialog-hint plugin-empty">No plugins yet. A plugin is a folder with a plugin.json; put it in a plugins folder beside the library.</p>}
        {data.plugins.map(item => <div key={keyOf(item)} className={`plugin-row${keyOf(item) === chosen ? ' selected' : ''}`} role="button" tabIndex={0} aria-pressed={keyOf(item) === chosen}
          onClick={() => { setChosen(keyOf(item)); setChecked(null); }} onKeyDown={event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); setChosen(keyOf(item)); setChecked(null); } }}>
          <span className="plugin-icon" aria-hidden="true">{initial(item.name)}</span>
          <span className="plugin-text"><b>{item.name}</b> <small>{item.status === 'broken' ? `folder ${item.folder}` : `${item.version} · ${item.author || 'unknown author'}`}</small>
            <small className="plugin-line">{item.status === 'broken' ? item.problems?.[0] : item.status === 'changed' ? 'Files changed since it was checked' : item.description}</small></span>
          {item.status === 'broken' ? <span className="plugin-status broken">Broken</span>
            : item.status === 'changed' ? <button type="button" className="button" onClick={event => { event.stopPropagation(); setChosen(keyOf(item)); setSheet(item); }}>Check again</button>
            : <button type="button" role="switch" aria-checked={item.enabled} aria-label={`${item.name}: ${item.enabled ? 'on' : 'off'}`} className={`plugin-toggle${item.enabled ? ' on' : ''}`}
                title={item.enabled ? 'On. Use Turn off in the details to switch it off.' : 'Off. Turning it on runs its checks first.'}
                onClick={event => { event.stopPropagation(); toggle(item); }} />}
        </div>)}
      </section>
      {plugin && <section className="plugin-box plugin-detail" aria-label={`${plugin.name} details`}>
        <div className="plugin-box-head"><span>{plugin.name}</span><span className={`plugin-status ${plugin.status}`}>{STATUS[plugin.status]}</span></div>
        <div className="plugin-detail-body">
          {plugin.status === 'broken' ? <><p className="dialog-hint">This folder is not a plugin MT Studio can read:</p><ul className="plugin-problems">{(plugin.problems || []).map(text => <li key={text}>{text}</li>)}</ul></>
            : <>
              <p>{plugin.description}</p>
              <p className="plugin-needs">Adds {(plugin.needs || []).map(need => <span key={need} className="plugin-chip" title={data.needs?.[need] || ''}>{NEED_SHORT[need] || need}</span>)}</p>
              <dl className="plugin-kv">
                {adds.classes.length > 0 && <><dt>Classes</dt><dd>{adds.classes.map(name => <code key={name}>{name}</code>)}</dd></>}
                {adds.ribbon.length > 0 && <><dt>Ribbon</dt><dd>{adds.ribbon.join('; ')}</dd></>}
                {(plugin.commands || []).length > 0 && <><dt>Commands</dt><dd>{plugin.commands.map(command => <code key={command.id}>plugin.{plugin.name.toLowerCase()}.{command.id}</code>)}</dd></>}
                {adds.skills.length > 0 && <><dt>Skills</dt><dd>{adds.skills.join(', ')}</dd></>}
                <dt>Checks</dt><dd>{(checked?.checks || []).length ? checked.checks.map(check => <span key={check.model} className={`plugin-check ${check.ok ? 'ok' : 'no'}`}>{check.ok ? '✓' : '✗'} {check.model}: {checkText(check)}</span>)
                  : (plugin.checks || []).map(check => <span key={check.model} className="plugin-check">{check.model} should make {Object.entries(check.expect || {}).map(([key, value]) => `${value} ${value === 1 ? key.replace(/s$/, '') : key}`).join(', ') || 'a model that builds'}</span>)}</dd>
                <dt>Folder</dt><dd><code>{plugin.folder}</code></dd>
                {plugin.enabled && plugin.enabled_at && <><dt>Switched on</dt><dd>by {plugin.enabled_by || 'a person'}, {when(plugin.enabled_at)}</dd></>}
              </dl>
              <div className="plugin-actions">
                <button type="button" className="button" disabled={busy !== ''} onClick={runChecks}>{busy === 'check' ? <Loader2 size={13} className="spin" /> : <RefreshCw size={13} />} Run checks</button>
                {plugin.enabled ? <button type="button" className="button" disabled={busy !== ''} onClick={turnOff}>{busy === 'off' ? 'Turning off…' : 'Turn off'}</button>
                  : <button type="button" className="button primary" onClick={() => setSheet(plugin)}><Plug size={13} /> Turn on…</button>}
              </div>
            </>}
        </div>
      </section>}
    </div>
    <p className="pref-hint plugins-note">Plugins run no code of their own: classes are MT, commands are the Studio's own editing steps, checked like any other edit. Code plugins (importers, kernel operations) come later. A plugin whose files change after it was switched on is not loaded until it is checked again.</p>
    {sheet && <Sheet plugin={sheet} onClose={() => setSheet(null)} onDone={() => { setSheet(null); load(); }} />}
  </div>;
}
