MT CompressorRotor {
  // The turning half of the compressor.
  descriptor { role Assembly; version "0.1"; usage Template; }

  about { summary "Compressor rotor of the GasTurbine: fourteen discs clamped between the front stub shaft and the centre shaft by a ring of tie bolts. Stages 1 to 4 have dovetail slots along the axis, closed by a spacer ring under the vanes; stages 5 to 14 carry their blades in one groove turned round the rim (the loading gap and its lock are not drawn). Each blade is one piece: root, platform, foot and airfoil. The root sizes are first estimates, not stress-checked."; }

  outputs {
    output List<Solid> discs source steps.discs;
    output List<Solid> blades source steps.blades;
    output List<Solid> tieBolts source steps.tieBolts;
  }

  parameters {
    parameter Integer every domain [1,10] default 1;           // 3 draws every third blade only: a lighter view
    parameter Length tipGap domain [0.2 mm,5 mm] default 1.2 mm;
    parameter Length platformGap domain [0.1 mm,2 mm] default 0.3 mm;     // between two platforms
    parameter Length rootGap domain [0.02 mm,0.5 mm] default 0.1 mm;      // between a root and its slot
    parameter Length boltCircle domain [100 mm,240 mm] default 205 mm;
    parameter Integer boltCount domain [6,24] default 12;
    parameter Length boltDiameter domain [20 mm,60 mm] default 40 mm;
  }

  steps {
    module GasTurbine.Parts.Made.GasPath path;
    module Geometry.Planes.StandardPlane across(orientation: "YZ");
    module Geometry.Points.PointXYZ centreA;
    module Geometry.Points.PointXYZ centreB(x: 1 m);
    module Geometry.Curves.TwoPointLine axis(startPoint: centreA.point, endPoint: centreB.point);
    let List<Solid> discs = [];
    let List<Solid> blades = [];
    let List<String> label = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14"];
    for each i in range(14) {
      let Length x0 = path.compressorGapX[2 * i];
      let Length x1 = path.compressorGapX[2 * i + 1];
      let Length x2 = path.compressorGapX[2 * i + 2];
      let Length h0 = path.compressorHub[2 * i];
      let Length h1 = path.compressorHub[2 * i + 1];
      let Length h2 = path.compressorHub[2 * i + 2];
      let Length mid = path.rotorX[i];
      let Length w = x1 - x0;
      let Integer many = path.rotorCount[i];
      let Angle pitch = 360 deg / many;
      let Angle sector = pitch - inputs.platformGap / h0 * 1 rad;
      let Length web = max(10 mm, w * 0.14);
      let Length bulb = min(web * 1.5, w * 0.48);
      module GasTurbine.Parts.Made.HoleRing holes(x: mid - 25 mm, length: 50 mm, circle: inputs.boltCircle, diameter: inputs.boltDiameter + 1 mm, count: inputs.boltCount);
      let List<Solid> bodies = [];                                      // the disc, and the root with its platform
      let List<Solid> roots = [];
      if i < 4 {
        // ---- stages 1 to 4: dovetail slots broached along the axis; a spacer ring under the vanes closes them
        let Length s = [1 mm, 1 mm, 0.82 mm, 0.75 mm][i];
        let Length low = h0 - 41.5 * s - 19.5 mm;                       // inside of the rim
        let Length below = 9 * s;
        let List<Real> half = [12, 12, 19, 19, 17];
        let List<Real> high = [13, -20, -32, -38, -40];
        let List<Solid> shapes = [];
        for each kind in [0, 1] {
          let Length more = kind * inputs.rootGap;
          let List<Point> outline = [];
          for each side in [1, -1] {
            for each k in range(5) {
              let Integer j = if side == 1 then k else 4 - k;
              module Geometry.Points.PointXYZ corner(y: side * (half[j] * s + more), z: h0 + high[j] * s + (if j == 0 then kind * 20 mm else if j < 3 then more else 0 mm - 15 * more));
              append corner.point to outline;
            }
          }
          module Geometry.Profiles.ClosedPolygonProfile section(points: outline);
          module Geometry.Solids.ExtrudeClosedProfile bar(profile: section.profile, plane: across.plane, startOffset: if kind == 0 then x0 + 0.3 mm else x0 - 5 mm, distance: if kind == 0 then w - 0.6 mm else w + 10 mm);
          module Geometry.Operations.FilletEdges eased(solid: bar.solid, radius: 1.5 * s, selector: "parallel-x");
          append eased.solid to shapes;
        }
        module GasTurbine.Parts.Made.Turned slottedBody(x: [x0, x1, x1, mid + web, mid + web, mid + bulb, mid + bulb, mid - bulb, mid - bulb, mid - web, mid - web, x0],
          r: [h0 - below - 1 mm, h1 - below - 1 mm, low, low, 150 mm, 135 mm, 95 mm, 95 mm, 135 mm, 150 mm, low, low]);
        module Geometry.Operations.RotateSolid firstSlot(solid: shapes[1], axis: axis.line, angle: 0 deg - 90 deg - pitch);
        module Geometry.Assembly.ComponentPattern slots(solids: [firstSlot.solid], kind: "round", axis: axis.line, angle: pitch, count: many + 1);
        module Geometry.Boolean.BooleanDifference slotted(target: slottedBody.solid, tool: slots.copies[0], tools: slots.copies);
        append slotted.solid to bodies;
        // the spacer's front face keeps the blades in their slots, its lip centres it in the disc
        module GasTurbine.Parts.Made.Turned spacer(x: [x1, x2, x2, x1 + 32 mm, x1 + 12 mm, x1 - 8 mm, x1 - 8 mm, x1], r: [h1, h2, h2 - 38 mm, h1 - 38 mm, low - 9 mm, low - 9 mm, low - 0.1 mm, low - 0.1 mm]);
        module Geometry.Assembly.Component spacerPart(solids: [spacer.solid], name: "Spacer ring " + label[i], parent: "Compressor rotor", material: "Steel 4340", colour: "#848c94");
        append spacerPart.parts[0] to discs;
        module GasTurbine.Parts.Made.Turned plate(x: [x0 + 0.3 mm, x1 - 0.3 mm, x1 - 0.3 mm, x0 + 0.3 mm], r: [h0, h1, h1 - below, h0 - below], startAngle: 90 deg - sector / 2, sweep: sector);
        module GasTurbine.Parts.Made.Turned under(x: [x0, x1, x1, x0], r: [h0 - 2 mm, h1 - 2 mm, h0 - 60 mm, h0 - 60 mm], startAngle: 70 deg, sweep: 40 deg);
        module Geometry.Boolean.BooleanIntersection dovetail(target: shapes[0], tool: under.solid);
        module Geometry.Boolean.BooleanUnion based(target: plate.solid, tool: dovetail.solid);
        append based.solid to roots;
      } else {
        // ---- stages 5 to 14: the roots stand side by side in one groove turned round the rim; the rim runs on under the vanes
        let Length c = (x0 + x1) / 2;
        let Real climb = (h1 - h0) / w;
        let Length p = 0.08 * w;                                        // thickness of the platform
        let Length n = 0.17 * w;                                        // half the width of the neck and of the lobe
        let Length l = 0.30 * w;
        let Length hc = h0 + climb * w / 2;
        let Length d1 = hc - p - 0.12 * w;                              // top and bottom of the shoulder, and the floor
        let Length d2 = d1 - 0.13 * w;
        let Length d3 = d2 - 0.10 * w;
        let Length g = inputs.rootGap / 2;
        module GasTurbine.Parts.Made.Turned grooved(x: [x0, c - n - g, c - n - g, c - l - g, c - l - g, c + l + g, c + l + g, c + n + g, c + n + g, x1, x1, x2, x2, mid + web, mid + web, mid + bulb, mid + bulb, mid - bulb, mid - bulb, mid - web, mid - web, x0],
          r: [h0 - p - g, hc - climb * (n + g) - p - g, d1 + g, d2 + g, d3 - 0.5 mm, d3 - 0.5 mm, d2 + g, d1 + g, hc + climb * (n + g) - p - g, h1 - p - g, h1, h2, h2 - 38 mm, h1 - 46 mm, 150 mm, 135 mm, 95 mm, 95 mm, 135 mm, 150 mm, h0 - 46 mm, h0 - 38 mm]);
        append grooved.solid to bodies;
        module GasTurbine.Parts.Made.Turned hook(x: [x0 + 0.2 mm, x1 - 0.2 mm, x1 - 0.2 mm, c + n, c + n, c + l, c + l, c - l, c - l, c - n, c - n, x0 + 0.2 mm],
          r: [h0 + climb * 0.2 mm, h1 - climb * 0.2 mm, h1 - climb * 0.2 mm - p, hc + climb * n - p, d1, d2, d3, d3, d2, d1, hc - climb * n - p, h0 + climb * 0.2 mm - p], startAngle: 90 deg - sector / 2, sweep: sector);
        append hook.solid to roots;
      }
      module Geometry.Boolean.BooleanDifference disc(target: bodies[0], tool: holes.all[0], tools: holes.all);
      module Geometry.Assembly.Component discPart(solids: [disc.solid], name: "Compressor disc " + label[i], parent: "Compressor rotor", material: "Steel 4340", colour: "#8f979f");
      append discPart.parts[0] to discs;

      // ---- blade: root, foot and airfoil, joined one by one, then repeated round the disc
      let Boolean coarse = i > 3;
      let Real thin = if i < 2 then 0.04 else 0.06;
      let Length flare = [4 mm, 3.5 mm, 3 mm, 2.5 mm, 2 mm, 1.8 mm, 1.6 mm, 1.5 mm, 1.4 mm, 1.3 mm, 1.2 mm, 1.2 mm, 1.2 mm, 1.2 mm][i];
      let Length sink = if i < 4 then 3 mm else 1 mm;
      let Length chord = path.rotorChord[i];
      let Length t0 = path.compressorTip[2 * i] - inputs.tipGap;
      let Length t1 = path.compressorTip[2 * i + 1] - inputs.tipGap;
      module GasTurbine.Parts.Made.Airfoil airfoil(x: mid, axialChord: chord, meanRadius: path.compressorMean[i], coneIn: x0, coneOut: x1, hubIn: h0 - sink, hubOut: h1 - sink, tipIn: t0, tipOut: t1,
        bladeSpeed: path.compressorSpeed[i], swirlIn: path.compressorSwirl1[i], swirlOut: path.compressorSwirl2[i], thicknessHub: 0.1, thicknessTip: thin, edge: chord * 0.012, sections: if i < 2 then 5 else 3, coarse: coarse);
      module GasTurbine.Parts.Made.Airfoil bladeFoot(x: mid, axialChord: chord, meanRadius: path.compressorMean[i], coneIn: x0, coneOut: x1, hubIn: h0, hubOut: h1, tipIn: t0, tipOut: t1,
        bladeSpeed: path.compressorSpeed[i], swirlIn: path.compressorSwirl1[i], swirlOut: path.compressorSwirl2[i], thicknessHub: 0.1, thicknessTip: thin, edge: chord * 0.012, flare: flare, coarse: coarse);
      module Geometry.Boolean.BooleanUnion footed(target: roots[0], tool: bladeFoot.solid);
      module Geometry.Boolean.BooleanUnion joined(target: footed.solid, tool: airfoil.solid);
      module Geometry.Assembly.Component bladePart(solids: [joined.solid], name: "Compressor blade " + label[i], parent: "Compressor rotor", material: "Stainless Steel 17-4PH", colour: "#c3c9cf");
      module GasTurbine.Parts.Made.RingOf ring(solid: bladePart.parts[0], count: many, every: inputs.every, offset: 0);
      for each one in ring.upper { append one to blades; }
      for each one in ring.lower { append one to blades; }
    }

    // tie bolts: from the flange of the front stub shaft to the flange of the centre shaft
    module GasTurbine.Parts.Fasteners.Stud bolt(diameter: inputs.boltDiameter, along: "X", x: 180 mm, z: inputs.boltCircle, grip: 1482 mm);
    module Geometry.Assembly.Component boltPart(solids: [bolt.solid], name: "Compressor tie bolt", parent: "Compressor rotor");
    module GasTurbine.Parts.Made.RingOf bolts(solid: boltPart.parts[0], count: inputs.boltCount, offset: 0);
    let List<Solid> tieBolts = [];
    for each one in bolts.upper { append one to tieBolts; }
    for each one in bolts.lower { append one to tieBolts; }
  }
}
