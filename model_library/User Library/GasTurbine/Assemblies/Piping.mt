MT Piping {
  descriptor { role Assembly; version "0.1"; usage Template; }
  about { summary "Main piping of the GasTurbine at layout level: two bleed pipes that take cooling air from the compressor to the turbine vanes, the fuel gas supply, and the lube oil supply and drain of both bearing housings with their headers along the base frame."; }
  outputs {
    output List<Solid> bleed source steps.bleed;
    output List<Solid> oil source steps.oil;
    output List<Solid> fuel source steps.fuel;
  }
  parameters {
    parameter List<Length> bleedFrom default [959.05 mm, 1293.56 mm];
    parameter List<Length> bleedTo default [2960 mm, 3290 mm];
    parameter List<Angle> bleedAngle default [60 deg, 120 deg];
    parameter List<Length> fromRadius default [545 mm, 540 mm];            // a little clear of the casing walls
    parameter List<Length> toRadius default [906 mm, 914 mm];
    parameter Length bleedRadius domain [1080 mm,1600 mm] default 1230 mm;
    parameter Length bleedDiameter domain [60 mm,250 mm] default 139.7 mm;
  }
  steps {
    let List<Solid> bleed = [];
    for each k in range(2) {
      let Real c = cos(inputs.bleedAngle[k]);
      let Real s = sin(inputs.bleedAngle[k]);
      module Geometry.Points.PointXYZ p0(x: inputs.bleedFrom[k], y: inputs.fromRadius[k] * c, z: inputs.fromRadius[k] * s);
      module Geometry.Points.PointXYZ p1(x: inputs.bleedFrom[k], y: inputs.bleedRadius * c, z: inputs.bleedRadius * s);
      module Geometry.Points.PointXYZ p2(x: inputs.bleedTo[k], y: inputs.bleedRadius * c, z: inputs.bleedRadius * s);
      module Geometry.Points.PointXYZ p3(x: inputs.bleedTo[k], y: inputs.toRadius[k] * c, z: inputs.toRadius[k] * s);
      module Geometry.Weldments.BentTube tube(points: [p0.point, p1.point, p2.point, p3.point], diameter: inputs.bleedDiameter, wall: 5 mm, radius: 210 mm);
      // flanged joints in both legs, where the casing halves come apart from the pipe
      let List<Solid> collars = [];
      for each leg in [0, 1] {
        let Length x = if leg == 0 then inputs.bleedFrom[k] else inputs.bleedTo[k];
        let Length r = if leg == 0 then inputs.fromRadius[k] + 170 mm else inputs.toRadius[k] + 30 mm;
        module Geometry.Points.PointXYZ at(x: x, y: r * c, z: r * s);
        module Geometry.Solids.CylinderAt disc(base: at.point, direction: "vector", dx: 0, dy: c, dz: s, height: 44 mm, radius: 125 mm);
        module Geometry.Points.PointXYZ below(x: x, y: (r - 5 mm) * c, z: (r - 5 mm) * s);
        module Geometry.Solids.CylinderAt bore(base: below.point, direction: "vector", dx: 0, dy: c, dz: s, height: 54 mm, radius: inputs.bleedDiameter / 2 - 2.5 mm);
        module Geometry.Boolean.BooleanDifference collar(target: disc.solid, tool: bore.solid);
        append collar.solid to collars;
      }
      module Geometry.Boolean.BooleanUnion joined(target: tube.solid, tool: collars[0], tools: collars);
      module Geometry.Assembly.Component bleedPart(solids: [joined.solid], name: "Bleed air pipe", parent: "Piping", material: "Stainless Steel 304", colour: "#9fb7c9");
      append bleedPart.parts[0] to bleed;
    }

    // lube oil: drain (large) and supply (small) from each bearing housing down to headers along the frame
    let List<Solid> oil = [];
    for each end in [0, 1] {
      let Length x = if end == 0 then -60 mm else 4080 mm;
      let Length r = if end == 0 then 598 mm else 876 mm;
      for each pipe in [0, 1] {
        let Length d = if pipe == 0 then 114.3 mm else 48.3 mm;
        let Length y = if pipe == 0 then 0 mm else 180 mm;
        let Length z = 0 m - sqrt(1 - (y / r) * (y / r)) * r - (if pipe == 0 then 4 mm else 14 mm);
        module Geometry.Points.PointXYZ a(x: x, y: y, z: z);
        module Geometry.Points.PointXYZ b(x: x, y: y, z: -1250 mm);
        module Geometry.Points.PointXYZ c(x: 2000 mm + (if end == 0 then -2 mm else 2 mm), y: y, z: -1250 mm);
        module Geometry.Weldments.BentTube run(points: [a.point, b.point, c.point], diameter: d, wall: if pipe == 0 then 4.5 mm else 3.2 mm, radius: 170 mm);
        module Geometry.Assembly.Component runPart(solids: [run.solid], name: if pipe == 0 then "Oil drain pipe" else "Oil supply pipe", parent: "Piping", material: "Stainless Steel 316", colour: if pipe == 0 then "#6b5b2a" else "#8f7a33");
        append runPart.parts[0] to oil;
      }
    }

    // fuel gas supply from the frame up to the underside of the fuel ring
    let List<Solid> fuel = [];
    module Geometry.Points.PointXYZ f0(x: 1470 mm, y: 0 mm, z: -925 mm);
    module Geometry.Points.PointXYZ f1(x: 1470 mm, y: 0 mm, z: -1080 mm);
    module Geometry.Points.PointXYZ f2(x: 1470 mm, y: -1600 mm, z: -1080 mm);
    module Geometry.Weldments.BentTube supply(points: [f0.point, f1.point, f2.point], diameter: 88.9 mm, wall: 5.5 mm, radius: 130 mm);
    module Geometry.Assembly.Component supplyPart(solids: [supply.solid], name: "Fuel gas supply pipe", parent: "Piping", material: "Stainless Steel 316", colour: "#c9a227");
    append supplyPart.parts[0] to fuel;
  }
}
