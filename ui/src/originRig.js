// The built-in origin of the 3D view, drawn at one constant size on screen whatever the zoom: three corner tiles (the XY, XZ and YZ
// planes), three axes with letters and dashed negative halves, and a ring-and-dot marker with an "O". It is built in pixel units; the
// caller scales the whole group by the size of a pixel at the origin every frame.
//
// A solid in front of it hides it (the user, 2026-12-23), except while a dialog field or a sketch asks for one of its items.
//
// Scene axes are Y up: model X is scene x, model Y is scene -z and model Z is scene y.
const RED = 0xe5604f, GREEN = 0x43b36f, BLUE = 0x3d86dc, AMBER = 0xe0a63a;
const AXIS_LENGTH = 95, TILE = 44, MARKER = 44;
export const CHOOSING_SCALE = 4;   // the tiles while a sketch asks for a plane: 176 px
const AXES = [
  { id: 'X', setting: 'graphics.axisX', dir: [1, 0, 0], color: RED },
  { id: 'Y', setting: 'graphics.axisY', dir: [0, 0, -1], color: GREEN },
  { id: 'Z', setting: 'graphics.axisZ', dir: [0, 1, 0], color: BLUE },
];
const TILES = [   // corners in scene axes, starting at the origin
  { id: 'XY', setting: 'graphics.planeXY', color: BLUE, corners: [[0, 0, 0], [TILE, 0, 0], [TILE, 0, -TILE], [0, 0, -TILE]], centre: [0.62, 0, -0.58] },
  { id: 'XZ', setting: 'graphics.planeXZ', color: GREEN, corners: [[0, 0, 0], [TILE, 0, 0], [TILE, TILE, 0], [0, TILE, 0]], centre: [0.62, 0.58, 0] },
  { id: 'YZ', setting: 'graphics.planeYZ', color: RED, corners: [[0, 0, 0], [0, 0, -TILE], [0, TILE, -TILE], [0, TILE, 0]], centre: [0, 0.58, -0.62] },
];

const hex = number => `#${number.toString(16).padStart(6, '0')}`;

function labelTexture(THREE, text, color, size = 64, weight = 600) {
  const canvas = document.createElement('canvas'); canvas.width = canvas.height = size;
  const g = canvas.getContext('2d');
  g.font = `${weight} ${Math.round(size * 0.62)}px system-ui, -apple-system, "Segoe UI", sans-serif`;
  g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillStyle = hex(color);
  g.fillText(text, size / 2, size / 2 + size * 0.04);
  const texture = new THREE.CanvasTexture(canvas); texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
}

function markerTexture(THREE, pulsing) {   // ring, dot, "O"; the pulsing one adds a dashed halo
  const size = 128, canvas = document.createElement('canvas'); canvas.width = canvas.height = size;
  const g = canvas.getContext('2d'), c = size / 2, scale = size / MARKER;   // canvas pixels per screen pixel
  if (pulsing) { g.strokeStyle = hex(AMBER); g.globalAlpha = 0.65; g.lineWidth = 1.5 * scale; g.setLineDash([3 * scale, 3 * scale]); g.beginPath(); g.arc(c, c, 14 * scale, 0, Math.PI * 2); g.stroke(); g.setLineDash([]); g.globalAlpha = 1; }
  const ring = (pulsing ? 8 : 6) * scale;
  g.fillStyle = '#262b36'; g.beginPath(); g.arc(c, c, ring, 0, Math.PI * 2); g.fill();
  g.strokeStyle = hex(AMBER); g.lineWidth = 2 * scale; g.beginPath(); g.arc(c, c, ring, 0, Math.PI * 2); g.stroke();
  g.fillStyle = hex(AMBER); g.beginPath(); g.arc(c, c, 2.4 * scale, 0, Math.PI * 2); g.fill();
  g.font = `600 ${11 * scale}px system-ui, -apple-system, "Segoe UI", sans-serif`; g.textAlign = 'center'; g.textBaseline = 'middle';
  g.fillText('O', c - 13 * scale, c - 10 * scale);
  const texture = new THREE.CanvasTexture(canvas); texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
}

export function createOriginRig(THREE) {
  const group = new THREE.Group(); group.name = 'origin-rig';
  const up = new THREE.Vector3(0, 1, 0);
  const spriteFor = (texture, pixels) => {
    const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: texture, transparent: true, depthWrite: false }));
    sprite.scale.set(pixels, pixels, 1); sprite.renderOrder = 6; return sprite;
  };
  // Axes: a solid positive half (a thin cylinder, so it can be thick), a dashed faint negative half, a handle and a letter.
  const axes = AXES.map(axis => {
    const dir = new THREE.Vector3(...axis.dir), material = new THREE.MeshBasicMaterial({ color: axis.color, transparent: true, depthWrite: false });
    const bar = new THREE.Mesh(new THREE.CylinderGeometry(1, 1, 1, 8), material);
    bar.position.copy(dir).multiplyScalar(AXIS_LENGTH / 2); bar.quaternion.setFromUnitVectors(up, dir); bar.renderOrder = 4;
    const negative = new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(), dir.clone().multiplyScalar(-AXIS_LENGTH * 0.8)]),
      new THREE.LineDashedMaterial({ color: axis.color, transparent: true, opacity: 0.3, dashSize: 3, gapSize: 4, depthWrite: false }));
    negative.computeLineDistances(); negative.renderOrder = 3; negative.raycast = () => {};
    const handle = new THREE.Mesh(new THREE.SphereGeometry(6, 12, 8), new THREE.MeshBasicMaterial({ color: axis.color, transparent: true, depthWrite: false }));
    handle.position.copy(dir).multiplyScalar(AXIS_LENGTH); handle.renderOrder = 5; handle.visible = false;
    const letter = spriteFor(labelTexture(THREE, axis.id, axis.color), 18); letter.position.copy(dir).multiplyScalar(AXIS_LENGTH + 15); letter.raycast = () => {};
    const unit = new THREE.Group(); unit.add(bar, negative, handle, letter); group.add(unit);
    bar.userData.pick = handle.userData.pick = `Origin.${axis.id}`;
    return { ...axis, unit, bar, handle, material, negative, letter };
  });
  // Tiles: a faint fill and an outline in the colour of the axis the plane faces, with a small label.
  const tiles = TILES.map(tile => {
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute('position', new THREE.Float32BufferAttribute(tile.corners.flat(), 3)); geometry.setIndex([0, 1, 2, 0, 2, 3]);
    const fill = new THREE.Mesh(geometry, new THREE.MeshBasicMaterial({ color: tile.color, transparent: true, opacity: 0.06, side: THREE.DoubleSide, depthWrite: false }));
    fill.renderOrder = -1; fill.userData.sketchPlane = tile.id; fill.userData.pick = `Origin.${tile.id}`;
    const edge = geometry.clone(); edge.setIndex(null);   // the four corners in turn: the fill's triangles would draw a diagonal
    const outline = new THREE.LineLoop(edge, new THREE.LineBasicMaterial({ color: tile.color, transparent: true, opacity: 0.45, depthWrite: false })); outline.raycast = () => {}; outline.renderOrder = 2;
    const label = spriteFor(labelTexture(THREE, tile.id, tile.color), 17);
    label.position.set(...tile.centre.map(part => part * TILE)); label.raycast = () => {};
    const unit = new THREE.Group(); unit.add(fill, outline, label); group.add(unit);
    return { ...tile, unit, fill, outline, label };
  });
  const normal = markerTexture(THREE, false), pulsing = markerTexture(THREE, true);
  const marker = spriteFor(normal, MARKER); marker.renderOrder = 7; marker.material.depthTest = false; marker.userData.pick = 'Origin.O'; group.add(marker);

  let want = null, hover = null, visible = {}, selected = null, choosing = false;   // choosing: a sketch is asking for a plane
  // quiet: the file has bodies. The origin is drawn faint there unless something asks for it (the user, 2026-12-11: 'too visible when a part is there')
  let quiet = false;
  // covered: a solid stands in front of the origin point. The flat ring is shown or hidden whole: tested pixel by pixel, a face through the
  // origin would cut it in half.
  let covered = false;
  const over = (material, onTop) => { material.depthTest = !onTop; };   // drawn over the solids, or hidden by them
  const apply = () => {
    const planeWanted = want === 'Plane' || choosing, lineWanted = want === 'Line', pointWanted = want === 'Point';
    const asked = !!want || choosing;   // something asks for an origin item: all of it shows through the solids
    const masterAxes = visible['graphics.axes'] !== false;
    axes.forEach(axis => {
      axis.unit.visible = masterAxes && visible[axis.setting] !== false;
      const radius = lineWanted ? 2.4 : 1.1;
      axis.bar.scale.set(radius, AXIS_LENGTH, radius);
      const hush = quiet && !want && !choosing;
      axis.material.opacity = lineWanted ? 1 : planeWanted || pointWanted ? 0.45 : hush ? 0.28 : 0.95;
      axis.negative.material.opacity = hush ? 0.1 : 0.3;
      axis.letter.material.opacity = hush ? 0.35 : 1;
      axis.handle.visible = lineWanted;
      for (const part of [axis.bar, axis.negative, axis.handle, axis.letter]) over(part.material, asked);
    });
    tiles.forEach(tile => {
      const chosen = selected === tile.id, shown = visible[tile.setting] === true || planeWanted || chosen;   // off unless asked for: a sketch, a dialog field or a click chose it
      tile.unit.visible = shown;
      // Live check 2026-12-09 (SK-044): 44 px tiles at the origin hid behind the docked plane chooser; asked for by a sketch they are
      // drawn CHOOSING_SCALE times bigger, so there is a plane to see and click beside the panel
      const size = choosing ? CHOOSING_SCALE : 1; tile.fill.scale.setScalar(size); tile.outline.scale.setScalar(size); tile.label.position.set(...tile.centre.map(part => part * TILE * size));
      const hot = hover === tile.fill;
      tile.fill.material.opacity = planeWanted ? (hot ? 0.4 : 0.22) : chosen ? 0.3 : hot ? 0.2 : lineWanted ? 0.02 : 0.06;
      tile.outline.material.opacity = planeWanted || chosen ? 0.95 : lineWanted ? 0.2 : 0.45;
      tile.label.material.opacity = chosen ? 1 : lineWanted ? 0.3 : 0.75;
      // Audit SK-044 (2026-12-08): while a plane is asked for, the tiles are drawn over the bodies: the origin sits inside most parts, where
      // the solid hid them and 'click a lit-up plane' showed nothing to click. A selected plane shows through too.
      const onTop = planeWanted || chosen;
      for (const part of [tile.fill, tile.outline, tile.label]) over(part.material, onTop);
      tile.fill.renderOrder = onTop ? 5 : -1; tile.outline.renderOrder = onTop ? 6 : 2;
      tile.outline.material.needsUpdate = true;
    });
    marker.visible = (visible['graphics.origin'] !== false && (asked || !covered)) || pointWanted;
    marker.material.map = pointWanted ? pulsing : normal; marker.material.opacity = quiet && !want && !choosing ? 0.4 : 1; marker.material.needsUpdate = true;
  };
  apply();
  return {
    group,
    planes: tiles.map(tile => tile.fill),
    setValues(values) { visible = values; apply(); },
    setQuiet(value) { if (!!value !== quiet) { quiet = !!value; apply(); } },
    setCovered(value) { if (!!value !== covered) { covered = !!value; apply(); } },
    setWant(type) { const next = ['Plane', 'Line', 'Point'].includes(type) ? type : null; if (next !== want) { want = next; apply(); } },
    get want() { return want; },
    setChoosing(active) { if (!!active !== choosing) { choosing = !!active; apply(); } },
    setSelected(plane) { const next = plane || null; if (next !== selected) { selected = next; apply(); } },
    get selected() { return selected; },
    setHover(mesh) { if (mesh !== hover) { hover = mesh; apply(); } },
    // Size of one screen pixel at the origin, in scene units: the rig is built in pixels.
    scaleTo(unitsPerPixel) { group.scale.setScalar(unitsPerPixel); group.updateMatrixWorld(true); },
    // What the wanted kind of input would take from a click: the name to write (`Origin.XY`, `Origin.Z`, `Origin.O`) or null.
    pick(raycaster) {
      if (!want) return null;
      const objects = want === 'Plane' ? tiles.map(tile => tile.fill) : want === 'Line' ? axes.flatMap(axis => [axis.handle, axis.bar]) : [marker];
      const hit = raycaster.intersectObjects(objects.filter(item => item.visible && item.parent.visible !== false), false)[0];
      return hit?.object.userData.pick || null;
    },
    dispose() { group.traverse(item => { item.geometry?.dispose?.(); item.material?.map?.dispose?.(); item.material?.dispose?.(); }); },
  };
}
