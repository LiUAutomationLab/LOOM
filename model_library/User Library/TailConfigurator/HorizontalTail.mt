MT HorizontalTail {
  descriptor { version "0.3"; usage Instance; }
  naturalLanguage { summary "Horizontal tail on its own axes (x downstream, y to the right, z up; origin on the plane of symmetry at the root leading edge, placed at (originX, originY, originZ)): two mirrored halves of the WingConfigurator wing with a symmetric NACA 00xx section, dihedral as a roll of the section plane, an elevator aft of a hinge line on both halves, and spars carried through the gap between the two root ribs. details is passed to the wing: false keeps only the root and tip ribs."; }
  methodSignature {
    value Length semiSpan source configuration.semiSpan;
    value Length rootOffset source configuration.rootOffset;
    value Length rootChord source configuration.rootChord;
    value Length tipChord source configuration.tipChord;
    value Length sweep source configuration.sweep;
    value Angle dihedral source configuration.dihedral;
    value Real thickness source configuration.thickness;
    value Real elevatorHinge source configuration.elevatorHinge;
    value Angle elevatorDeflection source configuration.elevatorDeflection;
    value Length maxRibSpacing source configuration.maxRibSpacing;
    value Length ribThickness source configuration.ribThickness;
    value Length sparRadius source configuration.sparRadius;
    value Length originX source configuration.originX;
    value Length originY source configuration.originY;
    value Length originZ source configuration.originZ;
    value Boolean details source configuration.details;
    output List<Solid> ribs source algorithm.allRibs.items;
    output List<Solid> spars source algorithm.allSpars.items;
    output List<Solid> carryThrough source algorithm.carryThrough.solids;
    output List<Curve> stringers source algorithm.allStringers.items;
    output List<Solid> elevator source algorithm.allElevator.items;
    output List<Solid> elevatorHinge source algorithm.allHinges.items;
    output Integer ribsPerSide source algorithm.right.ribCount;
  }
  configuration {
    parameter Length semiSpan domain [0.3 m,20 m] default 2.4 m;
    parameter Length rootOffset domain [0 m,5 m] default 0.3 m;
    parameter Length rootChord domain [0.1 m,10 m] default 1.6 m;
    parameter Length tipChord domain [0.1 m,10 m] default 0.7 m;
    parameter Length sweep domain [-2 m,10 m] default 1 m;
    parameter Angle dihedral domain [-20 deg,60 deg] default 6 deg;
    parameter Real thickness domain [0.06,0.2] default 0.1;
    parameter Real elevatorHinge domain [0.5,1] default 0.7;
    parameter Angle elevatorDeflection domain [-30 deg,30 deg] default 0 deg;
    parameter Length maxRibSpacing domain [0.05 m,5 m] default 0.4 m;
    parameter Length ribThickness domain [0.002 m,0.1 m] default 0.015 m;
    parameter Length sparRadius domain [0.005 m,0.2 m] default 0.02 m;
    parameter Length originX default 0 m;
    parameter Length originY default 0 m;
    parameter Length originZ default 0 m;
    parameter Boolean details default true;
  }
  algorithm {
    // The right half is the wing as it is; the left half is the same wing mirrored (side -1).
    module WingConfigurator.WingConfigurator right;
    right.span = inputs.semiSpan; right.rootChord = inputs.rootChord; right.tipChord = inputs.tipChord;
    right.sweep = inputs.sweep; right.tipRise = 0 m; right.tipTwist = 0 deg;
    right.maxCamber = 0; right.thickness = inputs.thickness;
    right.maxRibSpacing = inputs.maxRibSpacing; right.ribThickness = inputs.ribThickness; right.sparRadius = inputs.sparRadius;
    right.roll = inputs.dihedral; right.side = 1; right.rootOffset = inputs.rootOffset;
    right.hingeFraction = inputs.elevatorHinge; right.deflection = inputs.elevatorDeflection;
    right.originX = inputs.originX; right.originY = inputs.originY; right.originZ = inputs.originZ; right.details = inputs.details;
    module WingConfigurator.WingConfigurator left;
    left.span = inputs.semiSpan; left.rootChord = inputs.rootChord; left.tipChord = inputs.tipChord;
    left.sweep = inputs.sweep; left.tipRise = 0 m; left.tipTwist = 0 deg;
    left.maxCamber = 0; left.thickness = inputs.thickness;
    left.maxRibSpacing = inputs.maxRibSpacing; left.ribThickness = inputs.ribThickness; left.sparRadius = inputs.sparRadius;
    left.roll = inputs.dihedral; left.side = -1; left.rootOffset = inputs.rootOffset;
    left.hingeFraction = inputs.elevatorHinge; left.deflection = inputs.elevatorDeflection;
    left.originX = inputs.originX; left.originY = inputs.originY; left.originZ = inputs.originZ; left.details = inputs.details;
    // Carry-through: the front and rear spars continue across the gap between the two root ribs.
    module Geometry.Curves.TwoPointLine frontCarry;
    module Geometry.Curves.TwoPointLine rearCarry;
    module Geometry.Solids.CylindersAlongLines carryThrough;
    frontCarry.startPoint = right.frontSparPoints[0]; frontCarry.endPoint = left.frontSparPoints[0];
    rearCarry.startPoint = right.rearSparPoints[0]; rearCarry.endPoint = left.rearSparPoints[0];
    carryThrough.axes = [frontCarry.line, rearCarry.line]; carryThrough.radius = inputs.sparRadius;
    // One list per part, right half first.
    module Collections.Lists.Flatten<Solid> allRibs;
    module Collections.Lists.Flatten<Solid> allSpars;
    module Collections.Lists.Flatten<Curve> allStringers;
    module Collections.Lists.Flatten<Solid> allElevator;
    module Collections.Lists.Flatten<Solid> allHinges;
    allRibs.rows = [right.ribs, left.ribs];
    allSpars.rows = [right.spars, left.spars];
    allStringers.rows = [right.stringers, left.stringers];
    allElevator.rows = [right.controlRibs, left.controlRibs];
    allHinges.rows = [right.hinge, left.hinge];
  }
}
