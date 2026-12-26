MT ExhaustSection {
  descriptor { role Assembly; version "0.1"; usage Template; }
  about { summary "Exhaust section of the GasTurbine: the split exhaust casing with six streamlined struts that carry the rear bearing hub, the conical diffuser behind it with its tail cone, and sixteen thermocouples round the exhaust."; }
  outputs {
    output Solid casingUpper source steps.casing.upper;
    output Solid casingLower source steps.casing.lower;
    output List<Solid> studs source steps.casing.studs;
    output List<Solid> upper source steps.upper;
    output List<Solid> lower source steps.lower;
    output List<Solid> probesUpper source steps.probes.upper;
    output List<Solid> probesLower source steps.probes.lower;
  }
  parameters {
    parameter Integer probeCount domain [4,32] default 16;
    parameter Length diffuserEnd domain [4800 mm,8000 mm] default 6000 mm;
    parameter Length diffuserRadius domain [900 mm,1600 mm] default 1130 mm;
  }
  steps {
    module GasTurbine.Parts.Made.GasPath path;
    let List<Solid> addUpper = [];
    let List<Solid> addLower = [];
    let List<Length> hubX = [3524 mm, 4300 mm, 4300 mm, 4285 mm, 4285 mm, 3544 mm, 3544 mm, 3524 mm];
    let List<Length> hubR = [508 mm, 470 mm, 225.5 mm, 225.5 mm, 452 mm, 489 mm, 400 mm, 400 mm];
    module GasTurbine.Parts.Made.Turned hubUpper(x: hubX, r: hubR, startAngle: 0 deg, sweep: 180 deg);
    module GasTurbine.Parts.Made.Turned hubLower(x: hubX, r: hubR, startAngle: 180 deg, sweep: 180 deg);
    // a web under the struts carries the bearing housing
    module GasTurbine.Parts.Made.Turned webUpper(x: [3935 mm, 3965 mm, 3965 mm, 3935 mm], r: [226 mm, 226 mm, 470 mm, 470 mm], startAngle: 0 deg, sweep: 180 deg);
    module GasTurbine.Parts.Made.Turned webLower(x: [3935 mm, 3965 mm, 3965 mm, 3935 mm], r: [226 mm, 226 mm, 470 mm, 470 mm], startAngle: 180 deg, sweep: 180 deg);
    append hubUpper.solid to addUpper; append webUpper.solid to addUpper;
    append hubLower.solid to addLower; append webLower.solid to addLower;
    module GasTurbine.Parts.Made.Airfoil strut;
    strut.x = 3900 mm; strut.axialChord = 330 mm; strut.coneIn = 3524 mm; strut.coneOut = 4300 mm; strut.hubIn = 498 mm; strut.hubOut = 460 mm; strut.tipIn = 785 mm; strut.tipOut = 872 mm;
    strut.meanRadius = 650 mm; strut.bladeSpeed = 0; strut.swirlIn = 0; strut.swirlOut = 0; strut.thicknessHub = 0.2; strut.thicknessTip = 0.2; strut.edge = 6 mm; strut.sections = 3;
    module GasTurbine.Parts.Made.RingOf struts(solid: strut.solid, count: 6);
    for each one in struts.upper { append one to addUpper; }
    for each one in struts.lower { append one to addLower; }

    module Geometry.Points.PointXYZ probeAt(x: 4170 mm, z: 700 mm);
    module Geometry.Solids.CylinderAt probeHole(base: probeAt.point, direction: "Z", height: 300 mm, radius: 8.1 mm);
    module GasTurbine.Parts.Made.RingOf probeHoles(solid: probeHole.solid, count: inputs.probeCount);
    module GasTurbine.Parts.Made.SplitCasing casing;
    casing.outerX = [3522 mm, 3560 mm, 3560 mm, 3605 mm, 3605 mm, 4260 mm, 4260 mm, 4300 mm];
    casing.outerR = [800 mm, 804 mm, 1010 mm, 1010 mm, 812 mm, 890 mm, 985 mm, 985 mm];
    casing.innerX = [3522 mm, 4300 mm];
    casing.innerR = [path.turbineTip[8] + 2 mm, 862 mm];
    casing.splitX = [3605 mm, 4260 mm]; casing.splitR = [950 mm, 985 mm];
    casing.splitWidth = 140 mm; casing.splitThickness = 40 mm; casing.splitStud = 30 mm; casing.splitPitch = 120 mm;
    casing.ringX = [3582.5 mm, 4280 mm]; casing.ringR = [970 mm, 950 mm]; casing.ringCount = [56, 48]; casing.ringHole = [33 mm, 27 mm]; casing.ringDepth = [50 mm, 46 mm];
    casing.cutsUpper = probeHoles.upper; casing.cutsLower = probeHoles.lower; casing.addUpper = addUpper; casing.addLower = addLower;
    casing.material = "Stainless Steel 304"; casing.colour = "#c6c2bb";

    // diffuser and tail cone
    module GasTurbine.Parts.Made.HoleRing rearHoles(x: 4290 mm, length: 50 mm, circle: 950 mm, diameter: 27 mm, count: 48, offset: 0.5);
    let List<Solid> upper = [];
    let List<Solid> lower = [];
    for each half in [0, 1] {
      let Length e = inputs.diffuserEnd;
      let Length r = inputs.diffuserRadius;
      module GasTurbine.Parts.Made.Turned coneShape(x: [4300 mm, 4325 mm, 4325 mm, e - 20 mm, e - 20 mm, e, e, 4300 mm], r: [985 mm, 985 mm, 875 mm, r + 10 mm, r + 70 mm, r + 70 mm, r, 862 mm], startAngle: half * 180 deg, sweep: 180 deg);
      module Geometry.Boolean.BooleanDifference coneCut(target: coneShape.solid, tool: if half == 0 then rearHoles.upper[0] else rearHoles.lower[0], tools: if half == 0 then rearHoles.upper else rearHoles.lower);
      module Geometry.Assembly.Component conePart(solids: [coneCut.solid], name: "Exhaust diffuser half", parent: "Exhaust", material: "Stainless Steel 304", colour: "#b8b4ad");
      module GasTurbine.Parts.Made.Turned tailShape(x: [4300 mm, 5000 mm, 5450 mm, 5450 mm, 4995 mm, 4300 mm], r: [470 mm, 400 mm, 160 mm, 150 mm, 392 mm, 462 mm], startAngle: half * 180 deg, sweep: 180 deg);
      module Geometry.Assembly.Component tailPart(solids: [tailShape.solid], name: "Tail cone half", parent: "Exhaust", material: "Stainless Steel 304", colour: "#b8b4ad");
      for each one in [conePart.parts[0], tailPart.parts[0]] { if half == 0 { append one to upper; } else { append one to lower; } }
    }
    // thermocouples
    module Geometry.Points.PointXYZ tip(x: 4170 mm, z: 690 mm);
    module Geometry.Solids.CylinderAt stem(base: tip.point, direction: "Z", height: 250 mm, radius: 8 mm);
    module Geometry.Points.PointXYZ headAt(x: 4170 mm, z: 925 mm);
    module Geometry.Solids.CylinderAt head(base: headAt.point, direction: "Z", height: 45 mm, radius: 20 mm);
    module Geometry.Boolean.BooleanUnion probe(target: stem.solid, tool: head.solid);
    module Geometry.Assembly.Component probePart(solids: [probe.solid], name: "Exhaust thermocouple", parent: "Instruments", material: "Stainless Steel 316", colour: "#3c6ea5");
    module GasTurbine.Parts.Made.RingOf probes(solid: probePart.parts[0], count: inputs.probeCount);
  }
}
