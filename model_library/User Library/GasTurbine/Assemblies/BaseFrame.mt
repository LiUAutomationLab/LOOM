MT BaseFrame {
  descriptor { role Assembly; version "0.1"; usage Template; }
  about { summary "Base frame of the GasTurbine: two long I-beams, six cross beams, two front columns under the paws of the inlet casing and two rear columns under the paws of the combustor casing, on the floor 1.9 m under the machine axis."; }
  outputs { output List<Solid> members source steps.members; }
  parameters {
    parameter Length floor domain [1300 mm,3000 mm] default 1900 mm;        // depth of the floor under the machine axis
    parameter Length beamHeight domain [200 mm,900 mm] default 500 mm;
    parameter Length beamWidth domain [150 mm,500 mm] default 300 mm;
    parameter Length beamY domain [700 mm,1600 mm] default 1230 mm;
    parameter Length front default -1000 mm;
    parameter Length back default 5600 mm;
    parameter Length frontPawY default 860 mm;
    parameter String colour default "#2f4a63";
  }
  steps {
    let List<Solid> members = [];
    let Length bottom = 0 m - inputs.floor;
    let Length top = bottom + inputs.beamHeight;
    let Length flange = 28 mm;
    let Length web = 15 mm;
    let Length w = inputs.beamWidth / 2;
    module Geometry.Planes.StandardPlane crossPlane(orientation: "YZ");
    module Geometry.Planes.OffsetPlane frontPlane(plane: crossPlane.plane, distance: inputs.front);
    for each side in [1, -1] {
      let Length y = side * inputs.beamY;
      let List<Point> corners = [];
      for each n in range(12) {
        let Length u = [0 m - w, w, w, web / 2, web / 2, w, w, 0 m - w, 0 m - w, 0 m - web / 2, 0 m - web / 2, 0 m - w][n];
        let Length v = [bottom, bottom, bottom + flange, bottom + flange, top - flange, top - flange, top, top, top - flange, top - flange, bottom + flange, bottom + flange][n];
        module Geometry.Points.PointXYZ corner(x: inputs.front, y: y + u, z: v);
        append corner.point to corners;
      }
      module Geometry.Profiles.ClosedPolygonProfile section(points: corners);
      module Geometry.Solids.ExtrudeClosedProfile beam(profile: section.profile, plane: frontPlane.plane, distance: inputs.back - inputs.front);
      module Geometry.Assembly.Component beamPart(solids: [beam.solid], name: "Long beam", parent: "Base frame", material: "Steel S355", colour: inputs.colour, grounded: true);
      append beamPart.parts[0] to members;
    }
    // cross beams between the webs of the long beams
    let Length inside = inputs.beamY - web / 2;
    for each k in range(6) {
      let Length x = if k == 1 then -100 mm else (if k == 3 then 2440 mm else inputs.front + 120 mm + (inputs.back - inputs.front - 240 mm) * k / 5);
      module Geometry.Points.PointXYZ c0(x: x - 110 mm, y: 0 m - inside, z: bottom + flange);
      module Geometry.Solids.Box cross(corner: c0.point, sizeX: 220 mm, sizeY: 2 * inside, sizeZ: inputs.beamHeight - 2 * flange);
      module Geometry.Points.PointXYZ c1(x: x - 98 mm, y: 0 m - inside - 1 mm, z: bottom + flange + 12 mm);
      module Geometry.Solids.Box hollow(corner: c1.point, sizeX: 196 mm, sizeY: 2 * inside + 2 mm, sizeZ: inputs.beamHeight - 2 * flange - 24 mm);
      module Geometry.Boolean.BooleanDifference box(target: cross.solid, tool: hollow.solid);
      module Geometry.Assembly.Component crossPart(solids: [box.solid], name: "Cross beam", parent: "Base frame", material: "Steel S355", colour: inputs.colour);
      append crossPart.parts[0] to members;
    }
    // columns: front ones on the cross beam, rear ones on the long beams
    for each side in [1, -1] {
      for each end in [0, 1] {
        let Length x = if end == 0 then -100 mm else 2440 mm;
        let Length y = side * (if end == 0 then inputs.frontPawY else inputs.beamY);
        let Length foot = if end == 0 then top - flange else top;
        let Length head = if end == 0 then -165 mm else -210 mm;
        let Length half = if end == 0 then 75 mm else 90 mm;
        module Geometry.Points.PointXYZ a(x: x - half, y: y - half, z: foot);
        module Geometry.Solids.Box post(corner: a.point, sizeX: 2 * half, sizeY: 2 * half, sizeZ: head - foot);
        module Geometry.Points.PointXYZ b(x: x - half - 30 mm, y: y - half + 10 mm, z: foot);
        module Geometry.Solids.Box base(corner: b.point, sizeX: 2 * half + 60 mm, sizeY: 2 * half - 20 mm, sizeZ: 30 mm);
        module Geometry.Boolean.BooleanUnion column(target: post.solid, tool: base.solid);
        module Geometry.Assembly.Component columnPart(solids: [column.solid], name: if end == 0 then "Front column" else "Rear column", parent: "Base frame", material: "Steel S355", colour: "#3d5c79");
        append columnPart.parts[0] to members;
      }
    }
  }
}
