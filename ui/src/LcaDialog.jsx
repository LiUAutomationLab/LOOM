import React, { useEffect, useState } from 'react';
import { X } from 'lucide-react';
import { exportUrl } from './actions.js';
import LcaView from './LcaView.jsx';
import { t } from './i18n/index.js';

// Production > Packaging > LCA: a screening footprint of the open container, from its measured mass and material.
// It lives in the Packaging tab only; Inspect stays the general measuring dialog for every model.
export default function LcaDialog({ path, onClose }) {
  const [report, setReport] = useState(null), [error, setError] = useState(''), [busy, setBusy] = useState(true);
  useEffect(() => {
    let cancelled = false;
    setBusy(true); setError('');
    fetch(exportUrl(path, 'analysis', { clearance: '0', sameGroup: 'ignore' }), { headers: { 'X-Mesh-Quality': 'coarse' } })
      .then(async response => { if (!response.ok) { let message = `Request failed (${response.status})`; try { message = (await response.json()).error || message; } catch { /* not JSON */ } throw new Error(message); } return response.json(); })
      .then(data => { if (!cancelled) setReport(data); })
      .catch(failure => { if (!cancelled) setError(failure.message); })
      .finally(() => { if (!cancelled) setBusy(false); });
    return () => { cancelled = true; };
  }, [path]);
  return <div className="modal-backdrop" onMouseDown={event => { if (event.target === event.currentTarget) onClose(); }}>
    <div className="modal parameters-dialog inspect-dialog" role="dialog" aria-modal="true" aria-labelledby="lca-title" onKeyDown={event => { if (event.key === 'Escape') onClose(); }}>
      <div className="modal-heading"><h2 id="lca-title">{t('Packaging LCA')} <small>{path.split('/').pop().replace(/\.mt$/, '')}</small></h2>
        <button type="button" className="icon-button" title={t('Close')} aria-label={t('Close')} onClick={onClose}><X size={16} /></button></div>
      <div className="modal-body">
        {error && <p className="three-group-error" role="alert">{error}</p>}
        {busy && !error && <p className="dialog-hint" role="status">{t('Measuring…')}</p>}
        {report && <LcaView report={report} />}
      </div>
    </div>
  </div>;
}
