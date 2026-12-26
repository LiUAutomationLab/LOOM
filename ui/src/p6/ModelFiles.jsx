import React, { useEffect, useState } from 'react';
import { Copy, Download } from 'lucide-react';
import { api } from '../model.js';
import { exportUrl } from '../actions.js';
import { downloadFile } from '../downloadFile.js';
import { Frame } from './P6Dialogs.jsx';
import { copyRows, copySet, packSummary, sizeText, stemOf, usedInText } from './modelFiles.js';
import { t } from '../i18n/index.js';

const post = (path, body) => api(path, { method: 'POST', body: JSON.stringify(body) });
const open = path => window.dispatchEvent(new CustomEvent('mt-open-model', { detail: { path } }));

function useFiles(path, body = {}) {
  const [found, setFound] = useState(null), [problem, setProblem] = useState('');
  useEffect(() => {
    let live = true;
    setProblem('');
    post('/api/p6/files', { source_path: path, ...body }).then(result => live && setFound(result), failure => live && setProblem(failure.message));
    return () => { live = false; };
  }, [path, JSON.stringify(body)]);   // eslint-disable-line react-hooks/exhaustive-deps
  return [found, problem, setProblem];
}

// Pack and go (AS-161): every file the model reads, listed, and one zip of them.
export function PackDialog({ path, onClose, notify, fail }) {
  const [drawings, setDrawings] = useState(true), [appClasses, setAppClasses] = useState(false);
  const [found, problem] = useFiles(path, { drawings });
  const download = () => {
    downloadFile(exportUrl(path, 'pack', { ...(drawings ? { drawings: 1 } : {}), ...(appClasses ? { appclasses: 1 } : {}) }), `${stemOf(path)}_pack.zip`, { notify, fail: message => fail([message]) });
    onClose();
  };
  return <Frame title={t('Pack and go: {value}', { value: stemOf(path) })} onClose={onClose} wide>
    <p className="dialog-hint">{t('One zip with every file this model reads, as last saved.')}</p>
    <label className="model-files-check"><input type="checkbox" checked={drawings} onChange={event => setDrawings(event.target.checked)} /> {t('Drawings and documents of its parts')}</label>
    <label className="model-files-check"><input type="checkbox" checked={appClasses} onChange={event => setAppClasses(event.target.checked)} /> {t('The app\'s own classes')}</label>
    {problem && <p role="alert">{problem}</p>}
    {!found && !problem && <p role="status">{t('Finding the files…')}</p>}
    {found && <>
      {found.missing.length > 0 && <p className="three-group-error" role="alert">{found.missing.length} {t('missing, and not in the zip:')} {found.missing.map(row => row.name).join(', ')}</p>}
      <div className="model-files"><table className="parameter-table"><thead><tr><th>{t('File')}</th><th>{t('Kind')}</th><th>{t('Size')}</th></tr></thead><tbody>
        {found.files.map(row => <tr key={row.path} title={row.read_by.length ? t('Read by {value}', { value: row.read_by.map(stemOf).join(', ') }) : undefined}><td>{row.path.replace(/^User Library\//, '')}</td><td className="used-by">{row.kind}</td><td className="used-by">{sizeText(row.bytes)}</td></tr>)}
      </tbody></table></div>
      <p className="dialog-hint">{packSummary(found, appClasses)}</p></>}
    <button type="button" className="button primary" disabled={!found} onClick={download}><Download size={14} />{t('Download zip')}</button>
  </Frame>;
}

// Copy design (AS-163): a new assembly where the ticked parts become new files; the others stay shared.
export function CopyDesignDialog({ path, onClose, notify }) {
  const [found, problem, setProblem] = useFiles(path), [name, setName] = useState(`${stemOf(path)}Copy`), [ticked, setTicked] = useState(new Set()), [busy, setBusy] = useState(false);
  const rows = found ? copyRows(found) : [], { all, held } = copySet(rows, ticked);
  const tick = file => setTicked(previous => { const next = new Set(previous); if (next.has(file)) next.delete(file); else next.add(file); return next; });
  const copy = async () => {
    setBusy(true); setProblem('');
    try {
      const made = await post('/api/p6/files/copy', { source_path: path, name: name.trim(), parts: [...ticked] });
      window.dispatchEvent(new CustomEvent('mt-library-changed', { detail: { created_source_path: made.source_path } }));
      notify(`${made.done}.`); open(made.source_path); onClose();
    } catch (failure) { setProblem(failure.message); setBusy(false); }
  };
  return <Frame title={t('Copy design: {value}', { value: stemOf(path) })} onClose={onClose} wide>
    <label>{t('New name')}<input value={name} spellCheck={false} onChange={event => setName(event.target.value)} /></label>
    <p className="dialog-hint">{t('Tick the parts that become new files. The others stay shared: a change to them reaches both. The copy is made from the saved files.')}</p>
    {problem && <p role="alert">{problem}</p>}
    {!found && !problem && <p role="status">{t('Finding the parts…')}</p>}
    {found && (rows.length ? <>
      <div className="p6-buttons"><button type="button" className="button" onClick={() => setTicked(new Set(rows.map(row => row.path)))}>{t('All')}</button><button type="button" className="button" onClick={() => setTicked(new Set())}>{t('None')}</button></div>
      <div className="model-files">{rows.map(row => <label className="model-files-check" key={row.path} title={row.path}><input type="checkbox" checked={all.has(row.path)} disabled={held.includes(row.path)} onChange={() => tick(row.path)} /> {stemOf(row.path)} <small>{held.includes(row.path) ? t('holds a ticked part') : row.kind}</small></label>)}</div></>
      : <p className="dialog-hint">{t('It uses no parts of your own.')}</p>)}
    <button type="button" className="button primary" disabled={!found || busy || !name.trim()} onClick={copy}><Copy size={14} />{busy ? t('Copying…') : `Make ${all.size + 1} new file${all.size ? 's' : ''}`}</button>
  </Frame>;
}

// Used in (AS-162): the files that use this one; a click opens one.
export function UsedInDialog({ path, onClose }) {
  const [found, setFound] = useState(null), [problem, setProblem] = useState('');
  useEffect(() => { post('/api/p6/files/used', { source_path: path }).then(setFound, failure => setProblem(failure.message)); }, [path]);
  const line = (row, note) => <button type="button" className="browser-row browser-action" key={row.path} title={row.path} onClick={() => { open(row.path); onClose(); }}><span>{row.name}</span><small>{[row.project, row.kind, note].filter(Boolean).join(' · ')}</small></button>;
  return <Frame title={t('Used in: {value}', { value: stemOf(path) })} onClose={onClose}>
    {problem && <p role="alert">{problem}</p>}
    {!found && !problem && <p role="status">{t('Looking through the library…')}</p>}
    {found && <><p className="dialog-hint">{usedInText(found, stemOf(path))}</p>
      <div className="model-files">{found.used_in.map(row => line(row, row.times > 1 ? `${row.times} times` : ''))}
        {found.through.length > 0 && <p className="dialog-hint">{t('Through these')}</p>}{found.through.map(row => line(row, ''))}</div></>}
  </Frame>;
}

// Open parts (AS-151): the parts of an assembly the window builds. For the open model through its own text; for a file of the Library, kept in the
// saved file before it is opened.
export function OpenPartsDialog({ path, sourcePath, tools, onClose }) {
  const here = Boolean(tools) && path === sourcePath;
  const [parts, setParts] = useState(null), [ticked, setTicked] = useState(new Set()), [problem, setProblem] = useState(''), [busy, setBusy] = useState(false);
  useEffect(() => {
    const take = rows => { setParts(rows); setTicked(new Set(rows.filter(row => row.open).map(row => row.name))); };
    post('/api/p6/files/parts', { source_path: path, ...(here ? { source: tools.currentSource() } : {}) }).then(found => take(here ? found.parts.map(row => ({ ...row, open: !(tools.document?.notOpen || []).includes(row.name) })) : found.parts), failure => setProblem(failure.message));
  }, [path]);   // eslint-disable-line react-hooks/exhaustive-deps
  const tick = name => setTicked(previous => { const next = new Set(previous); if (next.has(name)) next.delete(name); else next.add(name); return next; });
  const go = async () => {
    setBusy(true); setProblem('');
    try {
      if (here) await tools.run('component.open', { only: [...ticked] });
      else { await post('/api/p6/files/open', { source_path: path, only: [...ticked] }); open(path); }
      onClose();
    } catch (failure) { setProblem(failure.message); setBusy(false); }
  };
  return <Frame title={t('Open parts: {value}', { value: stemOf(path) })} onClose={onClose}>
    <p className="dialog-hint">{t('Only the ticked parts are built and shown. Checks and exports use them all.')}</p>
    {problem && <p role="alert">{problem}</p>}
    {!parts && !problem && <p role="status">{t('Finding the parts…')}</p>}
    {parts && (parts.length ? <>
      <div className="p6-buttons"><button type="button" className="button" onClick={() => setTicked(new Set(parts.map(row => row.name)))}>{t('All')}</button><button type="button" className="button" onClick={() => setTicked(new Set())}>{t('None')}</button></div>
      <div className="model-files">{parts.map(row => <label className="model-files-check" key={row.name} title={row.class}><input type="checkbox" checked={ticked.has(row.name)} onChange={() => tick(row.name)} /> {row.name} <small>{row.class.split('.').pop()}</small></label>)}</div></>
      : <p className="dialog-hint">{t('This file is not an assembly of parts.')}</p>)}
    <button type="button" className="button primary" disabled={busy || !ticked.size} onClick={go}>{busy ? t('Opening…') : `Open ${ticked.size} of ${parts?.length || 0}`}</button>
  </Frame>;
}
