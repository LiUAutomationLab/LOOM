// Agentic-workspace audit 2026-12-10 (AW-001..034): the UI side of the fixes. Pure helpers are run; the rest is read from the source.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { splitCommand, joinCommand, serverRow } from './src/agentic/mcpCommand.js';
import { readSource } from './testSource.mjs';

const read = name => readSource(new URL(`./src/${name}`, import.meta.url), 'utf8');
const tree = read('agentic/RunTree.jsx'), proposals = read('agentic/ProposalsTab.jsx'), agents = read('agentic/AgentsPages.jsx'), automations = read('agentic/AutomationsPage.jsx');
const workspace = read('agentic/AgenticWorkspace.jsx'), actions = read('actions.js'), project = read('agentic/ProjectPage.jsx'), facts = read('agentic/SuggestedFacts.jsx');
const feedback = read('agentic/FeedbackTab.jsx'), mcpCard = read('agentic/McpServersCard.jsx'), library = read('LibraryWorkspace.jsx');

// An exported arrow helper of a .jsx file, run as plain JavaScript (the file itself needs the JSX build).
const helper = (source, name, ...inject) => {
  const match = source.match(new RegExp(`export const ${name} = ([\\s\\S]*?);[ \\t]*(?:\\/\\/[^\\n]*)?\\r?\\n(?=[^\\s}]|\\r?\\n)`));
  assert.ok(match, `${name} is exported`);
  return new Function(...inject.map(([key]) => key), `return (${match[1]});`)(...inject.map(([, value]) => value));
};

test('AW-029: a quoted program path with spaces stays one part, and goes back quoted', () => {
  assert.deepEqual(splitCommand('"C:\\Program Files\\nodejs\\npx.cmd" -y my-server'), ['C:\\Program Files\\nodejs\\npx.cmd', '-y', 'my-server']);
  assert.equal(joinCommand(['C:\\Program Files\\x.exe', 'a']), '"C:\\Program Files\\x.exe" a');
  assert.deepEqual(serverRow({ id: 'w', where: 'https://example.test/mcp', allow: 'a, b' }), { label: 'w', allow: ['a', 'b'], url: 'https://example.test/mcp' });
});

test('AW-030/031: the MCP card can edit a server, connect it, and says when it is on but not connected', () => {
  assert.match(mcpCard, /Reconnect|Connect/);
  assert.match(mcpCard, /On, not connected/);
  assert.match(mcpCard, /Edit/);
});

test('AW-002/020: a variant run is cancelled alone, the rest on request, and a requested cancel is shown', () => {
  assert.match(proposals, /Cancel this proposal/);
  assert.match(proposals, /Cancel all proposals/);
  assert.match(proposals, /cancel_requested/);
});

test('AW-018/019: a run that cannot be read offers to clear the selection, and Apply reloads the open file', () => {
  assert.match(proposals, /Clear the selection/);
  assert.match(proposals, /mt-file-changed-on-disk/);
  assert.match(library, /mt-file-changed-on-disk/);
});

test('AW-022: a busy GPU queue is named beside Start', () => {
  const queueNote = helper(proposals, 'queueNote');
  assert.equal(queueNote(null), '');
  assert.equal(queueNote({ running: [], waiting: 0 }), '');
  assert.match(queueNote({ running: ['skill evals'], waiting: 2 }), /running skill evals \(2 waiting\).*waits until it ends/);
  assert.match(queueNote({ running: [], waiting: 1, paused: true }), /1 job wait.*paused/);
  assert.match(proposals, /queueNote\(data\?\.gpu_queue\)/);
});

test('AW-027: a chosen project agent shows what it changes about the run', () => {
  const agentLimits = helper(proposals, 'agentLimits');
  assert.equal(agentLimits({ model: 'm:27b', steps: 20, seconds: 900, safe: true, skills: ['machined-part'] }), 'model m:27b · 20 steps · 15 min · safe moves only · skills machined-part');
  assert.match(proposals, /chosenAgent && <span className="ag-muted pr-agent-limits"/);
});

test('AW-034: a failed run opens its trace, and verdicts say who graded them; the tree of runs has a per-model rollup', () => {
  assert.match(proposals, /setTrace\(run\.status === 'failed'\)/);
  assert.match(proposals, /graded by the harness/);
  assert.match(tree, /<details className="ag-rollup">/);
});

test('AW-021: the tree of runs has Stop on what works now, and list and tree share the filters', () => {
  assert.match(tree, /LIVE\.has\(node\.status\) && node\.kind === 'agent' && <button/);
  assert.match(tree, /\/api\/harness\/runs\/cancel/);
  assert.match(proposals, /aria-label="Outcome"/);
  assert.match(proposals, /<RunTree project=\{project\} filters=\{filters\}/);
});

test('AW-006/007: skill cards show the judged tasks, a placeholder badge, tools and references, grouped with a filter', () => {
  const matchesSkill = helper(agents, 'matchesSkill');
  assert.equal(matchesSkill({ name: 'sketching', description: 'How a draftsman sketches', when: ['flex test'] }, 'flex draftsman'), true);
  assert.equal(matchesSkill({ name: 'sketching', description: '', when: [] }, 'weld'), false);
  const skillGroup = helper(agents, 'skillGroup');
  assert.deepEqual([{ scope: 'project' }, { scope: 'standard' }, { scope: 'standard', invocable: false }].map(skillGroup), ['project', 'standard', 'reference']);
  assert.match(agents, /Judged on \$\{skill\.tasks\} task/);
  assert.match(agents, />Placeholder</);
  assert.match(agents, /References: /);
  assert.match(agents, /Tools: /);
});

test('AW-024/025: scores carry their date and an old mark; agent cards name each benchmark', () => {
  assert.match(read('agentic/modelTable.js'), /row\.old \? ' \(old\)' : ''/);
  assert.match(read('agentic/modelTable.js'), /Skill tasks: /);
  assert.match(agents, /row\.label \|\| row\.bench/);
});

test('AW-026/028: the agents list offers Retry on an error, and deleting a project agent asks first', () => {
  assert.match(agents, /onClick=\{load\}>Retry</);
  assert.match(agents, /window\.confirm\(`Delete the agent/);
});

test('AW-033: the skills page drops the last project\'s cards and polls only running skills', () => {
  assert.match(agents, /setData\(null\); load\(\);/);
  assert.match(agents, /\/api\/harness\/skills\/evals\?project=/);
});

test('AW-004: the PROJECT.md draft is not wiped by a re-render of the page', () => {
  assert.match(project, /const onError = useCallback\(/);
  assert.doesNotMatch(project, /onError=\{message => setProblems/);
  assert.match(project, /\}, \[project\]\);/);
  assert.match(facts, /report\.current\(failure\.message\)/);
});

test('AW-012..015: automations poll only while seen, open the run they made, and can cancel', () => {
  const pollDelay = helper(automations, 'pollDelay');
  assert.equal(pollDelay(0), 5000);
  assert.equal(pollDelay(9), 60000);
  assert.match(automations, /Running now/);
  assert.match(automations, /\/api\/harness\/automations\/cancel/);
  const logKey = helper(automations, 'logKey');
  assert.notEqual(logKey({ at: 1, what: 'a' }), logKey({ at: 1, what: 'b' }));
});

test('AW-016/017: a command sent while the workspace is hidden is kept, and cleared when leaving its page', () => {
  assert.match(actions, /window\.__mtAgenticPending = \{/);
  assert.match(workspace, /export function takePending|export const takePending/);
});

test('AW-032: deleting a report asks first and keeps the selection when it failed', () => {
  assert.match(feedback, /window\.confirm\(`Delete the report/);
  assert.match(feedback, /then\(value => \{ if \(value\) setSelected\(null\); \}\)/);
  assert.match(feedback, /useEffect\(\(\) => setDraft\(config\), \[saved\]\)/);
});

test('AW-034: a run shows what graded it: the evaluators, the harness checks, and the agent\'s own checks apart', () => {
  const gradedLines = helper(proposals, 'gradedLines');
  assert.deepEqual(gradedLines(null), []);
  const lines = gradedLines({ evaluators: [{ name: 'geometry.mass.size_z', for: ['R1', 'R2'] }], guards: [{ code: 'regression', label: 'nothing that passed breaks', level: 'fail', count: 2 }],
    agent_checks: [{ tool: 'draft.verify', count: 3 }], validated: true });
  assert.deepEqual(lines.map(line => line.kind), ['measured', 'fail', 'measured', 'agent']);
  assert.equal(lines[0].text, 'geometry.mass.size_z (R1, R2)');
  assert.equal(lines[1].text, 'nothing that passed breaks ×2');
  assert.equal(lines[3].text, 'draft.verify ×3');
  assert.match(proposals, /<GradedBy graded=\{run\.graded_by\} \/>/);
});
