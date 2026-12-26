MT VariableVanes {
  descriptor { role Assembly; version "0.1"; usage Template; }

  about { summary "The three turning vane rows of the GasTurbine compressor: the inlet guide vanes (row 0) and the vanes of stages 1 and 2. Each vane has a round foot in a pocket of the casing and a spindle through a bronze bush; a lever with its nut joins it to the turning ring of its row. Sorted into an upper and a lower half."; }

  outputs {
    output List<Solid> vanesUpper source steps.vanesUpper;
    output List<Solid> vanesLower source steps.vanesLower;
    output List<Solid> leversUpper source steps.leversUpper;
    output List<Solid> leversLower source steps.leversLower;
  }

  parameters {
    parameter Integer every domain [1,10] default 1;
    parameter Length hubGap domain [0.2 mm,5 mm] default 1 mm;
    parameter Length guideX default 178 mm;
    parameter Length guideChord domain [40 mm,130 mm] default 76 mm;
    parameter Integer guideCount domain [12,60] default 24;
    parameter Length button domain [20 mm,50 mm] default 34 mm;           // radius of the vane's round foot
    parameter List<Length> pocket default [561 mm, 546.5 mm, 530.5 mm];                               // radius of the bottom of the foot's pocket, per row
    parameter List<Length> seat default [602 mm, 590 mm, 574 mm];                                 // radius the collar of the bush sits on, per row
    parameter Length ringRadius domain [620 mm,900 mm] default 700 mm;
  }

  steps {
    module GasTurbine.Parts.Made.GasPath path;
    let List<Solid> vanesUpper = [];
    let List<Solid> vanesLower = [];
    let List<Solid> leversUpper = [];
    let List<Solid> leversLower = [];
    let Length top = inputs.ringRadius;
    for each row in [0, 1, 2] {
      let Length at = [inputs.guideX, path.statorX[0], path.statorX[1]][row];
      let Integer many = [inputs.guideCount, path.statorCount[0], path.statorCount[1]][row];
      let Length x1 = [90 mm, path.compressorGapX[1], path.compressorGapX[3]][row];
      let Length x2 = path.compressorGapX[2 * row];
      let Length h1 = path.compressorHub[[0, 1, 3][row]];
      let Length h2 = path.compressorHub[2 * row];
      let Length t1 = path.compressorTip[[0, 1, 3][row]];
      let Length t2 = path.compressorTip[2 * row];
      module GasTurbine.Parts.Made.Airfoil fixed;
      fixed.x = at; fixed.axialChord = [inputs.guideChord, path.statorChord[0], path.statorChord[1]][row]; fixed.meanRadius = path.compressorMean[[0, 0, 1][row]]; fixed.coneIn = x1; fixed.coneOut = x2;
      fixed.hubIn = h1 + inputs.hubGap; fixed.hubOut = h2 + inputs.hubGap; fixed.tipIn = t1 - 0.8 mm; fixed.tipOut = t2 - 0.8 mm;
      fixed.bladeSpeed = 0; fixed.swirlIn = [0, path.compressorSwirl2[0], path.compressorSwirl2[1]][row]; fixed.swirlOut = [path.compressorSwirl1[0], path.compressorSwirl3[0], path.compressorSwirl3[1]][row];
      fixed.thicknessHub = if row == 0 then 0.1 else 0.08; fixed.thicknessTip = 0.1; fixed.edge = 1 mm; fixed.sections = 4;
      module Geometry.Points.PointXYZ footAt(x: at, z: t1 - 45 mm);
      module Geometry.Solids.CylinderAt footBar(base: footAt.point, direction: "Z", height: inputs.pocket[row] - 0.5 mm - t1 + 45 mm, radius: inputs.button);
      module GasTurbine.Parts.Made.Turned bore;
      bore.x = [x1, x2, x2, x1]; bore.r = [t1 - 2 mm, t2 - 2 mm, t1 + 40 mm, t1 + 40 mm]; bore.startAngle = 70 deg; bore.sweep = 40 deg;
      module Geometry.Boolean.BooleanIntersection foot(target: footBar.solid, tool: bore.solid);
      module Geometry.Points.PointXYZ spindleAt(x: at, z: inputs.pocket[row] - 6 mm);
      module Geometry.Solids.CylinderAt spindle(base: spindleAt.point, direction: "Z", height: top - 12 mm - inputs.pocket[row] + 6 mm, radius: 10 mm);
      module Geometry.Points.PointXYZ threadAt(x: at, z: top - 13 mm);
      module Geometry.Solids.CylinderAt thread(base: threadAt.point, direction: "Z", height: 30 mm, radius: 7 mm);
      module Geometry.Boolean.BooleanUnion button(target: foot.solid, tool: spindle.solid);
      module Geometry.Boolean.BooleanUnion shaped(target: button.solid, tool: thread.solid);
      module Geometry.Boolean.BooleanUnion vane(target: fixed.solid, tool: shaped.solid);
      module Geometry.Assembly.Component vanePart(solids: [vane.solid], name: "Variable vane " + ["0", "1", "2"][row], parent: "Compressor stator", material: "Stainless Steel 17-4PH", colour: "#9fabb8");
      module GasTurbine.Parts.Made.RingOf vanes(solid: vanePart.parts[0], count: many, every: inputs.every);
      for each one in vanes.upper { append one to vanesUpper; }
      for each one in vanes.lower { append one to vanesLower; }

      // ---- what turns the vanes: bush, lever, nut and the ring
      module Geometry.Points.PointXYZ bushAt(x: at, z: inputs.pocket[row] + 1.5 mm);
      module Geometry.Solids.CylinderAt bushBar(base: bushAt.point, direction: "Z", height: inputs.seat[row] + 14 mm - inputs.pocket[row] - 1.5 mm, radius: 13.9 mm);
      module Geometry.Points.PointXYZ collarAt(x: at, z: inputs.seat[row]);
      module Geometry.Solids.CylinderAt collar(base: collarAt.point, direction: "Z", height: 14 mm, radius: 22 mm);
      module Geometry.Points.PointXYZ bushHoleAt(x: at, z: inputs.pocket[row] - 6 mm);
      module Geometry.Solids.CylinderAt bushHole(base: bushHoleAt.point, direction: "Z", height: 90 mm, radius: 10.05 mm);
      module Geometry.Boolean.BooleanUnion bushFull(target: bushBar.solid, tool: collar.solid);
      module Geometry.Boolean.BooleanDifference bush(target: bushFull.solid, tool: bushHole.solid);
      module Geometry.Assembly.Component bushPart(solids: [bush.solid], name: "Spindle bush", parent: "Turning gear", material: "Bronze C95400", colour: "#a9763a");

      module Geometry.Points.PointXYZ armAt(x: at, y: -11 mm, z: top - 12 mm);
      module Geometry.Solids.Box arm(corner: armAt.point, sizeX: 80 mm, sizeY: 22 mm, sizeZ: 11.5 mm);
      module Geometry.Points.PointXYZ bossAt(x: at, z: top - 12 mm);
      module Geometry.Solids.CylinderAt boss(base: bossAt.point, direction: "Z", height: 11.5 mm, radius: 20 mm);
      module Geometry.Points.PointXYZ endAt(x: at + 80 mm, z: top - 12 mm);
      module Geometry.Solids.CylinderAt end(base: endAt.point, direction: "Z", height: 11.5 mm, radius: 11 mm);
      module Geometry.Points.PointXYZ pinAt(x: at + 80 mm, z: top - 6 mm);
      module Geometry.Solids.CylinderAt pin(base: pinAt.point, direction: "Z", height: 32 mm, radius: 5 mm);
      module Geometry.Boolean.BooleanUnion armFull(target: arm.solid, tool: boss.solid, tools: [boss.solid, end.solid, pin.solid]);
      module Geometry.Points.PointXYZ eyeAt(x: at, z: top - 20 mm);
      module Geometry.Solids.CylinderAt eye(base: eyeAt.point, direction: "Z", height: 40 mm, radius: 7.1 mm);
      module Geometry.Boolean.BooleanDifference lever(target: armFull.solid, tool: eye.solid);
      module Geometry.Assembly.Component leverPart(solids: [lever.solid], name: "Vane lever", parent: "Turning gear", material: "Stainless Steel 410", colour: "#7a6a3a");
      let List<Point> hex = [];
      for each k in range(6) { module Geometry.Points.PointXYZ corner(x: at + 12.1 mm * cos(k * 60 deg), y: 12.1 mm * sin(k * 60 deg), z: top - 0.5 mm); append corner.point to hex; }
      module Geometry.Planes.StandardPlane ground(orientation: "XY");
      module Geometry.Planes.PlaneThroughPoint level(referencePlane: ground.plane, point: hex[0]);
      module Geometry.Profiles.ClosedPolygonProfile hexagon(points: hex);
      module Geometry.Solids.ExtrudeClosedProfile nutBlank(profile: hexagon.profile, plane: level.plane, distance: 13 mm);
      module Geometry.Boolean.BooleanDifference nut(target: nutBlank.solid, tool: eye.solid);
      module Geometry.Assembly.Component nutPart(solids: [nut.solid], name: "Lever nut", parent: "Turning gear", material: "Steel 4140", colour: "#54606c");
      module GasTurbine.Parts.Made.RingOf levers(solid: leverPart.parts[0], also: [bushPart.parts[0], nutPart.parts[0]], count: many);
      for each one in levers.upper { append one to leversUpper; }
      for each one in levers.lower { append one to leversLower; }
      module Geometry.Points.PointXYZ pinHoleAt(x: at + 80 mm, z: top - 10 mm);
      module Geometry.Solids.CylinderAt pinHole(base: pinHoleAt.point, direction: "Z", height: 50 mm, radius: 5.1 mm);
      module GasTurbine.Parts.Made.RingOf pinHoles(solid: pinHole.solid, count: many);
      for each side in [0, 1] {
        module GasTurbine.Parts.Made.Turned unison(x: [at + 67 mm, at + 93 mm, at + 93 mm, at + 67 mm], r: [top, top, top + 22 mm, top + 22 mm], startAngle: side * 180 deg + 0.1 deg, sweep: 179.8 deg);
        module Geometry.Boolean.BooleanDifference drilled(target: unison.solid, tool: if side == 0 then pinHoles.upper[0] else pinHoles.lower[0], tools: if side == 0 then pinHoles.upper else pinHoles.lower);
        module Geometry.Assembly.Component unisonPart(solids: [drilled.solid], name: "Turning ring half", parent: "Turning gear", material: "Steel 4140", colour: "#54606c");
        if side == 0 { append unisonPart.parts[0] to leversUpper; } else { append unisonPart.parts[0] to leversLower; }
      }
    }
  }
}
