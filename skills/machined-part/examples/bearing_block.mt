// expected volume: 44069.7 mm3
// Volume = 70*40*20 - pi*11^2*20 (bore) - 20*20*2 (relief) - 2*(pi*3.3^2*33.5 + pi*5.5^2*6.5) (M6 counterbores, 6.6 clearance, 11 x 6.5 counterbore) = 44069.7 mm3.
MT BearingBlock {
  descriptor { usage Template; }
  naturalLanguage { summary "Skill example (machined-part): a bearing block machined from bar. The side profile with the bearing bore is sketched once and extruded both ways from the mid plane; a relief pocket is cut from the underside; two counterbored M6 holes are one hole series at sketched centres; the bore edges are chamfered last."; }
  methodSignature {
    values configuration;
    output Solid solid source algorithm.block.solid;
  }
  configuration {
    parameter Length length domain [0.02 m,0.5 m] default 70 mm;
    parameter Length height domain [0.01 m,0.5 m] default 40 mm;
    parameter Length thickness domain [0.005 m,0.2 m] default 20 mm;
    parameter Length boreDiameter domain [0.003 m,0.3 m] default 22 mm;
    parameter Length boreHeight domain [0.005 m,0.5 m] default 24 mm;
    parameter Length boltSpacing domain [0.01 m,0.5 m] default 50 mm;
    parameter Length reliefWidth domain [0.002 m,0.3 m] default 20 mm;
    parameter Length reliefDepth domain [0.0005 m,0.05 m] default 2 mm;
  }
  algorithm {
    // Base feature: the side profile with the bore, sketched on the mid plane and extruded both ways
    module Geometry.Planes.StandardPlane midPlane;
    midPlane.orientation = "XZ";
    module Geometry.Sketches.Sketch sideProfile;
    sideProfile.plane = midPlane.plane;
    sideProfile.entities = [
      "point a -0.035 0", "point b 0.035 0", "point c 0.035 0.04", "point d -0.035 0.04",
      "line l1 a b", "line l2 b c", "line l3 c d", "line l4 d a",
      "horizontal l1", "vertical l2", "horizontal l3", "vertical l4", "midpoint O l1",
      "dim dx a b #0", "dim dy b c #1",
      "point boreCentre 0 0.024", "circle bore boreCentre 11mm", "dim diameter bore #2", "dim dx O boreCentre 0mm", "dim dy O boreCentre #3"
    ];
    sideProfile.dimensions = [inputs.length, inputs.height, inputs.boreDiameter, inputs.boreHeight];
    module Geometry.Solids.ExtrudeSymmetric body;
    body.profile = sideProfile.profile; body.plane = sideProfile.plane; body.distance = inputs.thickness;

    // Relief pocket across the underside, so the block sits on its two feet
    module Geometry.Planes.StandardPlane underside;
    underside.orientation = "XY";
    module Geometry.Sketches.Sketch reliefOutline;
    reliefOutline.plane = underside.plane;
    reliefOutline.entities = ["rectangle relief centre O #0 #1"];
    reliefOutline.dimensions = [inputs.reliefWidth, inputs.thickness + 2 mm];
    module Geometry.Operations.ExtrudeCut relieved;
    relieved.solid = body.solid; relieved.profile = reliefOutline.profile; relieved.plane = reliefOutline.plane; relieved.distance = inputs.reliefDepth;

    // Two counterbored M6 holes from the top face, one hole series at sketched centres
    module Geometry.Planes.OffsetPlane topFace;
    topFace.plane = underside.plane; topFace.distance = inputs.height;
    module Geometry.Sketches.Sketch boltCentres;
    boltCentres.plane = topFace.plane;
    boltCentres.entities = ["point h1 0.025 0", "point h2 -0.025 0", "dim dx O h1 #0", "dim dx h2 O #0", "dim dy O h1 0mm", "dim dy O h2 0mm"];
    boltCentres.dimensions = [inputs.boltSpacing / 2];
    module Geometry.Sketches.SketchPoints boltPoints;
    boltPoints.plane = boltCentres.plane;
    module Geometry.Hardware.IsoHoleSeries block;
    block.solid = relieved.solid; block.at = boltPoints.points; block.size = "M6"; block.kind = "counterbore";
  }
}
