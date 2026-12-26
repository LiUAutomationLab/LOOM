import React, { useCallback, useEffect, useRef, useState } from 'react';
import { ChevronRight } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import { api } from '../model.js';
import { stateIcon } from '../chat/Working.jsx';
import ChatMarkdown from '../chat/ChatMarkdown.jsx';
import { SIGN } from '../chat/BuildTimeline.jsx';
import { pollInterval, subscribe } from '../runEvents.js';
import { argsText, foldActivity, groupActivity } from './activityFold.js';
import { everyWhileShown } from '../usePolling.js';
import { t } from '../i18n/index.js';

/* What an agent is doing, as it does it (harness/run_activity.py): its short notes in order, and between them the tool calls folded into
   one line ("+ 6 tools") that opens on each call in one line: the tool, its arguments, its state and a short result. Live while the run
   works (an `activity` event on the run stream says there is more; a slow poll covers a lost stream), and kept after it ends. */

const toolName = name => String(name || '').replace(/\./g, '_');
const ICON = { running: 'running', failed: 'error' };
/** A finished call shows the sign of its sort (reading, looking, building, checking), in that sort's colour as on the Chat's card. */
const signOf = call => { const Sign = SIGN[call.look]; return call.state === 'ok' && Sign ? <Sign size={13} aria-hidden="true" /> : stateIcon(ICON[call.state] || (call.state === 'ok' ? 'done' : 'pending')); };
const sortsOf = calls => [...new Set(calls.map(call => call.look).filter(look => SIGN[look]))];

function ToolGroup({ calls, open: startOpen }) {
  const [open, setOpen] = useState(startOpen);
  useEffect(() => setOpen(startOpen), [startOpen]);   // the group being worked on is open; it folds when the agent moves on
  const running = calls.find(call => call.state === 'running'), failed = calls.filter(call => call.state === 'failed').length;
  return <div className="pr-act-group">
    <button type="button" className="pr-act-fold" aria-expanded={open} onClick={() => setOpen(value => !value)}>
      <ChevronRight size={12} aria-hidden="true" className="pr-act-chev" />
      {running ? stateIcon('running') : null}
      <span>{open ? '−' : '+'} {calls.length} tool{calls.length === 1 ? '' : 's'}</span>
      {!open && sortsOf(calls).map(look => { const Sign = SIGN[look]; return <i key={look} className={`pr-act-sort is-${look}`}><Sign size={12} aria-hidden="true" /></i>; })}
      {running && <span className="pr-act-now">{running.label || toolName(running.tool)}</span>}
      {failed > 0 && <small className="pr-act-failed">{t('{failed} failed', { failed: failed })}</small>}
    </button>
    {open && <ol className="pr-act-calls">{calls.map(call => <li key={call.i} className={`is-${call.look || 'read'}`} data-state={call.state} title={`${toolName(call.tool)}${call.result ? `: ${call.result}` : ''}`}>
      {signOf(call)}
      <span className="pr-act-line"><b>{call.label || toolName(call.tool)}</b>{argsText(call.args) && <span className="pr-act-args"> [{argsText(call.args)}]</span>}
        {call.result && <small className="pr-act-result"> {call.result}</small>}</span>
      {call.seconds >= 1 && <small className="pr-act-secs">{Math.round(call.seconds)} s</small>}</li>)}</ol>}
  </div>;
}

/** The feed of one run (`id` a run id) or of an outside agent's session (`live-<key>`). `live`: the run still works. */
const FEED_CAP = 1500;   // run_activity.MAX_EVENTS: past it a working run's feed waits for its end

export default function ActivityFeed({ project, id, live, outside, onRead }) {
  const [events, setEvents] = useState([]);
  const next = useRef(0), busy = useRef(false), current = useRef(id), told = useRef(onRead), again = useRef(false);
  told.current = onRead;
  const load = useCallback(async () => {
    if (!project || !id) return;
    if (busy.current) { again.current = true; return; }   // more came while reading: read once more after this one
    busy.current = true;
    try {
      const result = await api(`/api/harness/runs/activity?project=${encodeURIComponent(project)}&id=${encodeURIComponent(id)}&since=${next.current}`);
      if (current.current !== id) return;
      next.current = result.next ?? next.current;
      if (result.events?.length) setEvents(old => [...old, ...result.events]);
      told.current?.(result);
    } catch { /* the next event or poll tries again */ }
    finally { busy.current = false; }
    if (again.current) { again.current = false; load(); }
  }, [project, id]);
  useEffect(() => { current.current = id; next.current = 0; setEvents([]); }, [id]);
  useEffect(() => {
    load();
    const off = subscribe(event => { if (event.id === id && 'activity' in event) load(); });
    const stopTimer = live ? everyWhileShown(load, pollInterval(1500, 6000)) : null;   // not while the page is hidden (SPD-024)
    return () => { off(); stopTimer?.(); };
  }, [id, live, load]);
  const items = foldActivity(events);
  if (!items.length) return live ? <section className="pr-activity"><h4>{t('Activity')} <small className="ag-muted">live</small></h4>
    <p className="ag-muted">{outside ? t('Waiting for its first call.') : t('Waiting for the model’s first turn.')}</p></section> : null;
  const groups = groupActivity(items), calls = items.filter(item => item.kind === 'tool').length;
  return <section className="pr-activity" aria-live="off">
    <h4>{t('Activity')} <small className="ag-muted">{live ? 'live · ' : ''}{calls} {t('tool call')}{calls === 1 ? '' : 's'}</small>{outside && <> <InfoTip about={t('the activity')}>{t('The notes are what the agent sent with its calls. Studio cannot see its thinking.')}</InfoTip></>}</h4>
    {live && events.length >= FEED_CAP && <p className="ag-muted pr-feed-paused">{t('Feed paused at')} {FEED_CAP.toLocaleString('en-US')} {t('events: the run goes on, and its last events come when it ends (HB-033).')}</p>}
    <div className="pr-act-feed">{groups.map((group, index) => group.kind === 'tools'
      ? <ToolGroup key={`t${group.calls[0].i}`} calls={group.calls} open={live && index === groups.length - 1} />
      : group.kind === 'thinking' ? <p key={`n${group.i}`} className="pr-act-thinking">{group.text}</p>
        : <div key={`n${group.i}`} className="pr-act-note"><ChatMarkdown text={group.text} /></div>)}</div>
  </section>;
}
