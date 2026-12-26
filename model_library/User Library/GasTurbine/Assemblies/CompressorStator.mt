MT CompressorStator {
  // The standing half of the compressor.
  descriptor { role Assembly; version "0.1"; usage Template; }

  about { summary "Compressor stator of the GasTurbine: the split casing, the three turning vane rows with their gear (inlet guide vanes, stages 1 and 2), and the fixed vanes of stages 3 to 14, each hooked by its foot into a groove of the casing. Sorted into an upper and a lower half, so the machine can be shown open."; }

  outputs {
    output Solid casingUpper source steps.casing.upper;
    output Solid casingLower source steps.casing.lower;
    output List<Solid> studs source steps.casing.studs;
    output List<Solid> vanesUpper source steps.vanesUpper;
    output List<Solid> vanesLower source steps.vanesLower;
    output List<Solid> leversUpper source steps.turning.leversUpper;
    output List<Solid> leversLower source steps.turning.leversLower;
  }

  parameters {
    parameter Integer every domain [1,10] default 1;           // 3 draws every third blade only: a lighter view
    parameter Length hubGap domain [0.2 mm,5 mm] default 1 mm;
    parameter Length footGap domain [0.1 mm,2 mm] default 0.25 mm;        // between two vane feet
    parameter Length guideX default 178 mm;
    parameter Integer guideCount domain [12,60] default 24;
    parameter Length ringRadius domain [620 mm,900 mm] default 700 mm;
  }

  steps {
    module GasTurbine.Parts.Made.GasPath path;
    // the casing and the turning vanes share the places of the vanes' feet
    let List<Length> pocket = [561 mm, 546.5 mm, 530.5 mm];
    let List<Length> seat = [602 mm, 590 mm, 574 mm];
    module GasTurbine.Parts.Made.CompressorCasing casing(guideX: inputs.guideX, guideCount: inputs.guideCount, pocket: pocket, seat: seat);
    module GasTurbine.Assemblies.VariableVanes turning(every: inputs.every, hubGap: inputs.hubGap, guideX: inputs.guideX, guideCount: inputs.guideCount, pocket: pocket, seat: seat, ringRadius: inputs.ringRadius);
    let List<Solid> vanesUpper = [];
    let List<Solid> vanesLower = [];
    for each one in turning.vanesUpper { append one to vanesUpper; }
    for each one in turning.vanesLower { append one to vanesLower; }

    // stages 3 to 14: fixed vanes, each with a foot that hooks into a groove of the casing (the same sizes as in CompressorCasing)
    let List<String> label = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14"];
    for each k in range(12) {
      let Integer i = k + 2;
      let Length x1 = path.compressorGapX[2 * i + 1];
      let Length x2 = path.compressorGapX[2 * i + 2];
      let Length t1 = path.compressorTip[2 * i + 1];
      let Length t2 = path.compressorTip[2 * i + 2];
      let Length chord = path.statorChord[i];
      module GasTurbine.Parts.Made.Airfoil airfoil(x: path.statorX[i] - (if i == 4 or i == 8 then 2.5 mm else 0 mm), axialChord: chord, meanRadius: path.compressorMean[i], coneIn: x1, coneOut: x2,
        hubIn: path.compressorHub[2 * i + 1] + inputs.hubGap, hubOut: path.compressorHub[2 * i + 2] + inputs.hubGap, tipIn: t1 + 1 mm, tipOut: t2 + 1 mm,
        bladeSpeed: 0, swirlIn: path.compressorSwirl2[i], swirlOut: path.compressorSwirl3[i], thicknessHub: 0.08, thicknessTip: 0.1, edge: chord * 0.012, sections: 3, coarse: i > 3);
      let Real climb = (t2 - t1) / (x2 - x1);
      let Length a = x1 + 1 mm;
      let Length b = if i == 4 or i == 8 then x2 - 6 mm else x2 - 1 mm;       // the bleed slots lie behind rows 5 and 9
      let Length w = b - a;
      let Length c = (a + b) / 2;
      let Length tc = t1 + climb * (c - x1);
      let Length p = 0.07 * w;
      let Length n = 0.17 * w;
      let Length l = 0.30 * w;
      let Length d1 = tc + p + 0.11 * w;
      let Length d2 = d1 + 0.09 * w;
      let Angle sector = 360 deg / path.statorCount[i] - inputs.footGap / t1 * 1 rad;
      module GasTurbine.Parts.Made.Turned hook(x: [a, b, b, c + n, c + n, c + l, c + l, c - l, c - l, c - n, c - n, a],
        r: [t1 + climb * 1 mm, tc + climb * w / 2, tc + climb * w / 2 + p, tc + climb * n + p, d1, d1, d2, d2, d1, d1, tc - climb * n + p, t1 + climb * 1 mm + p], startAngle: 90 deg - sector / 2, sweep: sector);
      module Geometry.Boolean.BooleanUnion vane(target: hook.solid, tool: airfoil.solid);
      module Geometry.Assembly.Component vanePart(solids: [vane.solid], name: "Compressor vane " + label[i], parent: "Compressor stator", material: "Stainless Steel 17-4PH", colour: "#9fabb8");
      module GasTurbine.Parts.Made.RingOf ring(solid: vanePart.parts[0], count: path.statorCount[i], every: inputs.every);
      for each one in ring.upper { append one to vanesUpper; }
      for each one in ring.lower { append one to vanesLower; }
    }
  }
}
