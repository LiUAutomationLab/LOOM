MT Combustor {
  descriptor { role Assembly; version "0.1"; usage Template; }
  about { summary "Combustor of the GasTurbine: the pressure casing, the diffuser behind the compressor with its struts, the inner casing over the shaft, the annular liner with its dome and cooling jacket, 24 burners and the fuel gas ring with a pipe to each burner. All sorted into an upper and a lower half."; }
  outputs {
    output Solid casingUpper source steps.casing.upper;
    output Solid casingLower source steps.casing.lower;
    output List<Solid> studs source steps.casing.studs;
    output List<Solid> upper source steps.upper;
    output List<Solid> lower source steps.lower;
    output List<Solid> burnersUpper source steps.burners.upper;
    output List<Solid> burnersLower source steps.burners.lower;
    output List<Solid> fuelUpper source steps.fuelUpper;
    output List<Solid> fuelLower source steps.fuelLower;
  }
  parameters {
    parameter Integer burnerCount domain [12,40] default 24;
    parameter Length burnerRing domain [640 mm,800 mm] default 700 mm;
    parameter Length wall domain [20 mm,80 mm] default 40 mm;                // casing wall: 2 MPa on 1 m radius gives 50 MPa hoop stress
    parameter Length pawReach domain [1150 mm,1500 mm] default 1320 mm;
  }
  steps {
    module GasTurbine.Parts.Made.GasPath path;
    // ---- pressure casing
    module Geometry.Points.PointXYZ openingAt(x: 1600 mm, z: inputs.burnerRing);
    module Geometry.Solids.CylinderAt opening(base: openingAt.point, direction: "X", height: 130 mm, radius: 45 mm);
    let List<Solid> taps = [];
    for each j in range(8) {
      let Angle b = (j + 0.5) * 45 deg;
      module Geometry.Points.PointXYZ tap(x: 1600 mm, y: 58 mm * cos(b), z: inputs.burnerRing + 58 mm * sin(b));
      module Geometry.Solids.CylinderAt tapped(base: tap.point, direction: "X", height: 66 mm, radius: 6 mm);
      append tapped.solid to taps;
    }
    module GasTurbine.Parts.Made.RingOf openings(solid: opening.solid, also: taps, count: inputs.burnerCount);
    let List<Solid> paws = [];
    for each side in [1, -1] {
      module Geometry.Points.PointXYZ corner(x: 2330 mm, y: if side == 1 then 1015 mm else 0 mm - inputs.pawReach, z: -210 mm);
      module Geometry.Solids.Box paw(corner: corner.point, sizeX: 220 mm, sizeY: inputs.pawReach - 1015 mm, sizeZ: 100 mm);
      append paw.solid to paws;
    }
    module GasTurbine.Parts.Made.SplitCasing casing;
    casing.outerX = [1640 mm, 1680 mm, 2600 mm, 2600 mm, 2650 mm];
    casing.outerR = [960 mm + inputs.wall, 1000 mm + inputs.wall, 1000 mm + inputs.wall, 1110 mm, 1110 mm];
    casing.innerX = [1640 mm, 1700 mm, 1700 mm, 1740 mm, 2650 mm];
    casing.innerR = [500 mm, 500 mm, 960 mm, 1000 mm, 1000 mm];
    casing.splitX = [1680 mm, 2600 mm];
    casing.splitR = [1145 mm, 1145 mm];
    casing.splitWidth = 130 mm; casing.splitThickness = 60 mm; casing.splitStud = 42 mm; casing.splitPitch = 130 mm;
    casing.ringX = [1667.5 mm, 2625 mm]; casing.ringR = [572 mm, 1075 mm]; casing.ringCount = [44, 64]; casing.ringHole = [30 mm, 39 mm]; casing.ringDepth = [57 mm, 60 mm];
    casing.cutsUpper = openings.upper; casing.cutsLower = openings.lower; casing.addLower = paws;

    // ---- burners
    module GasTurbine.Parts.Made.Burner burner(ringRadius: inputs.burnerRing);
    module GasTurbine.Parts.Made.RingOf burners(solid: burner.solids[0], count: inputs.burnerCount);

    module GasTurbine.Parts.Made.HoleRing domeHoles(x: 2040 mm, length: 30 mm, circle: inputs.burnerRing, diameter: 123 mm, count: inputs.burnerCount, offset: 0.5);
    let List<Solid> upper = [];
    let List<Solid> lower = [];
    for each half in [0, 1] {
      let Angle start = half * 180 deg;
      let List<Solid> made = [];
      // diffuser: outer wall, inner casing over the shaft
      module GasTurbine.Parts.Made.Turned outerWall(x: [1640 mm, 1705 mm, 1950 mm, 1950 mm, 1640 mm], r: [499.8 mm, 499.8 mm, 534 mm, 522 mm, 475.8 mm], startAngle: start, sweep: 180 deg);
      module Geometry.Assembly.Component outerPart(solids: [outerWall.solid], name: "Diffuser outer half", parent: "Combustor", material: "Stainless Steel 410", colour: "#a3a9ae");
      append outerPart.parts[0] to made;
      module GasTurbine.Parts.Made.Turned innerCasing;
      innerCasing.x = [1682 mm, 1950 mm, 1975 mm, 2655 mm, 2655 mm, 2673 mm, 2673 mm, 1962 mm, 1938 mm, 1682 mm];
      innerCasing.r = [440 mm, 424 mm, 342 mm, 342 mm, 520 mm, 520 mm, 326 mm, 326 mm, 408 mm, 424 mm];
      innerCasing.startAngle = start; innerCasing.sweep = 180 deg;
      module Geometry.Assembly.Component innerPart(solids: [innerCasing.solid], name: "Inner casing half", parent: "Combustor", material: "Stainless Steel 410", colour: "#8f969c");
      append innerPart.parts[0] to made;
      // liner: dome, outer and inner wall, and the jacket that guides cooling air along the outer wall
      module GasTurbine.Parts.Made.Turned linerShape;
      linerShape.x = [2050 mm, 2370 mm, 2600 mm, 2669 mm, 2669 mm, 2597 mm, 2368 mm, 2060 mm, 2060 mm, 2400 mm, 2600 mm, 2669 mm, 2669 mm, 2598 mm, 2400 mm, 2050 mm];
      linerShape.r = [812 mm, 812 mm, 700 mm, 627 mm, 619 mm, 692 mm, 804 mm, 804 mm, 598 mm, 588 mm, 566 mm, 560 mm, 552 mm, 558 mm, 580 mm, 590 mm];
      linerShape.startAngle = start; linerShape.sweep = 180 deg;
      module Geometry.Boolean.BooleanDifference linerCut(target: linerShape.solid, tool: if half == 0 then domeHoles.upper[0] else domeHoles.lower[0], tools: if half == 0 then domeHoles.upper else domeHoles.lower);
      module Geometry.Assembly.Component linerPart(solids: [linerCut.solid], name: "Liner half", parent: "Combustor", material: "Hastelloy C-276", colour: "#8b5a3c");
      append linerPart.parts[0] to made;
      module GasTurbine.Parts.Made.Turned jacketShape(x: [2080 mm, 2380 mm, 2615 mm, 2655 mm, 2655 mm, 2612 mm, 2378 mm, 2080 mm], r: [840 mm, 840 mm, 725 mm, 683 mm, 678 mm, 720 mm, 835 mm, 835 mm], startAngle: start, sweep: 180 deg);
      module Geometry.Assembly.Component jacketPart(solids: [jacketShape.solid], name: "Liner jacket half", parent: "Combustor", material: "Stainless Steel 304", colour: "#b3b7ba");
      append jacketPart.parts[0] to made;
      for each one in made { if half == 0 { append one to upper; } else { append one to lower; } }
    }
    // diffuser struts: they hold the inner casing
    module GasTurbine.Parts.Made.Airfoil strut;
    strut.x = 1830 mm; strut.axialChord = 120 mm; strut.coneIn = 1682 mm; strut.coneOut = 1950 mm; strut.hubIn = 440 mm; strut.hubOut = 424 mm; strut.tipIn = 482.06 mm; strut.tipOut = 522 mm;
    strut.meanRadius = 470 mm; strut.bladeSpeed = 0; strut.swirlIn = 0; strut.swirlOut = 0; strut.thicknessHub = 0.16; strut.thicknessTip = 0.16; strut.edge = 3 mm; strut.sections = 3;
    module Geometry.Assembly.Component strutPart(solids: [strut.solid], name: "Diffuser strut", parent: "Combustor", material: "Stainless Steel 410", colour: "#a3a9ae");
    module GasTurbine.Parts.Made.RingOf struts(solid: strutPart.parts[0], count: 16);
    for each one in struts.upper { append one to upper; }
    for each one in struts.lower { append one to lower; }

    // ---- fuel gas ring and the pipe to each burner
    let List<Solid> fuelUpper = [];
    let List<Solid> fuelLower = [];
    let Length ringX = 1470 mm;
    let Length ringR = 880 mm;
    for each half in [0, 1] {
      let List<Solid> round = [];                        // outside and bore of the pipe, each a twelve-sided ring
      for each size in [44 mm, 38 mm] {
        let List<Length> aroundX = [];
        let List<Length> aroundR = [];
        for each k in range(12) { append ringX + size * cos(k * 30 deg) to aroundX; append ringR + size * sin(k * 30 deg) to aroundR; }
        module GasTurbine.Parts.Made.Turned tube(x: aroundX, r: aroundR, startAngle: half * 180 deg + 1 deg, sweep: 178 deg);
        append tube.solid to round;
      }
      module Geometry.Boolean.BooleanDifference pipe(target: round[0], tool: round[1]);
      module Geometry.Assembly.Component tubePart(solids: [pipe.solid], name: "Fuel gas ring half", parent: "Fuel system", material: "Stainless Steel 316", colour: "#c9a227");
      if half == 0 { append tubePart.parts[0] to fuelUpper; } else { append tubePart.parts[0] to fuelLower; }
    }
    module Geometry.Points.PointXYZ p0(x: 1560 mm, z: inputs.burnerRing + 58 mm);
    module Geometry.Points.PointXYZ p1(x: 1560 mm, z: ringR);
    module Geometry.Points.PointXYZ p2(x: ringX + 44 mm, z: ringR);
    module Geometry.Weldments.BentTube pigtail(points: [p0.point, p1.point, p2.point], diameter: 24 mm, wall: 2.5 mm, radius: 34 mm, material: "Stainless Steel 316", colour: "#c9a227");
    module Geometry.Assembly.Component pigtailPart(solids: [pigtail.solid], name: "Burner fuel pipe", parent: "Fuel system");
    module GasTurbine.Parts.Made.RingOf pigtails(solid: pigtailPart.parts[0], count: inputs.burnerCount);
    for each one in pigtails.upper { append one to fuelUpper; }
    for each one in pigtails.lower { append one to fuelLower; }
  }
}
