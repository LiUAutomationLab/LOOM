MT Sprocket {
  descriptor { version "0.1"; usage Template; }
  about { summary "Toothed sprocket or gear wheel with a bore, lying in the XZ plane with its axis along Y and extruded in +Y by its thickness. The outline is a real polygon: per tooth two tip points and one root valley, so teeth is limited to 6..42 (126 vertices). Typical roller-chain pitch radius is teeth x 0.0127 m / (2 pi). Use it for chainrings, cassette cogs, jockey wheels and timing pulleys. at (a click on a face of onSolid) lays it on that face instead: its centre at the click and its axis along the face's outward normal, standing out of the face by its thickness; cx, cy, cz are then not used."; useWhen "Insert a toothed sprocket or gear wheel with a bore, positioned in the XZ plane and extruded along Y."; }
  outputs {
    output Solid solid source steps.tagged.solid;
  }
  parameters {
    parameter Length cx default 0 m;
    parameter Length cy default 0 m;
    parameter Length cz default 0 m;
    parameter Integer teeth domain [6,60] default 12;
    parameter Length rootRadius domain [0.001 m,10 m] default 0.04 m;
    parameter Length tipRadius domain [0.001 m,10 m] default 0.044 m;
    parameter Length thickness domain [0.0001 m,10 m] default 0.002 m;
    parameter Length boreRadius domain [0.0005 m,10 m] default 0.01 m;
    parameter String material default "Steel";
    parameter String colour default "";
    parameter Angle turn default 0 deg;
    parameter Solid onSolid optional;
    parameter List<Point> at default [];
  }
  steps {
    let List<Point> outline = [];
    let Angle pitch = 360 deg / inputs.teeth;
    // A closed polygon holds at most 128 vertices: up to 42 teeth keep the flat-topped tooth (3 vertices), a bigger ring uses a pointed tooth (2 vertices)
    let Real flank = if inputs.teeth * 3 <= 128 then 0.14 else 0.0;
    for each i in range(inputs.teeth) {
      module Geometry.Points.PointXYZ tipA;
      module Geometry.Points.PointXYZ tipB;
      module Geometry.Points.PointXYZ valley;
      let Angle a0 = inputs.turn + i * pitch - flank * pitch;
      let Angle a1 = inputs.turn + i * pitch + flank * pitch;
      let Angle a2 = inputs.turn + i * pitch + 0.5 * pitch;
      tipA.x = inputs.cx + inputs.tipRadius * cos(a0);
      tipA.y = inputs.cy;
      tipA.z = inputs.cz + inputs.tipRadius * sin(a0);
      tipB.x = inputs.cx + inputs.tipRadius * cos(a1);
      tipB.y = inputs.cy;
      tipB.z = inputs.cz + inputs.tipRadius * sin(a1);
      valley.x = inputs.cx + inputs.rootRadius * cos(a2);
      valley.y = inputs.cy;
      valley.z = inputs.cz + inputs.rootRadius * sin(a2);
      append tipA.point to outline;
      if inputs.teeth * 3 <= 128 { append tipB.point to outline; }
      append valley.point to outline;
    }
    module Geometry.Points.PointXYZ origin;
    module Geometry.Planes.PlaneThroughPointNormal plane;
    module Geometry.Profiles.ClosedPolygonProfile toothed;
    module Geometry.Solids.ExtrudeClosedProfile blank;
    module Geometry.Points.PointXYZ boreA;
    module Geometry.Points.PointXYZ boreB;
    module Geometry.Curves.TwoPointLine boreAxis;
    module Geometry.Solids.Cylinder bore;
    module Geometry.Boolean.BooleanDifference bored;
    module Geometry.Operations.AssignMaterial tagged;
    origin.x = inputs.cx; origin.y = inputs.cy; origin.z = inputs.cz;
    plane.point = origin.point;
    plane.nx = 0;
    plane.ny = 1;
    plane.nz = 0;
    toothed.points = outline;
    blank.profile = toothed.profile; blank.plane = plane.plane; blank.distance = inputs.thickness;
    boreA.x = inputs.cx; boreA.y = inputs.cy - 0.001 m; boreA.z = inputs.cz;
    boreB.x = inputs.cx; boreB.y = inputs.cy + inputs.thickness + 0.001 m; boreB.z = inputs.cz;
    boreAxis.startPoint = boreA.point; boreAxis.endPoint = boreB.point;
    bore.axis = boreAxis.line; bore.radius = inputs.boreRadius;
    bored.target = blank.solid; bored.tool = bore.solid;
    // Tool guide TG-026 (2026-12-09): a click on a face lays the sprocket on it: turned a quarter about the X line through the centre (its axis
    // +Y becomes +Z), then carried by FaceFrame so the centre sits at the click and the axis runs along the face normal. No click: as before.
    let List<Solid> laid = [];
    if count(inputs.at) > 0 {
      module Geometry.Points.PointXYZ turnA; module Geometry.Points.PointXYZ turnB;
      turnA.x = inputs.cx; turnA.y = inputs.cy; turnA.z = inputs.cz;
      turnB.x = inputs.cx + 1 m; turnB.y = inputs.cy; turnB.z = inputs.cz;
      module Geometry.Curves.TwoPointLine turnAxis;
      turnAxis.startPoint = turnA.point; turnAxis.endPoint = turnB.point;
      module Geometry.Operations.RotateSolid upright;
      upright.solid = bored.solid; upright.axis = turnAxis.line; upright.angle = 90 deg;
      module Geometry.Operations.FaceFrame onFace;
      onFace.solid = upright.solid; onFace.part = inputs.onSolid; onFace.at = inputs.at;
      onFace.x = inputs.cx; onFace.y = inputs.cy; onFace.z = inputs.cz;
      append onFace.solid to laid;
    } else {
      append bored.solid to laid;
    }
    tagged.solid = laid[0]; tagged.material = inputs.material; tagged.colour = inputs.colour;
  }
}
