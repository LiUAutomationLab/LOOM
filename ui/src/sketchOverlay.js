// Sketches in the 3D view (CM052): draws what sketchProfiles.js worked out for the open file's sketches: their edges (construction dashed),
// the closed profiles shaded on their plane, dimension values as labels, and 3D sketch paths with their points. Only the dimension labels
// are picked (Round 3 PF-055, the Dimensions selection filter): a click on one opens the sketch's dimensions as pills to edit
// (mt-feature-dimensions, useInstant3D.js); every other click goes through to the solids as before. useSketchOverlay (ViewerPanels.jsx)
// sends the drawing for one file; each 3D view draws only its own.
//
// Events (window):
//   mt-sketch-overlay       detail: { path, sketches: [sketchDrawing...] }   draw these (replacing the last)
//   mt-sketch-overlay-want  detail: { path }                                  sent by a 3D view that has just opened: send the drawing again
import * as THREE from 'three';
import { getValues } from './settings.js';

const toScene = ([x, y, z]) => new THREE.Vector3(x, z, -y);
const COLOURS = { sketch: 0x1f6fd1, sketch3d: 0xc2410c, construction: 0xd08a1e, fill: 0x3d8bfd };
const LABEL_PX = 15;

function labelSprite(text) {
  const canvas = document.createElement('canvas'), context = canvas.getContext('2d'), ratio = 2, font = `${LABEL_PX * ratio}px system-ui, sans-serif`;
  context.font = font;
  const width = Math.ceil(context.measureText(text).width + 10 * ratio), height = Math.ceil(LABEL_PX * ratio * 1.45);
  canvas.width = width; canvas.height = height;
  context.font = font; context.fillStyle = 'rgba(255,255,255,0.88)'; context.strokeStyle = 'rgba(31,111,209,0.9)'; context.lineWidth = ratio;
  context.beginPath(); context.roundRect?.(ratio, ratio, width - 2 * ratio, height - 2 * ratio, 4 * ratio); context.fill(); context.stroke();
  context.fillStyle = '#123a6b'; context.textBaseline = 'middle'; context.fillText(text, 5 * ratio, height / 2 + ratio * 0.5);
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: texture, depthTest: false, depthWrite: false, transparent: true }));
  sprite.renderOrder = 20; sprite.raycast = () => {};
  sprite.userData.px = [width / ratio, height / ratio];
  return sprite;
}

export function attachSketchOverlay({ scene, getCamera, renderer, wake = () => {}, path = () => '' }) {
  let group = null;
  const clear = () => {
    if (!group) return;
    scene.remove(group);
    group.traverse(item => { item.geometry?.dispose(); if (item.material) { item.material.map?.dispose(); item.material.dispose(); } });
    group = null;
  };
  const sizeLabel = sprite => {   // a label stays the same size on screen however far the camera is (both projections)
    sprite.onBeforeRender = () => {
      const camera = getCamera(), height = Math.max(renderer.getSize(new THREE.Vector2()).y, 1);
      const worldPerPixel = camera.isOrthographicCamera ? (camera.top - camera.bottom) / camera.zoom / height
        : 2 * camera.position.distanceTo(sprite.position) * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) / height;
      sprite.scale.set(sprite.userData.px[0] * worldPerPixel, sprite.userData.px[1] * worldPerPixel, 1);
      sprite.updateMatrixWorld();   // this frame, not the next: the renderer reads the matrix right after this call
    };
  };
  const draw = sketches => {
    clear();
    if (!sketches?.length) { wake(); return; }
    group = new THREE.Group();
    group.userData.sketchOverlay = true;
    for (const sketch of sketches) {
      const colour = sketch.kind === 'sketch3d' ? COLOURS.sketch3d : COLOURS.sketch;
      for (const points of sketch.lines || []) {
        if (points.length < 2) continue;
        const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints(points.map(toScene)), new THREE.LineBasicMaterial({ color: colour }));
        line.raycast = () => {}; line.renderOrder = 5; line.userData.sketch = sketch.name;
        group.add(line);
      }
      for (const points of sketch.construction || []) {
        if (points.length < 2) continue;
        const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints(points.map(toScene)), new THREE.LineDashedMaterial({ color: COLOURS.construction, dashSize: 0.002, gapSize: 0.0015 }));
        line.computeLineDistances(); line.raycast = () => {}; line.userData.sketch = sketch.name;
        const distances = line.geometry.getAttribute('lineDistance'), dash = Math.max(distances.getX(distances.count - 1) / 40, 1e-5);
        line.material.dashSize = dash; line.material.gapSize = dash * 0.7;   // about 40 dashes along the line, whatever its size
        group.add(line);
      }
      if (sketch.regions?.length && sketch.frame) {
        const shapes = sketch.regions.map(region => {
          const shape = new THREE.Shape(region.outer.map(([u, v]) => new THREE.Vector2(u, v)));
          shape.holes = region.holes.map(hole => new THREE.Path(hole.map(([u, v]) => new THREE.Vector2(u, v))));
          return shape;
        });
        const { origin, u, v, n } = sketch.frame, basis = new THREE.Matrix4().makeBasis(toScene(u), toScene(v), toScene(n)).setPosition(toScene(origin));
        const geometry = new THREE.ShapeGeometry(shapes, 24);
        geometry.applyMatrix4(basis);
        const fill = new THREE.Mesh(geometry, new THREE.MeshBasicMaterial({ color: COLOURS.fill, transparent: true, opacity: 0.16, side: THREE.DoubleSide, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1 }));
        fill.raycast = () => {}; fill.renderOrder = 4; fill.userData.sketch = sketch.name; fill.userData.profile = true;
        group.add(fill);
      }
      if (sketch.points?.length) {
        const dots = new THREE.Points(new THREE.BufferGeometry().setFromPoints(sketch.points.map(toScene)), new THREE.PointsMaterial({ color: colour, size: 6, sizeAttenuation: false }));
        dots.raycast = () => {}; dots.renderOrder = 6;
        group.add(dots);
      }
      for (const mark of sketch.dims || []) {
        const sprite = labelSprite(mark.text);
        sprite.position.copy(toScene(mark.at)); sprite.userData.sketch = sketch.name; sprite.userData.dimension = mark.text; sprite.userData.at = mark.at;
        sizeLabel(sprite);
        group.add(sprite);
      }
    }
    scene.add(group);
    wake();
  };
  const onOverlay = event => { if ((event.detail?.path || '') === (path() || '')) draw(event.detail.sketches || []); };
  window.addEventListener('mt-sketch-overlay', onOverlay);
  // Round 3 PF-055: the dimension labels can be picked. They are sprites drawn over everything (no depth test), so the hit is on screen:
  // the label's box round its projected middle. The listeners run in the capture phase on the canvas, before the view's own click (a
  // selection on pointerup), and take only a click that went down and up on the same label without moving.
  const element = renderer?.domElement;
  const labelAt = event => {
    if (!group || !element || getValues()['select.dimensions'] === false) return null;
    const rect = element.getBoundingClientRect(), camera = getCamera();
    if (!camera || !rect.width) return null;
    const labels = [];
    group.traverse(item => { if (item.userData.dimension && item.visible) labels.push(item); });
    return labelHit(labels.map(sprite => {
      const at = sprite.position.clone().project(camera);
      return { sprite, x: rect.left + (at.x + 1) / 2 * rect.width, y: rect.top + (1 - at.y) / 2 * rect.height, w: sprite.userData.px[0], h: sprite.userData.px[1], behind: at.z > 1 };
    }), event.clientX, event.clientY)?.sprite || null;
  };
  let downOn = null, hovering = false;
  const onDown = event => { downOn = event.button === 0 ? labelAt(event) : null; if (downOn) downOn.userData.from = [event.clientX, event.clientY]; };
  const onUp = event => {
    const label = downOn; downOn = null;
    if (!label || labelAt(event) !== label || Math.hypot(event.clientX - label.userData.from[0], event.clientY - label.userData.from[1]) > 4) return;
    event.stopImmediatePropagation(); event.preventDefault();
    window.dispatchEvent(new CustomEvent('mt-feature-dimensions', { detail: { module: label.userData.sketch, at: label.userData.at, dimension: label.userData.dimension } }));
  };
  const onMove = event => { if (event.buttons) return; const over = Boolean(labelAt(event)); if (over !== hovering) { hovering = over; element.style.cursor = over ? 'pointer' : ''; } };
  element?.addEventListener('pointerdown', onDown, true); element?.addEventListener('pointerup', onUp, true); element?.addEventListener('pointermove', onMove);
  const timer = window.setTimeout(() => window.dispatchEvent(new CustomEvent('mt-sketch-overlay-want', { detail: { path: path() || '' } })), 0);
  return {
    group: () => group,
    dispose() { window.clearTimeout(timer); window.removeEventListener('mt-sketch-overlay', onOverlay); element?.removeEventListener('pointerdown', onDown, true); element?.removeEventListener('pointerup', onUp, true); element?.removeEventListener('pointermove', onMove); clear(); },
  };
}

/** The label under a click (Round 3 PF-055): `labels` are { x, y, w, h, behind } on screen (the middle and the size in px); the nearest whose
 *  box holds the point, null for none. A label behind the camera is never hit. */
export function labelHit(labels, x, y) {
  let best = null, bestGap = Infinity;
  for (const label of labels) {
    if (label.behind || Math.abs(x - label.x) > label.w / 2 || Math.abs(y - label.y) > label.h / 2) continue;
    const gap = Math.hypot(x - label.x, y - label.y);
    if (gap < bestGap) { best = label; bestGap = gap; }
  }
  return best;
}
