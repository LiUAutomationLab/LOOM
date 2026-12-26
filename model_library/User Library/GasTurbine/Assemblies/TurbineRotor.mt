MT TurbineRotor {
  // The turning half of the turbine.
  descriptor { role Assembly; version "0.1"; usage Template; }

  about { summary "Turbine rotor of the GasTurbine behind stage 1: the discs of stages 2 to 4 with fir-tree slots, bolted cover plates and seal grooves in their arms, their blades with platforms, shanks and three-lobe roots, platform dampers, and the tie bolts that clamp all four discs between the centre shaft and the rear stub shaft. The blades of stage 2 are hollow and cooled; stages 3 and 4 are solid. Stage 1 is TurbineStageOne. The sizes are first estimates, not stress-checked."; }

  outputs {
    output List<Solid> discs source steps.discs;
    output List<Solid> blades source steps.blades;
    output List<Solid> tieBolts source steps.tieBolts;
  }

  parameters {
    parameter Integer every domain [1,10] default 1;           // 3 draws every third blade only: a lighter view
    parameter Length tipGap domain [0.2 mm,5 mm] default 1.5 mm;
    parameter Length boltCircle domain [250 mm,340 mm] default 300 mm;
    parameter Integer boltCount domain [6,24] default 12;
    parameter Length boltDiameter domain [20 mm,60 mm] default 48 mm;
    parameter Length platform domain [3 mm,12 mm] default 5 mm;
    parameter Length slit domain [0.1 mm,2 mm] default 0.4 mm;
    parameter Length rootGap domain [0.02 mm,0.5 mm] default 0.1 mm;
    parameter Length blend domain [0.5 mm,6 mm] default 3.5 mm;
    parameter Length wall domain [1 mm,5 mm] default 2 mm;
  }

  steps {
    module GasTurbine.Parts.Made.GasPath path;
    module Geometry.Planes.StandardPlane across(orientation: "YZ");
    module Geometry.Points.PointXYZ centreA;
    module Geometry.Points.PointXYZ centreB(x: 1 m);
    module Geometry.Curves.TwoPointLine axis(startPoint: centreA.point, endPoint: centreB.point);
    let List<Solid> discs = [];
    let List<Solid> blades = [];
    let List<String> label = ["1", "2", "3", "4"];
    // the fir tree, as in stage 1: half widths, and heights from the hub down; scaled with the room between two blades
    let List<Real> half = [14, 14, 10.5, 10.5, 14.5, 14.5, 8.5, 8.5, 12, 12, 6.5, 6.5, 9.5, 9.5, 7.5];
    let List<Real> high = [10, -15, -21, -26, -31, -33.5, -40, -42, -46.5, -49, -55, -57, -61, -63.5, -66];
    for each i in [1, 2, 3] {                                          // stage 1 is TurbineStageOne
      let Length x1 = path.turbineGapX[2 * i + 1];
      let Length x2 = path.turbineGapX[2 * i + 2];
      let Length h1 = path.turbineHub[2 * i + 1];
      let Length h2 = path.turbineHub[2 * i + 2];
      let Length t1 = path.turbineTip[2 * i + 1] - inputs.tipGap;
      let Length t2 = path.turbineTip[2 * i + 2] - inputs.tipGap;
      let Length mid = path.bladeX[i];
      let Integer many = path.bladeCount[i];
      let Angle pitch = 360 deg / many;
      let Length unit = [1 mm, 1 mm, 1.1 mm, 1.2 mm][i];                // the scale of the fir tree
      let Length w = [34 mm, 34 mm, 40 mm, 44 mm][i];                  // half the width of the rim
      let Length floor = h2 - 70 * unit;                               // bottom of the slots

      // root and slot
      let List<Solid> shapes = [];
      for each kind in [0, 1] {
        let List<Point> outline = [];
        let Length more = kind * inputs.rootGap;
        let Integer first = kind * 2;
        for each side in [1, -1] {
          for each k in range(15 - first) {
            let Integer j = if side == 1 then first + k else 14 - k;
            module Geometry.Points.PointXYZ corner(y: side * (half[j] * unit + more), z: h2 + high[j] * unit + (if kind == 0 then 0 mm else if j == 2 then 10 mm else if j > 12 then -4 * unit else 0 mm));
            append corner.point to outline;
          }
        }
        module Geometry.Profiles.ClosedPolygonProfile section(points: outline);
        module Geometry.Solids.ExtrudeClosedProfile bar(profile: section.profile, plane: across.plane, startOffset: mid - w - kind * 5 mm, distance: 2 * w + kind * 10 mm);
        module Geometry.Operations.FilletEdges eased(solid: bar.solid, radius: 0.8 * unit, selector: "parallel-x");
        append eased.solid to shapes;
      }

      // disc, with two seal grooves in each arm under the vanes
      let Length front = (path.bladeX[i - 1] + mid) / 2;
      let Length back = if i == 3 then 3540 mm else (mid + path.bladeX[i + 1]) / 2;
      let Length g = 381.5 mm;
      module GasTurbine.Parts.Made.Turned body;
      body.x = [mid - w, mid + w, mid + w, mid + 17 mm, mid + 17 mm, back - 12 mm, back - 12 mm, back - 8.5 mm, back - 8.5 mm, back - 5 mm, back - 5 mm, back - 1.5 mm, back - 1.5 mm, back, back,
                mid + 17 mm, mid + 17 mm, mid + 36 mm, mid + 36 mm, mid - 36 mm, mid - 36 mm, mid - 17 mm, mid - 17 mm,
                front, front, front + 1.5 mm, front + 1.5 mm, front + 5 mm, front + 5 mm, front + 8.5 mm, front + 8.5 mm, front + 12 mm, front + 12 mm, mid - 17 mm, mid - 17 mm, mid - w];
      body.r = [h2 - 22 * unit, h2 - 22 * unit, floor - 30 mm, max(floor - 50 mm, 388 mm), 385 mm, 385 mm, g, g, 385 mm, 385 mm, g, g, 385 mm, 385 mm, 350 mm,
                350 mm, 255 mm, 215 mm, 100 mm, 100 mm, 215 mm, 255 mm, 350 mm,
                350 mm, 385 mm, 385 mm, g, g, 385 mm, 385 mm, g, g, 385 mm, 385 mm, max(floor - 50 mm, 388 mm), floor - 30 mm];
      module Geometry.Operations.RotateSolid firstSlot(solid: shapes[1], axis: axis.line, angle: 0 deg - 90 deg - pitch);
      module Geometry.Assembly.ComponentPattern slots(solids: [firstSlot.solid], kind: "round", axis: axis.line, angle: pitch, count: many + 1);
      module GasTurbine.Parts.Made.HoleRing holes(x: mid - 40 mm, length: 80 mm, circle: inputs.boltCircle, diameter: inputs.boltDiameter + 1 mm, count: inputs.boltCount);
      module GasTurbine.Parts.Made.HoleRing plateHoles(x: mid - w - 11 mm, length: 2 * w + 22 mm, circle: floor - 13 mm, diameter: 10.5 mm, count: 24);
      let List<Solid> cuts = [];
      for each group in [slots.copies, holes.all, plateHoles.all] { for each one in group { append one to cuts; } }
      module Geometry.Boolean.BooleanDifference slotted(target: body.solid, tool: cuts[0], tools: cuts);
      module Geometry.Assembly.Component discPart(solids: [slotted.solid], name: "Turbine disc " + label[i], parent: "Turbine rotor", material: "Inconel 718", colour: "#8a8078");
      append discPart.parts[0] to discs;
      // cover plates and their bolts
      for each side in [-1, 1] {
        let Length near = mid + side * (w + 0.2 mm);
        let Length far = mid + side * (w + 5.2 mm);
        module GasTurbine.Parts.Made.Turned plateShape(x: [near, near, far, far, near + side * 9 mm, near + side * 9 mm, far, far], r: [floor - 27 mm, h2 - 11 mm, h2 - 11 mm, h2 - 39 mm, h2 - 39 mm, h2 - 43 mm, h2 - 43 mm, floor - 27 mm]);
        module Geometry.Boolean.BooleanDifference plateCut(target: plateShape.solid, tool: plateHoles.all[0], tools: plateHoles.all);
        module Geometry.Assembly.Component platePart(solids: [plateCut.solid], name: "Cover plate", parent: "Turbine rotor", material: "Inconel 718", colour: "#9a8f84");
        append platePart.parts[0] to discs;
      }
      module GasTurbine.Parts.Fasteners.Stud plateBolt(diameter: 10 mm, along: "X", x: mid - w - 5.2 mm, z: floor - 13 mm, grip: 2 * w + 10.4 mm);
      module Geometry.Assembly.Component plateBoltPart(solids: [plateBolt.solid], name: "Cover plate bolt", parent: "Turbine rotor");
      module GasTurbine.Parts.Made.RingOf plateBolts(solid: plateBoltPart.parts[0], count: 24, offset: 0);
      for each one in plateBolts.upper { append one to discs; }
      for each one in plateBolts.lower { append one to discs; }

      // blade: platform, root, foot and airfoil, joined one by one
      let Length chord = path.bladeChord[i];
      let Real thin = if i == 1 then 0.15 else 0.08;
      module GasTurbine.Parts.Made.Airfoil airfoil(x: mid, axialChord: chord, meanRadius: path.turbineMean[i], coneIn: x1, coneOut: x2, hubIn: h1 - 2 mm, hubOut: h2 - 2 mm, tipIn: t1, tipOut: t2,
        bladeSpeed: path.turbineSpeed[i], swirlIn: path.turbineSwirl2[i], swirlOut: path.turbineSwirl3[i], thicknessHub: 0.2, thicknessTip: thin, edge: 1.8 mm, sections: if i == 3 then 4 else 3);
      module GasTurbine.Parts.Made.Airfoil bladeFoot(x: mid, axialChord: chord, meanRadius: path.turbineMean[i], coneIn: x1, coneOut: x2, hubIn: h1, hubOut: h2, tipIn: t1, tipOut: t2,
        bladeSpeed: path.turbineSpeed[i], swirlIn: path.turbineSwirl2[i], swirlOut: path.turbineSwirl3[i], thicknessHub: 0.2, thicknessTip: thin, edge: 1.8 mm, flare: inputs.blend);
      let Angle sector = pitch - inputs.slit / h2 * 1 rad;
      let Angle shift = [0.4 deg, 0.28 deg, 0.23 deg, 0.11 deg][i];     // the platform stands under the middle of the airfoil
      module GasTurbine.Parts.Made.Turned plate(x: [x1 + 4 mm, x2 - 4 mm, x2 - 4 mm, x1 + 4 mm], r: [h1, h2, h2 - inputs.platform, h1 - inputs.platform], startAngle: 90 deg + shift - sector / 2, sweep: sector);
      module GasTurbine.Parts.Made.Turned under(x: [mid - w - 6 mm, mid + w + 6 mm, mid + w + 6 mm, mid - w - 6 mm], r: [h1 - 1.5 mm, h2 - 1.5 mm, floor - 10 mm, floor - 10 mm], startAngle: 70 deg, sweep: 40 deg);
      module Geometry.Boolean.BooleanIntersection root(target: shapes[0], tool: under.solid);
      module Geometry.Boolean.BooleanUnion based(target: plate.solid, tool: root.solid);
      module Geometry.Boolean.BooleanUnion footed(target: based.solid, tool: bladeFoot.solid);
      module Geometry.Boolean.BooleanUnion joined(target: footed.solid, tool: airfoil.solid);
      let List<Solid> finished = [joined.solid];
      if i == 1 {
        // stage 2 is cooled: a hollow with two ribs, fed through the root, blowing out at the trailing edge and the tip
        module GasTurbine.Parts.Made.Airfoil core(x: mid, axialChord: chord, meanRadius: path.turbineMean[i], coneIn: x1, coneOut: x2, hubIn: h2 - 10 mm, hubOut: h2 - 11 mm, tipIn: t1 - 5 mm, tipOut: t2 - 5 mm,
          bladeSpeed: path.turbineSpeed[i], swirlIn: path.turbineSwirl2[i], swirlOut: path.turbineSwirl3[i], from: 0.07, to: 0.72,
          thicknessHub: 0.2 - 2 * inputs.wall / chord, thicknessTip: thin - 2 * inputs.wall / chord, edge: 1 mm, sections: 3);
        let List<Solid> ribs = [];
        for each f in [0.27, 0.48] {
          module Geometry.Points.PointXYZ ribAt(x: mid + chord * (f - 0.5) - 0.8 mm, y: -30 mm, z: h2 - 6 mm);
          module Geometry.Solids.Box rib(corner: ribAt.point, sizeX: 1.6 mm, sizeY: 60 mm, sizeZ: t2 - h2 + 10 mm);
          append rib.solid to ribs;
        }
        module Geometry.Boolean.BooleanDifference coreParts(target: core.solid, tool: ribs[0], tools: ribs);
        module Geometry.Points.PointXYZ chamberAt(x: mid - 25 mm, y: -7.5 mm, z: h2 - 25 mm);
        module Geometry.Solids.Box chamber(corner: chamberAt.point, sizeX: 48 mm, sizeY: 15 mm, sizeZ: 16.5 mm);
        let List<Solid> hollow = [chamber.solid];
        for each f in [-17, 0, 17] {
          module Geometry.Points.PointXYZ passageAt(x: mid + f * 1 mm, z: h2 - 72 mm);
          module Geometry.Solids.CylinderAt passage(base: passageAt.point, direction: "Z", height: 50 mm, radius: 3.5 mm);
          append passage.solid to hollow;
        }
        module GasTurbine.Parts.Made.Airfoil recess(x: mid, axialChord: chord, meanRadius: path.turbineMean[i], coneIn: x1, coneOut: x2, hubIn: t1 - 2.5 mm, hubOut: t2 - 2.5 mm, tipIn: t1 + 6 mm, tipOut: t2 + 6 mm,
          bladeSpeed: path.turbineSpeed[i], swirlIn: path.turbineSwirl2[i], swirlOut: path.turbineSwirl3[i], from: 0.05, to: 0.8, thicknessHub: 0.112, thicknessTip: 0.112, edge: 0.8 mm, sections: 3);
        module GasTurbine.Parts.Made.CoolingHoles film(x: mid, axialChord: chord, meanRadius: path.turbineMean[i], bladeSpeed: path.turbineSpeed[i], swirlIn: path.turbineSwirl2[i], swirlOut: path.turbineSwirl3[i],
          lowRadius: h1 + 6 mm, highRadius: t1 - 10 mm, start: [0.70], finish: [1.03], side: [0 mm], many: [14], diameter: [1 mm]);
        module Geometry.Boolean.BooleanDifference cored(target: joined.solid, tool: coreParts.solid);
        module Geometry.Boolean.BooleanDifference fed(target: cored.solid, tool: hollow[0], tools: hollow);
        module Geometry.Boolean.BooleanDifference tipped(target: fed.solid, tool: recess.solid);
        module Geometry.Boolean.BooleanDifference blown(target: tipped.solid, tool: film.tools[0], tools: film.tools);
        append blown.solid to finished;
      }
      module Geometry.Assembly.Component bladePart(solids: [finished[count(finished) - 1]], name: "Turbine blade " + label[i], parent: "Turbine rotor", material: "Inconel 718", colour: "#b59a76");
      module GasTurbine.Parts.Made.RingOf ring(solid: bladePart.parts[0], count: many, every: inputs.every, offset: 0);
      for each one in ring.upper { append one to blades; }
      for each one in ring.lower { append one to blades; }
      // dampers
      let List<Point> wedge = [];
      for each k in range(3) { module Geometry.Points.PointXYZ tip(y: [-5 mm, 5 mm, 0 mm][k], z: h2 - [13 mm, 13 mm, 6.5 mm][k]); append tip.point to wedge; }
      module Geometry.Profiles.ClosedPolygonProfile wedgeShape(points: wedge);
      module Geometry.Solids.ExtrudeClosedProfile damper(profile: wedgeShape.profile, plane: across.plane, startOffset: mid - w + 8 mm, distance: 2 * w - 16 mm);
      module Geometry.Assembly.Component damperPart(solids: [damper.solid], name: "Platform damper", parent: "Turbine rotor", material: "Inconel 625", colour: "#6f675c");
      module GasTurbine.Parts.Made.RingOf dampers(solid: damperPart.parts[0], count: many, every: inputs.every, offset: 0.5 + shift / pitch);
      for each one in dampers.upper { append one to blades; }
      for each one in dampers.lower { append one to blades; }
    }
    module GasTurbine.Parts.Fasteners.Stud bolt(diameter: inputs.boltDiameter, along: "X", x: 2725 mm, z: inputs.boltCircle, grip: 855 mm);
    module Geometry.Assembly.Component boltPart(solids: [bolt.solid], name: "Turbine tie bolt", parent: "Turbine rotor");
    module GasTurbine.Parts.Made.RingOf bolts(solid: boltPart.parts[0], count: inputs.boltCount, offset: 0);
    let List<Solid> tieBolts = [];
    for each one in bolts.upper { append one to tieBolts; }
    for each one in bolts.lower { append one to tieBolts; }
  }
}
