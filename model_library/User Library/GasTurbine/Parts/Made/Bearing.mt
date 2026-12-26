MT Bearing {
  descriptor { role Part; version "0.1"; usage Template; }
  about { summary "Tilting-pad journal bearing of the GasTurbine, in place on the machine axis: white-metal pads round the journal, a split steel ring that holds them and a split housing. Pads are 0.15 mm clear of the journal."; }
  outputs {
    output List<Solid> pads source steps.pads;
    output List<Solid> upper source steps.upper;
    output List<Solid> lower source steps.lower;
  }
  parameters {
    parameter Length x default -300 mm;
    parameter Length width domain [40 mm,400 mm] default 160 mm;
    parameter Length journal domain [40 mm,300 mm] default 130 mm;       // journal radius
    parameter Length clearance domain [0.05 mm,1 mm] default 0.15 mm;
    parameter Length housing domain [100 mm,600 mm] default 225 mm;      // outside radius of the housing
    parameter Integer padCount domain [3,8] default 5;
  }
  steps {
    let Length a = inputs.x - inputs.width / 2;
    let Length b = inputs.x + inputs.width / 2;
    let Length r0 = inputs.journal + inputs.clearance;
    let Length r1 = inputs.journal + 32 mm;
    let Length r2 = inputs.journal + 58 mm;
    let List<Solid> pads = [];
    for each k in range(inputs.padCount) {
      module GasTurbine.Parts.Made.Turned pad(x: [a, b, b, a], r: [r0, r0, r1, r1], startAngle: (k + 0.1) * 360 deg / inputs.padCount - 90 deg - 180 deg / inputs.padCount, sweep: 288 deg / inputs.padCount);
      module Geometry.Assembly.Component padPart(solids: [pad.solid], name: "Journal pad", parent: "Bearing", material: "Bronze C95400", colour: "#b98a4b");
      append padPart.parts[0] to pads;
    }
    let List<Solid> upper = [];
    let List<Solid> lower = [];
    for each half in [0, 1] {
      module GasTurbine.Parts.Made.Turned ring(x: [a - 12 mm, b + 12 mm, b + 12 mm, b, b, a, a, a - 12 mm], r: [r2, r2, r0 + 6 mm, r0 + 6 mm, r1, r1, r0 + 6 mm, r0 + 6 mm], startAngle: half * 180 deg, sweep: 180 deg);
      module Geometry.Assembly.Component ringPart(solids: [ring.solid], name: "Bearing ring half", parent: "Bearing", material: "Steel 4140", colour: "#6f777f");
      module GasTurbine.Parts.Made.Turned shell(x: [a - 20 mm, b + 20 mm, b + 20 mm, a - 20 mm], r: [r2, r2, inputs.housing, inputs.housing], startAngle: half * 180 deg, sweep: 180 deg);
      module Geometry.Assembly.Component shellPart(solids: [shell.solid], name: "Bearing housing half", parent: "Bearing", material: "Cast Iron Ductile", colour: "#5d6770");
      if half == 0 { append ringPart.parts[0] to upper; append shellPart.parts[0] to upper; } else { append ringPart.parts[0] to lower; append shellPart.parts[0] to lower; }
    }
  }
}
