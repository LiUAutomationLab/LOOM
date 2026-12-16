MT Stud {
  // A large stud bolt. The standard catalogue stops at M20; a casing this size needs M24 to M64, so the stud is drawn here.
  descriptor { role Part; version "0.1"; usage Template; }

  about { summary "Stud bolt with a hexagon nut at one or both ends, drawn at the size of its thread (no thread form). The grip starts at the point (x, y, z) and runs along +X or +Z; a stud without an end nut goes tapped deep into the last part. Nut sizes follow ISO 4032 proportions: 1.5 d across flats, 0.8 d high."; }

  outputs {
    output Solid solid source steps.stud.solid;
  }

  parameters {
    parameter Length diameter domain [10 mm,120 mm] default 30 mm;
    parameter Length grip domain [5 mm,3 m] default 90 mm;
    parameter String along domain ["X", "Z"] default "X";
    parameter Boolean endNut default true;
    parameter Length x default 0 m; parameter Length y default 0 m; parameter Length z default 0 m;
  }

  steps {
    let Length nut = inputs.diameter * 0.8;
    let Length past = nut + inputs.diameter * 0.2;
    let Length tail = if inputs.endNut then past else inputs.diameter * 1.2;
    let Real ax = if inputs.along == "X" then 1 else 0;
    module Geometry.Points.PointXYZ foot(x: inputs.x - past * ax, y: inputs.y, z: inputs.z - past * (1 - ax));
    module Geometry.Solids.CylinderAt shank(base: foot.point, direction: inputs.along, height: inputs.grip + past + tail, radius: inputs.diameter / 2);
    module Geometry.Planes.StandardPlane square;
    square.orientation = if inputs.along == "X" then "YZ" else "XY";
    // one hexagon, at the start of the grip, for both nuts
    module Geometry.Points.PointXYZ start(x: inputs.x, y: inputs.y, z: inputs.z);
    module Geometry.Planes.PlaneThroughPoint seat(referencePlane: square.plane, point: start.point);
    module Geometry.Sketches.Sketch hex(plane: seat.plane, entities: ["point c 0 0 fixed", "polygon nut c 6 #0"], dimensions: [inputs.diameter * 0.866]);
    module Geometry.Solids.ExtrudeClosedProfile nutA(profile: hex.profile, plane: seat.plane, startOffset: 0 m - nut, distance: nut);
    let List<Solid> nuts = [];
    if inputs.endNut {
      module Geometry.Solids.ExtrudeClosedProfile nutB(profile: hex.profile, plane: seat.plane, startOffset: inputs.grip, distance: nut);
      append nutB.solid to nuts;
    }
    module Geometry.Boolean.BooleanUnion joined(target: shank.solid, tool: nutA.solid, tools: nuts);
    module Geometry.Operations.AssignMaterial stud(solid: joined.solid, material: "Steel 4140", colour: "#4b4f55");
  }
}
