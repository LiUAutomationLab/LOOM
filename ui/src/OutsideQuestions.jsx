import React, { useEffect, useState } from 'react';
import { Bot } from 'lucide-react';
import { api } from './model.js';
import { t } from './i18n/index.js';
import QuestionCard from './chat/QuestionCard.jsx';
import ProductPlan from './chat/ProductPlan.jsx';
import { liveQuestions } from './chat/LiveBuildCard.jsx';
import './chat/chatCards.css';
import './outsideQuestions.css';

/* What an agent outside the Studio (OpenCode's own app, Claude Code) asks the person, such as "Build this plan?" (harness/outside_questions.py).
   It has no card in the Chat, so the question stands in the window, whatever is open. Asking for the list is also what tells the server that somebody
   is here to answer: with no window open the agent goes on by itself and says so. */
const ROUTE = '/api/mcp/questions';
const EVERY_MS = 4000;

export default function OutsideQuestions() {
  const [rows, setRows] = useState([]), [problem, setProblem] = useState('');
  useEffect(() => {
    let gone = false, timer = 0;
    const look = () => api(ROUTE).then(found => { if (!gone) setRows(found.questions || []); }).catch(() => {}).finally(() => { if (!gone) timer = setTimeout(look, EVERY_MS); });
    look();
    return () => { gone = true; clearTimeout(timer); };
  }, []);
  const row = rows[0];
  if (!row) return null;
  const send = text => api(ROUTE, { method: 'POST', body: JSON.stringify({ id: row.id, answer: text }) })
    .then(() => { setProblem(''); setRows(now => now.filter(item => item.id !== row.id)); }).catch(failure => setProblem(failure.message));
  return <aside className="outside-question" role="dialog" aria-label={t('A question from {agent}', { agent: row.agent })}>
    <header><Bot size={14} aria-hidden="true" /><b>{t('{agent} asks', { agent: row.agent })}</b>{row.project && <span>{row.project}</span>}{rows.length > 1 && <span>{t('1 of {count}', { count: rows.length })}</span>}</header>
    {row.product && <ProductPlan plan={row.product} project={row.project} />}
    <QuestionCard key={row.id} result={liveQuestions(row)} canSend onAsk={send} />
    <p className="chat-hint">{t('The agent waits for you. With no answer by')} {new Date(row.until).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })} {t('it goes on as it thinks best.')}</p>
    {problem && <p className="chat-error" role="alert">{problem}</p>}</aside>;
}
