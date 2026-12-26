import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { argsText, foldActivity, groupActivity } from './src/agentic/activityFold.js';

// 2026-12-10: a live activity feed on agent runs (harness/run_activity.py), as opencode shows an agent at work: its notes in order, and between
// them folded groups "+ 6 tools" that open on each call in one line (tool [args], state, short result). Live while the run works, kept after.
const read = path => readFileSync(new URL(path, import.meta.url), 'utf8');
const feed = read('./src/agentic/ActivityFeed.jsx'), proposals = read('./src/agentic/ProposalsTab.jsx'), pages = read('./src/agentic/RunTree.jsx');

const events = [
  { i: 0, kind: 'note', text: 'First I read the Sketch inputs.' },
  { i: 1, kind: 'tool', tool: 'mt_describe_class', args: { name: 'Geometry.Sketches.Sketch' }, state: 'running' },
  { i: 2, kind: 'tool', tool: 'mt_find_usage', args: { name: 'Sketch' }, state: 'running' },
  { i: 1, kind: 'done', state: 'ok', result: 'inputs: plane, profile' },
  { i: 2, kind: 'done', state: 'failed', result: 'no use found' },
  { i: 3, kind: 'note', text: 'Now the base outline.' },
  { i: 4, kind: 'tool', tool: 'part_sketch', args: {}, state: 'running' },
];

test('events fold into items with each call at its last state', () => {
  const items = foldActivity(events);
  assert.deepEqual(items.map(item => [item.kind, item.state || '']), [['note', ''], ['tool', 'ok'], ['tool', 'failed'], ['note', ''], ['tool', 'running']]);
  assert.equal(items[1].result, 'inputs: plane, profile');
  assert.deepEqual(foldActivity([{ i: 9, kind: 'done', state: 'ok' }]), []);   // a finish whose start was not read is skipped
});

test('the calls between two notes are one group', () => {
  const groups = groupActivity(foldActivity(events));
  assert.deepEqual(groups.map(group => group.kind === 'tools' ? group.calls.length : group.kind), ['note', 2, 'note', 1]);
});

test('arguments read as opencode shows them', () => {
  assert.equal(argsText({ name: 'Geometry.Sketches.Sketch' }), 'name=Geometry.Sketches.Sketch');
  assert.equal(argsText({ a: '1', b: 'x' }), 'a=1, b=x');
  assert.equal(argsText(undefined), '');
});

test('the feed reads new events since an index on an activity event, and polls slowly only while live', () => {
  assert.match(feed, /\/api\/harness\/runs\/activity\?project=\$\{encodeURIComponent\(project\)\}&id=\$\{encodeURIComponent\(id\)\}&since=\$\{next\.current\}/);
  assert.match(feed, /subscribe\(event => \{ if \(event\.id === id && 'activity' in event\) load\(\); \}\)/);
  assert.match(feed, /const stopTimer = live \? everyWhileShown\(load, pollInterval\(/);   // and not while the page is hidden (usePolling.js, SPD-024)
  assert.match(feed, /\{open \? '−' : '\+'\} \{calls\.length\} tool/);
  assert.match(feed, /Studio cannot see its thinking/);
});

test('the run card shows the feed while live and after; pages that read whole runs skip activity events', () => {
  assert.match(proposals, /\{LIVE\.has\(run\.status\) && feed\}/);
  assert.match(proposals, /\{!LIVE\.has\(run\.status\) && feed\}/);
  assert.match(proposals, /run\.trace\?\.length > 0 && !fed &&/);
  assert.match(proposals, /match: event => event\.project === project && !\('activity' in event\) \}\);   \/\/ a run of this project changed/);
  assert.match(pages, /event\.project === project && !\('activity' in event\)/);
  assert.match(proposals, /\/api\/harness\/runs\/live\?project=/);
  assert.match(proposals, /<LiveSession key=\{selected\}/);
});
