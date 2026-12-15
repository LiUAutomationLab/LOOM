// The wires, segments and connectors of a harness as tables (gap audit 2026-12-13, TR-127). The MT text keeps one line for each with bars between the
// fields; these read such a list into rows and write rows back. No React here, so node tests read it as it is.
import { harnessNodes, listParts, moduleOfReference, segmentsOf } from './routePicks.js';

export const WIRE_FIELDS = ['label', 'from', 'to', 'type', 'colour', 'fromPin', 'toPin', 'signal'];
export const CONNECTOR_FIELDS = ['node', 'housing', 'pins', 'part'];
export const COLOURS = { BK: 'Black', BN: 'Brown', RD: 'Red', OG: 'Orange', YE: 'Yellow', GN: 'Green', BU: 'Blue', VT: 'Violet', GY: 'Grey', WH: 'White', PK: 'Pink', TQ: 'Turquoise', GNYE: 'Green and yellow' };
const tidy = text => String(text ?? '').replace(/[|"\\]/g, ' ').trim();

// A list this table cannot hold (an expression, a name from Parameters): null, and the text box stays the place to edit it.
export const isPlainList = text => { const parts = listParts(text); return parts !== null && parts.every(part => /^"(?:[^"\\]|\\.)*"$/.test(part)); };
const read = (text, fields) => segmentsOf(text).map(line => { const cells = line.split('|'); return Object.fromEntries(fields.map((field, at) => [field, (cells[at] || '').trim()])); });
export const wiresOf = text => read(text, WIRE_FIELDS);
export const connectorsOf = text => read(text, CONNECTOR_FIELDS);
export const segmentRows = text => segmentsOf(text).map(line => { const [from = '', to = ''] = line.split('>'); return { from: from.trim(), to: to.trim() }; });

const line = (row, fields) => fields.map(field => tidy(row[field])).join('|').replace(/\|+$/, '');
export const wiresText = rows => `[${rows.map(row => JSON.stringify(line(row, WIRE_FIELDS))).join(', ')}]`;
export const connectorsText = rows => `[${rows.map(row => JSON.stringify(line(row, CONNECTOR_FIELDS))).join(', ')}]`;
export const segmentsText = rows => `[${rows.map(row => JSON.stringify(`${tidy(row.from)}>${tidy(row.to)}`)).join(', ')}]`;

// The nodes wires can run to: the named points, and the connectors and clips given as parts (their ports).
export function nodeChoices(values = {}, ports = [], moduleOf = () => null) {
  const out = harnessNodes(values.nodes, values.nodeNames).filter(node => node.name).map(node => ({ name: node.name, pins: null }));
  const given = (listParts(values.partNames) || []).map(text => text.replace(/^"|"$/g, ''));
  (listParts(values.parts) || []).forEach((part, index) => {
    const module = moduleOfReference(part);
    const own = [...new Map(ports.filter(port => (port.kind === 'connector' || port.kind === 'cable') && module && moduleOf(port.objectId) === module).map(port => [port.name, port])).values()];
    for (const port of own) out.push({ name: !given[index] ? port.name : own.length === 1 ? given[index] : `${given[index]}.${port.name}`, pins: port.pins || null });
  });
  for (const row of connectorsOf(values.connectors)) {
    const node = out.find(item => item.name === row.node), count = Number(row.pins);
    if (node && !node.pins && count > 0 && count <= 500) node.pins = Array.from({ length: count }, (_, k) => String(k + 1));
  }
  return out;
}

// What is wrong, one sentence each; the build says the same, only later.
export function problemsOf({ wires, segments, connectors }, nodes = [], types = []) {
  const out = [], names = new Set(nodes.map(node => node.name)), known = new Set(types), labels = new Set(), pins = new Map();
  const missing = name => name && names.size > 0 && !names.has(name);
  for (const [at, wire] of wires.entries()) {
    const called = wire.label || `Wire ${at + 1}`;
    if (!wire.label) out.push(`${called} has no name.`);
    if (labels.has(wire.label)) out.push(`Two wires are called ${wire.label}.`);
    labels.add(wire.label);
    if (!wire.from || !wire.to) out.push(`${called} needs a From and a To.`);
    else if (wire.from === wire.to) out.push(`${called} runs from ${wire.from} to itself.`);
    for (const end of [wire.from, wire.to]) if (missing(end)) out.push(`${called}: there is no node ${end}.`);
    if (!wire.type || (known.size && !known.has(wire.type))) out.push(`${called} needs a type from the list.`);
    for (const [node, pin] of [[wire.from, wire.fromPin], [wire.to, wire.toPin]]) {
      if (!pin) continue;
      const list = nodes.find(item => item.name === node)?.pins, key = `${node} pin ${pin}`;
      if (list && !list.includes(pin)) out.push(`${called}: ${node} has no pin ${pin}.`);
      if (pins.has(key)) out.push(`${key} has two wires: ${pins.get(key)} and ${called}.`);
      pins.set(key, called);
    }
  }
  for (const row of segments) {
    if (!row.from || !row.to || row.from === row.to) out.push('A segment needs two different nodes.');
    for (const end of [row.from, row.to]) if (missing(end)) out.push(`A segment names ${end}, which is no node.`);
  }
  for (const row of connectors) if (!row.node || !(Number(row.pins) >= 1 && Number(row.pins) <= 500)) out.push(`Connector ${row.node || ''} needs a node and a number of pins.`.replace('  ', ' '));
  return [...new Set(out)];
}

// What a file gave, put with what is there. A wire with a name that is there already takes the place of the old one.
export function withRead(tables, read) {
  const join = (rows, more, key) => { const out = new Map(rows.map(row => [key(row), row])); for (const row of more) out.set(key(row), row); return [...out.values()]; };
  const list = rows => `[${(rows || []).map(row => JSON.stringify(row)).join(', ')}]`;
  return {
    wires: join(tables.wires, wiresOf(list(read.wires)), row => row.label),
    segments: join(tables.segments, segmentRows(list(read.segments)), row => [row.from, row.to].sort().join('>')),
    connectors: join(tables.connectors, connectorsOf(list(read.connectors)), row => row.node),
  };
}

// The points of a KBL file that the harness does not have yet, as values for Node points and Node names ({} when there are none).
export function nodesRead(values, read, have = []) {
  const known = new Set(have.map(node => node.name)), fresh = (read.nodes || []).filter(node => node.at && !known.has(node.name));
  if (!fresh.length) return {};
  const points = listParts(values.nodes), names = listParts(values.nodeNames);
  if (points === null || names === null) return {};
  return { nodes: `[${[...points, ...fresh.map(node => `Pick(${node.at.map(value => `${+Number(value).toFixed(4)} mm`).join(', ')})`)].join(', ')}]`,
    nodeNames: `[${[...names, ...fresh.map(node => JSON.stringify(tidy(node.name)))].join(', ')}]` };
}
