MT Burner {
  descriptor { role Part; version "0.1"; usage Template; }
  about { summary "One burner of the GasTurbine, drawn at its place at the top of the ring: a flange bolted on the front wall of the combustor casing, a fuel body outside it, the barrel through the wall, a swirler with eight vanes and the nozzle that stands in the dome. The fuel inlet points outward. Our own simple premix layout, not a proven burner."; }
  outputs { output List<Solid> solids source steps.solids; }
  parameters {
    parameter Length ringRadius domain [500 mm,900 mm] default 700 mm;
    parameter Length wall default 1640 mm;             // outside face of the casing's front wall
    parameter Length dome default 2050 mm;             // the dome plate it ends in
  }
  steps {
    // the body turned about its own axis at the origin, then moved up to the ring
    module GasTurbine.Parts.Made.Turned body;
    body.x = [inputs.wall - 130 mm, inputs.wall - 120 mm, inputs.wall - 20 mm, inputs.wall - 20 mm, inputs.wall, inputs.wall, inputs.dome - 150 mm, inputs.dome - 150 mm, inputs.dome - 40 mm, inputs.dome - 40 mm, inputs.dome + 12 mm, inputs.dome + 12 mm, inputs.dome - 35 mm, inputs.dome - 35 mm, inputs.wall - 100 mm, inputs.wall - 100 mm, inputs.wall - 130 mm];
    body.r = [30 mm, 40 mm, 40 mm, 73 mm, 73 mm, 34 mm, 34 mm, 30 mm, 30 mm, 24 mm, 24 mm, 10 mm, 10 mm, 14 mm, 14 mm, 0 mm, 0 mm];
    body.material = "Stainless Steel 316"; body.colour = "#a08552";
    module GasTurbine.Parts.Made.Turned sleeve(x: [inputs.dome - 90 mm, inputs.dome + 14 mm, inputs.dome + 14 mm, inputs.dome - 90 mm], r: [56 mm, 56 mm, 61 mm, 61 mm], material: "Hastelloy C-276", colour: "#8c6f4e");
    let List<Solid> vanes = [];
    for each k in range(8) {
      module Geometry.Points.PointXYZ corner(x: inputs.dome - 78 mm, y: -2 mm, z: 28 mm);
      module Geometry.Solids.Box flat(corner: corner.point, sizeX: 42 mm, sizeY: 4 mm, sizeZ: 30 mm);
      module Geometry.Points.PointXYZ low(x: inputs.dome - 57 mm, z: 0 mm);
      module Geometry.Points.PointXYZ high(x: inputs.dome - 57 mm, z: 60 mm);
      module Geometry.Curves.TwoPointLine stem(startPoint: low.point, endPoint: high.point);
      module Geometry.Operations.RotateSolid turned(solid: flat.solid, axis: stem.line, angle: 40 deg);
      module Geometry.Points.PointXYZ c0;
      module Geometry.Points.PointXYZ c1(x: 1 m);
      module Geometry.Curves.TwoPointLine centre(startPoint: c0.point, endPoint: c1.point);
      module Geometry.Operations.RotateSolid vane(solid: turned.solid, axis: centre.line, angle: k * 45 deg);
      append vane.solid to vanes;
    }
    module Geometry.Boolean.BooleanUnion swirler(target: sleeve.solid, tool: vanes[0], tools: vanes);
    // fuel inlet on the outside, and eight bolt holes in the flange
    module Geometry.Points.PointXYZ inletAt(x: inputs.wall - 80 mm, z: 30 mm);
    module Geometry.Solids.CylinderAt inlet(base: inletAt.point, direction: "Z", height: 28 mm, radius: 19 mm);
    module Geometry.Boolean.BooleanUnion joined(target: body.solid, tool: swirler.solid, tools: [inlet.solid]);
    let List<Solid> holes = [];
    for each k in range(8) {
      let Angle a = (k + 0.5) * 45 deg;
      module Geometry.Points.PointXYZ spot(x: inputs.wall - 25 mm, y: 58 mm * cos(a), z: 58 mm * sin(a));
      module Geometry.Solids.CylinderAt hole(base: spot.point, direction: "X", height: 30 mm, radius: 6.5 mm);
      append hole.solid to holes;
    }
    module Geometry.Boolean.BooleanDifference drilled(target: joined.solid, tool: holes[0], tools: holes);
    module Geometry.Operations.AssignMaterial burner(solid: drilled.solid, material: "Stainless Steel 316", colour: "#a08552");
    module Geometry.Assembly.Component part(solids: [burner.solid], name: "Burner", parent: "Combustor");
    module Geometry.Operations.TranslateSolid placed(solid: part.parts[0], dz: inputs.ringRadius);
    let List<Solid> solids = [placed.solid];
  }
}
