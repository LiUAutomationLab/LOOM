MT WingConfigurator {
  descriptor { version "0.5"; usage Instance; }
  naturalLanguage { summary "Parametric wing: tapered, swept, raised and twisted NACA ribs at the fewest equal stations that respect a maximum rib spacing, two tube spars and stringer curves through the sections. Version 0.2 adds side (mirror), roll (rotation about the chord axis: dihedral for a tailplane, 90 deg for a fin), rootOffset (gap from the plane of symmetry) and a control surface aft of hingeFraction with its hinge tube; version 0.3 adds originX, originY, originZ, where the root leading edge on the plane of symmetry is placed. The defaults give the version 0.1 wing. Version 0.4: With details false, only the root and tip ribs are made, with 8 instead of 16 points per side. Version 0.5: thicknessChange is passed to every rib."; }
  methodSignature {
    value Length span source configuration.span;
    value Length rootChord source configuration.rootChord;
    value Length tipChord source configuration.tipChord;
    value Length sweep source configuration.sweep;
    value Length tipRise source configuration.tipRise;
    value Angle tipTwist source configuration.tipTwist;
    value Real maxCamber source configuration.maxCamber;
    value Real camberPosition source configuration.camberPosition;
    value Real thickness source configuration.thickness;
    value Length maxRibSpacing source configuration.maxRibSpacing;
    value Length ribThickness source configuration.ribThickness;
    value Length sparRadius source configuration.sparRadius;
    value Real side source configuration.side;
    value Angle roll source configuration.roll;
    value Length rootOffset source configuration.rootOffset;
    value Real hingeFraction source configuration.hingeFraction;
    value Angle deflection source configuration.deflection;
    value Length originX source configuration.originX;
    value Length originY source configuration.originY;
    value Length originZ source configuration.originZ;
    value Boolean details source configuration.details;
    value Real thicknessChange source configuration.thicknessChange;
    output List<Solid> ribs source algorithm.ribs;
    output List<Solid> spars source algorithm.spars.solids;
    output List<Curve> stringers source algorithm.stringers.curves;
    output Integer ribCount source algorithm.ribCount;
    output List<Solid> controlRibs source algorithm.flatControl.items;
    output List<Solid> hinge source algorithm.hinge;
    output List<Point> frontSparPoints source algorithm.frontPoints;
    output List<Point> rearSparPoints source algorithm.rearPoints;
  }
  configuration {
    parameter Length span domain [0.5 m,40 m] default 6 m;
    parameter Length rootChord domain [0.01 m,100 m] default 2 m;
    parameter Length tipChord domain [0.01 m,100 m] default 1 m;
    parameter Length sweep domain [-20 m,60 m] default 0.8 m;
    parameter Length tipRise domain [-2 m,5 m] default 0.5 m;
    parameter Angle tipTwist domain [-15 deg,15 deg] default -3 deg;
    parameter Real maxCamber domain [0,0.095] default 0.02;
    parameter Real camberPosition domain [0.1,0.9] default 0.4;
    parameter Real thickness domain [0.06,0.3] default 0.12;
    parameter Length maxRibSpacing domain [0.05 m,10 m] default 0.6 m;
    parameter Length ribThickness domain [0.002 m,0.2 m] default 0.02 m;
    parameter Length sparRadius domain [0.005 m,0.5 m] default 0.035 m;
    parameter Real side domain [-1,1] default 1;
    parameter Angle roll domain [-180 deg,180 deg] default 0 deg;
    parameter Length rootOffset domain [0 m,20 m] default 0 m;
    parameter Real hingeFraction domain [0.5,1] default 1;
    parameter Angle deflection domain [-30 deg,30 deg] default 0 deg;
    parameter Length originX default 0 m;
    parameter Length originY default 0 m;
    parameter Length originZ default 0 m;
    parameter Boolean details default true;
    parameter Real thicknessChange domain [-0.2,0.2] default 0;
  }
  algorithm {
    // Without details, one bay: only the root and tip ribs, which already fix the shape of the wing.
    module Collections.Math.DivisionsForMaxSpacing bays;
    bays.length = inputs.span; bays.maxSpacing = if inputs.details then inputs.maxRibSpacing else inputs.span; bays.maxDivisions = 40;
    let Integer ribCount = algorithm.bays.divisions + 1;
    let List<Solid> ribs = [];
    let List<List<Point>> sections = [];
    let List<Point> frontPoints = [];
    let List<Point> rearPoints = [];
    let List<List<Solid>> controlRows = [];
    let List<List<Point>> hingeRows = [];
    for each i in range(algorithm.ribCount) {
      module WingConfigurator.library.WingRib rib;
      rib.station = i * algorithm.bays.spacing;
      rib.span = inputs.span; rib.rootChord = inputs.rootChord; rib.tipChord = inputs.tipChord;
      rib.sweep = inputs.sweep; rib.tipRise = inputs.tipRise; rib.tipTwist = inputs.tipTwist;
      rib.maxCamber = inputs.maxCamber; rib.camberPosition = inputs.camberPosition; rib.thickness = inputs.thickness; rib.thicknessChange = inputs.thicknessChange;
      rib.ribThickness = inputs.ribThickness; rib.sparRadius = inputs.sparRadius;
      rib.pointsPerSide = if inputs.details then 16 else 8;
      rib.side = inputs.side; rib.roll = inputs.roll; rib.rootOffset = inputs.rootOffset;
      rib.hingeFraction = inputs.hingeFraction; rib.deflection = inputs.deflection;
      rib.originX = inputs.originX; rib.originY = inputs.originY; rib.originZ = inputs.originZ;
      append rib.plate to ribs;
      append rib.section to sections;
      append rib.frontSparPoint to frontPoints;
      append rib.rearSparPoint to rearPoints;
      append rib.controlPlates to controlRows;
      append rib.hingePoints to hingeRows;
    }
    // Control surface plates, and a hinge tube of half the spar radius from root to tip.
    module Collections.Lists.Flatten<Solid> flatControl;
    flatControl.rows = algorithm.controlRows;
    module Collections.Lists.Flatten<Point> flatHinge;
    flatHinge.rows = algorithm.hingeRows;
    let List<Solid> hinge = [];
    if inputs.hingeFraction < 1 {
      module Geometry.Curves.TwoPointLine hingeAxis;
      module Geometry.Solids.Cylinder hingeTube;
      hingeAxis.startPoint = flatHinge.items[0]; hingeAxis.endPoint = flatHinge.items[algorithm.ribCount - 1];
      hingeTube.axis = hingeAxis.line; hingeTube.radius = inputs.sparRadius / 2;
      append hingeTube.solid to hinge;
    }
    // Spars run from the root rib to the tip rib.
    module Geometry.Curves.TwoPointLine frontAxis;
    module Geometry.Curves.TwoPointLine rearAxis;
    module Geometry.Solids.CylindersAlongLines spars;
    frontAxis.startPoint = algorithm.frontPoints[0]; frontAxis.endPoint = algorithm.frontPoints[algorithm.ribCount - 1];
    rearAxis.startPoint = algorithm.rearPoints[0]; rearAxis.endPoint = algorithm.rearPoints[algorithm.ribCount - 1];
    spars.axes = [frontAxis.line, rearAxis.line]; spars.radius = inputs.sparRadius;
    // Stringers: one curve per section point index, through every rib.
    let List<List<Point>> stringerRows = [];
    for each k in range(count(algorithm.sections[0])) {
      let List<Point> row = [];
      for each section in algorithm.sections { append section[k] to row; }
      append row to stringerRows;
    }
    module Geometry.Curves.InterpolateRows stringers;
    stringers.rows = algorithm.stringerRows;
  }
}
