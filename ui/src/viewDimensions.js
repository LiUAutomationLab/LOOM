// Dimension lines drawn over the 3D view (Audit PF-026, round 3, 2026-12-09): a panel sends `mt-view-dimensions` ({ items: [{ from, to, label }] },
// model metres) and the view draws each as a thin line with its two ends marked and the label at its middle, following the camera. An empty
// list clears them. Plain DOM and SVG, so the 3D view only calls draw() each frame.
const SVG = 'http://www.w3.org/2000/svg';

/** place([x, y, z] in model metres) -> [x, y] pixels in the container, or null. Returns { draw, dispose }. */
export function attachViewDimensions({ container, place, wake }) {
  const svg = document.createElementNS(SVG, 'svg');
  svg.setAttribute('class', 'view-dimensions'); svg.setAttribute('aria-hidden', 'true');
  container.appendChild(svg);
  let items = [];
  const draw = () => {
    for (const item of items) {
      const a = place(item.from), b = place(item.to);
      const ok = a && b && [...a, ...b].every(Number.isFinite);
      item.group.style.display = ok ? '' : 'none';
      if (!ok) continue;
      item.line.setAttribute('x1', a[0]); item.line.setAttribute('y1', a[1]); item.line.setAttribute('x2', b[0]); item.line.setAttribute('y2', b[1]);
      item.ends[0].setAttribute('cx', a[0]); item.ends[0].setAttribute('cy', a[1]); item.ends[1].setAttribute('cx', b[0]); item.ends[1].setAttribute('cy', b[1]);
      item.text.setAttribute('x', (a[0] + b[0]) / 2); item.text.setAttribute('y', (a[1] + b[1]) / 2 - 4);
    }
  };
  const onItems = event => {
    svg.replaceChildren(); items = [];
    for (const row of event.detail?.items || []) {
      if (!Array.isArray(row.from) || !Array.isArray(row.to)) continue;
      const group = document.createElementNS(SVG, 'g'), line = document.createElementNS(SVG, 'line'), text = document.createElementNS(SVG, 'text');
      const ends = [0, 1].map(() => { const dotMark = document.createElementNS(SVG, 'circle'); dotMark.setAttribute('r', '2.5'); return dotMark; });
      text.textContent = row.label || ''; text.setAttribute('text-anchor', 'middle');
      group.append(line, ...ends, text); svg.appendChild(group);
      items.push({ ...row, group, line, ends, text });
    }
    draw(); wake?.();
  };
  window.addEventListener('mt-view-dimensions', onItems);
  return { draw, dispose() { window.removeEventListener('mt-view-dimensions', onItems); svg.remove(); } };
}
