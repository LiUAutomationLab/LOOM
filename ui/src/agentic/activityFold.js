// How a run's activity events (harness/run_activity.py) become what ActivityFeed.jsx shows: kept apart from the component so it is tested alone.

/** The events folded into items: each tool with its last state. */
export function foldActivity(events) {
  const items = [], byIndex = new Map();
  for (const event of events || []) {
    if (event.kind === 'done') { const item = byIndex.get(event.i); if (item) Object.assign(item, { state: event.state, result: event.result, seconds: event.seconds }); continue; }
    const item = { ...event };
    byIndex.set(event.i, item);
    items.push(item);
  }
  return items;
}

/** Notes stay as they are; the tool calls between two notes become one group. */
export function groupActivity(items) {
  const groups = [];
  for (const item of items) {
    if (item.kind !== 'tool') { groups.push(item); continue; }
    const last = groups[groups.length - 1];
    if (last?.kind === 'tools') last.calls.push(item); else groups.push({ kind: 'tools', calls: [item] });
  }
  return groups;
}

/** `name=value` pairs, as opencode shows a call: mt_describe_class [name=Geometry.Sketches.Sketch]. */
export const argsText = args => Object.entries(args || {}).map(([key, value]) => `${key}=${value}`).join(', ');
