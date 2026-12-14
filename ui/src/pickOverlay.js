// Click targets drawn over the 3D view for routing (tool guide audit, batch D, 2026-12-09): the ports of the parts and the nodes of a harness
// as round markers with their names, and a route as a line that takes a click where along it. A panel sends `mt-pick-markers`
// ({ markers: [{ key, at, label, kind, chosen }], along: [{ key, points }] }, model metres; null clears); a click answers `mt-marker-picked`
// ({ key }) or `mt-along-picked` ({ key, segment, t }). Plain DOM and SVG over the canvas, so a marker behind a part can still be clicked and
// the 3D view's own picking is untouched; the view only calls draw() each frame. The rules are in routePicks.js.
import './pickOverlay.css';
import { ALONG_PICKED, MARKER_PICKED, PICK_MARKERS, nearestOnPolyline } from './routePicks.js';

const SVG = 'http://www.w3.org/2000/svg';

/** place([x, y, z] in model metres) -> [x, y] pixels in the container, or null. Returns { draw, dispose }. */
export function attachPickOverlay({ container, place, wake }) {
  const layer = document.createElement('div');
  layer.className = 'pick-overlay';
  const svg = document.createElementNS(SVG, 'svg');
  svg.setAttribute('class', 'pick-overlay-lines');
  layer.appendChild(svg);
  container.appendChild(layer);
  let markers = [], lines = [];
  const finite = point => point && point.every(Number.isFinite);
  const draw = () => {
    for (const item of markers) {
      const at = place(item.at);
      item.el.style.display = finite(at) ? '' : 'none';
      if (finite(at)) item.el.style.transform = `translate(${at[0]}px, ${at[1]}px)`;
    }
    for (const item of lines) {
      item.pixels = item.points.map(place);
      const ok = item.pixels.every(finite);
      const text = ok ? item.pixels.map(([x, y]) => `${x},${y}`).join(' ') : '';
      item.shown.setAttribute('points', text); item.target.setAttribute('points', text);
    }
  };
  const stop = event => { event.stopPropagation(); };
  const onMarkers = event => {
    for (const item of markers) item.el.remove();
    svg.replaceChildren(); markers = []; lines = [];
    const detail = event.detail || {};
    for (const row of detail.markers || []) {
      if (!Array.isArray(row.at) || row.at.length !== 3) continue;
      const el = document.createElement('button');
      el.type = 'button';
      el.className = `pick-marker ${row.kind || 'port'}${row.chosen ? ' chosen' : ''}`;
      el.title = row.kind === 'node' ? `${row.label}: click two nodes to join them with a segment` : `${row.label}: click to use this port`;
      el.setAttribute('aria-label', row.label);
      el.innerHTML = '<i></i><span></span>';
      el.querySelector('span').textContent = row.label;
      el.addEventListener('pointerdown', stop);
      el.addEventListener('click', click => { click.stopPropagation(); window.dispatchEvent(new CustomEvent(MARKER_PICKED, { detail: { key: row.key } })); });
      layer.appendChild(el);
      markers.push({ ...row, el });
    }
    for (const row of detail.along || []) {
      if (!Array.isArray(row.points) || row.points.length < 2) continue;
      const shown = document.createElementNS(SVG, 'polyline'), target = document.createElementNS(SVG, 'polyline');
      shown.setAttribute('class', 'pick-along-line'); target.setAttribute('class', 'pick-along-target');
      const title = document.createElementNS(SVG, 'title'); title.textContent = 'Click on the route where it goes'; target.appendChild(title);
      const item = { ...row, shown, target, pixels: [] };
      target.addEventListener('pointerdown', stop);
      target.addEventListener('click', click => {
        click.stopPropagation();
        const box = container.getBoundingClientRect(), near = nearestOnPolyline(item.pixels, click.clientX - box.left, click.clientY - box.top);
        if (near) window.dispatchEvent(new CustomEvent(ALONG_PICKED, { detail: { key: row.key, segment: near.segment, t: near.t } }));
      });
      svg.append(shown, target);
      lines.push(item);
    }
    draw(); wake?.();
  };
  window.addEventListener(PICK_MARKERS, onMarkers);
  return { draw, dispose() { window.removeEventListener(PICK_MARKERS, onMarkers); layer.remove(); } };
}
