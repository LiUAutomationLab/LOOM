MT SplitCasing {
  // A casing cut in two at the horizontal plane through the machine axis, so the rotor can be lifted out.
  descriptor { role Part; version "0.1"; usage Template; }

  about { summary "Casing of revolution in an upper and a lower half with bolted split flanges along both sides. The wall lies between the outer and the inner line (x and r from front to back); the split flange follows splitX and splitR; the rings are the bolt circles drilled through its end flanges; cutsUpper and cutsLower are extra openings. Gives both halves and the studs of the split flanges."; useWhen "Use it for every casing of the GasTurbine."; }

  outputs {
    output Solid upper source steps.upperHalf.solid;
    output Solid lower source steps.lowerHalf.solid;
    output List<Solid> studs source steps.studs;
  }

  parameters {
    parameter List<Length> outerX required;
    parameter List<Length> outerR required;
    parameter List<Length> innerX required;
    parameter List<Length> innerR required;
    parameter List<Length> splitX required;
    parameter List<Length> splitR required;
    parameter Length splitWidth domain [30 mm,300 mm] default 105 mm;
    parameter Length splitThickness domain [15 mm,150 mm] default 36 mm;
    parameter Length splitInset domain [0 m,200 mm] default 45 mm;      // the split flange stops this short of both ends, to leave room for the nuts of the end flanges
    parameter Length splitStud domain [12 mm,64 mm] default 30 mm;
    parameter Length splitPitch domain [40 mm,400 mm] default 105 mm;
    parameter List<Length> ringX default [];           // middle of the hole, its circle, how many, its diameter and its length
    parameter List<Length> ringR default [];
    parameter List<Integer> ringCount default [];
    parameter List<Length> ringHole default [];
    parameter List<Length> ringDepth default [];
    parameter List<Solid> cutsUpper default [];
    parameter List<Solid> cutsLower default [];
    parameter List<Solid> addUpper default [];
    parameter List<Solid> addLower default [];
    parameter String material default "Cast Iron Ductile";
    parameter String colour default "#d9dcdf";
  }

  steps {
    let List<Length> x = [];
    let List<Length> r = [];
    for each k in range(count(inputs.outerX)) { append inputs.outerX[k] to x; append inputs.outerR[k] to r; }
    let Integer inner = count(inputs.innerX);
    for each k in range(inner) { append inputs.innerX[inner - 1 - k] to x; append inputs.innerR[inner - 1 - k] to r; }
    module GasTurbine.Parts.Made.Turned upperShell(x: x, r: r, startAngle: 0 deg, sweep: 180 deg);
    module GasTurbine.Parts.Made.Turned lowerShell(x: x, r: r, startAngle: 180 deg, sweep: 180 deg);

    let List<Length> splitX = [];
    for each k in range(count(inputs.splitX)) { append inputs.splitX[k] + (if k == 0 then inputs.splitInset else if k == count(inputs.splitX) - 1 then 0 mm - inputs.splitInset else 0 mm) to splitX; }

    // the split flanges: one strip on each side, above and below the split plane
    module Geometry.Planes.StandardPlane split;
    split.orientation = "XY";
    let Integer n = count(splitX);
    let List<Solid> upperStrips = [];
    let List<Solid> lowerStrips = [];
    for each side in [1, -1] {
      let List<Point> edge = [];
      for each k in range(n) {
        module Geometry.Points.PointXYZ out(x: splitX[k], y: side * inputs.splitR[k]);
        append out.point to edge;
      }
      for each k in range(n) {
        module Geometry.Points.PointXYZ back(x: splitX[n - 1 - k], y: side * (inputs.splitR[n - 1 - k] - inputs.splitWidth));
        append back.point to edge;
      }
      module Geometry.Profiles.ClosedPolygonProfile outline(points: edge);
      module Geometry.Solids.ExtrudeClosedProfile above(profile: outline.profile, plane: split.plane, distance: inputs.splitThickness);
      module Geometry.Solids.ExtrudeClosedProfile below(profile: outline.profile, plane: split.plane, distance: 0 m - inputs.splitThickness);
      append above.solid to upperStrips;
      append below.solid to lowerStrips;
    }

    // holes and studs along the split, spread over each straight length of the flange
    let List<Solid> studs = [];
    let List<Solid> upperCuts = [];
    let List<Solid> lowerCuts = [];
    let Length inset = inputs.splitStud * 1.25;
    module GasTurbine.Parts.Fasteners.Stud model(diameter: inputs.splitStud, grip: 2 * inputs.splitThickness, along: "Z", z: 0 m - inputs.splitThickness);
    module Geometry.Points.PointXYZ middle(z: 0 m - inputs.splitThickness - 1 mm);
    module Geometry.Solids.CylinderAt drill(base: middle.point, direction: "Z", height: 2 * inputs.splitThickness + 2 mm, radius: inputs.splitStud / 2 + 1.5 mm);
    for each k in range(n - 1) {
      let Length length = splitX[k + 1] - splitX[k];
      let Integer many = floor(max(1, length / inputs.splitPitch));
      for each j in range(many) {
        let Real f = (j + 0.5) / many;
        let Length at = splitX[k] + length * f;
        let Length out = inputs.splitR[k] + (inputs.splitR[k + 1] - inputs.splitR[k]) * f - inset;
        for each side in [1, -1] {
          module Geometry.Operations.TranslateSolid hole(solid: drill.solid, dx: at, dy: side * out);
          append hole.solid to upperCuts;
          append hole.solid to lowerCuts;
          module Geometry.Operations.TranslateSolid stud(solid: model.solid, dx: at, dy: side * out);
          append stud.solid to studs;
        }
      }
    }
    // bolt circles through the end flanges
    for each k in range(count(inputs.ringX)) {
      module GasTurbine.Parts.Made.HoleRing ring(x: inputs.ringX[k] - inputs.ringDepth[k] / 2, length: inputs.ringDepth[k], circle: inputs.ringR[k], diameter: inputs.ringHole[k], count: inputs.ringCount[k], offset: 0.5);
      for each one in ring.upper { append one to upperCuts; }
      for each one in ring.lower { append one to lowerCuts; }
    }
    for each cut in inputs.cutsUpper { append cut to upperCuts; }
    for each cut in inputs.cutsLower { append cut to lowerCuts; }
    for each more in inputs.addUpper { append more to upperStrips; }
    for each more in inputs.addLower { append more to lowerStrips; }

    module Geometry.Boolean.BooleanUnion upperBlank(target: upperShell.solid, tool: upperStrips[0], tools: upperStrips);
    module Geometry.Boolean.BooleanUnion lowerBlank(target: lowerShell.solid, tool: lowerStrips[0], tools: lowerStrips);
    module Geometry.Boolean.BooleanDifference upperCut(target: upperBlank.solid, tool: upperCuts[0], tools: upperCuts);
    module Geometry.Boolean.BooleanDifference lowerCut(target: lowerBlank.solid, tool: lowerCuts[0], tools: lowerCuts);
    module Geometry.Operations.AssignMaterial upperHalf(solid: upperCut.solid, material: inputs.material, colour: inputs.colour);
    module Geometry.Operations.AssignMaterial lowerHalf(solid: lowerCut.solid, material: inputs.material, colour: inputs.colour);
  }
}
