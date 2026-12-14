MT Lip {
  descriptor { version "0.2"; usage Template; }
  naturalLanguage { summary "A lip: a thin rectangular wall standing up (+Z) from a flat face around a rectangle, the tongue of a tongue-and-groove joint between a lid and a case, or a raised rim. x, y, z is the lower-left corner of the outer rectangle on the face; sizeX and sizeY are its outer size; wall is the wall thickness and height how far it stands. The wall starts 1% of its height inside the part so no coplanar faces remain. The mating part gets a Groove of the same rectangle, a little wider. side inside (the default) keeps the wall inside the rectangle; outside puts it outside, so the rectangle is the inside of the lip (the rim of a shelled case: the lip stands on the inner edge of the wall). at (a click on any face of the solid) stands the lip on that face instead, the click the middle of the rectangle, along the face's outward normal (spin turns the rectangle about the normal); x, y, z are then not used."; useWhen "Add a raised rectangular rim to a flat face to mate with a Groove on a lid or case."; }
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
    parameter Length wall domain [0.0001 m,10 m] default 1.2 mm;
    parameter Length height domain [0.0001 m,10 m] default 2 mm;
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
      outerCorner.x = inputs.x - inputs.wall;
      outerCorner.y = inputs.y - inputs.wall;
      outerCorner.z = inputs.z - inputs.height * 0.01;
      innerCorner.x = inputs.x - inputs.wall + inputs.wall;
      innerCorner.y = inputs.y - inputs.wall + inputs.wall;
      innerCorner.z = inputs.z - inputs.height * 0.1;
      module Geometry.Solids.Box outer;
      outer.corner = outerCorner.point;
      outer.sizeX = inputs.sizeX + inputs.wall * 2;
      outer.sizeY = inputs.sizeY + inputs.wall * 2;
      outer.sizeZ = inputs.height * 1.01;
      module Geometry.Solids.Box inner;
      inner.corner = innerCorner.point;
      inner.sizeX = inputs.sizeX + inputs.wall * 2 - inputs.wall * 2;
      inner.sizeY = inputs.sizeY + inputs.wall * 2 - inputs.wall * 2;
      inner.sizeZ = inputs.height * 1.2;
      module Geometry.Boolean.BooleanDifference ring;
      ring.target = outer.solid; ring.tool = inner.solid;
      append ring.solid to rings;
    } else {
      module Geometry.Points.PointXYZ outerCorner; module Geometry.Points.PointXYZ innerCorner;
      outerCorner.x = inputs.x; outerCorner.y = inputs.y; outerCorner.z = inputs.z - inputs.height * 0.01;
      innerCorner.x = inputs.x + inputs.wall;
      innerCorner.y = inputs.y + inputs.wall;
      innerCorner.z = inputs.z - inputs.height * 0.1;
      module Geometry.Solids.Box outer;
      outer.corner = outerCorner.point;
      outer.sizeX = inputs.sizeX;
      outer.sizeY = inputs.sizeY;
      outer.sizeZ = inputs.height * 1.01;
      module Geometry.Solids.Box inner;
      inner.corner = innerCorner.point;
      inner.sizeX = inputs.sizeX - inputs.wall * 2;
      inner.sizeY = inputs.sizeY - inputs.wall * 2;
      inner.sizeZ = inputs.height * 1.2;
      module Geometry.Boolean.BooleanDifference ring;
      ring.target = outer.solid; ring.tool = inner.solid;
      append ring.solid to rings;
    }
    module Geometry.Boolean.BooleanUnion joined;
    joined.target = local.solid; joined.tool = rings[0];
    module Geometry.Operations.FaceFrame placed;
    placed.solid = joined.solid;
    placed.part = inputs.solid;
    placed.at = inputs.at;
    placed.x = inputs.x + inputs.sizeX / 2;
    placed.y = inputs.y + inputs.sizeY / 2;
    placed.z = inputs.z;
    placed.spin = inputs.spin;
  }
}
