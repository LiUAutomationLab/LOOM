// Pipes > Line list check: the line list of a P&ID, read from a spreadsheet, kept beside the model and compared with its pipes (TR-115).
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { FileUp } from 'lucide-react';
import { api } from './model.js';
import { Frame } from './p6/P6Dialogs.jsx';
import { lineListSummary, shownRows } from './lineList.js';
import { t } from './i18n/index.js';

const asData = file => new Promise((resolve, reject) => { const reader = new FileReader(); reader.onload = () => resolve(reader.result); reader.onerror = () => reject(new Error('The file could not be read')); reader.readAsDataURL(file); });

export default function LineListDialog({ sourcePath, tools, onClose }) {
  const [found, setFound] = useState(null), [problem, setProblem] = useState(''), [busy, setBusy] = useState(false), file = useRef(null);
  const ask = useCallback(async chosen => {
    setBusy(true); setProblem('');
    try {
      setFound(await api('/api/p6/pipes/lines', { method: 'POST', body: JSON.stringify({ source_path: sourcePath, source: tools?.currentSource?.() || tools?.source || undefined, ...(chosen ? { name: chosen.name, data: await asData(chosen) } : {}) }) }));
    } catch (failure) { setProblem(failure.message); } finally { setBusy(false); }
  }, [sourcePath]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { ask(null); }, [ask]);
  const rows = shownRows(found);
  return <Frame title={t('Line list check')} onClose={onClose} wide info="Export the line list of your P&ID as a spreadsheet. Columns that are read: line (needed), size, from, to, tags, valves, instruments, tees, elbows, flanges, reducers, caps. The P&ID drawing itself is not read.">
    <div className="harness-table-file"><button type="button" className="button" disabled={busy} onClick={() => file.current?.click()}><FileUp size={14} />{found?.kept ? t('Read another file') : t('Read a file')}</button>
      <small>{t('A line list as CSV or Excel, one row for each line. A P&ID drawing cannot be read.')}</small>
      <input ref={file} type="file" hidden accept=".csv,.txt,.tsv,.xlsx,.xls" aria-label={t('Line list file')} onChange={event => { const chosen = event.target.files?.[0]; event.target.value = ''; if (chosen) ask(chosen); }} /></div>
    {problem && <p className="three-group-error" role="alert">{problem}</p>}
    {busy ? <p role="status">{t('Comparing with the model…')}</p> : found && <p role="status">{lineListSummary(found)}</p>}
    {!busy && rows.length > 0 && <div className="harness-table-scroll"><table className="parameter-table"><thead><tr><th>{t('Line')}</th><th>{t('What')}</th><th>{t('In the list')}</th><th>{t('In the model')}</th><th>{t('Result')}</th></tr></thead><tbody>
      {rows.map((row, at) => <tr key={at}><td>{row.line}</td><td>{row.what}</td><td>{row.list}</td><td>{row.model}</td><td>{row.result}</td></tr>)}
    </tbody></table></div>}
  </Frame>;
}
