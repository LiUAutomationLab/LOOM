// The marks of a 3D sketch in the 3D view: a size as a label with thin lines to what it measures, a relation as its icon, in the look of the 2D
// sketch's labels and marks. Sprites of one size on screen however far the camera is; marks at one place stand side by side.
// What to draw comes from sketch3dRules.marks3D by way of the editor: [{ kind, text, icon, at, lines, rays, selected, bad }].
import * as THREE from 'three';
import { RELATION_ICONS } from '../sketch/sketchRelationIcons.js';

const toScene = ([x, y, z]) => new THREE.Vector3(x, z, -y);
const FONT = 12, ICON = 14, RATIO = 2;

// Where each mark stands beside its place, in pixels (x right, y up): sizes above, one over the other; relations below, in a row.
export function spreadMarks(marks) {
  const taken = new Map();
  return marks.map(mark => {
    const key = `${mark.kind}|${mark.at.map(value => value.toFixed(6)).join()}`, n = taken.get(key) || 0;
    taken.set(key, n + 1);
    return mark.kind === 'size' ? [0, 16 + 22 * n] : [12 + 21 * n, -15];
  });
}

export function sketchMarks({ getCamera, renderer, container }) {
  const textures = new Map();
  let drawn = [];
  const tone = (name, other) => getComputedStyle(container).getPropertyValue(name).trim() || other;
  const face = mark => {      // the picture of a mark, kept: the view draws again at every move of the mouse
    const colours = [tone('--sc-bar', '#ffffff'), tone(mark.driven ? '--sc-dim' : '--sc-text', mark.driven ? '#5d6b70' : '#1d2a30'), mark.bad ? tone('--sk-bad', '#d0352f') : mark.selected ? '#2563eb' : tone('--sc-border', '#ccd6d9')];
    const key = [mark.kind, mark.text, mark.icon, mark.driven, ...colours].join('|');
    if (textures.has(key)) return textures.get(key);
    const canvas = document.createElement('canvas'), context = canvas.getContext('2d'), font = `500 ${FONT * RATIO}px ui-monospace, Consolas, monospace`;
    context.font = font;
    const size = mark.kind === 'size' ? [context.measureText(mark.text).width / RATIO + 10, 19] : [ICON + 5, ICON + 5];
    canvas.width = Math.ceil(size[0] * RATIO); canvas.height = Math.ceil(size[1] * RATIO);
    context.beginPath(); context.roundRect(RATIO, RATIO, canvas.width - 2 * RATIO, canvas.height - 2 * RATIO, 4 * RATIO);
    context.fillStyle = colours[0]; context.fill(); context.strokeStyle = colours[2]; context.lineWidth = RATIO * (mark.selected || mark.bad ? 1.6 : 1); if (!mark.driven || mark.selected || mark.bad) context.stroke();      // a measured size has no frame, as in the 2D sketch
    if (mark.kind === 'size') { context.font = font; context.fillStyle = colours[1]; context.textBaseline = 'middle'; context.fillText(mark.text, 5 * RATIO, canvas.height / 2 + RATIO * 0.5); }
    else {
      const icon = RELATION_ICONS[mark.icon] || {};
      context.translate(2.5 * RATIO, 2.5 * RATIO); context.scale(ICON * RATIO / 16, ICON * RATIO / 16);
      context.strokeStyle = context.fillStyle = mark.bad || mark.selected ? colours[2] : tone('--sk-relation', '#2f9e44'); context.lineWidth = 1.6; context.lineCap = context.lineJoin = 'round';
      if (icon.d) context.stroke(new Path2D(icon.d));
      if (icon.dash) { context.setLineDash([2.2, 1.8]); context.stroke(new Path2D(icon.dash)); }
      for (const [x, y, r] of icon.dots || []) { context.beginPath(); context.arc(x, y, r, 0, 2 * Math.PI); context.fill(); }
    }
    const map = new THREE.CanvasTexture(canvas);
    map.colorSpace = THREE.SRGBColorSpace;
    if (textures.size > 400) { for (const old of textures.values()) old.map.dispose(); textures.clear(); }
    textures.set(key, { map, size });
    return textures.get(key);
  };
  // What is drawn for the marks; `span`: how big the model is, for the arc of an angle.
  const objects = (marks, span) => {
    const places = spreadMarks(marks), out = [];
    drawn = marks.map((mark, index) => {
      const { map, size } = face(mark), sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map, depthTest: false, depthWrite: false, transparent: true }));
      sprite.position.copy(toScene(mark.at));
      sprite.center.set(0.5 - places[index][0] / size[0], 0.5 - places[index][1] / size[1]);
      sprite.renderOrder = 40; sprite.raycast = () => {};
      sprite.onBeforeRender = () => {
        const camera = getCamera(), height = Math.max(renderer.getSize(new THREE.Vector2()).y, 1);
        const unit = camera.isOrthographicCamera ? (camera.top - camera.bottom) / camera.zoom / height : 2 * camera.position.distanceTo(sprite.position) * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) / height;
        sprite.scale.set(size[0] * unit, size[1] * unit, 1); sprite.updateMatrixWorld();
      };
      out.push(sprite);
      const colour = mark.bad ? 0xd0352f : mark.selected ? 0x2563eb : 0x64748b, lines = [...(mark.lines || [])];
      if (mark.rays) lines.push(arcBetween(mark.at, mark.rays, span * 0.06));
      for (const line of lines) {
        const object = new THREE.Line(new THREE.BufferGeometry().setFromPoints(line.map(toScene)), new THREE.LineBasicMaterial({ color: colour, transparent: true, opacity: 0.85, depthTest: false }));
        object.renderOrder = 35; object.raycast = () => {};
        out.push(object);
      }
      return { at: mark.at, offset: places[index], size };
    });
    return out;
  };
  // Which mark is under the mouse (its index), or -1. `screenOf(at)`: the place in pixels of the view.
  const under = ([x, y], screenOf) => {
    for (let index = drawn.length - 1; index >= 0; index--) {
      const { at, offset, size } = drawn[index], [px, py, pz] = screenOf(at);
      if (pz <= 1 && Math.abs(x - px - offset[0]) <= size[0] / 2 + 2 && Math.abs(y - py + offset[1]) <= size[1] / 2 + 2) return index;
    }
    return -1;
  };
  return { objects, under, dispose: () => { for (const row of textures.values()) row.map.dispose(); textures.clear(); } };
}
// A small arc at `at` from one direction to the other.
export function arcBetween(at, [one, two], radius, steps = 24) {
  const angle = Math.acos(Math.max(-1, Math.min(1, one.reduce((sum, value, k) => sum + value * two[k], 0)))), down = Math.sin(angle);
  if (down < 1e-9) return [at, at];
  return Array.from({ length: steps + 1 }, (_, i) => { const t = i / steps, a = Math.sin((1 - t) * angle) / down, b = Math.sin(t * angle) / down; return at.map((value, k) => value + radius * (a * one[k] + b * two[k])); });
}
