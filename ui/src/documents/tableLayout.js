// The layout of a table written with axes: what a person sees on paper, drawn from what the table says and nothing else.
//
// A table with axes is a function from members of its axes to values. A *view* says where each axis is drawn: the axes `across` become column headings (the first outermost, merged over
// the ones inside it), the axes `down` become row labels (a label spans the rows of its block), and a value printed once for several columns is one spanning cell. The view is written in the
// table (`view across Type down Condition`), so the arrangement belongs to the document, and a reader may swap it for a moment without changing the file. Without one, the last axis runs across
// and the others run down. Nothing is stored here: the same unit and view give the same drawing, and the drawing never says more than the unit does. A table that cannot be drawn this way
// (two lines for one cell because each holds in its own situation, no axes at all) returns null and is drawn row by row.

const sameCell = (a, b) => !!a && !!b && a.text === b.text && JSON.stringify(a.quantity || null) === JSON.stringify(b.quantity || null);

// every combination of the members of these axes, the first axis varying slowest
const product = (axes) => axes.reduce((combos, axis) => combos.flatMap(combo => axis.members.map(member => [...combo, member])), [[]]);

export function defaultView(unit) {
  const names = (unit?.axes || []).map(axis => axis.name);
  return names.length < 2 ? { across: [], down: names } : { across: [names[names.length - 1]], down: names.slice(0, -1) };
}

export function swapView(view) {
  return { across: view.down, down: view.across };
}

export function tableLayout(unit, viewOverride) {
  const axes = unit?.axes;
  const values = unit?.values?.length ? unit.values : ['Value'];
  if (!axes?.length || !unit.rows?.length) return null;
  const n = axes.length;
  const view = viewOverride || unit.view || defaultView(unit);
  const named = [...view.across, ...view.down];
  if (named.length !== n || new Set(named).size !== n || !named.every(name => axes.some(axis => axis.name === name))) return null;
  const axisOf = name => axes.find(axis => axis.name === name);
  const across = view.across.map(axisOf);
  const down = view.down.map(axisOf);
  const read = unit.read || {};
  const mark = (row) => (row.marks || []).map(marker => ({ marker, text: read.marks?.[marker]?.text || '' }));
  const means = (cell) => read.absent?.[(cell?.text || '').trim()] || '';

  const byKey = new Map();
  for (const row of unit.rows) {
    const key = JSON.stringify(row.cells.slice(0, n).map(cell => cell.text));
    if (byKey.has(key)) return null;   // two lines for one cell: each holds in its own situation, and a grid would hide that
    byKey.set(key, row);
  }
  const rowOf = (downCombo, acrossCombo) => {   // the labels in the order of the axes, whichever way they are drawn
    const labels = axes.map(axis => {
      const at = down.indexOf(axis);
      return at >= 0 ? downCombo[at] : acrossCombo[across.indexOf(axis)];
    });
    return byKey.get(JSON.stringify(labels));
  };

  const downCombos = product(down).filter(combo => !across.length && !down.length ? true : unit.rows.some(row => down.every((axis, i) => row.cells[axes.indexOf(axis)].text === combo[i])));
  const acrossCombos = product(across);
  const levels = 1 + across.length;   // the value heading, then one heading row for each axis across

  // headings: the value over everything, then each axis across, an outer member spanning the members inside it
  const head = [];
  // Part flags for the look (looks.py draws lines and shading by part): `last` marks the label column next to the values, `bottom` a heading that reaches the body, and `cg` a cell that
  // starts a block of the outermost axis across (or the next value column), where the `colgroups` line goes.
  const blockSize = across.length > 1 ? acrossCombos.length / across[0].members.length : 0;   // columns in one block of the outermost axis across; 0 when only one axis is across
  const topRow = [...down.map((axis, level) => ({ text: axis.name, kind: 'axis', rowSpan: levels, last: level === down.length - 1, bottom: true })),
    ...values.map((text, valueIndex) => ({ text, kind: 'value', colSpan: acrossCombos.length || 1, title: across.length ? `by ${across.map(axis => axis.name).join(', ')}` : undefined, cg: valueIndex > 0, bottom: !across.length }))];
  head.push(topRow);
  across.forEach((axis, level) => {
    const inner = across.slice(level + 1).reduce((size, a) => size * a.members.length, 1);
    const outer = across.slice(0, level).reduce((size, a) => size * a.members.length, 1);
    head.push(values.flatMap((_, valueIndex) => Array.from({ length: outer }, () => axis.members.map(member => ({ text: member, kind: 'member', colSpan: inner > 1 ? inner : undefined, title: axis.name }))).flat()
      .map((cell, position) => { const start = (position * inner) % acrossCombos.length; return { ...cell, bottom: level === across.length - 1, cg: (blockSize > 0 && start % blockSize === 0 && start > 0) || (start === 0 && valueIndex > 0) }; })));
  });

  let merged = 0;
  const body = downCombos.map((combo, rowIndex) => {
    const cells = [];
    combo.forEach((label, level) => {   // a label spans the rows of its block, written once
      const same = (other) => other && other.slice(0, level + 1).every((x, index) => x === combo[index]);
      if (rowIndex > 0 && same(downCombos[rowIndex - 1])) return;
      let span = 1;
      while (rowIndex + span < downCombos.length && same(downCombos[rowIndex + span])) span += 1;
      cells.push({ text: label, kind: 'label', rowSpan: span > 1 ? span : undefined, title: down[level].name, last: level === down.length - 1 });
    });
    values.forEach((_, valueIndex) => {
      const found = acrossCombos.map(acrossCombo => {
        const row = rowOf(combo, acrossCombo);
        return { acrossCombo, row, cell: row ? row.cells[n + valueIndex] : null };
      });
      const inner = across.length ? across[across.length - 1].members.length : 1;   // neighbours merge only inside one block of the innermost axis
      for (let i = 0; i < found.length;) {
        const blockEnd = Math.floor(i / inner) * inner + inner;
        let run = 1;
        while (i + run < blockEnd && found[i].cell && sameCell(found[i].cell, found[i + run].cell)) run += 1;
        const { cell, row } = found[i];
        if (run > 1) merged += 1;
        cells.push({ kind: cell ? 'value' : 'missing', cell, row: row ? unit.rows.indexOf(row) : null, column: n + valueIndex, marks: row ? mark(row) : [], means: means(cell), when: row?.applies?.map(item => item.text), colSpan: run > 1 ? run : undefined,
          cg: (blockSize > 0 && i % blockSize === 0 && i > 0) || (i === 0 && valueIndex > 0),
          title: run > 1 ? `${found.slice(i, i + run).map(item => item.acrossCombo[item.acrossCombo.length - 1]).join(' and ')}: one value` : undefined });
        i += run;
      }
    });
    // which block of the outermost row label this row is in: a new block starts where that label changes (`group`), and `groupFirst` marks the first row of every block after the first
    const group = downCombos.slice(0, rowIndex + 1).reduce((count, other, at) => (at > 0 && down.length && other[0] !== downCombos[at - 1][0] ? count + 1 : count), 0);
    return Object.assign(cells, { index: rowIndex, group, groupFirst: rowIndex > 0 && group !== downCombos.slice(0, rowIndex).reduce((count, other, at) => (at > 0 && down.length && other[0] !== downCombos[at - 1][0] ? count + 1 : count), 0) });
  });
  return { head, body, across: across.map(axis => axis.name).join(', ') || null, down: down.map(axis => axis.name), merged, view: { across: view.across, down: view.down } };
}

// What the paper prints under the table: footnotes, what symbols mean, and how it is read.
export function tableNotes(unit) {
  const read = unit?.read || {};
  const notes = (unit?.variables || []).length ? [{ kind: 'variables', label: 'inputs', text: unit.variables.map(v => v.heading).join(', ') }] : [];   // the measurements a formula cell needs
  if (!unit?.read) return notes;
  notes.push(...Object.entries(read.marks || {}).map(([marker, mark]) => ({ kind: 'mark', label: marker, text: mark.text + (mark.on ? ` (${mark.on})` : ''), plain: mark.text, on: mark.on })));
  for (const [symbol, meaning] of Object.entries(read.absent || {})) notes.push({ kind: 'absent', label: symbol, text: meaning });
  if (read.key?.length) notes.push({ kind: 'key', label: 'a question names', text: read.key.join(', ') });
  if (read.between && read.between !== 'refuse') notes.push({ kind: 'between', label: 'between rows', text: `${read.between}${read.interpolate ? ` along ${read.interpolate}` : ''}` });
  return notes;
}

/** A heading split at its units: "Measured [mA]" -> [{ text: 'Measured ' }, { text: '[mA]', unit: true }]. A caps look upper-cases the words, never a unit (mA is not MA). */
export function unitParts(text) {
  return String(text ?? '').split(/(\[[^\][]*\])/).filter(Boolean).map(part => /^\[[^\][]*\]$/.test(part) ? { text: part, unit: true } : { text: part });
}
