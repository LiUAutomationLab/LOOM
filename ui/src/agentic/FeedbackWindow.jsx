import React, { useCallback, useEffect, useState } from 'react';
import { Bug, X } from 'lucide-react';
import FeedbackTab from './FeedbackTab.jsx';
import './agentic.css';

// Feedback (bug reports, ideas, unanswered help questions, where they go, the teacher's inbox and digest) is about MT Studio itself, not
// about agents, so it lives in Learn: its ribbon tab opens this window (`feedback:<command>`, actions.js). The page itself is unchanged.
export default function FeedbackWindow() {
  const [open, setOpen] = useState(false), [command, setCommand] = useState(null), [message, setMessage] = useState(''), [problems, setProblemList] = useState([]);
  useEffect(() => {
    const onFeedback = event => {
      const name = event.detail?.command || '';
      setOpen(true);
      if (name) setCommand({ page: 'feedback', name, at: event.detail?.at || Date.now() });
    };
    window.addEventListener('mt-feedback', onFeedback);
    return () => window.removeEventListener('mt-feedback', onFeedback);
  }, []);
  const setNotice = useCallback(text => { setMessage(text || ''); setProblemList([]); }, []);
  const setProblems = useCallback(list => { setProblemList(list || []); }, []);
  if (!open) return null;
  return <div className="modal-backdrop" onKeyDown={event => { if (event.key === 'Escape') setOpen(false); }}>
    <section className="modal feedback-window" role="dialog" aria-modal="true" aria-labelledby="feedback-window-title">
      <div className="modal-heading"><h2 id="feedback-window-title"><Bug size={16} aria-hidden="true" /> Feedback</h2>
        <button type="button" className="icon-button" title="Close" aria-label="Close feedback" onClick={() => setOpen(false)}><X size={16} /></button></div>
      {message && <p className="ag-muted feedback-window-note" role="status">{message}</p>}
      {problems.length > 0 && <p className="ag-warning" role="alert">{problems.join(' ')}</p>}
      <div className="feedback-window-body"><FeedbackTab setNotice={setNotice} setProblems={setProblems} command={command} /></div>
    </section>
  </div>;
}
