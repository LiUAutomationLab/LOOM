// How welds are drawn (View options > Welds, graphics.welds): full beads, a line along the seam, or not at all. Only the view changes: the
// model, its mass and its lists keep the whole weld. A bead is any body with a Weld size; one that nobody painted, and every bead under
// Colour by feature or Colour by part, has the weld colour, so it reads as a weld and not as a piece of the part.
import * as THREE from 'three';
import { LineMaterial } from 'three/addons/lines/LineMaterial.js';
import { LineSegments2 } from 'three/addons/lines/LineSegments2.js';
import { LineSegmentsGeometry } from 'three/addons/lines/LineSegmentsGeometry.js';
import { scenePoint } from './sceneGeometry.js';

export const WELD_COLOUR = 0xe09e40;
export const isWeld = row => Boolean(row?.properties?.['Weld size']) && row.properties['Weld type'] !== 'surface';      // a glue layer is no weld

/** The colour the view gives a bead, or undefined for a body that is no weld or a weld painted by hand. `weld_plain` is the colour the bead
    had from its material when it was laid. */
export const weldColour = row => isWeld(row) && (!row.color || row.color === row.weld_plain) ? WELD_COLOUR : undefined;

export function seamSegments(row) {
  return (row?.weld_seam || []).flatMap(run => run.slice(1).flatMap((point, index) => [...scenePoint(run[index]), ...scenePoint(point)]));
}

function dropLine(mesh) {
  const line = mesh.userData.weldLine;
  if (!line) return;
  mesh.remove(line); line.geometry.dispose(); line.material.dispose();
  delete mesh.userData.weldLine;
}

/** Draw one body by the setting, after its visual style is set. A bead with no seam on record (a plug, a spot) stays a bead under 'line'. */
export function styleWeld(mesh, mode) {
  const row = mesh.userData.preview, weld = isWeld(row), edges = mesh.userData.edges;
  mesh.userData.weldColour = weldColour(row);
  const hidden = weld && mode === 'hidden', seam = weld && mode === 'line' ? seamSegments(row) : [];
  for (const object of [mesh, edges, edges?.userData.hiddenLines]) if (object) hidden ? object.layers.disable(0) : object.layers.enable(0);   // off the camera's layer: not drawn, not picked
  const key = seam.length ? `${mesh.userData.shapeVersion}|${seam[0]}|${seam[1]}|${seam[2]}|${seam.length}` : '';
  if (mesh.userData.weldLine?.userData.key !== key) dropLine(mesh);
  if (!seam.length) return;
  mesh.material.visible = false;       // the faces are gone but can still be picked
  if (edges) edges.visible = false;
  if (mesh.userData.stripes) mesh.userData.stripes.visible = false;
  if (!mesh.userData.weldLine) {
    const line = new LineSegments2(new LineSegmentsGeometry().setPositions(seam), new LineMaterial({ color: WELD_COLOUR, linewidth: 3 }));
    line.raycast = () => {}; line.userData.key = key; line.renderOrder = 1;
    mesh.add(line); mesh.userData.weldLine = line;
  }
}
