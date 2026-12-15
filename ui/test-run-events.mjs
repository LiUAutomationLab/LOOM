import assert from 'node:assert/strict';
import test from 'node:test';
import { follow, isOpen, pollInterval, RETRY_MS, setEventSourceFactory, subscribe, watchOpen } from './src/runEvents.js';

class FakeSource {
  static made = [];
  constructor() { this.readyState = 0; this.handlers = {}; this.closed = false; FakeSource.made.push(this); }
  addEventListener(type, fn) { this.handlers[type] = fn; }
  close() { this.closed = true; this.readyState = 2; }
  emit(event) { this.handlers.run?.({ data: JSON.stringify(event) }); }
  opened() { this.readyState = 1; this.onopen?.(); }
  failed(readyState) { this.readyState = readyState; this.onerror?.(); }
}
const fresh = () => { FakeSource.made = []; setEventSourceFactory(() => new FakeSource()); };

test('run events: one shared stream for every subscriber, closed when the last one leaves', () => {
  fresh();
  const a = [], b = [];
  const stopA = subscribe(event => a.push(event.id)), stopB = subscribe(event => b.push(event.id));
  assert.equal(FakeSource.made.length, 1);
  const source = FakeSource.made[0];
  source.opened();
  assert.equal(isOpen(), true);
  source.emit({ id: 'r1', state: 'running' });
  assert.deepEqual([a, b], [['r1'], ['r1']]);
  stopA();
  assert.equal(source.closed, false);
  stopB();
  assert.equal(source.closed, true);
  assert.equal(isOpen(), false);
});

test('run events: polling stays fast without a stream and slows while it is open', () => {
  fresh();
  const states = [];
  const stop = watchOpen(open => states.push(open));
  assert.equal(pollInterval(2000), 2000);
  FakeSource.made[0].opened();
  assert.equal(pollInterval(2000), 30000);
  FakeSource.made[0].failed(0);      // the browser reconnects by itself: poll meanwhile
  assert.equal(pollInterval(2000), 2000);
  assert.deepEqual(states, [false, true, false]);
  stop();
});

test('run events: no EventSource at all keeps today\'s polling', () => {
  setEventSourceFactory(() => null);
  const stop = subscribe(() => {});
  assert.equal(isOpen(), false);
  assert.equal(pollInterval(2000), 2000);
  stop();
  setEventSourceFactory(() => { throw new Error('refused'); });
  const stop2 = subscribe(() => {});
  assert.equal(pollInterval(2000), 2000);
  stop2();
});

test('run events: a stream the browser gave up on is tried again later', t => {
  t.mock.timers.enable({ apis: ['setTimeout'] });
  fresh();
  const stop = subscribe(() => {});
  FakeSource.made[0].opened();
  FakeSource.made[0].failed(2);      // CLOSED: the server refused (503) or is gone
  assert.equal(isOpen(), false);
  assert.equal(FakeSource.made.length, 1);
  t.mock.timers.tick(RETRY_MS);
  assert.equal(FakeSource.made.length, 2);
  FakeSource.made[1].opened();
  assert.equal(isOpen(), true);
  stop();
});

test('run events: follow refreshes once after a burst of matching events, and when the stream reopens', t => {
  t.mock.timers.enable({ apis: ['setTimeout'] });
  fresh();
  let refreshed = 0;
  const stop = follow(() => { refreshed += 1; }, { match: event => event.project === 'Demo', delay: 100 });
  const source = FakeSource.made[0];
  source.opened();
  t.mock.timers.tick(100);
  assert.equal(refreshed, 1);        // opened: events may have been missed
  for (const id of ['r1', 'r2', 'r3']) source.emit({ id, project: 'Demo' });
  source.emit({ id: 'r9', project: 'Other' });
  t.mock.timers.tick(50);
  assert.equal(refreshed, 1);
  t.mock.timers.tick(100);
  assert.equal(refreshed, 2);
  source.emit({ id: 'r9', project: 'Other' });
  t.mock.timers.tick(200);
  assert.equal(refreshed, 2);
  source.emit({ id: 'r4', project: 'Demo' });
  stop();
  t.mock.timers.tick(200);
  assert.equal(refreshed, 2);        // stopped: nothing after
  assert.equal(source.closed, true);
});

test('run events: a bad event or a failing subscriber does not stop the others', () => {
  fresh();
  const seen = [];
  const stopA = subscribe(() => { throw new Error('page bug'); }), stopB = subscribe(event => seen.push(event.id));
  const source = FakeSource.made[0];
  source.handlers.run({ data: 'not json' });
  source.emit({ id: 'r1' });
  assert.deepEqual(seen, ['r1']);
  stopA(); stopB();
  setEventSourceFactory(null);
});
