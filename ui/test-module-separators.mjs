import assert from 'node:assert/strict';
import test from 'node:test';
import { moduleSeparatorLines } from './src/mtIntelligence.js';
import { indexSource } from './src/mtSymbols.js';

const marked = text => { const rows = text.split('\n'), index = indexSource(text); return moduleSeparatorLines(index, rows.length, n => rows[n] ?? '').map(line => rows[line].trim()); };

test('a line goes above each module block, not under the section opening', () => {
  const text = `MT Box {
  algorithm {
    module Geometry.Sketches.Sketch sketch1;
    sketch1.plane = plane_xy.plane;
    module Geometry.Solids.ExtrudeClosedProfile extrude1;
    extrude1.profile = sketch1.profile;
    extrude1.distance = 28 mm;
    module Geometry.Planes.OffsetPlane plane1;
    plane1.plane = plane_xz.plane;

    module Geometry.Sketches.Sketch sketch2;
    sketch2.plane = plane1.plane;
  }
}`;
  assert.deepEqual(marked(text), ['module Geometry.Solids.ExtrudeClosedProfile extrude1;', 'module Geometry.Planes.OffsetPlane plane1;', 'module Geometry.Sketches.Sketch sketch2;']);
});

test('runs of one-line modules get no stripes, but a block after them still gets its line', () => {
  const text = `MT Bike {
  algorithm {
    let Length az = inputs.wheelR;
    module Geometry.Points.PointXYZ hubFrame; hubFrame.x = 0 m; hubFrame.z = 0 m;
    module Geometry.Points.PointXYZ rearAxle; rearAxle.x = 0 m;
    module Geometry.Assembly.MateSolids rearMate;
    rearMate.parts = rearWheel.parts;
    rearMate.frame = rearAxle.point;
  }
}`;
  assert.deepEqual(marked(text), ['module Geometry.Assembly.MateSolids rearMate;']);
});

test('where a "Tool ×3" group header starts, no second line is drawn', () => {
  const text = `MT Plate {
  algorithm {
    module Geometry.Solids.Box base;
    base.size = 1 m;
    module Hardware.IsoHole h1;
    h1.d = 5 mm;
    module Hardware.IsoHole h2;
    h2.d = 5 mm;
    module Hardware.IsoHole h3;
    h3.d = 5 mm;
  }
}`;
  assert.deepEqual(marked(text), ['module Hardware.IsoHole h2;', 'module Hardware.IsoHole h3;']);
});

test('the line goes above the comments that belong to a module, not between them', () => {
  const text = `MT Box {
  algorithm {
    module Geometry.Solids.Box base;
    base.size = 1 m;

    // the lid, hinged at the back
    // (opens with lidAngle)
    module Geometry.Solids.Box lid;
    lid.size = 1 m;
  }
}`;
  assert.deepEqual(marked(text), ['// the lid, hinged at the back']);
});
