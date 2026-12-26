import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Bot, FileText, Keyboard, LayoutPanelTop, Monitor, Mouse, Palette, Plug, Ruler, Search, SlidersHorizontal, Sparkles, Sun, Trash2, Volume2, Wrench, X } from 'lucide-react';
import InfoTip from './InfoTip.jsx';
import NumberInput from './NumberInput.jsx';
import { BY_ID, PAGES, SETTINGS, applyProfile, deleteProfile, exportProfile, getValues, parseProfile, readProfiles, resetPage, saveProfile, searchSettings, setValues, withChange } from './settings.js';
import { parseTheme } from './applySettings.js';
import { api } from './model.js';
import { LOCAL_URL } from './chatModel.js';
import { allCommands } from './commandRegistry.js';
import { profileList } from './profilePresets.js';
import ShortcutsEditor from './ShortcutsEditor.jsx';
import GestureTable from './GestureTable.jsx';
import GesturePad from './GesturePad.jsx';
import PluginsSettings from './PluginsSettings.jsx';
import OutsideAgentsSettings from './OutsideAgentsSettings.jsx';
import LayoutManager from './LayoutManager.jsx';
import ChatModelSettings from './ChatModelSettings.jsx';
import DialogCard from './DialogCard.jsx';
import { PERSONAS, voiceFor } from './help/personas.js';
import { speak } from './help/voice.js';
import { tPrefs as t, useLanguage } from './i18n/index.js';   // Preferences words first, then the app's

const pageOf = row => row.page;
const PAGE_ICONS = { general: SlidersHorizontal, appearance: Palette, layout: LayoutPanelTop, graphics: Monitor, lighting: Sun, design: Ruler, tools: Wrench, documents: FileText, navigation: Mouse, shortcuts: Keyboard, assistant: Sparkles, plugins: Plug, outside: Bot };
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
// Cards whose on/off rows read better as a two-column checklist than as a stack of switches; a card's master switch stays a row.
const CHECKLISTS = new Set(['Toolbar tabs', 'View tools', 'Show in the view', 'Selecting']);
const MASTER = new Set(['layout.nav.show']);
// A choice is a segmented control only while its options are few and short; otherwise it is a select, so options never wrap.
export const segmentedFits = options => options.length <= 4 && options.every(option => String(option.label).length <= 20) && options.reduce((sum, option) => sum + String(option.label).length, 0) <= 44;
// A two-way choice labelled Off / On is a switch like every other on/off setting.
const onOff = options => options.length === 2 && options.map(option => String(option.label).toLowerCase()).join('/') === 'off/on';

const Help = ({ text, about }) => text ? <InfoTip about={about} hover={text} className="pref-help">{text}</InfoTip> : null;   // hovering shows it too, as before
const Switch = ({ id, checked, onChange }) => <input id={id} className="pref-switch" type="checkbox" role="switch" checked={checked} onChange={event => onChange(event.target.checked)} />;

function Field({ row, value, onChange }) {
  const id = `pref-${row.id}`;
  const label = <label htmlFor={id}><span className="pref-label-text">{t(row.label)}</span><Help text={t(row.help)} about={t(row.label)} /></label>;
  if (row.type === 'toggle') return <div className="pref-row pref-toggle">{label}<Switch id={id} checked={Boolean(value)} onChange={onChange} /></div>;
  if (row.type === 'choice' && !row.cards && onOff(row.options)) return <div className="pref-row pref-toggle">{label}<Switch id={id} checked={value === row.options[1].value} onChange={on => onChange(row.options[on ? 1 : 0].value)} /></div>;
  return <div className={`pref-row${row.cards ? ' pref-row-wide' : ''}`}>{label}
    {row.type === 'choice' && row.cards && <div className="code-theme-cards" role="radiogroup" aria-label={t(row.label)}>{row.options.map(option => <button key={option.value} type="button" role="radio" aria-checked={value === option.value} className={`code-theme-card${value === option.value ? ' active' : ''}`} data-code-theme-preview={option.value} onClick={() => onChange(option.value)}>
      <span className="code-theme-sample"><i>1</i><b className="k">module</b> <b className="t">Geometry.Box</b> <b className="n">top</b>;<br /><i>2</i><b className="n">top</b>.width = <b className="num">120</b> <b className="u">mm</b>;<br /><i>3</i><b className="c">// the lid</b></span>
      <span className="code-theme-name">{t(option.label)}</span></button>)}</div>}
    {row.type === 'choice' && !row.cards && (segmentedFits(row.options)
      ? <div className="segmented" role="radiogroup" aria-label={t(row.label)}>{row.options.map(option => <button key={option.value} type="button" role="radio" aria-checked={value === option.value} className={value === option.value ? 'active' : ''} onClick={() => onChange(option.value)}>{t(option.label)}</button>)}</div>
      : <select id={id} className="pref-select" value={value} onChange={event => onChange(event.target.value)}>{row.options.map(option => <option key={option.value} value={option.value}>{t(option.label)}</option>)}</select>)}
    {row.hear && <HearButton person={PERSONAS[row.hear]} voice={value} />}
    {row.type === 'number' && <span className="pref-number"><NumberInput id={id} min={row.min} max={row.max} step={row.step} value={value} onNumber={onChange} />{row.unit && <small>{row.unit}</small>}</span>}
    {row.type === 'text' && row.models && <ModelSelect id={id} value={value} placeholder={t(row.placeholder)} onChange={onChange} />}
    {row.type === 'text' && !row.models && <input id={id} className="pref-text" type="text" value={value} maxLength={row.max || 200} placeholder={t(row.placeholder || '')} spellCheck={false} onChange={event => onChange(event.target.value)} />}
    {row.type === 'slider' && <span className="pref-slider"><input id={id} type="range" min={row.min} max={row.max} step={row.step} value={value} onChange={event => onChange(Number(event.target.value))} /><output htmlFor={id}>{value}{row.unit}</output></span>}
  </div>;
}

// Say a line in the voice picked for a helper, before it is saved.
function HearButton({ person, voice }) {
  const [said, setSaid] = useState('');
  const hear = async () => {
    setSaid('…');
    try {
      const done = await speak(`Hi, I am ${person.name}.`, { engine: 'phonon', voice: voiceFor(person, '', voice), persona: person });
      setSaid(done.engine === 'browser' ? done.fallback || 'Phonon cannot speak here.' : '');
    } catch (failure) { setSaid(failure.message); }
  };
  return <><button type="button" className="icon-button" title={t('Hear {name}', { name: person.name })} aria-label={t('Hear {name}', { name: person.name })} disabled={said === '…'} onClick={hear}><Volume2 size={14} /></button>
    {said && said !== '…' && <small className="dialog-hint" role="status">{said}</small>}</>;
}

// A model setting (Agent model, Drawing reader model): a list of the models Ollama has on this computer, local and cloud, as the Chat's own
// model menu lists them; empty is "the Chat model". A name typed earlier that Ollama no longer lists stays in the list (the user, 2026-12-11:
// "why can't I choose from the box").
let modelList = null;
function ModelSelect({ id, value, placeholder, onChange }) {
  const [models, setModels] = useState(modelList);
  useEffect(() => {
    if (modelList) return undefined;
    let live = true;
    api(`/api/chat/model/models?base_url=${encodeURIComponent(LOCAL_URL)}`).then(listing => {
      modelList = (listing?.models || []).filter(item => !item.embedding_only).map(item => ({ name: item.name, note: [item.parameters, item.vision ? 'sees pictures' : '', /[:-]cloud$/.test(item.name) ? 'cloud' : 'on this PC'].filter(Boolean).join(' · ') }));
      if (live) setModels(modelList);
    }).catch(() => { if (live) setModels([]); });
    return () => { live = false; };
  }, []);
  const rows = models || [];
  return <select id={id} className="pref-select" value={value} onChange={event => onChange(event.target.value)}>
    <option value="">{placeholder ? t('Default: {name}', { name: placeholder }) : t('Default')}</option>
    {value && !rows.some(row => row.name === value) && <option value={value}>{value}{models ? ` ${t('(not installed)')}` : ''}</option>}
    {rows.map(row => <option key={row.name} value={row.name}>{row.name}{row.note ? ` (${row.note})` : ''}</option>)}
  </select>;
}

// An on/off setting as one cell of a checklist card.
const Check = ({ row, value, onChange }) => <label className="pref-check" htmlFor={`pref-${row.id}`}><input id={`pref-${row.id}`} type="checkbox" checked={Boolean(value)} onChange={event => onChange(event.target.checked)} /><span className="pref-label-text">{t(row.label)}</span><Help text={t(row.help)} about={t(row.label)} /></label>;

function ThemeBox({ value, onChange, onError }) {
  const [text, setText] = useState(''), file = useRef(null);
  const theme = useMemo(() => { try { return value ? parseTheme(value) : null; } catch { return null; } }, [value]);
  const load = source => { try { parseTheme(source); onChange(source); setText(''); } catch (failure) { onError(failure.message); } };
  return <div className="pref-block pref-theme">
    <div className="pref-bar">
      <button type="button" className="button" onClick={() => file.current?.click()}>{t('Import theme…')}</button> <InfoTip about="theme files">A theme is a JSON file of colour variables, for example <code>{'{ "name": "Gruvbox", "dark": { "--c18765c": "#b8bb26" } }'}</code>.</InfoTip>
      <input ref={file} type="file" accept="application/json,.json" hidden onChange={async event => { const chosen = event.target.files?.[0]; event.target.value = ''; if (chosen) load(await chosen.text()); }} />
      <input className="pref-input" aria-label={t('Paste a theme')} placeholder={t('…or paste theme JSON')} value={text} onChange={event => setText(event.target.value)} />
      <button type="button" className="button" disabled={!text.trim()} onClick={() => load(text)}>{t('Use pasted')}</button>
      <button type="button" className="button" disabled={!value} onClick={() => onChange('')}>{t('Remove')}</button>
    </div>
    {theme && <p className="pref-hint">{t('Imported theme:')} <strong>{theme.name}</strong> {t('({light} light and {dark} dark colours).', { light: Object.keys(theme.light).length, dark: Object.keys(theme.dark).length })}</p>}
  </div>;
}

function Profiles({ values, onApply, onError, commands = [] }) {
  const [name, setName] = useState(''), [profiles, setProfiles] = useState(() => readProfiles()), file = useRef(null);
  const profileScoped = PAGES.filter(page => { const rows = SETTINGS.filter(row => pageOf(row) === page.id); return rows.length && rows.every(row => row.scope === 'profile'); });
  const ready = useMemo(() => profileList({ saved: [], commands, current: values }), [commands, values]);
  return <div className="pref-profiles">
    <ul className="pref-list" aria-label={t('Ready-made profiles')}>{ready.map(profile => <li key={profile.name} className="pref-list-row"><span className="pref-list-text"><b>{t(profile.name)}</b><small>{t(profile.note)}{profile.about && <> <InfoTip about={t(profile.name)}>{t(profile.about)}</InfoTip></>}</small></span>
      <button type="button" className="button" onClick={() => onApply(profile)}>{t('Apply')}</button></li>)}</ul>
    {profiles.length > 0 && <ul className="pref-list" aria-label={t('Your profiles')}>{profiles.map(profile => <li key={profile.name} className="pref-list-row"><span className="pref-list-text"><b>{profile.name}</b><small>{t('Saved on this computer')}</small></span>
      <button type="button" className="button" onClick={() => onApply(profile)}>{t('Apply')}</button>
      <button type="button" className="icon-button" aria-label={`Delete profile ${profile.name}`} title={t('Delete')} onClick={() => setProfiles(deleteProfile(profile.name))}><Trash2 size={13} /></button></li>)}</ul>}
    <div className="pref-block">
      <div className="pref-bar"><input className="pref-input" aria-label={t('Profile name')} placeholder={t('Name this setup')} value={name} maxLength={40} onChange={event => setName(event.target.value)} />
        <button type="button" className="button primary" disabled={!name.trim()} onClick={() => { setProfiles(saveProfile(name, values)); setName(''); }}>{t('Save as new')}</button> <InfoTip about="profiles">A profile holds {profileScoped.map(page => page.label).join(', ')}. Graphics, files and the assistant stay with this computer.</InfoTip>
        <button type="button" className="button" onClick={() => file.current?.click()}>{t('Import…')}</button>
        <button type="button" className="button" onClick={() => { const link = document.createElement('a'); link.href = URL.createObjectURL(new Blob([exportProfile(values, name.trim())], { type: 'application/json' })); link.download = 'mt-studio-profile.json'; link.click(); URL.revokeObjectURL(link.href); }}>{t('Export current')}</button>
        <input ref={file} type="file" accept="application/json,.json" hidden onChange={async event => { const chosen = event.target.files?.[0]; event.target.value = ''; if (!chosen) return; try { const profile = parseProfile(await chosen.text()); onApply(profile); if (profile.name) setProfiles(saveProfile(profile.name, applyProfile(values, profile))); } catch (failure) { onError(failure.message); } }} /></div>
    </div>
  </div>;
}

// The Preferences window. Changes wait in a working copy until Apply or OK; Cancel throws them away.
export default function PreferencesDialog({ catalog, file = null, startPage = 'general', onClose }) {
  useLanguage();   // Apply with another Language shows this window in it at once
  const [lit, setLit] = useState(null);   // the gesture last tried on the Navigation page's pad
  const [working, setWorking] = useState(getValues), [page, setPage] = useState(startPage), [query, setQuery] = useState(''), [error, setError] = useState('');
  const search = useRef(null), content = useRef(null);
  useEffect(() => { if (content.current) content.current.scrollTop = 0; }, [page, query === '']);   // a new page opens at its top
  const commands = useMemo(() => allCommands(catalog), [catalog]);
  const dirty = !same(working, getValues());
  const change = (id, value) => setWorking(previous => withChange(previous, id, value));
  // a search finds a setting by its English or its translated words; the rows shown are the settings themselves
  const results = useMemo(() => searchSettings(query, SETTINGS.map(row => ({ ...row, label: `${row.label} ${t(row.label)}`, section: `${row.section} ${t(row.section)}`, help: `${row.help} ${t(row.help)}` }))).map(row => BY_ID.get(row.id)), [query]);
  const apply = () => setValues(working);
  useEffect(() => {
    const keys = event => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'f') { event.preventDefault(); event.stopPropagation(); search.current?.focus(); }
      else if (event.key === 'Escape' && !event.defaultPrevented) onClose();
    };
    window.addEventListener('keydown', keys);
    return () => window.removeEventListener('keydown', keys);
  }, [onClose]);
  const rows = SETTINGS.filter(row => pageOf(row) === page && row.type !== 'keymap' && row.type !== 'theme' && row.type !== 'gestures' && !row.id.startsWith('layout.tab.') && !row.id.startsWith('layout.nav.'));
  const sections = [...new Set(rows.map(row => row.section))];
  const tabRows = SETTINGS.filter(row => row.id.startsWith('layout.tab.')), navRows = SETTINGS.filter(row => row.id.startsWith('layout.nav.'));
  const current = PAGES.find(item => item.id === page) || PAGES[0];   // a link to a page that is not there opens the first, it does not stop the app
  const pageRows = SETTINGS.filter(row => pageOf(row) === page), badge = pageRows.length > 0 && pageRows.every(row => row.scope === 'profile');   // Plugins and Outside agents hold no profile settings
  const groups = [...new Set(PAGES.map(item => item.group))];
  const renderSection = (title, list, extra) => {
    const checks = CHECKLISTS.has(title) ? list.filter(row => row.type === 'toggle' && !MASTER.has(row.id)) : [];
    return <DialogCard key={title} title={t(title)} remember={`pref-${title}`} className="pref-section">
      {list.filter(row => !checks.includes(row)).map(row => <Field key={row.id} row={row} value={working[row.id]} onChange={value => change(row.id, value)} />)}
      {checks.length > 0 && <div className="pref-checks">{checks.map(row => <Check key={row.id} row={row} value={working[row.id]} onChange={value => change(row.id, value)} />)}</div>}
      {extra}</DialogCard>;
  };
  return <div className="modal-backdrop" onMouseDown={event => { if (event.target === event.currentTarget) onClose(); }}>
    <div className="modal preferences-dialog" role="dialog" aria-modal="true" aria-label={t('Preferences')}>
      <div className="pref-head"><h2>{t('Preferences')}</h2>
        <label className="pref-search"><Search size={14} /><input ref={search} aria-label={t('Search preferences')} placeholder={t('Search preferences')} value={query} onChange={event => setQuery(event.target.value)} /><kbd>Ctrl F</kbd></label>
        <button type="button" className="icon-button" title={t('Close')} aria-label={t('Close')} onClick={onClose}><X size={16} /></button></div>
      <div className="pref-body">
        <nav className="pref-nav" aria-label={t('Preference pages')}>{groups.map(group => <div key={group || 'top'} className={group ? '' : 'pref-nav-top'}>{group && <h4>{t(group)}</h4>}
          {PAGES.filter(item => item.group === group).map(item => <button key={item.id} type="button" className={page === item.id && !query ? 'active' : ''} onClick={() => { setPage(item.id); setQuery(''); }}>{(() => { const Icon = PAGE_ICONS[item.id] || SlidersHorizontal; return <Icon size={16} strokeWidth={1.6} />; })()}<span>{t(item.label)}</span></button>)}</div>)}</nav>
        <div className="pref-content" ref={content}>
          {error && <p className="three-group-error" role="alert">{error}</p>}
          {query ? <><div className="pref-title"><h3>{t(results.length === 1 ? '{n} result for “{query}”' : '{n} results for “{query}”', { n: results.length, query })}</h3></div>
            {results.length > 0 && <section className="dlg-card pref-section pref-results">{results.map(row => <div key={row.id} className="pref-result"><button type="button" className="pref-where" onClick={() => { setPage(pageOf(row)); setQuery(''); }}>{t(PAGES.find(item => item.id === pageOf(row))?.label)} › {t(row.section)}</button><Field row={row} value={working[row.id]} onChange={value => change(row.id, value)} /></div>)}</section>}</>
            : <>
              <div className="pref-title"><h3>{t(current.label)}</h3>{badge && <span className="pref-badge" title={t('Saved with a profile')}>{t('In profile')}</span>}</div>
              {page === 'general' && <DialogCard title={t('Profiles')} remember="pref-Profiles" className="pref-section"><Profiles commands={commands} values={working} onError={setError} onApply={profile => { setWorking(previous => applyProfile(previous, profile)); setError(''); }} /></DialogCard>}
              {page === 'shortcuts' ? <ShortcutsEditor commands={commands} overrides={working['shortcuts.bindings']} onError={setError} onChange={value => change('shortcuts.bindings', value)} />
                : sections.map(section => <React.Fragment key={section}>{renderSection(section, rows.filter(row => row.section === section), page === 'appearance' && section === 'Theme' ? <ThemeBox value={working['appearance.customTheme']} onChange={value => change('appearance.customTheme', value)} onError={setError} /> : null)}
                {page === 'assistant' && section === 'Chat' && <ChatModelSettings onError={setError} />}</React.Fragment>)}
              {page === 'navigation' && <DialogCard title={t('Mouse gestures')} remember="pref-Gestures" className="pref-section"><GestureTable preset={working['nav.mapping']} overrides={working['nav.gestures']} lit={lit} onChange={value => change('nav.gestures', value)} />
                <GesturePad preset={working['nav.mapping']} overrides={working['nav.gestures']} reverseZoom={working['nav.reverseZoom']} toCursor={working['nav.zoomToCursor']} onGesture={setLit} /></DialogCard>}
              {page === 'plugins' && <PluginsSettings onError={setError} />}
              {page === 'outside' && <OutsideAgentsSettings onError={setError} />}
              {page === 'layout' && <><DialogCard title={t('Saved layouts')} remember="pref-Layouts" className="pref-section"><LayoutManager values={working} file={file} onError={setError} onApplied={() => setWorking(getValues())} /></DialogCard>{renderSection('Toolbar tabs', tabRows)}{renderSection('View tools', navRows)}</>}
            </>}
        </div>
      </div>
      <div className="pref-foot"><button type="button" className="link-button" disabled={query !== '' || !pageRows.length} onClick={() => setWorking(previous => resetPage(previous, page))}>{t('Restore page defaults')}</button>
        <span className="pref-foot-actions"><button type="button" className="button" onClick={onClose}>{t('Cancel')}</button>
          <button type="button" className="button" disabled={!dirty} onClick={apply}>{t('Apply')}</button>
          <button type="button" className="button primary" onClick={() => { apply(); onClose(); }}>{t('OK')}</button></span></div>
    </div>
  </div>;
}
