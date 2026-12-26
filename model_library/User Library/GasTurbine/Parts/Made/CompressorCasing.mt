MT CompressorCasing {
  // The split casing round the compressor: its bore is the casing line of the gas path.
  descriptor { role Part; version "0.1"; usage Template; }

  about { summary "Compressor casing of the GasTurbine in two halves: bore on the gas path, flanges to the inlet casing and to the combustor casing, split flanges, pockets, bush bores and seats for the three rows of turning vanes, grooves for the feet of the fixed vanes, and two bleed slots with their ports in the upper half."; }

  outputs {
    output Solid upper source steps.casing.upper;
    output Solid lower source steps.casing.lower;
    output List<Solid> studs source steps.casing.studs;
  }

  parameters {
    parameter Length guideX default 178 mm;                    // the inlet guide vanes' spindle
    parameter Integer guideCount domain [12,60] default 24;
    parameter Length spindle domain [10 mm,40 mm] default 20 mm;
    parameter List<Length> pocket default [561 mm, 546.5 mm, 530.5 mm]; // of the three turning vane rows: bottom of the pockets for their feet
    parameter List<Length> seat default [602 mm, 590 mm, 574 mm];       // and where the collars of their bushes sit
    parameter Length bleedDepth domain [20 mm,45 mm] default 36 mm;
    parameter List<Length> bleedFrom default [515 mm, 506 mm];          // the ports start behind the vane feet and meet the bleed slots
    parameter List<Length> bleedX default [959.05 mm, 1293.56 mm];
    parameter List<Angle> bleedAngle default [60 deg, 120 deg];
    parameter Length bleedBore domain [40 mm,200 mm] default 128 mm;
  }

  steps {
    module GasTurbine.Parts.Made.GasPath path;
    let List<Length> innerX = [90 mm];
    let List<Length> innerR = [path.compressorTip[0] + 0.5 mm];
    for each k in range(count(path.compressorGapX)) { append path.compressorGapX[k] to innerX; append path.compressorTip[k] to innerR; }
    append 1640 mm to innerX;
    append path.compressorTip[28] to innerR;

    let List<Solid> upperCuts = [];
    let List<Solid> lowerCuts = [];
    // the grooves that hold the feet of the fixed vanes (stages 3 to 14), 0.05 mm wider all round than the feet in CompressorStator
    let Length g = 0.05 mm;
    for each k in range(12) {
      let Integer i = k + 2;
      let Length x1 = path.compressorGapX[2 * i + 1];
      let Length x2 = path.compressorGapX[2 * i + 2];
      let Length t1 = path.compressorTip[2 * i + 1];
      let Length t2 = path.compressorTip[2 * i + 2];
      let Boolean bleeds = i == 4 or i == 8;
      let Real climb = (t2 - t1) / (x2 - x1);
      let Length a = x1 + 1 mm;
      let Length b = if bleeds then x2 - 6 mm else x2 - 1 mm;
      let Length w = b - a;
      let Length c = (a + b) / 2;
      let Length tc = t1 + climb * (c - x1);
      let Length p = tc + 0.07 * w + g;
      let Length n = 0.17 * w + g;
      let Length l = 0.30 * w + g;
      let Length d1 = tc + 0.18 * w - g;
      let Length d2 = tc + 0.27 * w + 0.5 mm;
      module GasTurbine.Parts.Made.Turned groove(x: [a - g, b + g, b + g, c + n, c + n, c + l, c + l, c - l, c - l, c - n, c - n, a - g],
        r: [tc - 5 mm, tc - 5 mm, p + climb * w / 2, p + climb * n, d1, d1, d2, d2, d1, d1, p - climb * n, p - climb * w / 2]);
      append groove.solid to upperCuts; append groove.solid to lowerCuts;
      if bleeds {                                                        // a slot round the casing that leads the bleed air to the ports
        module GasTurbine.Parts.Made.Turned bleedSlot(x: [x2 - 5 mm, x2 - 0.5 mm, x2 - 0.5 mm, x2 - 5 mm], r: [t2 - 5 mm, t2 - 5 mm, t2 + inputs.bleedDepth, t2 + inputs.bleedDepth]);
        append bleedSlot.solid to upperCuts; append bleedSlot.solid to lowerCuts;
      }
    }
    let List<Length> rowX = [inputs.guideX, path.statorX[0], path.statorX[1]];
    let List<Integer> rowCount = [inputs.guideCount, path.statorCount[0], path.statorCount[1]];
    for each row in range(3) {
      module Geometry.Points.PointXYZ spot(x: rowX[row], z: 450 mm);
      module Geometry.Solids.CylinderAt bore(base: spot.point, direction: "Z", height: 250 mm, radius: inputs.spindle / 2 + 0.1 mm);
      module GasTurbine.Parts.Made.RingOf bores(solid: bore.solid, count: rowCount[row]);
      for each one in bores.upper { append one to upperCuts; }
      for each one in bores.lower { append one to lowerCuts; }
      module Geometry.Points.PointXYZ pocketAt(x: rowX[row], z: 480 mm);
      module Geometry.Solids.CylinderAt pocket(base: pocketAt.point, direction: "Z", height: inputs.pocket[row] - 480 mm, radius: 34.3 mm);
      module Geometry.Solids.CylinderAt bushBore(base: pocketAt.point, direction: "Z", height: inputs.seat[row] - 470 mm, radius: 14 mm);
      module Geometry.Points.PointXYZ seatAt(x: rowX[row], z: inputs.seat[row]);
      module Geometry.Solids.CylinderAt collarSeat(base: seatAt.point, direction: "Z", height: 110 mm, radius: 23 mm);
      module GasTurbine.Parts.Made.RingOf pockets(solid: pocket.solid, also: [bushBore.solid, collarSeat.solid], count: rowCount[row]);
      for each one in pockets.upper { append one to upperCuts; }
      for each one in pockets.lower { append one to lowerCuts; }
    }
    for each k in range(count(inputs.bleedX)) {
      module Geometry.Points.PointXYZ port(x: inputs.bleedX[k], y: inputs.bleedFrom[k] * cos(inputs.bleedAngle[k]), z: inputs.bleedFrom[k] * sin(inputs.bleedAngle[k]));
      module Geometry.Solids.CylinderAt opening(base: port.point, direction: "vector", dx: 0, dy: cos(inputs.bleedAngle[k]), dz: sin(inputs.bleedAngle[k]), height: 300 mm, radius: inputs.bleedBore / 2);
      append opening.solid to upperCuts;
    }
    module GasTurbine.Parts.Made.SplitCasing casing;
    casing.splitWidth = 80 mm;                                         // ends clear of the grooves
    casing.outerX = [90 mm, 135 mm, 135 mm, 600 mm, 1000 mm, 1590 mm, 1590 mm, 1640 mm];
    casing.outerR = [690 mm, 690 mm, 600 mm, 565 mm, 535 mm, 525 mm, 610 mm, 610 mm];
    casing.innerX = innerX; casing.innerR = innerR;
    casing.splitX = [135 mm, 280 mm, 380 mm, 490 mm, 520 mm, 728 mm, 1000 mm, 1590 mm];   // the studs stand between the spindles of the turning vanes
    casing.splitR = [665 mm, 655 mm, 648 mm, 640 mm, 638 mm, 622 mm, 602 mm, 592 mm];
    casing.ringX = [112.5 mm, 1615 mm]; casing.ringR = [648 mm, 572 mm]; casing.ringCount = [40, 44];
    casing.ringHole = [33 mm, 33 mm]; casing.ringDepth = [50 mm, 60 mm];
    casing.cutsUpper = upperCuts; casing.cutsLower = lowerCuts;
  }
}
