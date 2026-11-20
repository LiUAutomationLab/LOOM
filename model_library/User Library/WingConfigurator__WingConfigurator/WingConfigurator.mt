MT WingConfigurator {
  descriptor { version "0.6"; usage Instance; }
  naturalLanguage { summary "Build tapered, swept and twisted ribs at ordered spanwise stations, connect spar and hinge tubes, and interpolate stringers through matching section points. The same wing can be mirrored, rolled and translated. Turning details off keeps only the root and tip ribs and uses fewer profile samples."; }
  methodSignature {
    input Length span source configuration.span;
    input Length rootChord source configuration.rootChord;
    input Length tipChord source configuration.tipChord;
    input Length sweep source configuration.sweep;
    input Length tipRise source configuration.tipRise;
    input Angle tipTwist source configuration.tipTwist;
    input Real maxCamber source configuration.maxCamber;
    input Real camberPosition source configuration.camberPosition;
    input Real thickness source configuration.thickness;
    input Length maxRibSpacing source configuration.maxRibSpacing;
    input Length ribThickness source configuration.ribThickness;
    input Length sparRadius source configuration.sparRadius;
    input Real side source configuration.side;
    input Angle roll source configuration.roll;
    input Length rootOffset source configuration.rootOffset;
    input Real hingeFraction source configuration.hingeFraction;
    input Angle deflection source configuration.deflection;
    input Length originX source configuration.originX;
    input Length originY source configuration.originY;
    input Length originZ source configuration.originZ;
    input Boolean details source configuration.details;
    input Real thicknessChange source configuration.thicknessChange;
    output List<Solid> ribs source algorithm.ribs;
    output List<Solid> spars source algorithm.members.spars;
    output List<Curve> stringers source algorithm.stringers.curves;
    output Integer ribCount source algorithm.ribCount;
    output List<Solid> controlRibs source algorithm.flatControl.items;
    output List<Solid> hinge source algorithm.members.hinge;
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
    let List<Length> stations = [i * bays.spacing for i in range(ribCount)];
    let List<Solid> ribs = [];
    let List<List<Point>> sections = [];
    let List<Point> frontPoints = [];
    let List<Point> rearPoints = [];
    let List<List<Solid>> controlRows = [];
    let List<List<Point>> hingeRows = [];
    for each station in algorithm.stations {
      module WingConfigurator.library.WingRib rib;
      rib.station = station;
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
    module Collections.Lists.Flatten<Solid> flatControl;
    flatControl.rows = algorithm.controlRows;
    module WingConfigurator.library.WingSpanMembers members;
    members.sparRows = [algorithm.frontPoints, algorithm.rearPoints];
    members.hingeRows = algorithm.hingeRows;
    members.sparRadius = inputs.sparRadius;

    // Each column follows one section point index through the ordered ribs.
    module Collections.Lists.Transpose<Point> stringerRows;
    stringerRows.rows = algorithm.sections;
    module Geometry.Curves.InterpolateRows stringers;
    stringers.rows = stringerRows.columns;
  }
}
