import React, { useEffect, useState } from 'react';
import { Check, Copy, Loader2 } from 'lucide-react';
import InfoTip from './InfoTip.jsx';
import { api } from './model.js';
import DialogCard from './DialogCard.jsx';

// Preferences > Extend > Outside agents: whether agents outside LOOM (Claude Code, Claude Desktop, other MCP clients on this computer) may
// reach this Studio over MCP, and how far. The choice is kept by the server beside the library (output/mcp/settings.json, outside_agent.py) and
// read again on every request, so it takes effect at once: it is saved when changed, not with the dialog's OK. Only this window can change it.
const LEVELS = [['off', 'Off'], ['read', 'Look only'], ['propose', 'Propose changes']];
const EXPLAIN = {
  off: 'Off: no outside agent can connect. LOOM answers every request with a refusal.',
  read: 'Look only: an agent may list the projects, read models, the library and the feature registry, build and take pictures. It cannot hand anything in.',
  propose: 'Propose changes: an agent may open a draft, change it with the Studio\'s commands and hand it in. Nothing is saved until you press Apply in Agents > Proposals. Signing, publishing and web access are never offered.',
};
const FORCED = { flag: 'This Studio was started with --mcp, which sets access until it is restarted.', environment: 'MT_MCP_ACCESS is set for this Studio, which sets access while it runs.' };

function CopyLine({ label, note, text }) {
  const [done, setDone] = useState(false);
  const copy = () => { navigator.clipboard?.writeText(text).then(() => { setDone(true); window.setTimeout(() => setDone(false), 1500); }).catch(() => {}); };
  return <div className="mcp-connect pref-block"><span className="mcp-connect-label">{label}{note && <small> ({note})</small>}</span>
    <div className="mcp-code"><code className={text.includes('\n') ? 'mcp-code-block' : ''}>{text}</code><button type="button" className="button" onClick={copy} aria-label={`Copy the ${label} command`}>{done ? <Check size={13} /> : <Copy size={13} />} {done ? 'Copied' : 'Copy'}</button></div></div>;
}

// Orchestrate > Proposals shows one project, the open model's by default: open it on the project the hand-ins are in (2026-12-10: three
// waited in CloudTest while Proposals showed Practice, and nothing said where they were).
const showProposals = project => window.dispatchEvent(new CustomEvent('mt-agentic', { detail: { tab: 'proposals', project, at: Date.now() } }));

// OpenCode in the Chat's model menu: which of its models may be picked there (harness/opencode_acp.py). Not the same as Access below, which is
// for agents that connect by themselves: here the person sends each message.
const USES = [['off', 'Off'], ['local', 'On this PC only'], ['all', 'Online too']];
const USE_TEXT = {
  off: 'Off: the Chat offers only the Studio assistant.',
  local: "On this PC only: the Chat offers OpenCode's models that run on this computer.",
  all: "Online too: the Chat also offers OpenCode's online models, listed under Online. With one of those, your messages, pictures and the model's code leave this PC.",
};
function OpenCodeInChat({ onError }) {
  const [data, setData] = useState(null), [busy, setBusy] = useState(false);
  useEffect(() => { api('/api/opencode').then(setData).catch(failure => onError?.(failure.message)); }, []);   // eslint-disable-line react-hooks/exhaustive-deps
  const save = async use => {
    setBusy(true);
    try { setData(await api('/api/opencode', { method: 'POST', body: JSON.stringify({ use }) })); onError?.(''); } catch (failure) { onError?.(failure.message); } finally { setBusy(false); }
  };
  return <DialogCard title="OpenCode in the Chat" remember="pref-OpenCode chat" className="pref-section">
    <div className="pref-row"><label>Status</label><span className="pref-value">{!data ? 'Asking OpenCode…' : !data.installed ? 'Not installed (opencode.ai)' : data.problem || `Ready, version ${data.version}`}</span></div>
    {data?.installed && <><div className="pref-row"><label>Models the Chat may use</label>
      <div className="segmented" role="radiogroup" aria-label="OpenCode models in the Chat">{USES.map(([value, label]) => <button key={value} type="button" role="radio" aria-checked={data.use === value}
        className={data.use === value ? 'active' : ''} disabled={busy} onClick={() => save(value)}>{label}</button>)}</div></div>
    <p className="pref-hint">{USE_TEXT[data.use]} Pick a model in the Chat's model menu to talk to OpenCode.</p></>}
  </DialogCard>;
}

// The Claude Agent in the same menu (harness/claude_acp.py): paid by use with the key kept under Assistant, never a claude.ai login.
function ClaudeInChat({ onError }) {
  const [data, setData] = useState(null), [busy, setBusy] = useState(false);
  useEffect(() => { api('/api/claude-agent').then(setData).catch(failure => onError?.(failure.message)); }, []);   // eslint-disable-line react-hooks/exhaustive-deps
  const save = async use => {
    setBusy(true);
    try { setData(await api('/api/claude-agent', { method: 'POST', body: JSON.stringify({ use }) })); onError?.(''); } catch (failure) { onError?.(failure.message); } finally { setBusy(false); }
  };
  if (!data) return null;
  return <DialogCard title="Claude Agent in the Chat" remember="pref-Claude agent chat" className="pref-section">
    <div className="pref-row"><label>Status</label><span className="pref-value">{!data.installed ? 'Not installed' : !data.has_key ? 'Needs an Anthropic API key: add it under Assistant' : 'Ready'}</span></div>
    {!data.installed && <CopyLine label="Install" note="run in a terminal, then reopen this page" text={data.install} />}
    {data.installed && <div className="pref-row"><label>Offer it in the Chat</label>
      <div className="segmented" role="radiogroup" aria-label="Claude Agent in the Chat">{[['off', 'Off'], ['on', 'On']].map(([value, label]) => <button key={value} type="button" role="radio" aria-checked={data.use === value}
        className={data.use === value ? 'active' : ''} disabled={busy} onClick={() => save(value)}>{label}</button>)}</div></div>}
    <p className="pref-hint">Claude's own agent, with your API key. Your messages, pictures and the model's code go to Anthropic. <InfoTip about="Claude Agent">It works on the open model with LOOM's tools, as OpenCode does. It is paid by use, and the card shows what a conversation has cost. A claude.ai plan cannot be used here.</InfoTip></p>
  </DialogCard>;
}

export default function OutsideAgentsSettings({ onError }) {
  const [data, setData] = useState(null), [busy, setBusy] = useState(false);
  const load = () => api('/api/mcp/settings').then(setData).catch(failure => onError?.(failure.message));
  useEffect(() => { load(); const again = window.setInterval(load, 10000); return () => window.clearInterval(again); }, []);   // who is connected changes while the page is open
  if (!data) return <p className="dialog-hint"><Loader2 size={13} className="spin" /> Reading the outside agents setting…</p>;
  const save = async change => {
    setBusy(true);
    try { setData(await api('/api/mcp/settings', { method: 'POST', body: JSON.stringify({ access: data.access, project: data.project || '', ...change }) })); onError?.(''); }
    catch (failure) { onError?.(failure.message); } finally { setBusy(false); }
  };
  const python = data.python || 'python';
  const desktop = JSON.stringify({ mcpServers: { 'mt-studio': { command: python, args: ['-m', 'mtstudio.harness.mcp_bridge', data.url], ...(data.repo ? { env: { PYTHONPATH: data.repo } } : {}) } } }, null, 2);
  const opencode = JSON.stringify({ mcp: { 'mt-studio': { type: 'remote', url: data.url, enabled: true } } }, null, 2);   // opencode.json in the folder OpenCode starts in (cloud test 3.1, 2026-12-10)
  const clients = data.clients || [];
  return <div className="outside-agents">
    <OpenCodeInChat onError={onError} />
    <ClaudeInChat onError={onError} />
    <DialogCard title="Access" remember="pref-Outside access" className="pref-section">
      <div className="pref-row"><label>Outside agents may<InfoTip about="outside agents" hover="Claude Code, Claude Desktop and other MCP clients on this computer">Claude Code, Claude Desktop and other MCP clients on this computer.</InfoTip></label>
        <div className="segmented" role="radiogroup" aria-label="Outside agents access">{LEVELS.map(([value, label]) => <button key={value} type="button" role="radio" aria-checked={data.access === value}
          className={data.access === value ? 'active' : ''} disabled={busy || Boolean(data.forced)} onClick={() => save({ access: value })}>{label}</button>)}</div></div>
      <p className="pref-hint">{EXPLAIN[data.access]}</p>
      {data.forced && <p className="pref-hint mcp-forced">{FORCED[data.forced]}</p>}
      <div className="pref-row"><label htmlFor="mcp-project">Project <small className="mcp-hint">pin one and the agent sees only its models</small></label>
        <select id="mcp-project" aria-label="Project outside agents may see" value={data.project || ''} disabled={busy} onChange={event => save({ project: event.target.value })}>
          <option value="">Any project</option>{(data.projects || []).map(name => <option key={name} value={name}>{name}</option>)}</select></div>
      <div className="pref-row"><label>Connected now</label>
        <span className="pref-value mcp-now">{clients.length ? clients.map(name => <span key={name} className="mcp-chip">{name}</span>) : <span className="mcp-none">No agent connected</span>}
          {Object.entries(data.waiting || {}).map(([project, count]) => <button key={project} type="button" className="mcp-waiting-link" onClick={() => showProposals(project)}
            title={`Open Orchestrate > Proposals on ${project}`}>{count} proposal{count === 1 ? '' : 's'} waiting in {project}</button>)}</span></div>
    </DialogCard>
    <DialogCard title="Connect" remember="pref-Outside connect" className="pref-section">
      <div className="pref-row"><label>Address of this Studio</label><code className="pref-value">{data.url}</code></div>
      <p className="pref-hint">Tell the agent to start with <code>studio_task</code>. <InfoTip about="studio_task">It hands over the brief, the matching skill, the tool order and the project's drawing, as Studio's own agents get them.</InfoTip></p>
      <CopyLine label="Claude Code" note="run in a terminal" text={data.claude_code} />
      <CopyLine label="Claude Desktop" note="claude_desktop_config.json" text={desktop} />
      <CopyLine label="OpenCode" note="opencode.json in the folder you start it in" text={opencode} />
      <p className="pref-hint">Only programs on this computer can connect. <InfoTip about="connections">Each connection gets its own draft. A hand-in waits in Orchestrate &gt; Proposals, in its model's project, under the agent's name.</InfoTip></p>
    </DialogCard>
  </div>;
}
