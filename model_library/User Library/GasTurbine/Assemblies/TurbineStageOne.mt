MT TurbineStageOne {
  // The quality sample of the turbine: stage 1 with everything a layout leaves out.
  descriptor { role Assembly; version "0.1"; usage Template; }

  about { summary "Turbine stage 1 of the GasTurbine in full detail: a disc with fir-tree slots and through-bolted cover plates, hollow cooled blades (platform, shank, three-lobe fir-tree root, root passages, ribs, film holes, trailing edge holes, recessed tip), platform dampers, hollow cooled vanes with their platforms, hooks and support ring, shroud segments, and the split carrier the segments hang in. The sizes are first estimates; no heat or stress check has been made."; }

  outputs {
    output List<Solid> discs source steps.discs;
    output List<Solid> blades source steps.blades;
    output List<Solid> upper source steps.upper;
    output List<Solid> lower source steps.lower;
    output List<Solid> vanesUpper source steps.vanesUpper;
    output List<Solid> vanesLower source steps.vanesLower;
  }

  parameters {
    parameter Integer every domain [1,10] default 1;
    parameter Length tipGap domain [0.2 mm,5 mm] default 1.5 mm;
    parameter Length boltCircle domain [250 mm,340 mm] default 300 mm;
    parameter Integer boltCount domain [6,24] default 12;
    parameter Length boltHole domain [20 mm,64 mm] default 49 mm;
    parameter Length carrierRadius domain [800 mm,900 mm] default 850 mm;
    parameter Length platform domain [3 mm,12 mm] default 5 mm;
    parameter Length slit domain [0.1 mm,2 mm] default 0.4 mm;            // between two platforms or segments
    parameter Length rootGap domain [0.02 mm,0.5 mm] default 0.1 mm;
    parameter Length blend domain [0.5 mm,6 mm] default 2.5 mm;
    parameter Length wall domain [1 mm,5 mm] default 2 mm;                // of the hollow airfoils
  }

  steps {
    module GasTurbine.Parts.Made.GasPath path;
    let Length x0 = path.turbineGapX[0] + 2 mm;
    let Length x1 = path.turbineGapX[1];
    let Length x2 = path.turbineGapX[2];
    let Length h1 = path.turbineHub[1];
    let Length h2 = path.turbineHub[2];
    let Length t1 = path.turbineTip[1];
    let Length t2 = path.turbineTip[2];
    let Length mid = path.bladeX[0];
    let Length mv = path.vaneX[0];
    let Integer many = path.bladeCount[0];
    let Angle pitch = 360 deg / many;
    module Geometry.Planes.StandardPlane across(orientation: "YZ");
    module Geometry.Points.PointXYZ centreA;
    module Geometry.Points.PointXYZ centreB(x: 1 m);
    module Geometry.Curves.TwoPointLine axis(startPoint: centreA.point, endPoint: centreB.point);

    // ---- the fir tree: half widths and heights from the shank down; the slot is wider by rootGap and 4 mm deeper
    let List<Length> half = [14 mm, 14 mm, 10.5 mm, 10.5 mm, 14.5 mm, 14.5 mm, 8.5 mm, 8.5 mm, 12 mm, 12 mm, 6.5 mm, 6.5 mm, 9.5 mm, 9.5 mm, 7.5 mm];
    let List<Length> high = [562 mm, 537 mm, 531 mm, 526 mm, 521 mm, 518.5 mm, 512 mm, 510 mm, 505.5 mm, 503 mm, 497 mm, 495 mm, 491 mm, 488.5 mm, 486 mm];
    let List<Solid> shapes = [];
    for each kind in [0, 1] {
      let List<Point> outline = [];
      let Length more = kind * inputs.rootGap;
      let Integer first = kind * 2;                       // the slot has no shank: its neck runs out through the rim
      let Integer last = 14;
      for each k in range(last - first + 1) {
        let Integer j = first + k;
        module Geometry.Points.PointXYZ right(y: half[j] + more, z: high[j] + (if kind == 1 and j == 2 then 10 mm else if kind == 1 and j > 12 then -4 mm else 0 mm));
        append right.point to outline;
      }
      for each k in range(last - first + 1) {
        let Integer j = last - k;
        module Geometry.Points.PointXYZ left(y: 0 mm - half[j] - more, z: high[j] + (if kind == 1 and j == 2 then 10 mm else if kind == 1 and j > 12 then -4 mm else 0 mm));
        append left.point to outline;
      }
      module Geometry.Profiles.ClosedPolygonProfile section(points: outline);
      module Geometry.Solids.ExtrudeClosedProfile bar(profile: section.profile, plane: across.plane, startOffset: mid - 34 mm - kind * 5 mm, distance: 68 mm + kind * 10 mm);
      module Geometry.Operations.FilletEdges eased(solid: bar.solid, radius: 0.8 mm, selector: "parallel-x");
      append eased.solid to shapes;
    }

    // ---- disc
    let Length back = (mid + path.bladeX[1]) / 2;
    module GasTurbine.Parts.Made.Turned body;
    body.x = [mid - 34 mm, mid + 34 mm, mid + 34 mm, mid + 17 mm, mid + 17 mm, back - 12 mm, back - 12 mm, back - 8.5 mm, back - 8.5 mm, back - 5 mm, back - 5 mm, back - 1.5 mm, back - 1.5 mm, back, back, mid + 17 mm, mid + 17 mm, mid + 36 mm, mid + 36 mm,
              mid - 36 mm, mid - 36 mm, mid - 17 mm, mid - 17 mm, 2765 mm, 2765 mm, mid - 17 mm, mid - 17 mm, mid - 34 mm];
    body.r = [530 mm, 530 mm, 452 mm, 430 mm, 385 mm, 385 mm, 381.5 mm, 381.5 mm, 385 mm, 385 mm, 381.5 mm, 381.5 mm, 385 mm, 385 mm, 350 mm, 350 mm, 255 mm, 215 mm, 100 mm,
              100 mm, 215 mm, 255 mm, 350 mm, 350 mm, 385 mm, 385 mm, 430 mm, 452 mm];
    module Geometry.Operations.RotateSolid firstSlot(solid: shapes[1], axis: axis.line, angle: 0 deg - 90 deg - pitch);
    module Geometry.Assembly.ComponentPattern slots(solids: [firstSlot.solid], kind: "round", axis: axis.line, angle: pitch, count: many + 1);
    module GasTurbine.Parts.Made.HoleRing holes(x: mid - 40 mm, length: 80 mm, circle: inputs.boltCircle, diameter: inputs.boltHole, count: inputs.boltCount);
    module GasTurbine.Parts.Made.HoleRing plateHoles(x: mid - 45 mm, length: 90 mm, circle: 467 mm, diameter: 10.5 mm, count: 24);
    let List<Solid> cuts = [];
    for each group in [slots.copies, holes.all, plateHoles.all] { for each one in group { append one to cuts; } }
    module Geometry.Boolean.BooleanDifference slotted(target: body.solid, tool: cuts[0], tools: cuts);
    module Geometry.Assembly.Component discPart(solids: [slotted.solid], name: "Turbine disc 1", parent: "Turbine rotor", material: "Inconel 718", colour: "#8a8078");
    let List<Solid> discs = [discPart.parts[0]];
    // cover plates: they hold the blades along the axis and close the cooling air in under the roots
    for each side in [-1, 1] {
      let Length near = mid + side * 34.2 mm;
      let Length far = mid + side * 39.2 mm;
      module GasTurbine.Parts.Made.Turned plateShape(x: [near, near, far, far, near + side * 9 mm, near + side * 9 mm, far, far], r: [455 mm, 541 mm, 541 mm, 513 mm, 513 mm, 509 mm, 509 mm, 455 mm]);
      module Geometry.Boolean.BooleanDifference plateCut(target: plateShape.solid, tool: plateHoles.all[0], tools: plateHoles.all);
      module Geometry.Assembly.Component platePart(solids: [plateCut.solid], name: "Cover plate", parent: "Turbine rotor", material: "Inconel 718", colour: "#9a8f84");
      append platePart.parts[0] to discs;
    }
    module GasTurbine.Parts.Fasteners.Stud plateBolt(diameter: 10 mm, along: "X", x: mid - 39.2 mm, z: 467 mm, grip: 78.4 mm);
    module Geometry.Assembly.Component plateBoltPart(solids: [plateBolt.solid], name: "Cover plate bolt", parent: "Turbine rotor");
    module GasTurbine.Parts.Made.RingOf plateBolts(solid: plateBoltPart.parts[0], count: 24, offset: 0);
    for each one in plateBolts.upper { append one to discs; }
    for each one in plateBolts.lower { append one to discs; }

    // ---- blade: outside first, then hollowed
    let Length chord = path.bladeChord[0];
    module GasTurbine.Parts.Made.Airfoil airfoil;
    airfoil.x = mid; airfoil.axialChord = chord; airfoil.meanRadius = path.turbineMean[0]; airfoil.coneIn = x1; airfoil.coneOut = x2;
    airfoil.hubIn = h1 - 2 mm; airfoil.hubOut = h2 - 2 mm; airfoil.tipIn = t1 - inputs.tipGap; airfoil.tipOut = t2 - inputs.tipGap;
    airfoil.bladeSpeed = path.turbineSpeed[0]; airfoil.swirlIn = path.turbineSwirl2[0]; airfoil.swirlOut = path.turbineSwirl3[0];
    airfoil.thicknessHub = 0.2; airfoil.thicknessTip = 0.15; airfoil.edge = 1.8 mm; airfoil.sections = 5;
    // its foot, spread like a fillet (the fillet tool leaves ragged corners at the nose and tail of an airfoil)
    module GasTurbine.Parts.Made.Airfoil foot;
    foot.x = mid; foot.axialChord = chord; foot.meanRadius = path.turbineMean[0]; foot.coneIn = x1; foot.coneOut = x2;
    foot.hubIn = h1; foot.hubOut = h2; foot.tipIn = t1 - inputs.tipGap; foot.tipOut = t2 - inputs.tipGap;
    foot.bladeSpeed = path.turbineSpeed[0]; foot.swirlIn = path.turbineSwirl2[0]; foot.swirlOut = path.turbineSwirl3[0];
    foot.thicknessHub = 0.2; foot.thicknessTip = 0.15; foot.edge = 1.8 mm; foot.flare = inputs.blend;
    let Angle slitAngle = inputs.slit / h2 * 1 rad;
    module GasTurbine.Parts.Made.Turned plate;
    plate.x = [x1 + 4 mm, x2 - 4 mm, x2 - 4 mm, x1 + 4 mm];
    plate.r = [h1, h2, h2 - inputs.platform, h1 - inputs.platform];
    plate.startAngle = 90.4 deg - (pitch - slitAngle) / 2;   // moved 4 mm against the turning, so the tail of the airfoil stays on its own platform
    plate.sweep = pitch - slitAngle;
    module GasTurbine.Parts.Made.Turned under(x: [mid - 40 mm, mid + 40 mm, mid + 40 mm, mid - 40 mm], r: [h1 - 1.5 mm, h2 - 1.5 mm, 470 mm, 470 mm], startAngle: 70 deg, sweep: 40 deg);
    module Geometry.Boolean.BooleanIntersection root(target: shapes[0], tool: under.solid);
    module Geometry.Boolean.BooleanUnion based(target: plate.solid, tool: root.solid);
    module Geometry.Boolean.BooleanUnion footed(target: based.solid, tool: foot.solid);
    module Geometry.Boolean.BooleanUnion joined(target: footed.solid, tool: airfoil.solid);
    // the hollow: one core along the camber line, two ribs left in it, a chamber in the shank and three passages up the root
    module GasTurbine.Parts.Made.Airfoil core;
    core.x = mid; core.axialChord = chord; core.meanRadius = path.turbineMean[0]; core.coneIn = x1; core.coneOut = x2;
    core.hubIn = 543 mm; core.hubOut = 541 mm; core.tipIn = t1 - inputs.tipGap - 5 mm; core.tipOut = t2 - inputs.tipGap - 5 mm;
    core.bladeSpeed = path.turbineSpeed[0]; core.swirlIn = path.turbineSwirl2[0]; core.swirlOut = path.turbineSwirl3[0];
    core.from = 0.07; core.to = 0.72; core.thicknessHub = 0.2 - 2 * inputs.wall / chord; core.thicknessTip = 0.15 - 2 * inputs.wall / chord; core.edge = 1 mm; core.sections = 5;
    let List<Solid> ribs = [];
    for each f in [0.27, 0.48] {
      module Geometry.Points.PointXYZ ribAt(x: mid + chord * (f - 0.5) - 0.8 mm, y: -30 mm, z: 546 mm);
      module Geometry.Solids.Box rib(corner: ribAt.point, sizeX: 1.6 mm, sizeY: 60 mm, sizeZ: 90 mm);
      append rib.solid to ribs;
    }
    module Geometry.Boolean.BooleanDifference coreParts(target: core.solid, tool: ribs[0], tools: ribs);
    module Geometry.Points.PointXYZ chamberAt(x: mid - 25 mm, y: -7.5 mm, z: 527 mm);
    module Geometry.Solids.Box chamber(corner: chamberAt.point, sizeX: 48 mm, sizeY: 15 mm, sizeZ: 16.5 mm);
    let List<Solid> hollow = [chamber.solid];
    for each f in [-17, 0, 17] {
      module Geometry.Points.PointXYZ passageAt(x: mid + f * 1 mm, z: 480 mm);
      module Geometry.Solids.CylinderAt passage(base: passageAt.point, direction: "Z", height: 50 mm, radius: 3.5 mm);
      append passage.solid to hollow;
    }
    // recessed tip
    module GasTurbine.Parts.Made.Airfoil recess;
    recess.x = mid; recess.axialChord = chord; recess.meanRadius = path.turbineMean[0]; recess.coneIn = x1; recess.coneOut = x2;
    recess.hubIn = t1 - inputs.tipGap - 2.5 mm; recess.hubOut = t2 - inputs.tipGap - 2.5 mm; recess.tipIn = t1 + 4 mm; recess.tipOut = t2 + 4 mm;
    recess.bladeSpeed = path.turbineSpeed[0]; recess.swirlIn = path.turbineSwirl2[0]; recess.swirlOut = path.turbineSwirl3[0];
    recess.from = 0.05; recess.to = 0.8; recess.thicknessHub = 0.112; recess.thicknessTip = 0.112; recess.edge = 0.8 mm; recess.sections = 3;
    module GasTurbine.Parts.Made.CoolingHoles film;
    film.x = mid; film.axialChord = chord; film.meanRadius = path.turbineMean[0]; film.bladeSpeed = path.turbineSpeed[0];
    film.swirlIn = path.turbineSwirl2[0]; film.swirlOut = path.turbineSwirl3[0]; film.lowRadius = h1 + 6 mm; film.highRadius = t1 - 10 mm;
    module Geometry.Boolean.BooleanDifference cored(target: joined.solid, tool: coreParts.solid);
    module Geometry.Boolean.BooleanDifference fed(target: cored.solid, tool: hollow[0], tools: hollow);
    module Geometry.Boolean.BooleanDifference tipped(target: fed.solid, tool: recess.solid);
    module Geometry.Boolean.BooleanDifference blade(target: tipped.solid, tool: film.tools[0], tools: film.tools);
    module Geometry.Assembly.Component bladePart(solids: [blade.solid], name: "Turbine blade 1", parent: "Turbine rotor", material: "Inconel 718", colour: "#b59a76");
    module GasTurbine.Parts.Made.RingOf ring(solid: bladePart.parts[0], count: many, every: inputs.every, offset: 0);
    let List<Solid> blades = [];
    for each one in ring.upper { append one to blades; }
    for each one in ring.lower { append one to blades; }
    // dampers: a loose wedge under each pair of platforms
    let List<Point> wedge = [];
    for each k in range(3) { module Geometry.Points.PointXYZ tip(y: [-5 mm, 5 mm, 0 mm][k], z: [539 mm, 539 mm, 545.5 mm][k]); append tip.point to wedge; }
    module Geometry.Profiles.ClosedPolygonProfile wedgeShape(points: wedge);
    module Geometry.Solids.ExtrudeClosedProfile damper(profile: wedgeShape.profile, plane: across.plane, startOffset: mid - 26 mm, distance: 52 mm);
    module Geometry.Assembly.Component damperPart(solids: [damper.solid], name: "Platform damper", parent: "Turbine rotor", material: "Inconel 625", colour: "#6f675c");
    module GasTurbine.Parts.Made.RingOf dampers(solid: damperPart.parts[0], count: many, every: inputs.every, offset: 0.5 + 0.4 deg / pitch);
    for each one in dampers.upper { append one to blades; }
    for each one in dampers.lower { append one to blades; }

    // ---- the two hooked rows: vane platforms (0) and shroud segments (1), and the split carrier they hang in
    let List<Solid> upper = [];
    let List<Solid> lower = [];
    let List<Solid> vanesUpper = [];
    let List<Solid> vanesLower = [];
    let Integer vanes = path.vaneCount[0];
    let Angle step = 360 deg / vanes;
    let Angle part = step - inputs.slit / t1 * 1 rad;
    let List<Solid> segments = [];
    for each row in [0, 1] {
      let Length a = if row == 0 then x0 else x1 + 2 mm;
      let Length b = if row == 0 then x1 - 2 mm else x2 - 2 mm;
      let Length ra = if row == 0 then path.turbineTip[0] else t1 + (t2 - t1) * 0.04;
      let Length rb = if row == 0 then t1 else t2;
      let Length c = rb + 6 mm;
      let Length m = if row == 0 then mv else mid;
      module GasTurbine.Parts.Made.Turned segment;
      segment.x = [a, b, b, b - 8 mm, b - 8 mm, b - 20 mm, b - 20 mm, b - 14 mm, b - 14 mm, a + 14 mm, a + 14 mm, a + 20 mm, a + 20 mm, a + 8 mm, a + 8 mm, a];
      segment.r = [ra, rb, c, c, c + 18 mm, c + 18 mm, c + 12 mm, c + 12 mm, c, c, c + 12 mm, c + 12 mm, c + 18 mm, c + 18 mm, c, c];
      segment.startAngle = 90 deg - part / 2; segment.sweep = part;
      append segment.solid to segments;
      module GasTurbine.Parts.Made.HoleRing airHoles(x: m - 20 mm, length: 40 mm, circle: 770 mm, diameter: 22 mm, count: 36, offset: 0.5);
      for each side in [0, 1] {
        module GasTurbine.Parts.Made.Turned carrierShape;
        carrierShape.x = [a, a + 20.3 mm, a + 20.3 mm, a + 14.3 mm, a + 14.3 mm, b - 14.3 mm, b - 14.3 mm, b - 20.3 mm, b - 20.3 mm, b, b, m + 12 mm, m + 12 mm, m - 12 mm, m - 12 mm, a];
        carrierShape.r = [c + 18.3 mm, c + 18.3 mm, c + 11.7 mm, c + 11.7 mm, c + 3 mm, c + 3 mm, c + 11.7 mm, c + 11.7 mm, c + 18.3 mm, c + 18.3 mm, c + 44 mm, c + 60 mm, inputs.carrierRadius, inputs.carrierRadius, c + 60 mm, c + 44 mm];
        carrierShape.startAngle = side * 180 deg; carrierShape.sweep = 180 deg;
        module Geometry.Boolean.BooleanDifference carrier(target: carrierShape.solid, tool: if side == 0 then airHoles.upper[0] else airHoles.lower[0], tools: if side == 0 then airHoles.upper else airHoles.lower);
        module Geometry.Assembly.Component carrierPart(solids: [carrier.solid], name: if row == 0 then "Vane carrier half" else "Shroud carrier half", parent: "Turbine stator", material: "Stainless Steel 410", colour: "#9c8f7d");
        if side == 0 { append carrierPart.parts[0] to upper; } else { append carrierPart.parts[0] to lower; }
      }
    }
    module Geometry.Assembly.Component shroudPart(solids: [segments[1]], name: "Shroud segment", parent: "Turbine stator", material: "Inconel 625", colour: "#aaa094");
    module GasTurbine.Parts.Made.RingOf shrouds(solid: shroudPart.parts[0], count: vanes);
    for each one in shrouds.upper { append one to upper; }
    for each one in shrouds.lower { append one to lower; }

    // ---- vane: airfoil between two platforms, open to the cooling air at the top
    let Length vc = path.vaneChord[0];
    let Length hv0 = path.turbineHub[0];
    module GasTurbine.Parts.Made.Airfoil vaneFoil;
    vaneFoil.x = mv; vaneFoil.axialChord = vc; vaneFoil.meanRadius = path.turbineMean[0]; vaneFoil.coneIn = x0; vaneFoil.coneOut = x1;
    vaneFoil.hubIn = hv0 - 2 mm; vaneFoil.hubOut = h1 - 2 mm; vaneFoil.tipIn = path.turbineTip[0] + 2 mm; vaneFoil.tipOut = t1 + 2 mm;
    vaneFoil.bladeSpeed = 0; vaneFoil.swirlIn = path.turbineSwirl1[0]; vaneFoil.swirlOut = path.turbineSwirl2[0];
    vaneFoil.thicknessHub = 0.17; vaneFoil.thicknessTip = 0.17; vaneFoil.edge = 1.8 mm; vaneFoil.sections = 3;
    module GasTurbine.Parts.Made.Turned innerPlate;
    innerPlate.x = [x0, x1 - 2 mm, x1 - 2 mm, mv + 6 mm, mv + 6 mm, mv - 6 mm, mv - 6 mm, x0];
    innerPlate.r = [hv0, h1, h1 - 6 mm, h1 - 6 mm, 535 mm, 535 mm, h1 - 6 mm, h1 - 6 mm];
    innerPlate.startAngle = 90 deg - part / 2; innerPlate.sweep = part;
    module Geometry.Boolean.BooleanUnion vaneTop(target: segments[0], tool: vaneFoil.solid);
    module Geometry.Boolean.BooleanUnion vaneWhole(target: vaneTop.solid, tool: innerPlate.solid);
    module GasTurbine.Parts.Made.Airfoil vaneCore;
    vaneCore.x = mv; vaneCore.axialChord = vc; vaneCore.meanRadius = path.turbineMean[0]; vaneCore.coneIn = x0; vaneCore.coneOut = x1;
    vaneCore.hubIn = hv0 + 2 mm; vaneCore.hubOut = h1 + 2 mm; vaneCore.tipIn = t1 + 12 mm; vaneCore.tipOut = t1 + 12 mm;
    vaneCore.bladeSpeed = 0; vaneCore.swirlIn = path.turbineSwirl1[0]; vaneCore.swirlOut = path.turbineSwirl2[0];
    vaneCore.from = 0.07; vaneCore.to = 0.7; vaneCore.thicknessHub = 0.17 - 2 * inputs.wall / vc; vaneCore.thicknessTip = 0.17 - 2 * inputs.wall / vc; vaneCore.edge = 1 mm; vaneCore.sections = 3;
    module GasTurbine.Parts.Made.CoolingHoles vaneFilm;
    vaneFilm.x = mv; vaneFilm.axialChord = vc; vaneFilm.meanRadius = path.turbineMean[0]; vaneFilm.bladeSpeed = 0;
    vaneFilm.swirlIn = path.turbineSwirl1[0]; vaneFilm.swirlOut = path.turbineSwirl2[0]; vaneFilm.lowRadius = hv0 + 6 mm; vaneFilm.highRadius = t1 - 6 mm;
    vaneFilm.side = [0 mm, 14 mm, -14 mm, 0 mm];
    let List<Solid> vaneCuts = [vaneCore.solid];
    for each one in vaneFilm.tools { append one to vaneCuts; }
    module Geometry.Points.PointXYZ pinAt(x: mv - 18 mm, z: 541 mm);
    module Geometry.Solids.CylinderAt pin(base: pinAt.point, direction: "X", height: 36 mm, radius: 3 mm);
    module Geometry.Solids.CylinderAt pinBore(base: pinAt.point, direction: "X", height: 36 mm, radius: 3.05 mm);
    append pinBore.solid to vaneCuts;
    module Geometry.Boolean.BooleanDifference vane(target: vaneWhole.solid, tool: vaneCuts[0], tools: vaneCuts);
    module Geometry.Assembly.Component vanePart(solids: [vane.solid], name: "Turbine vane 1", parent: "Turbine stator", material: "Inconel 625", colour: "#c2a57c");
    module Geometry.Assembly.Component pinPart(solids: [pin.solid], name: "Vane pin", parent: "Turbine stator", material: "Inconel 625", colour: "#6f675c");
    module GasTurbine.Parts.Made.RingOf vaneRing(solid: vanePart.parts[0], also: [pinPart.parts[0]], count: vanes, every: inputs.every);
    for each one in vaneRing.upper { append one to vanesUpper; }
    for each one in vaneRing.lower { append one to vanesLower; }
    // support ring under the vanes, in two halves
    module GasTurbine.Parts.Made.HoleRing pinHoles(x: mv - 19 mm, length: 38 mm, circle: 541 mm, diameter: 6.1 mm, count: vanes, offset: 0.5);
    for each side in [0, 1] {
      module GasTurbine.Parts.Made.Turned support(x: [mv - 18 mm, mv - 6.2 mm, mv - 6.2 mm, mv + 6.2 mm, mv + 6.2 mm, mv + 18 mm, mv + 18 mm, mv - 18 mm], r: [550 mm, 550 mm, 534.5 mm, 534.5 mm, 550 mm, 550 mm, 520.5 mm, 520.5 mm], startAngle: side * 180 deg, sweep: 180 deg);
      module Geometry.Boolean.BooleanDifference supportCut(target: support.solid, tool: if side == 0 then pinHoles.upper[0] else pinHoles.lower[0], tools: if side == 0 then pinHoles.upper else pinHoles.lower);
      module Geometry.Assembly.Component supportPart(solids: [supportCut.solid], name: "Vane support ring half", parent: "Turbine stator", material: "Inconel 625", colour: "#877b6b");
      if side == 0 { append supportPart.parts[0] to upper; } else { append supportPart.parts[0] to lower; }
    }
  }
}
