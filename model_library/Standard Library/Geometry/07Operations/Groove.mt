MT Groove {
  descriptor { version "0.2"; usage Template; }
  naturalLanguage { summary "A groove: a thin rectangular channel cut down (-Z) into a flat face around a rectangle, the slot a Lip on the mating part fits into. x, y, z is the lower-left corner of the outer rectangle on the face; sizeX and sizeY are its outer size; wall is the channel width and depth how deep it goes. Make it a little wider than the Lip wall (about 0.1 to 0.2 mm each side) so the parts fit: clearance does that for you, widening the channel by that much on each side of the given wall (give the Lip's own rectangle and wall). side outside, as on Lip, puts the channel outside the rectangle. at (a click on any face of the solid) cuts the groove into that face instead, the click the middle of the rectangle, square to the face (spin turns the rectangle about the normal); x, y, z are then not used."; useWhen "Cut a rectangular channel into a flat face to receive a Lip from a mating part."; }
  methodSignature {
    value Solid solid source configuration.solid;
    value Length x source configuration.x;
    value Length y source configuration.y;
    value Length z source configuration.z;
    values configuration;
    output Solid solid source algorithm.placed.solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Length x default 0 m; parameter Length y default 0 m; parameter Length z default 0 m;
    parameter Length sizeX domain [0.0001 m,100 m] default 30 mm;
    parameter Length sizeY domain [0.0001 m,100 m] default 20 mm;
    parameter Length wall domain [0.0001 m,10 m] default 1.4 mm;
    parameter Length depth domain [0.0001 m,10 m] default 2 mm;
    parameter Length clearance domain [0 m,0.01 m] default 0 m;
    parameter String side domain ["inside", "outside"] default "inside";
    parameter List<Point> at default [];
    parameter Angle spin domain [-360 deg,360 deg] default 0 deg;
  }
  algorithm {
    // Tool guide TG-151/152 (2026-12-09): a click on a face places it there, as Boss and Snap hook do: the part is brought into a frame where the
    // face is +Z with the rectangle's middle at the click, the ring is made as on a +Z face, and the result is carried back. No click: unchanged.
    module Geometry.Operations.FaceFrame local;
    local.solid = inputs.solid;
    local.at = inputs.at;
    local.x = inputs.x + inputs.sizeX / 2;
    local.y = inputs.y + inputs.sizeY / 2;
    local.z = inputs.z;
    local.spin = inputs.spin;
    local.inverse = true;
    let List<Solid> rings = [];
    if inputs.side == "outside" {
      module Geometry.Points.PointXYZ outerCorner; module Geometry.Points.PointXYZ innerCorner;
      outerCorner.x = inputs.x - inputs.wall - inputs.clearance;
      outerCorner.y = inputs.y - inputs.wall - inputs.clearance;
      outerCorner.z = inputs.z - inputs.depth;
      innerCorner.x = inputs.x - inputs.wall - inputs.clearance + (inputs.wall + inputs.clearance * 2);
      innerCorner.y = inputs.y - inputs.wall - inputs.clearance + (inputs.wall + inputs.clearance * 2);
      innerCorner.z = inputs.z - inputs.depth * 1.1;
      module Geometry.Solids.Box outer;
      outer.corner = outerCorner.point;
      outer.sizeX = inputs.sizeX + inputs.wall * 2 + inputs.clearance * 2;
      outer.sizeY = inputs.sizeY + inputs.wall * 2 + inputs.clearance * 2;
      outer.sizeZ = inputs.depth * 1.1;
      module Geometry.Solids.Box inner;
      inner.corner = innerCorner.point;
      inner.sizeX = inputs.sizeX + inputs.wall * 2 + inputs.clearance * 2 - (inputs.wall + inputs.clearance * 2) * 2;
      inner.sizeY = inputs.sizeY + inputs.wall * 2 + inputs.clearance * 2 - (inputs.wall + inputs.clearance * 2) * 2;
      inner.sizeZ = inputs.depth * 1.3;
      module Geometry.Boolean.BooleanDifference ring;
      ring.target = outer.solid; ring.tool = inner.solid;
      append ring.solid to rings;
    } else {
      module Geometry.Points.PointXYZ outerCorner; module Geometry.Points.PointXYZ innerCorner;
      outerCorner.x = inputs.x - inputs.clearance;
      outerCorner.y = inputs.y - inputs.clearance;
      outerCorner.z = inputs.z - inputs.depth;
      innerCorner.x = inputs.x - inputs.clearance + (inputs.wall + inputs.clearance * 2);
      innerCorner.y = inputs.y - inputs.clearance + (inputs.wall + inputs.clearance * 2);
      innerCorner.z = inputs.z - inputs.depth * 1.1;
      module Geometry.Solids.Box outer;
      outer.corner = outerCorner.point;
      outer.sizeX = inputs.sizeX + inputs.clearance * 2;
      outer.sizeY = inputs.sizeY + inputs.clearance * 2;
      outer.sizeZ = inputs.depth * 1.1;
      module Geometry.Solids.Box inner;
      inner.corner = innerCorner.point;
      inner.sizeX = inputs.sizeX + inputs.clearance * 2 - (inputs.wall + inputs.clearance * 2) * 2;
      inner.sizeY = inputs.sizeY + inputs.clearance * 2 - (inputs.wall + inputs.clearance * 2) * 2;
      inner.sizeZ = inputs.depth * 1.3;
      module Geometry.Boolean.BooleanDifference ring;
      ring.target = outer.solid; ring.tool = inner.solid;
      append ring.solid to rings;
    }
    module Geometry.Boolean.BooleanDifference cut;
    cut.target = local.solid; cut.tool = rings[0];
    module Geometry.Operations.FaceFrame placed;
    placed.solid = cut.solid;
    placed.part = inputs.solid;
    placed.at = inputs.at;
    placed.x = inputs.x + inputs.sizeX / 2;
    placed.y = inputs.y + inputs.sizeY / 2;
    placed.z = inputs.z;
    placed.spin = inputs.spin;
  }
}
