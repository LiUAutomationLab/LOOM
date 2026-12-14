import React, { useEffect, useState } from 'react';
import { Check, Copy, Info, Loader2 } from 'lucide-react';
import { api } from './model.js';
import DialogCard from './DialogCard.jsx';

// Preferences > Extend > Outside agents: whether agents outside MT Studio (Claude Code, Claude Desktop, other MCP clients on this computer) may
// reach this Studio over MCP, and how far. The choice is kept by the server beside the library (output/mcp/settings.json, outside_agent.py) and
// read again on every request, so it takes effect at once: it is saved when changed, not with the dialog's OK. Only this window can change it.
const LEVELS = [['off', 'Off'], ['read', 'Look only'], ['propose', 'Propose changes']];
const EXPLAIN = {
  off: 'Off: no outside agent can connect. MT Studio answers every request with a refusal.',
  read: 'Look only: an agent may list the projects, read models, the library and the feature registry, build and take pictures. It cannot hand anything in.',
  propose: 'Propose changes: an agent may open a draft, change it with the Studio\'s commands and hand it in. Nothing is saved until you press Apply in Agents > Proposals. Signing, publishing and web access are never offered.',
};
const FORCED = { flag: 'This Studio was started with --mcp, which sets access until it is restarted.', environment: 'MT_MCP_ACCESS is set for this Studio, which sets access while it runs.' };

function CopyLine({ label, note, text }) {
  const [done, setDone] = useState(false);
  const copy = () => { navigator.clipboard?.writeText(text).then(() => { setDone(true); window.setTimeout(() => setDone(false), 1500); }).catch(() => {}); };
  return <div className="mcp-connect pref-block"><span className="mcp-connect-label">{label}{note && <small> ({note})</small>}</span>
    <div className="mcp-code"><code>{text}</code><button type="button" className="button" onClick={copy} aria-label={`Copy the ${label} command`}>{done ? <Check size={13} /> : <Copy size={13} />} {done ? 'Copied' : 'Copy'}</button></div></div>;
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
  const desktop = JSON.stringify({ mcpServers: { 'mt-studio': { command: python, args: ['-m', 'mtstudio.harness.mcp_bridge', data.url], ...(data.repo ? { env: { PYTHONPATH: data.repo } } : {}) } } });
  const clients = data.clients || [];
  return <div className="outside-agents">
    <DialogCard title="Access" remember="pref-Outside access" className="pref-section">
      <div className="pref-row"><label>Outside agents may<span className="pref-help" title="Claude Code, Claude Desktop and other MCP clients on this computer" aria-label="Claude Code, Claude Desktop and other MCP clients on this computer"><Info size={12} /></span></label>
        <div className="segmented" role="radiogroup" aria-label="Outside agents access">{LEVELS.map(([value, label]) => <button key={value} type="button" role="radio" aria-checked={data.access === value}
          className={data.access === value ? 'active' : ''} disabled={busy || Boolean(data.forced)} onClick={() => save({ access: value })}>{label}</button>)}</div></div>
      <p className="pref-hint">{EXPLAIN[data.access]}</p>
      {data.forced && <p className="pref-hint mcp-forced">{FORCED[data.forced]}</p>}
      <div className="pref-row"><label htmlFor="mcp-project">Project <small className="mcp-hint">pin one and the agent sees only its models</small></label>
        <select id="mcp-project" aria-label="Project outside agents may see" value={data.project || ''} disabled={busy} onChange={event => save({ project: event.target.value })}>
          <option value="">Any project</option>{(data.projects || []).map(name => <option key={name} value={name}>{name}</option>)}</select></div>
      <div className="pref-row"><label>Connected now</label>
        <span className="pref-value">{clients.length ? `${clients.length} agent${clients.length === 1 ? '' : 's'} (${clients.join(', ')})` : 'none'}{data.proposals ? `, ${data.proposals} proposal${data.proposals === 1 ? '' : 's'} waiting` : ''}</span></div>
    </DialogCard>
    <DialogCard title="Connect" remember="pref-Outside connect" className="pref-section">
      <div className="pref-row"><label>Address of this Studio</label><code className="pref-value">{data.url}</code></div>
      <CopyLine label="Claude Code" text={data.claude_code} />
      <CopyLine label="Claude Desktop" note="claude_desktop_config.json" text={desktop} />
      <p className="pref-hint">Only programs on this computer can connect. Each connection gets its own draft; a hand-in waits in Agents &gt; Proposals with the agent's name. The setup is described in docs/harness/MCP_SETUP.md.</p>
    </DialogCard>
  </div>;
}
