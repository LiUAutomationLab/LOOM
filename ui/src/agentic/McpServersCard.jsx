import React, { useCallback, useEffect, useState } from 'react';
import InfoTip from '../InfoTip.jsx';
import { PageActions } from './PageHead.jsx';
import { api } from '../model.js';
import { joinCommand, serverRow } from './mcpCommand.js';

// Agentic > MCP: the MCP servers a project's agents may use (harness/mcp.json, harness/mcp_client.py). Only a person adds, removes or switches
// one (the route takes only requests from the Studio window); enabled plugins' suggested servers are shown with Add and are never added on
// their own. A server is a program (command) or a Streamable HTTP url, with an allow-list of tool names.
const ROUTE = '/api/harness/mcp-servers';
const EMPTY = { id: '', label: '', where: '', allow: '' };
const whereOf = server => server.url || joinCommand(server.command);
// What the last start of a server said (harness/mcp_client.py load report): connected with its tools, or why not (audit AW-031).
function StartReport({ report }) {
  if (!report) return null;
  if (report.status === 'failed') return <p className="ag-warning">Could not connect{report.at ? ` (${report.at})` : ''}: {report.error}</p>;
  return <small className="ag-muted">{report.status === 'ok' ? `Connected${report.at ? ` at ${report.at}` : ''}: ${report.tools?.length ? report.tools.join(', ') : 'no allowed tool offered'}` : report.status}
    {report.missing?.length > 0 && <> · <span className="ag-warning">not offered by the server: {report.missing.join(', ')}</span></>}</small>;
}

export default function McpServersCard({ projects, project, setProject, Picker, onError }) {
  const [data, setData] = useState(null), [form, setForm] = useState(null), [busy, setBusy] = useState(false), [problem, setProblem] = useState('');
  const load = useCallback(() => { if (project) api(`${ROUTE}?project=${encodeURIComponent(project)}`).then(setData).catch(failure => setProblem(failure.message)); }, [project]);
  useEffect(() => { setData(null); setForm(null); setProblem(''); load(); }, [load]);
  const change = async body => {
    setBusy(true); setProblem('');
    try { setData(await api(ROUTE, { method: 'POST', body: JSON.stringify({ project, ...body }) })); setForm(null); onError?.(''); }
    catch (failure) { setProblem(failure.message); }
    finally { setBusy(false); }
  };
  const addOwn = event => {   // a new server, or an edit of one (its id stays): a quoted program path keeps its spaces (audit AW-029)
    event.preventDefault();
    change({ action: form.editing ? 'edit' : 'add', id: form.id.trim(), server: serverRow(form) });
  };
  const edit = server => setForm({ id: server.id, label: server.label, where: whereOf(server), allow: server.allow.join(', '), editing: true });
  const remove = server => { if (window.confirm(`Remove the MCP server ${server.label} from ${project}? Its tools stop being offered to the agents.`)) change({ action: 'remove', id: server.id }); };
  return <section className="ag-mcp-servers" aria-label="MCP servers">
    <h3>MCP servers for agents</h3>
    <p className="ag-muted">Outside tools this project's agents may use. <InfoTip about="MCP servers">Tools from MCP servers that this project's agents may use (the <b>reach</b> access class). A server runs code or reaches another system, so only you add one, and only the tools on its allow-list are offered. What a server returns is treated as data, never as instructions.</InfoTip></p>
    {Picker && <PageActions><Picker projects={projects || []} project={project} onChange={setProject} /></PageActions>}
    {!project && <p className="ag-muted">Choose a project.</p>}
    {problem && <p className="ag-warning" role="alert">{problem}</p>}
    {data?.problems?.length > 0 && <p className="ag-warning">{data.problems.join(' ')}</p>}
    {data && <div className="ag-cards">
      {data.servers.length === 0 && <p className="ag-muted">No servers in <code>harness/mcp.json</code> yet.</p>}
      {data.servers.map(server => <article key={server.id} className="ag-card">
        <h4>{server.label} <code>{server.id}</code></h4>
        <dl className="ag-facts"><dt>{server.url ? 'URL (HTTP)' : 'Program'}</dt><dd><code>{whereOf(server)}</code></dd>
          <dt>Allowed tools</dt><dd>{server.allow.length ? server.allow.join(', ') : 'none'}</dd>
          <dt>State</dt><dd>{server.enabled ? (server.connected ? 'On, connected' : 'On, not connected') : 'Off'}</dd></dl>
        {server.enabled && <StartReport report={server.report} />}
        <div className="pr-row">
          <button type="button" className="button" disabled={busy} onClick={() => change({ action: server.enabled ? 'disable' : 'enable', id: server.id })}>{server.enabled ? 'Switch off' : 'Switch on'}</button>
          {server.enabled && <button type="button" className="button" disabled={busy} onClick={() => change({ action: 'connect', id: server.id })}
            title="Start the server again and list the allowed tools it offers; the reason is shown if it cannot start">{server.connected ? 'Reconnect' : 'Connect'}</button>}
          <button type="button" className="button" disabled={busy || Boolean(form)} onClick={() => edit(server)}>Edit</button>
          <button type="button" className="button" disabled={busy} onClick={() => remove(server)}>Remove</button></div>
      </article>)}
    </div>}
    {data?.suggested?.length > 0 && <>
      <h4>Suggested by enabled plugins</h4>
      <p className="ag-muted">Suggestions only: nothing starts until you add one.</p>
      <div className="ag-cards">{data.suggested.map(row => <article key={`${row.plugin}/${row.id}`} className="ag-card">
        <h4>{row.server.label} <code>{row.id}</code></h4>
        <small>from the plugin {row.plugin_name}</small>
        <dl className="ag-facts"><dt>{row.server.url ? 'URL (HTTP)' : 'Program'}</dt><dd><code>{whereOf(row.server)}</code></dd><dt>Allowed tools</dt><dd>{row.server.allow.join(', ') || 'none'}</dd></dl>
        <div className="pr-row"><button type="button" className="button" disabled={busy || row.added} onClick={() => change({ action: 'add', id: row.id, plugin: row.plugin })}>{row.added ? 'Added' : 'Add'}</button></div>
      </article>)}</div></>}
    {project && (!form ? <button type="button" className="button" onClick={() => setForm({ ...EMPTY })}>Add a server</button>
      : <form className="ag-agent-form" onSubmit={addOwn}>
        <label>Id <input value={form.id} disabled={form.editing} onChange={event => setForm({ ...form, id: event.target.value })} placeholder="plm" required /></label>
        <label>Label <input value={form.label} onChange={event => setForm({ ...form, label: event.target.value })} placeholder="PLM" /></label>
        <label className="ag-agent-wide">Program or URL <input value={form.where} onChange={event => setForm({ ...form, where: event.target.value })} placeholder='npx my-mcp-server  or  "C:\Program Files\Tool\server.exe" --stdio  or  http://127.0.0.1:8123/mcp' required /></label>
        <label className="ag-agent-wide">Allowed tools <input value={form.allow} onChange={event => setForm({ ...form, allow: event.target.value })} placeholder="find_part, read_bom" /></label>
        <div className="pr-row"><button type="submit" className="button primary" disabled={busy}>{form.editing ? 'Save and connect' : 'Add'}</button><button type="button" className="button" onClick={() => setForm(null)}>Cancel</button></div>
      </form>)}
  </section>;
}
