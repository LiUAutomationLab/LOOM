// Dimension lines drawn over the 3D view (Audit PF-026, round 3, 2026-12-09): a panel sends `mt-view-dimensions` ({ items: [{ from, to, label }] },
// model metres) and the view draws each as a thin line with its two ends marked and the label at its middle, following the camera. An empty
// list clears them. Plain DOM and SVG, so the 3D view only calls draw() each frame.
const SVG = 'http://www.w3.org/2000/svg';

// The two short strokes of an arrow head at `tip`, pointing away from `tail` (pixels).
function arrow(tip, tail) {
  const long = Math.hypot(tail[0] - tip[0], tail[1] - tip[1]), ux = (tail[0] - tip[0]) / long, uy = (tail[1] - tip[1]) / long, at = [tip[0] + ux * 7, tip[1] + uy * 7];
  return `M${(at[0] - uy * 2.6).toFixed(1)} ${(at[1] + ux * 2.6).toFixed(1)}L${tip[0].toFixed(1)} ${tip[1].toFixed(1)}L${(at[0] + uy * 2.6).toFixed(1)} ${(at[1] - ux * 2.6).toFixed(1)}`;
}

/** place([x, y, z] in model metres) -> [x, y] pixels in the container, or null. Returns { draw, dispose }. */
export function attachViewDimensions({ container, place, wake }) {
  const svg = document.createElementNS(SVG, 'svg');
  svg.setAttribute('class', 'view-dimensions'); svg.setAttribute('aria-label', 'Sizes on the model');
  container.appendChild(svg);
  let items = [];
  const OFF = 18;      // how far a length stands off the side it measures, in pixels
  const draw = () => {
    const boxes = [];      // where the values already drawn are: the next one steps aside
    for (const item of items) {
      let a = place(item.from), b = place(item.to);
      const ok = a && b && [...a, ...b].every(Number.isFinite);
      item.group.style.display = ok ? '' : 'none';
      if (!ok) continue;
      let extra = '';
      const run = [b[0] - a[0], b[1] - a[1]], long = Math.hypot(...run), centre = item.centre && place(item.centre);
      if (centre && long > 6) {      // off the side away from the middle of the body, with a line from each end to it
        let out = [-run[1] / long, run[0] / long];
        const side = (centre[0] - a[0]) * out[0] + (centre[1] - a[1]) * out[1];
        if (side > 0) out = out.map(c => -c);
        const feet = [a, b];
        a = [a[0] + out[0] * OFF, a[1] + out[1] * OFF]; b = [b[0] + out[0] * OFF, b[1] + out[1] * OFF];
        extra = feet.map(([x, y]) => `M${(x + out[0] * 3).toFixed(1)} ${(y + out[1] * 3).toFixed(1)}L${(x + out[0] * (OFF + 4)).toFixed(1)} ${(y + out[1] * (OFF + 4)).toFixed(1)}`).join('');
      }
      const curve = item.path?.map(place);
      if (curve?.every(Boolean)) extra += curve.map(([x, y], k) => `${k ? 'L' : 'M'}${x.toFixed(1)} ${y.toFixed(1)}`).join('');
      item.more.setAttribute('d', extra + (item.note || long < 14 || curve ? '' : arrow(a, b) + arrow(b, a)));
      item.line.style.display = curve ? 'none' : '';
      item.line.setAttribute('x1', a[0]); item.line.setAttribute('y1', a[1]); item.line.setAttribute('x2', b[0]); item.line.setAttribute('y2', b[1]);
      item.ends.forEach((end, k) => { const at = k ? b : a; end.setAttribute('cx', at[0]); end.setAttribute('cy', at[1]); end.style.display = item.note || long < 14 ? '' : 'none'; });
      const middle = curve?.every(Boolean) ? curve[Math.floor(curve.length / 2)] : item.note ? b : [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];      // a note stands at the end of its leader
      const half = (item.label || '').length * 3.4 + 3, x = middle[0];
      let y = middle[1] - 4;
      for (let tries = 0; tries < 8 && boxes.some(box => Math.abs(box[0] - x) < box[2] + half && Math.abs(box[1] - y) < 15); tries += 1) y += 15;
      boxes.push([x, y, half]);
      item.text.setAttribute('x', x); item.text.setAttribute('y', y);
    }
  };
  const sent = new Map();      // each sender's own rows (an open panel, View > Dimensions): one clearing its rows leaves the others
  const onItems = event => {
    sent.set(event.detail?.source || 'panel', event.detail?.items || []);
    svg.replaceChildren(); items = [];
    for (const row of [...sent.values()].flat()) {
      if (!Array.isArray(row.from) || !Array.isArray(row.to)) continue;
      const group = document.createElementNS(SVG, 'g'), line = document.createElementNS(SVG, 'line'), more = document.createElementNS(SVG, 'path'), text = document.createElementNS(SVG, 'text');
      const ends = [0, 1].map(end => { const dotMark = document.createElementNS(SVG, 'circle'); dotMark.setAttribute('r', row.note && end ? '0' : '2.5'); return dotMark; });
      if (row.module) {      // a click on the value opens the box of that size there, to change it (FeaturePills.jsx)
        text.classList.add('can-edit');
        text.addEventListener('pointerdown', press => press.stopPropagation());
        text.addEventListener('click', click => { click.stopPropagation(); window.dispatchEvent(new CustomEvent('mt-feature-dimensions', { detail: { module: row.module, key: row.key, at: row.from.map((c, i) => (c + row.to[i]) / 2) } })); });
      }
      text.textContent = row.label || ''; text.setAttribute('text-anchor', 'middle');
      group.append(line, more, ...ends, text); svg.appendChild(group);
      items.push({ ...row, group, line, more, ends, text });
    }
    draw(); wake?.();
  };
  window.addEventListener('mt-view-dimensions', onItems);
  return { draw, dispose() { window.removeEventListener('mt-view-dimensions', onItems); svg.remove(); } };
}
