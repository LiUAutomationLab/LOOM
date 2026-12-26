MT GasTurbine {
  // A single-shaft industrial gas turbine of about 50 MW. Own design, sized from public class figures: Documents/Specification.md.
  // Machine axis X, flow along +X, x = 0 at the front flange of the compressor casing, Z up.
  descriptor { role Assembly; version "0.3"; usage Template; }

  about { summary "Single-shaft industrial gas turbine of about 50 MW: a fourteen stage compressor, an annular combustor with 24 burners, a four stage turbine, split casings with their studs, bearings, exhaust, base frame and main piping. The rotor turns on rotorAngle; casing upper takes every upper half off so the inside shows. A study model, not a certified or buildable design."; }

  outputs {
    output List<Solid> rotor source steps.rotorTurned.solids;
    output List<Solid> lowerHalf source steps.lower;
    output List<Solid> upperHalf source steps.upper;
    output List<Solid> frameAndPiping source steps.outside;
  }

  parameters {
    parameter Angle rotorAngle domain [-360 deg,360 deg] default 0 deg;       // the rotor turns in its two journal bearings
    parameter String casing domain ["closed", "open"] default "closed";       // open: every upper half is lifted off
    parameter String rows domain ["all", "some"] default "some";               // "all" draws every blade and vane: 15 million triangles, which blanks the Studio page
    parameter Boolean outsideShown default true;                               // base frame and piping
  }

  steps {
    // "some" keeps the page quick: every fourth blade and vane with the casing open, every eighth with it closed, when they are out of sight
    let Integer every = if inputs.rows == "all" then 1 else if inputs.casing == "open" then 4 else 8;

    // ---- the rotor: shafts, discs, blades and tie bolts, one turning body
    module GasTurbine.Parts.Made.FrontShaft frontShaft;
    module Geometry.Assembly.Component frontPart(solids: [frontShaft.solid], name: "Front stub shaft", parent: "Rotor");
    module GasTurbine.Parts.Made.CentreShaft centreShaft;
    module Geometry.Assembly.Component centrePart(solids: [centreShaft.solid], name: "Centre shaft", parent: "Rotor");
    module GasTurbine.Parts.Made.RearShaft rearShaft;
    module Geometry.Assembly.Component rearPart(solids: [rearShaft.solid], name: "Rear stub shaft", parent: "Rotor");
    module GasTurbine.Assemblies.CompressorRotor compressorRotor(every: every);
    module GasTurbine.Assemblies.TurbineStageOne turbineOne(every: every);
    module GasTurbine.Assemblies.TurbineRotor turbineRotor(every: every);
    let List<Solid> turning = [frontPart.parts[0], centrePart.parts[0], rearPart.parts[0]];
    for each group in [compressorRotor.discs, compressorRotor.tieBolts, turbineOne.discs, turbineRotor.discs, turbineRotor.tieBolts,
                       compressorRotor.blades, turbineOne.blades, turbineRotor.blades] {
      for each one in group { append one to turning; }
    }

    // ---- the standing halves
    module GasTurbine.Parts.Made.InletCasing inletCasing;
    module GasTurbine.Assemblies.CompressorStator compressorStator(every: every);
    module GasTurbine.Assemblies.Combustor combustor;
    module GasTurbine.Assemblies.TurbineStator turbineStator(every: every);
    module GasTurbine.Assemblies.ExhaustSection exhaust;
    module GasTurbine.Parts.Made.Bearing frontBearing(x: -300 mm, width: 160 mm, journal: 130 mm, housing: 218 mm);
    module GasTurbine.Parts.Made.Bearing rearBearing(x: 3950 mm, width: 160 mm, journal: 120 mm, housing: 225.5 mm);
    module GasTurbine.Parts.Made.ThrustBearing thrustBearing;
    module GasTurbine.Assemblies.CasingBolts casingBolts;

    let List<Solid> lower = [];
    let List<Solid> upper = [];
    let List<String> casingNames = ["Inlet casing", "Compressor casing", "Combustor casing", "Turbine casing", "Exhaust casing"];
    let List<Solid> lowerCasings = [inletCasing.lower, compressorStator.casingLower, combustor.casingLower, turbineStator.casingLower, exhaust.casingLower];
    let List<Solid> upperCasings = [inletCasing.upper, compressorStator.casingUpper, combustor.casingUpper, turbineStator.casingUpper, exhaust.casingUpper];
    for each k in range(5) {
      module Geometry.Assembly.Component lowerPart(solids: [lowerCasings[k]], name: casingNames[k] + ", lower half", parent: "Casings");
      append lowerPart.parts[0] to lower;
      module Geometry.Assembly.Component upperPart(solids: [upperCasings[k]], name: casingNames[k] + ", upper half", parent: "Casings");
      if inputs.casing == "closed" { append upperPart.parts[0] to upper; }
    }
    for each group in [frontBearing.pads, frontBearing.lower, rearBearing.pads, rearBearing.lower, thrustBearing.pads, thrustBearing.lower,
                       combustor.lower, combustor.burnersLower, combustor.fuelLower, turbineStator.lower, exhaust.lower, exhaust.probesLower, compressorStator.leversLower, casingBolts.lower, compressorStator.vanesLower, turbineStator.vanesLower,
                       turbineOne.lower, turbineOne.vanesLower] {
      for each one in group { append one to lower; }
    }
    if inputs.casing == "closed" {
      for each group in [frontBearing.upper, rearBearing.upper, thrustBearing.upper, combustor.upper, combustor.burnersUpper, combustor.fuelUpper, turbineStator.upper,
                         exhaust.upper, exhaust.probesUpper, compressorStator.leversUpper, casingBolts.upper, inletCasing.studs, compressorStator.studs, combustor.studs, turbineStator.studs, exhaust.studs, compressorStator.vanesUpper, turbineStator.vanesUpper,
                         turbineOne.upper, turbineOne.vanesUpper] {
        for each one in group { append one to upper; }
      }
    }

    // ---- the rotor turns about the machine axis, carried by the lower casings
    module Geometry.Points.PointXYZ centre;
    module Geometry.Joints.RevoluteJoint rotorTurned;
    rotorTurned.solids = turning; rotorTurned.parent = lower[0];
    rotorTurned.fromPoint = centre.point; rotorTurned.fromNx = 1; rotorTurned.fromNz = 0;
    rotorTurned.toPoint = centre.point; rotorTurned.toNx = 1; rotorTurned.toNz = 0;
    rotorTurned.angle = inputs.rotorAngle;

    // ---- what stands round the machine
    let List<Solid> outside = [];
    if inputs.outsideShown {
      module GasTurbine.Assemblies.BaseFrame frame;
      module GasTurbine.Assemblies.Piping piping;
      for each one in frame.members { append one to outside; }
      for each one in piping.oil { append one to outside; }
      for each one in piping.fuel { append one to outside; }
      if inputs.casing == "closed" { for each one in piping.bleed { append one to outside; } }
    }
  }
}
