import React, { useEffect, useState } from 'react';
import { escCloses } from './dialogEscape.js';
import { Check, Loader2, Plug, Plus, RefreshCw, TriangleAlert, X } from 'lucide-react';
import InfoTip from './InfoTip.jsx';
import { api } from './model.js';
import MakerForm, { Drafts } from './agentic/MakerForm.jsx';
import { PageActions } from './agentic/PageHead.jsx';
import useCommand from './agentic/useCommand.js';
import { t } from './i18n/index.js';

// Preferences > Extend > Plugins: every plugin found (the repo's plugins/ and plugins/ beside the library), what the selected one adds, and
// switching it on or off. Switching on never happens straight from the toggle: the confirm sheet runs the plugin's checks first and offers
// Turn on only when they pass (studio_plugins.enable checks again on the server). Turning a plugin on or off changes the library's classes
// and the ribbon, so the app is told (mt-library-changed, mt-plugins-changed).
const STATUS = { on: 'On', off: 'Off', changed: 'Changed', broken: 'Broken' };
const NEED_SHORT = { 'library.classes': 'MT classes', ribbon: 'ribbon buttons', 'model.edit': 'model commands', 'agent.skills': 'agent skills', automations: 'automations', 'agent.definitions': 'agents', 'chat.commands': 'Chat commands', 'agent.context': 'agent notes', 'mcp.suggest': 'MCP suggestions' };
const when = text => { try { return new Date(text).toLocaleString(undefined, { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' }); } catch { return text; } };
const tell = () => { window.dispatchEvent(new Event('mt-library-changed')); window.dispatchEvent(new Event('mt-plugins-changed')); };
const checkText = check => [check.solids !== undefined ? `${check.solids} solid${check.solids === 1 ? '' : 's'}` : '', check.note || check.error || ''].filter(Boolean).join(', ');
const initial = name => (name || '?').trim()[0]?.toUpperCase() || '?';

// how each automation trigger reads in the plugin sheet (the Automations page uses the same words)
const TRIGGER_WORDS = { save: 'on save', manual: 'Run now', schedule: 'on a schedule', before_apply: 'hook before apply', after_save: 'hook after save', after_run: 'hook after a run' };

function addsOf(plugin) {
  return {
    classes: (plugin.class_names || []).map(name => `Plugins.${plugin.name}.${name}`),
    ribbon: (plugin.ribbon || []).map(tab => `${tab.workspace[0].toUpperCase()}${tab.workspace.slice(1)} > ${tab.tab} tab: ${tab.buttons.map(button => button.label).join(', ')}`),
    commands: (plugin.commands || []).map(command => `${command.label || command.id} (${command.steps?.length || 0} step${command.steps?.length === 1 ? '' : 's'})`),
    skills: plugin.skill_names || [],
    automations: (plugin.automations || []).map(row => `${row.name} (${TRIGGER_WORDS[row.trigger] || 'Run now'}, ${row.steps?.length || 0} step${row.steps?.length === 1 ? '' : 's'})`),   // PG-013
    agents: (plugin.agent_names || []).map(name => `${(plugin.name || '').toLowerCase()}:${name}`),
    prompts: (plugin.prompt_names || []).map(name => `/${name}`),
    context: plugin.context || '',
    mcp: Object.entries(plugin.mcp || {}).map(([id, server]) => `${server.label || id} (${server.url || (server.command || []).join(' ')})`),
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
  return <div className="modal-backdrop plugin-sheet-backdrop" onKeyDown={escCloses} onMouseDown={event => { if (event.target === event.currentTarget) onClose(); }}>
    <div className="modal plugin-sheet" role="dialog" aria-modal="true" aria-label={t('Turn on {name}', { name: plugin.name })}>
      <h4>{busy === 'check' || ok ? t('Turn on {name} {version}?', { name: plugin.name, version: plugin.version }) : t('{name} {version} cannot be turned on', { name: plugin.name, version: plugin.version })}</h4>
      <p className="dialog-hint">{t('It will add:')}</p>
      <ul className="plugin-adds">
        {adds.classes.length > 0 && <li><b>{t('MT classes')}</b> {t('to the Standard Library:')} {adds.classes.join(', ')}</li>}
        {adds.ribbon.length > 0 && <li><b>{t('Ribbon buttons')}</b>: {adds.ribbon.join('; ')}</li>}
        {adds.commands.length > 0 && <li><b>{t('Model commands')}</b>: {adds.commands.join(', ')}</li>}
        {adds.skills.length > 0 && <li><b>{t('Agent skills')}</b>: {adds.skills.join(', ')}{t(', offered to Studio\'s agents')}</li>}
        {adds.automations.length > 0 && <li><b>{t('Automations')}</b>: {adds.automations.join(', ')}{t('; each stays off in a project until you switch it on in Agentic › Automations')}</li>}
        {adds.agents.length > 0 && <li><b>{t('Agents')}</b>: {adds.agents.join(', ')}{t(', offered on Proposals with the plugin\'s name')}</li>}
        {adds.prompts.length > 0 && <li><b>{t('Chat commands')}</b>: {adds.prompts.join(', ')}</li>}
        {adds.context && <li><b>{t('Agent notes')}</b>: {adds.context}{t(', added to the instructions agents read while the plugin is on')}</li>}
        {adds.mcp.length > 0 && <li><b>{t('Suggested MCP servers')}</b>: {adds.mcp.join(', ')}{t('; only suggested, you add one to a project in Agentic › Outside agents › MCP servers for agents')}</li>}
      </ul>
      <div className="plugin-checks" aria-live="polite">
        {busy === 'check' && <p className="plugin-check"><Loader2 size={13} className="spin" /> {t('Running the plugin\'s checks…')}</p>}
        {report && <p className={`plugin-check ${report.problems.length && !report.checks.length ? 'no' : 'ok'}`}>{report.problems.length && !report.checks.length ? <X size={13} /> : <Check size={13} />} {t('Manifest and classes')} {report.problems.length && !report.checks.length ? t('have problems') : t('read cleanly')}</p>}
        {(report?.checks || []).map(check => <p key={check.model} className={`plugin-check ${check.ok ? 'ok' : 'no'}`}>{check.ok ? <Check size={13} /> : <X size={13} />} {check.model} {check.ok ? 'builds' : 'failed'}: {checkText(check)}{check.ok ? t(', as expected') : ''}</p>)}
        {(report && !report.ok ? report.problems : []).filter(text => !(report.checks || []).some(check => text.includes(check.model))).map(text => <p key={text} className="plugin-check no"><X size={13} /> {text}</p>)}
        {problem && <p className="plugin-check no" role="alert"><TriangleAlert size={13} /> {problem}</p>}
        {report && !ok && <p className="dialog-hint">{t('Nothing was installed. Fix the plugin and run the checks again.')}</p>}
      </div>
      <div className="plugin-sheet-foot">
        <button type="button" className="button" onClick={onClose}>{report && !ok ? t('Close') : t('Cancel')}</button>
        {(busy === 'check' || ok || busy === 'enable') && <button type="button" className="button primary" disabled={!ok || busy !== ''} onClick={turnOn}>{busy === 'enable' ? t('Turning on…') : t('Turn on')}</button>}
      </div>
    </div>
  </div>;
}

export default function PluginsSettings({ onError, command }) {
  const [making, setMaking] = useState(null), [draftsAt, setDraftsAt] = useState(0);   // making: the New plugin form, { at, draftId? }
  useCommand(command, true, name => { if (name === 'new') setMaking({ at: Date.now() }); else if (name.startsWith('draft=')) setMaking({ at: Date.now(), draftId: name.slice(6) }); });
  const [data, setData] = useState(null), [chosen, setChosen] = useState(''), [sheet, setSheet] = useState(null), [busy, setBusy] = useState(''), [checked, setChecked] = useState(null);
  const load = () => api('/api/plugins').then(value => { setData(value); setChosen(current => current || value.plugins[0]?.id || value.plugins[0]?.name || ''); }).catch(failure => onError?.(failure.message));
  useEffect(() => { load(); }, []);
  if (!data) return <p className="dialog-hint"><Loader2 size={13} className="spin" /> {t('Looking for plugins…')}</p>;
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
  const draftsChanged = id => { setDraftsAt(value => value + 1); if (id) setMaking(current => current && { ...current, shown: id }); };
  return <div className="plugins-page">
    <PageActions><button type="button" className="button primary" onClick={() => setMaking({ at: Date.now() })} title={t('Say what a plugin should add and have a model write the draft')}><Plus size={14} aria-hidden="true" /> {t('New plugin')}</button></PageActions>
    {making && <MakerForm key={making.at} kind="plugin" draftId={making.draftId} onClose={() => setMaking(null)} onDrafts={draftsChanged}
      onSaved={result => { draftsChanged(); load().then(() => setChosen(result.id || result.name)); }} />}
    <Drafts kind="plugin" version={draftsAt} open={making?.shown || making?.draftId} onOpen={draftId => setMaking({ at: Date.now(), draftId })} />
    <div className="plugin-split">
      <section className="plugin-box" aria-label={t('Plugins found')}>
        <div className="plugin-box-head"><span>{t('Found {length}', { length: data.plugins.length })}</span><span>{t('plugins/ and beside the library')}</span></div>
        {data.plugins.length === 0 && <p className="dialog-hint plugin-empty">{t('No plugins yet.')} <InfoTip about="plugins">A plugin is a folder with a plugin.json. Put it in a plugins folder beside the library.</InfoTip></p>}
        {data.plugins.map(item => <div key={keyOf(item)} className={`plugin-row${keyOf(item) === chosen ? ' selected' : ''}`} role="button" tabIndex={0} aria-pressed={keyOf(item) === chosen}
          onClick={() => { setChosen(keyOf(item)); setChecked(null); }} onKeyDown={event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); setChosen(keyOf(item)); setChecked(null); } }}>
          <span className="plugin-icon" aria-hidden="true">{initial(item.name)}</span>
          <span className="plugin-text"><b>{item.name}</b> <small>{item.status === 'broken' ? t('folder {folder}', { folder: item.folder }) : `${item.version} · ${item.author || 'unknown author'}`}</small>
            <small className="plugin-line">{item.status === 'broken' ? item.problems?.[0] : item.status === 'changed' ? t('Files changed since it was checked') : item.description}</small></span>
          {item.status === 'broken' ? <span className="plugin-status broken">{t('Broken')}</span>
            : item.status === 'changed' ? <button type="button" className="button" onClick={event => { event.stopPropagation(); setChosen(keyOf(item)); setSheet(item); }}>{t('Check again')}</button>
            : <button type="button" role="switch" aria-checked={item.enabled} aria-label={`${item.name}: ${item.enabled ? 'on' : 'off'}`} className={`plugin-toggle${item.enabled ? ' on' : ''}`}
                title={item.enabled ? t('On. Use Turn off in the details to switch it off.') : t('Off. Turning it on runs its checks first.')}
                onClick={event => { event.stopPropagation(); toggle(item); }} />}
        </div>)}
      </section>
      {plugin && <section className="plugin-box plugin-detail" aria-label={t('{name} details', { name: plugin.name })}>
        <div className="plugin-box-head"><span>{plugin.name}</span><span className={`plugin-status ${plugin.status}`}>{STATUS[plugin.status]}</span></div>
        <div className="plugin-detail-body">
          {plugin.status === 'broken' ? <><p className="dialog-hint">{t('This folder is not a plugin LOOM can read:')}</p><ul className="plugin-problems">{(plugin.problems || []).map(text => <li key={text}>{text}</li>)}</ul></>
            : <>
              <p>{plugin.description}</p>
              <p className="plugin-needs">{t('Adds')} {(plugin.needs || []).map(need => <span key={need} className="plugin-chip" title={data.needs?.[need] || ''}>{NEED_SHORT[need] || need}</span>)}</p>
              <dl className="plugin-kv">
                {adds.classes.length > 0 && <><dt>{t('Classes')}</dt><dd>{adds.classes.map(name => <code key={name}>{name}</code>)}</dd></>}
                {adds.ribbon.length > 0 && <><dt>{t('Ribbon')}</dt><dd>{adds.ribbon.join('; ')}</dd></>}
                {(plugin.commands || []).length > 0 && <><dt>{t('Commands')}</dt><dd>{plugin.commands.map(command => <code key={command.id}>{t('plugin.')}{plugin.name.toLowerCase()}.{command.id}</code>)}</dd></>}
                {adds.skills.length > 0 && <><dt>{t('Skills')}</dt><dd>{adds.skills.join(', ')}</dd></>}
                {adds.automations.length > 0 && <><dt>{t('Automations')}</dt><dd>{adds.automations.join('; ')} <small>{t('(switched on per project in Agentic › Automations)')}</small></dd></>}
                {adds.agents.length > 0 && <><dt>{t('Agents')}</dt><dd>{adds.agents.map(name => <code key={name}>{name}</code>)} <small>{t('(offered on Proposals)')}</small></dd></>}
                {adds.prompts.length > 0 && <><dt>{t('Chat commands')}</dt><dd>{adds.prompts.join(', ')}</dd></>}
                {adds.context && <><dt>{t('Agent notes')}</dt><dd><code>{adds.context}</code></dd></>}
                {adds.mcp.length > 0 && <><dt>{t('MCP servers')}</dt><dd>{adds.mcp.join('; ')} <small>{t('(suggested only: add one in Agentic › Outside agents › MCP servers for agents)')}</small></dd></>}
                <dt>{t('Checks')}</dt><dd>{(checked?.checks || []).length ? checked.checks.map(check => <span key={check.model} className={`plugin-check ${check.ok ? 'ok' : 'no'}`}>{check.ok ? '✓' : '✗'} {check.model}: {checkText(check)}</span>)
                  : (plugin.checks || []).map(check => <span key={check.model} className="plugin-check">{check.model} {t('should make')} {Object.entries(check.expect || {}).map(([key, value]) => `${value} ${value === 1 ? key.replace(/s$/, '') : key}`).join(', ') || t('a model that builds')}</span>)}</dd>
                <dt>{t('Folder')}</dt><dd><code>{plugin.folder}</code></dd>
                {plugin.enabled && plugin.enabled_at && <><dt>{t('Switched on')}</dt><dd>by {plugin.enabled_by || t('a person')}, {when(plugin.enabled_at)}</dd></>}
              </dl>
              <div className="plugin-actions">
                <button type="button" className="button" disabled={busy !== ''} onClick={runChecks}>{busy === 'check' ? <Loader2 size={13} className="spin" /> : <RefreshCw size={13} />} {t('Run checks')}</button>
                {plugin.enabled ? <button type="button" className="button" disabled={busy !== ''} onClick={turnOff}>{busy === 'off' ? t('Turning off…') : t('Turn off')}</button>
                  : <button type="button" className="button primary" onClick={() => setSheet(plugin)}><Plug size={13} /> {t('Turn on…')}</button>}
              </div>
            </>}
        </div>
      </section>}
    </div>
    <p className="pref-hint plugins-note">{t('Plugins run no code of their own.')} <InfoTip about={t('what a plugin may do')}>{t('Its classes are MT. Its commands are the Studio\'s own editing steps, checked like any other edit. Code plugins (importers, kernel operations) come later. A plugin whose files change after it was switched on is not loaded until it is checked again.')}</InfoTip></p>
    {sheet && <Sheet plugin={sheet} onClose={() => setSheet(null)} onDone={() => { setSheet(null); load(); }} />}
  </div>;
}
