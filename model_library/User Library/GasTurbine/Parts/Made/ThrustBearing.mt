MT ThrustBearing {
  descriptor { role Part; version "0.1"; usage Template; }
  about { summary "Thrust bearing of the GasTurbine: a ring of tilting pads on each side of the collar of the front shaft, each on its split carrier ring. Pads are 0.2 mm clear of the collar."; }
  outputs {
    output List<Solid> pads source steps.pads;
    output List<Solid> upper source steps.upper;
    output List<Solid> lower source steps.lower;
  }
  parameters {
    parameter Length front default -580 mm;            // the collar's two faces
    parameter Length back default -540 mm;
    parameter Integer padCount domain [4,16] default 8;
    parameter Length clearance domain [0.05 mm,1 mm] default 0.2 mm;
  }
  steps {
    let List<Solid> pads = [];
    let List<Solid> upper = [];
    let List<Solid> lower = [];
    for each side in [0, 1] {
      let Length face = if side == 0 then inputs.front - inputs.clearance else inputs.back + inputs.clearance;
      let Real way = if side == 0 then -1 else 1;
      for each k in range(inputs.padCount) {
        module GasTurbine.Parts.Made.Turned pad(x: [face, face + way * 22 mm, face + way * 22 mm, face], r: [142 mm, 142 mm, 188 mm, 188 mm], startAngle: (k + 0.1) * 360 deg / inputs.padCount, sweep: 288 deg / inputs.padCount);
        module Geometry.Assembly.Component padPart(solids: [pad.solid], name: "Thrust pad", parent: "Thrust bearing", material: "Bronze C95400", colour: "#b98a4b");
        append padPart.parts[0] to pads;
      }
      for each half in [0, 1] {
        module GasTurbine.Parts.Made.Turned carrier(x: [face + way * 22 mm, face + way * 38 mm, face + way * 38 mm, face + way * 22 mm], r: [136 mm, 136 mm, 204 mm, 204 mm], startAngle: half * 180 deg, sweep: 180 deg);
        module Geometry.Assembly.Component carrierPart(solids: [carrier.solid], name: "Thrust carrier half", parent: "Thrust bearing", material: "Steel 4140", colour: "#6f777f");
        if half == 0 { append carrierPart.parts[0] to upper; } else { append carrierPart.parts[0] to lower; }
      }
    }
  }
}
