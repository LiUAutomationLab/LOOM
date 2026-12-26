MT TurbineStator {
  descriptor { role Assembly; version "0.1"; usage Template; }
  about { summary "Turbine stator of the GasTurbine behind the first row: the split casing, and for stages 2 to 4 the vanes between their hooked platforms, the shroud segments over the blades, the split carriers both hang in, and the diaphragms that are pinned to the vanes and seal against the grooved arms of the discs. The vanes of stage 2 are hollow and cooled. Sorted into an upper and a lower half. Stage 1 is TurbineStageOne."; }
  outputs {
    output Solid casingUpper source steps.casing.upper;
    output Solid casingLower source steps.casing.lower;
    output List<Solid> studs source steps.casing.studs;
    output List<Solid> upper source steps.upper;
    output List<Solid> lower source steps.lower;
    output List<Solid> vanesUpper source steps.vanesUpper;
    output List<Solid> vanesLower source steps.vanesLower;
  }
  parameters {
    parameter Integer every domain [1,10] default 1;           // 3 draws every third blade only: a lighter view
    parameter Length carrierRadius domain [800 mm,900 mm] default 850 mm;
    parameter Length slit domain [0.1 mm,2 mm] default 0.4 mm;            // between two platforms or segments
    parameter Length wall domain [1 mm,5 mm] default 2 mm;                // of the hollow vanes
    parameter Length seal domain [0.2 mm,3 mm] default 1 mm;
    parameter List<Length> bleedX default [2960 mm, 3290 mm];
    parameter List<Angle> bleedAngle default [60 deg, 120 deg];
    parameter Length bleedBore domain [40 mm,200 mm] default 128 mm;
  }
  steps {
    module GasTurbine.Parts.Made.GasPath path;
    let List<Solid> cutsUpper = [];
    for each k in range(count(inputs.bleedX)) {
      module Geometry.Points.PointXYZ port(x: inputs.bleedX[k], y: 700 mm * cos(inputs.bleedAngle[k]), z: 700 mm * sin(inputs.bleedAngle[k]));
      module Geometry.Solids.CylinderAt opening(base: port.point, direction: "vector", dx: 0, dy: cos(inputs.bleedAngle[k]), dz: sin(inputs.bleedAngle[k]), height: 400 mm, radius: inputs.bleedBore / 2);
      append opening.solid to cutsUpper;
    }
    module GasTurbine.Parts.Made.SplitCasing casing;
    casing.outerX = [2650 mm, 2700 mm, 2700 mm, 2850 mm, 3510 mm, 3510 mm, 3560 mm];
    casing.outerR = [1110 mm, 1110 mm, 1020 mm, 900 mm, 915 mm, 1010 mm, 1010 mm];
    casing.innerX = [2650 mm, 2690 mm, 2700 mm, 3560 mm];
    casing.innerR = [960 mm, 960 mm, inputs.carrierRadius, inputs.carrierRadius];
    casing.splitX = [2700 mm, 2850 mm, 3510 mm];
    casing.splitR = [1110 mm, 1010 mm, 1010 mm];
    casing.splitWidth = 128 mm; casing.splitThickness = 50 mm; casing.splitStud = 36 mm; casing.splitPitch = 120 mm;
    casing.ringX = [2675 mm, 3535 mm]; casing.ringR = [1075 mm, 970 mm]; casing.ringCount = [64, 56]; casing.ringHole = [39 mm, 33 mm]; casing.ringDepth = [60 mm, 60 mm];
    casing.cutsUpper = cutsUpper; casing.colour = "#cfd2d4";

    let List<Solid> upper = [];
    let List<Solid> lower = [];
    let List<Solid> vanesUpper = [];
    let List<Solid> vanesLower = [];
    let Length cr = inputs.carrierRadius;
    for each i in [1, 2, 3] {                                          // stage 1 is TurbineStageOne
      let Length x0 = path.turbineGapX[2 * i] + 2 mm;
      let Length x1 = path.turbineGapX[2 * i + 1];
      let Length x2 = path.turbineGapX[2 * i + 2];
      let Length h0 = path.turbineHub[2 * i];
      let Length h1 = path.turbineHub[2 * i + 1];
      let Length t0 = path.turbineTip[2 * i];
      let Length t1 = path.turbineTip[2 * i + 1];
      let Length t2 = path.turbineTip[2 * i + 2];
      let Length mv = path.vaneX[i];
      let Integer vanes = path.vaneCount[i];
      let Angle step = 360 deg / vanes;
      let Angle part = step - inputs.slit / t1 * 1 rad;
      // the two hooked rows, vane platforms (0) and shroud segments (1), and the split carriers they hang in
      let List<Solid> segments = [];
      for each row in [0, 1] {
        let Length a = if row == 0 then x0 else x1 + 2 mm;
        let Length b = if row == 0 then x1 - 2 mm else x2 - 2 mm;
        let Length ra = if row == 0 then t0 else t1 + (t2 - t1) * 0.04;
        let Length rb = if row == 0 then t1 else t2;
        let Length c = rb + 6 mm;
        let Length m = if row == 0 then mv else path.bladeX[i];
        module GasTurbine.Parts.Made.Turned segment(x: [a, b, b, b - 8 mm, b - 8 mm, b - 20 mm, b - 20 mm, b - 14 mm, b - 14 mm, a + 14 mm, a + 14 mm, a + 20 mm, a + 20 mm, a + 8 mm, a + 8 mm, a],
          r: [ra, rb, c, c, c + 18 mm, c + 18 mm, c + 12 mm, c + 12 mm, c, c, c + 12 mm, c + 12 mm, c + 18 mm, c + 18 mm, c, c], startAngle: 90 deg - part / 2, sweep: part);
        append segment.solid to segments;
        for each side in [0, 1] {
          module GasTurbine.Parts.Made.Turned carrierShape(x: [a, a + 20.3 mm, a + 20.3 mm, a + 14.3 mm, a + 14.3 mm, b - 14.3 mm, b - 14.3 mm, b - 20.3 mm, b - 20.3 mm, b, b, m + 12 mm, m + 12 mm, m - 12 mm, m - 12 mm, a],
            r: [c + 18.3 mm, c + 18.3 mm, c + 11.7 mm, c + 11.7 mm, c + 3 mm, c + 3 mm, c + 11.7 mm, c + 11.7 mm, c + 18.3 mm, c + 18.3 mm, c + 42 mm, c + 56 mm, cr, cr, c + 56 mm, c + 42 mm], startAngle: side * 180 deg, sweep: 180 deg);
          let List<Solid> made = [carrierShape.solid];
          if i == 1 {                                                    // cooling air for stage 2 passes through the carrier webs
            module GasTurbine.Parts.Made.HoleRing airHoles(x: m - 20 mm, length: 40 mm, circle: 790 mm, diameter: 22 mm, count: 36, offset: 0.5);
            module Geometry.Boolean.BooleanDifference carrier(target: carrierShape.solid, tool: if side == 0 then airHoles.upper[0] else airHoles.lower[0], tools: if side == 0 then airHoles.upper else airHoles.lower);
            append carrier.solid to made;
          }
          module Geometry.Assembly.Component carrierPart(solids: [made[count(made) - 1]], name: if row == 0 then "Vane carrier half" else "Shroud carrier half", parent: "Turbine stator", material: "Stainless Steel 410", colour: "#9c8f7d");
          if side == 0 { append carrierPart.parts[0] to upper; } else { append carrierPart.parts[0] to lower; }
        }
      }
      module Geometry.Assembly.Component shroudPart(solids: [segments[1]], name: "Shroud segment", parent: "Turbine stator", material: "Inconel 625", colour: "#aaa094");
      module GasTurbine.Parts.Made.RingOf shrouds(solid: shroudPart.parts[0], count: vanes);
      for each one in shrouds.upper { append one to upper; }
      for each one in shrouds.lower { append one to lower; }

      // vane: airfoil between two platforms, with a rib below that is pinned to the diaphragm
      let Length vc = path.vaneChord[i];
      let Length hm = (h0 + h1) / 2;
      module GasTurbine.Parts.Made.Airfoil vaneFoil(x: mv, axialChord: vc, meanRadius: path.turbineMean[i], coneIn: x0, coneOut: x1, hubIn: h0 - 2 mm, hubOut: h1 - 2 mm, tipIn: t0 + 2 mm, tipOut: t1 + 2 mm,
        bladeSpeed: 0, swirlIn: path.turbineSwirl1[i], swirlOut: path.turbineSwirl2[i], thicknessHub: 0.17, thicknessTip: 0.17, edge: 1.8 mm, sections: 3);
      module GasTurbine.Parts.Made.Turned innerPlate(x: [x0, x1 - 2 mm, x1 - 2 mm, mv + 6 mm, mv + 6 mm, mv - 6 mm, mv - 6 mm, x0], r: [h0, h1, h1 - 6 mm, hm - 6 mm, hm - 24 mm, hm - 24 mm, hm - 6 mm, h0 - 6 mm],
        startAngle: 90 deg - part / 2, sweep: part);
      module Geometry.Boolean.BooleanUnion vaneTop(target: segments[0], tool: vaneFoil.solid);
      module Geometry.Boolean.BooleanUnion vaneWhole(target: vaneTop.solid, tool: innerPlate.solid);
      module Geometry.Points.PointXYZ pinAt(x: mv - 18 mm, z: hm - 18 mm);
      module Geometry.Solids.CylinderAt pin(base: pinAt.point, direction: "X", height: 36 mm, radius: 3 mm);
      module Geometry.Solids.CylinderAt pinBore(base: pinAt.point, direction: "X", height: 36 mm, radius: 3.05 mm);
      let List<Solid> vaneCuts = [pinBore.solid];
      if i == 1 {                                                        // the vanes of stage 2 are cooled like those of stage 1, without film holes
        module GasTurbine.Parts.Made.Airfoil vaneCore(x: mv, axialChord: vc, meanRadius: path.turbineMean[i], coneIn: x0, coneOut: x1, hubIn: h0 + 2 mm, hubOut: h1 + 2 mm, tipIn: t1 + 12 mm, tipOut: t1 + 12 mm,
          bladeSpeed: 0, swirlIn: path.turbineSwirl1[i], swirlOut: path.turbineSwirl2[i], from: 0.07, to: 0.7, thicknessHub: 0.17 - 2 * inputs.wall / vc, thicknessTip: 0.17 - 2 * inputs.wall / vc, edge: 1 mm, sections: 3);
        module GasTurbine.Parts.Made.CoolingHoles vaneSlots(x: mv, axialChord: vc, meanRadius: path.turbineMean[i], bladeSpeed: 0, swirlIn: path.turbineSwirl1[i], swirlOut: path.turbineSwirl2[i],
          lowRadius: h0 + 6 mm, highRadius: t1 - 8 mm, start: [0.68], finish: [1.03], side: [0 mm], many: [12], diameter: [1 mm]);
        append vaneCore.solid to vaneCuts;
        for each one in vaneSlots.tools { append one to vaneCuts; }
      }
      module Geometry.Boolean.BooleanDifference vane(target: vaneWhole.solid, tool: vaneCuts[0], tools: vaneCuts);
      module Geometry.Assembly.Component vanePart(solids: [vane.solid], name: "Turbine vane " + ["1", "2", "3", "4"][i], parent: "Turbine stator", material: "Inconel 625", colour: "#c2a57c");
      module Geometry.Assembly.Component pinPart(solids: [pin.solid], name: "Vane pin", parent: "Turbine stator", material: "Inconel 625", colour: "#6f675c");
      module GasTurbine.Parts.Made.RingOf vaneRing(solid: vanePart.parts[0], also: [pinPart.parts[0]], count: vanes, every: inputs.every);
      for each one in vaneRing.upper { append one to vanesUpper; }
      for each one in vaneRing.lower { append one to vanesLower; }

      // diaphragm in two halves: a fork that holds the vane ribs, a web, and a seal land over the grooved arms of the discs
      let Length j = (path.bladeX[i - 1] + path.bladeX[i]) / 2;
      let Length land = 385 mm + inputs.seal;
      module GasTurbine.Parts.Made.HoleRing pinHoles(x: mv - 19 mm, length: 38 mm, circle: hm - 18 mm, diameter: 6.1 mm, count: vanes, offset: 0.5);
      for each side in [0, 1] {
        module GasTurbine.Parts.Made.Turned diaphragm(x: [mv - 18 mm, mv - 6.2 mm, mv - 6.2 mm, mv + 6.2 mm, mv + 6.2 mm, mv + 18 mm, mv + 18 mm, mv + 10 mm, mv + 10 mm, j + 15 mm, j + 15 mm, j - 15 mm, j - 15 mm, mv - 10 mm, mv - 10 mm, mv - 18 mm],
          r: [hm - 9 mm, hm - 9 mm, hm - 24.5 mm, hm - 24.5 mm, hm - 9 mm, hm - 9 mm, hm - 38 mm, hm - 46 mm, land + 12 mm, land + 12 mm, land, land, land + 12 mm, land + 12 mm, hm - 46 mm, hm - 38 mm], startAngle: side * 180 deg, sweep: 180 deg);
        module Geometry.Boolean.BooleanDifference pinned(target: diaphragm.solid, tool: if side == 0 then pinHoles.upper[0] else pinHoles.lower[0], tools: if side == 0 then pinHoles.upper else pinHoles.lower);
        module Geometry.Assembly.Component diaphragmPart(solids: [pinned.solid], name: "Diaphragm half", parent: "Turbine stator", material: "Inconel 625", colour: "#877b6b");
        if side == 0 { append diaphragmPart.parts[0] to upper; } else { append diaphragmPart.parts[0] to lower; }
      }
    }
  }
}
