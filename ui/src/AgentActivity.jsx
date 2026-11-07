import React from 'react';
import {activityExport, boundedEvidence} from './agentActivityData.js';
import './agentActivity.css';

export function downloadActivity(value, name) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(value, null, 2)], {type: 'application/json'}));
  const link = document.createElement('a'); link.href = url; link.download = name; link.click();
  setTimeout(() => URL.revokeObjectURL(url), 0);
}

export default function AgentActivity({turn, stale}) {
  const activity = turn.agent_activity;
  return <details className="agent-activity">
    <summary>Agent activity · {activity ? `${activity.model_invocations} model call${activity.model_invocations === 1 ? '' : 's'}` : 'historical trace'}</summary>
    <p>This turn runs supervisor → skills → supervisor. Tools read model facts; construction preview, draft edits and saving are separate actions.</p>
    <details><summary>Source snapshot · {turn.context?.unsaved ? 'draft' : 'saved'}{stale ? ' · earlier revision' : ''}</summary>
    <dl><dt>Project</dt><dd>{turn.context?.project}</dd>
      <dt>File</dt><dd>{turn.context?.source_path}</dd>
      <dt>Snapshot</dt><dd>{turn.context?.unsaved ? 'Unsaved draft' : 'Saved source'}{stale ? ' · earlier snapshot' : ''}</dd>
      <dt>Source hash</dt><dd>{turn.context?.source_hash}</dd>
      <dt>Library hash</dt><dd>{turn.context?.source_set_hash}</dd></dl></details>
    {activity ? <ol>{(activity.events || activity.supervisor_steps).map((step, index) => <li key={index}>
      <strong>{step.stage === 'skills' ? 'Skills' : 'Supervisor'}</strong> · {step.stage === 'skills' ? 'Execute deterministic tools' : step.routing === 'model' ? 'LLM invoked' : step.routing === 'tool_evidence' ? 'Reply from tool evidence' : 'Programmed routing'}
      <div>{step.stage === 'skills' ? `${step.tools.join(', ')} · ${step.statuses.join(', ')}` : step.decision === 'call_tools' ? `Request: ${step.tools.join(', ')}` : 'Return reply'} · {step.elapsed_ms} ms</div>
    </li>)}</ol> : <p>Routing and timing were not recorded for this older conversation. They cannot be reconstructed from a tool badge.</p>}
    {(turn.trace || []).map((step, index) => <details key={index}>
      <summary>{step.label} · {step.status}{step.elapsed_ms != null ? ` · ${step.elapsed_ms} ms` : ''}</summary>
      <strong>Tool arguments</strong><pre>{JSON.stringify(boundedEvidence(step.arguments ?? 'Not recorded'), null, 2)}</pre>
      <strong>Returned evidence</strong><pre>{JSON.stringify(boundedEvidence(turn.observations?.[index]?.result), null, 2)}</pre>
    </details>)}
    <p>Evidence displays and exports are bounded for readability. Timings measure observed execution; model configuration alone does not mean a model was called.</p>
    <button className="button" onClick={() => downloadActivity(activityExport(turn), 'loom-agent-activity.json')}>Download agent activity</button>
  </details>;
}
