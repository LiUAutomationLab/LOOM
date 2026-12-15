// The Models page's one table: a row for every model the Studio uses, has installed or has measured. Pure, so a test can read it.
const JOBS = { chat: 'Chat', design: 'Agent runs', reader: 'Drawing reader', helper: 'Helper in the corner' };
export const USES = [['chat', 'Chat'], ['assistant.agentModel', 'Agent runs'], ['assistant.readerModel', 'Drawing reader'], ['assistant.helperModel', 'Helper in the corner']];
const THIS_PC = /^https?:\/\/(127\.|localhost|\[::1\])/;
const isCloud = name => /[:-]cloud$/.test(name);

/** Where a model runs, in two or three words. */
export function placeOfModel({ provider = 'ollama', endpoint = '', name = '', outside = '' }) {
  if (provider === 'anthropic') return 'Anthropic, online';
  if (isCloud(name)) return 'Ollama cloud, online';
  if (outside) return `${outside}, online`;
  return !endpoint || THIS_PC.test(endpoint) ? 'This PC' : endpoint.replace(/^https?:\/\//, '').replace(/\/v1$/, '');
}

const total = rows => rows.reduce((sum, row) => ({ passed: sum.passed + row.passed, of: sum.of + row.of }), { passed: 0, of: 0 });

/** What a model measured: {passed, of, old, lines}. Agent benchmarks first; a model with only skill evals shows those. Null when not measured. */
export function scoreOf(name, data) {
  const runs = (data?.scores || []).filter(row => row.model === name), evals = Object.values(data?.skill_evals || {}).find(row => row.model === name);
  if (!runs.length && !evals?.with?.of) return null;
  const main = runs.length ? total(runs) : evals.with;
  return { passed: main.passed, of: main.of, kind: runs.length ? 'agent tasks' : 'skill tasks', old: runs.length > 0 && runs.every(row => row.old),
    lines: [...runs.map(row => ({ key: row.bench, text: `${data.benchmarks?.[row.bench]?.label || row.bench}: ${row.passed} of ${row.of}${row.declined_all ? ', declined what cannot be done' : ''}, ${row.date}${row.old ? ' (old)' : ''}`, note: row.note || '' })),
      ...(evals?.with?.of ? [{ key: 'skills', text: `Skill tasks: ${evals.with.passed} of ${evals.with.of} with the skill, ${evals.without?.of ? `${evals.without.passed} of ${evals.without.of}` : 'not measured'} without, ${evals.date}`, note: '' }] : [])] };
}

/** The rows, used models first, then installed, then the ones only measured. `picked`: {name, label, online} of an OpenCode or Claude Agent model
 * picked in the Chat's menu, which answers instead of the Chat model. */
export function modelRows({ agents = [], installed = null, endpoint = '', data = null, status = null, picked = null }) {
  const rows = new Map();
  const row = name => { if (!rows.has(name)) rows.set(name, { name, label: name, place: '', used: [], state: '', stateKind: '', can: false }); return rows.get(name); };
  for (const item of installed || []) Object.assign(row(item.name), { place: placeOfModel({ endpoint, name: item.name }), state: 'Installed', size: item.size_gb, can: Boolean(item.tools && item.completion && !item.embedding_only), sees: Boolean(item.vision) });
  for (const agent of agents.filter(item => JOBS[item.id] && item.model)) {
    const it = row(agent.model), chat = agent.id === 'chat';
    it.place ||= placeOfModel({ provider: agent.provider, endpoint: agent.endpoint, name: agent.model, outside: chat ? status?.outside : '' });
    it.used.push({ job: JOBS[agent.id], auto: !chat && !agent.chosen, why: agent.source || '', off: chat && picked ? 'when no other is picked in the Chat' : '' });
    if (agent.provider !== 'ollama') it.state ||= 'Ready';
    else if (installed && !it.state) Object.assign(it, { state: 'Not installed', stateKind: 'bad' });
    if (chat && status?.loaded) it.state = 'In memory';
  }
  if (picked) Object.assign(row(picked.name), { label: picked.label, place: picked.online ? 'Online' : 'This PC', state: 'Ready' }).used.push({ job: 'Chat', auto: false, why: 'picked in the Chat', off: '' });
  (data?.ladder || []).forEach(name => row(name).used.push({ job: 'Stuck runs', auto: true, why: 'a stuck agent run is handed to it', off: '' }));
  for (const name of new Set([...(data?.scores || []).map(item => item.model), ...Object.values(data?.skill_evals || {}).map(item => item.model)])) row(name);
  const share = it => it.score ? it.score.passed / it.score.of : -1;
  const out = [...rows.values()].map(it => ({ ...it, place: it.place || 'Not here', state: it.state || (installed ? 'Not installed' : 'Not known'), score: scoreOf(it.name, data) }));
  const rank = it => it.used.length ? 0 : it.state === 'Installed' ? 1 : 2;
  return out.filter(it => it.used.length || it.can || it.score).sort((a, b) => rank(a) - rank(b) || share(b) - share(a) || a.name.localeCompare(b.name));
}
