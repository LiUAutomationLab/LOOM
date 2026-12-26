MT CasingBolts {
  descriptor { role Assembly; version "0.1"; usage Template; }
  about { summary "The stud rings that hold the casings of the GasTurbine together end to end: inlet to compressor, compressor to combustor, combustor to turbine, turbine to exhaust, exhaust to diffuser; and the burner studs. Sorted into an upper and a lower half."; }
  outputs {
    output List<Solid> upper source steps.upper;
    output List<Solid> lower source steps.lower;
  }
  parameters {
    parameter Integer burnerCount domain [12,40] default 24;
    parameter Length burnerRing domain [640 mm,800 mm] default 700 mm;
  }
  steps {
    let List<Solid> upper = [];
    let List<Solid> lower = [];
    // front of the grip, bolt circle, how many, stud diameter, grip, a nut at both ends or tapped into the wall
    let List<Length> x = [45 mm, 1590 mm, 2600 mm, 3510 mm, 4260 mm];
    let List<Length> r = [648 mm, 572 mm, 1075 mm, 970 mm, 950 mm];
    let List<Integer> many = [40, 44, 64, 56, 48];
    let List<Length> d = [30 mm, 30 mm, 36 mm, 30 mm, 24 mm];
    let List<Length> grip = [90 mm, 50 mm, 100 mm, 95 mm, 65 mm];
    for each k in range(5) {
      module GasTurbine.Parts.Fasteners.Stud stud(diameter: d[k], grip: grip[k], along: "X", endNut: k != 1, x: x[k], z: r[k]);
      module Geometry.Assembly.Component part(solids: [stud.solid], name: "Casing stud", parent: "Casing bolts");
      module GasTurbine.Parts.Made.RingOf ring(solid: part.parts[0], count: many[k]);
      for each one in ring.upper { append one to upper; }
      for each one in ring.lower { append one to lower; }
    }
    // eight M12 studs round each burner flange, tapped into the wall
    let List<Solid> small = [];
    for each j in range(8) {
      let Angle b = (j + 0.5) * 45 deg;
      module GasTurbine.Parts.Fasteners.Stud stud(diameter: 12 mm, grip: 20 mm, along: "X", endNut: false, x: 1620 mm, y: 58 mm * cos(b), z: inputs.burnerRing + 58 mm * sin(b));
      append stud.solid to small;
    }
    module Geometry.Assembly.Component smallPart(solids: small, name: "Burner stud", parent: "Casing bolts");
    module GasTurbine.Parts.Made.RingOf smallRing(solid: smallPart.parts[0], also: [smallPart.parts[1], smallPart.parts[2], smallPart.parts[3], smallPart.parts[4], smallPart.parts[5], smallPart.parts[6], smallPart.parts[7]], count: inputs.burnerCount);
    for each one in smallRing.upper { append one to upper; }
    for each one in smallRing.lower { append one to lower; }
  }
}
