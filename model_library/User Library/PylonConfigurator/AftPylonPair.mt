MT AftPylonPair {
  descriptor { version "0.2"; usage Instance; }
  naturalLanguage { summary "Two engine pods mounted on the sides of an aft fuselage, on the nacelle and tail axes (x downstream, y right, z up). The pylons are the TailConfigurator horizontal tail without an elevator: its root ribs sit on a fuselage of radius fuselageRadius whose axis is at height fuselageCenterZ, its carry-through spars run through the fuselage as an engine beam, and its tips meet the cowls of two PylonNacelles whose axes are podDistance from the fuselage axis, in the direction of the dihedral. The pylon root leading edge is at x = mountX; the pylon tip leading edge is pylonStart behind each inlet lip. details is passed to the nacelles and the pylons."; }
  methodSignature {
    value Length mountX source configuration.mountX;
    value Length fuselageRadius source configuration.fuselageRadius;
    value Length fuselageCenterZ source configuration.fuselageCenterZ;
    value Length podDistance source configuration.podDistance;
    value Angle dihedral source configuration.dihedral;
    value Length nacelleLength source configuration.nacelleLength;
    value Length nacelleRadius source configuration.nacelleRadius;
    value Length pylonStart source configuration.pylonStart;
    value Length rootChord source configuration.rootChord;
    value Length tipChord source configuration.tipChord;
    value Length sweep source configuration.sweep;
    value Real thickness source configuration.thickness;
    value Length maxRibSpacing source configuration.maxRibSpacing;
    value Length ribThickness source configuration.ribThickness;
    value Length sparRadius source configuration.sparRadius;
    value Boolean details source configuration.details;
    output List<Surface> cowls source algorithm.cowls;
    output List<Surface> ducts source algorithm.ducts;
    output List<Surface> coreCowls source algorithm.coreCowls;
    output List<Surface> inletCones source algorithm.inletCones;
    output List<Surface> plugs source algorithm.plugs;
    output List<Solid> tips source algorithm.allTips.items;
    output List<Solid> frames source algorithm.allFrames.items;
    output List<Solid> stringers source algorithm.allStringers.items;
    output List<Solid> pylonRibs source algorithm.beam.ribs;
    output List<Solid> pylonSpars source algorithm.beam.spars;
    output List<Solid> carryThrough source algorithm.beam.carryThrough;
    output List<Curve> pylonLines source algorithm.beam.stringers;
    output Integer ribsPerPylon source algorithm.beam.ribsPerSide;
    output Length seatRadius source algorithm.right.seatRadius;
    output Length pylonSpan source algorithm.pylonSpan;
  }
  configuration {
    parameter Length mountX default 0 m;
    parameter Length fuselageRadius domain [0.2 m,5 m] default 1.1 m;
    parameter Length fuselageCenterZ domain [-5 m,5 m] default 0.3 m;
    parameter Length podDistance domain [0.5 m,20 m] default 2.3 m;
    parameter Angle dihedral domain [-20 deg,60 deg] default 8 deg;
    parameter Length nacelleLength domain [0.5 m,20 m] default 2.6 m;
    parameter Length nacelleRadius domain [0.1 m,5 m] default 0.62 m;
    parameter Length pylonStart domain [0 m,20 m] default 0.6 m;
    parameter Length rootChord domain [0.1 m,10 m] default 1.8 m;
    parameter Length tipChord domain [0.1 m,10 m] default 1.3 m;
    parameter Length sweep domain [-2 m,10 m] default 0.5 m;
    parameter Real thickness domain [0.06,0.2] default 0.14;
    parameter Length maxRibSpacing domain [0.05 m,5 m] default 0.25 m;
    parameter Length ribThickness domain [0.002 m,0.1 m] default 0.015 m;
    parameter Length sparRadius domain [0.005 m,0.2 m] default 0.025 m;
    parameter Boolean details default true;
  }
  algorithm {
    // The pods: their axes lie podDistance from the fuselage axis, along the dihedral, on both sides.
    // The pylon tip (leading edge at mountX + sweep) meets each cowl pylonStart behind the inlet lip.
    let Length podX = inputs.mountX + inputs.sweep - inputs.pylonStart;
    let Length podY = inputs.podDistance * cos(inputs.dihedral);
    let Length podZ = inputs.fuselageCenterZ + inputs.podDistance * sin(inputs.dihedral);
    module PylonConfigurator.library.PylonNacelle right;
    right.originX = algorithm.podX; right.centerY = algorithm.podY; right.centerZ = algorithm.podZ;
    right.length = inputs.nacelleLength; right.radius = inputs.nacelleRadius;
    right.seatStart = inputs.pylonStart; right.seatLength = inputs.tipChord; right.details = inputs.details;
    module PylonConfigurator.library.PylonNacelle left;
    left.originX = algorithm.podX; left.centerY = -algorithm.podY; left.centerZ = algorithm.podZ;
    left.length = inputs.nacelleLength; left.radius = inputs.nacelleRadius;
    left.seatStart = inputs.pylonStart; left.seatLength = inputs.tipChord; left.details = inputs.details;
    // The pylons span the gap between the fuselage skin and the cowl seat.
    let Length pylonSpan = inputs.podDistance - right.seatRadius - inputs.fuselageRadius;
    check algorithm.pylonSpan >= 0.3 m;
    // Both pylons and the beam through the fuselage are the horizontal tail without an elevator.
    module TailConfigurator.HorizontalTail beam;
    beam.originX = inputs.mountX; beam.originY = 0 m; beam.originZ = inputs.fuselageCenterZ;
    beam.rootOffset = inputs.fuselageRadius; beam.semiSpan = algorithm.pylonSpan; beam.dihedral = inputs.dihedral;
    beam.rootChord = inputs.rootChord; beam.tipChord = inputs.tipChord; beam.sweep = inputs.sweep;
    beam.thickness = inputs.thickness; beam.elevatorHinge = 1; beam.details = inputs.details;
    beam.maxRibSpacing = inputs.maxRibSpacing; beam.ribThickness = inputs.ribThickness; beam.sparRadius = inputs.sparRadius;
    // One list per part, right pod first.
    let List<Surface> cowls = [right.cowl, left.cowl];
    let List<Surface> ducts = [right.duct, left.duct];
    let List<Surface> coreCowls = [right.coreCowl, left.coreCowl];
    let List<Surface> inletCones = [right.inletCone, left.inletCone];
    let List<Surface> plugs = [right.plug, left.plug];
    module Collections.Lists.Flatten<Solid> allTips;
    module Collections.Lists.Flatten<Solid> allFrames;
    module Collections.Lists.Flatten<Solid> allStringers;
    allTips.rows = [right.tips, left.tips];
    allFrames.rows = [right.frames, left.frames];
    allStringers.rows = [right.stringers, left.stringers];
  }
}
