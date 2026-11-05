MT WingRib {
  descriptor { version "0.5"; usage Template; }
  naturalLanguage { summary "One rib station, composed from a shared wing section, a fixed plate, ordered spar supports, and an optional control rib."; }
  methodSignature {
    input Length station source configuration.station;
    input Length span source configuration.span;
    input Length rootChord source configuration.rootChord;
    input Length tipChord source configuration.tipChord;
    input Length sweep source configuration.sweep;
    input Length tipRise source configuration.tipRise;
    input Angle tipTwist source configuration.tipTwist;
    input Real maxCamber source configuration.maxCamber;
    input Real camberPosition source configuration.camberPosition;
    input Real thickness source configuration.thickness;
    input Integer pointsPerSide source configuration.pointsPerSide;
    input Length ribThickness source configuration.ribThickness;
    input Real frontSpar source configuration.frontSpar;
    input Real rearSpar source configuration.rearSpar;
    input Length sparRadius source configuration.sparRadius;
    input Real side source configuration.side;
    input Angle roll source configuration.roll;
    input Length rootOffset source configuration.rootOffset;
    input Real hingeFraction source configuration.hingeFraction;
    input Angle deflection source configuration.deflection;
    input Length originX source configuration.originX;
    input Length originY source configuration.originY;
    input Length originZ source configuration.originZ;
    input Real thicknessChange source configuration.thicknessChange;
    output Solid plate source algorithm.fixed.plate;
    output List<Point> section source algorithm.fixed.section;
    output Point frontSparPoint source algorithm.frontSparPoint;
    output Point rearSparPoint source algorithm.rearSparPoint;
    output List<Solid> controlPlates source algorithm.control.plates;
    output List<Point> hingePoints source algorithm.control.hingePoints;
  }
  configuration {
    parameter Length station default 0 m;
    parameter Length span domain [0.1 m,100 m] default 6 m;
    parameter Length rootChord domain [0.01 m,100 m] default 2 m;
    parameter Length tipChord domain [0.01 m,100 m] default 1 m;
    parameter Length sweep default 0.8 m;
    parameter Length tipRise default 0.5 m;
    parameter Angle tipTwist domain [-15 deg,15 deg] default -3 deg;
    parameter Real maxCamber domain [0,0.095] default 0.02;
    parameter Real camberPosition domain [0.1,0.9] default 0.4;
    parameter Real thickness domain [0.01,0.4] default 0.12;
    parameter Integer pointsPerSide domain [4,60] default 16;
    parameter Length ribThickness domain [0.001 m,1 m] default 0.02 m;
    parameter Real frontSpar domain [0.05,0.95] default 0.25;
    parameter Real rearSpar domain [0.05,0.95] default 0.6;
    parameter Length sparRadius domain [0.001 m,1 m] default 0.035 m;
    parameter Real side domain [-1,1] default 1;
    parameter Angle roll domain [-180 deg,180 deg] default 0 deg;
    parameter Length rootOffset domain [0 m,20 m] default 0 m;
    parameter Real hingeFraction domain [0.5,1] default 1;
    parameter Angle deflection domain [-30 deg,30 deg] default 0 deg;
    parameter Length originX default 0 m;
    parameter Length originY default 0 m;
    parameter Length originZ default 0 m;
    parameter Real thicknessChange domain [-0.2,0.2] default 0;
  }
  algorithm {
    check inputs.rearSpar < inputs.hingeFraction;

    module WingConfigurator.library.WingSectionAtStation section;
    section.station = inputs.station;
    section.span = inputs.span;
    section.rootChord = inputs.rootChord;
    section.tipChord = inputs.tipChord;
    section.sweep = inputs.sweep;
    section.tipRise = inputs.tipRise;
    section.tipTwist = inputs.tipTwist;
    section.thickness = inputs.thickness;
    section.thicknessChange = inputs.thicknessChange;
    section.ribThickness = inputs.ribThickness;
    section.side = inputs.side;
    section.roll = inputs.roll;
    section.rootOffset = inputs.rootOffset;
    section.originX = inputs.originX;
    section.originY = inputs.originY;
    section.originZ = inputs.originZ;

    module WingConfigurator.library.RibPlateAtSection fixed;
    fixed.platePlane = section.platePlane;
    fixed.chord = section.chord;
    fixed.twist = section.twist;
    fixed.thicknessRatio = section.thicknessRatio;
    fixed.maxCamber = inputs.maxCamber;
    fixed.camberPosition = inputs.camberPosition;
    fixed.pointsPerSide = inputs.pointsPerSide;
    fixed.side = inputs.side;
    fixed.roll = inputs.roll;
    fixed.ribThickness = inputs.ribThickness;
    fixed.endFraction = inputs.hingeFraction;

    module WingConfigurator.library.CamberSupportsAtSection supports;
    supports.leadingEdge = section.leadingEdge;
    supports.chord = section.chord;
    supports.twist = section.twist;
    supports.thicknessRatio = section.thicknessRatio;
    supports.maxCamber = inputs.maxCamber;
    supports.camberPosition = inputs.camberPosition;
    supports.side = inputs.side;
    supports.roll = inputs.roll;
    supports.fractions = [inputs.frontSpar, inputs.rearSpar];
    supports.radius = inputs.sparRadius;
    let Point frontSparPoint = supports.points[0];
    let Point rearSparPoint = supports.points[1];

    module WingConfigurator.library.ControlRibAtSection control;
    control.platePlane = section.platePlane;
    control.leadingEdge = section.leadingEdge;
    control.chord = section.chord;
    control.twist = section.twist;
    control.thicknessRatio = section.thicknessRatio;
    control.maxCamber = inputs.maxCamber;
    control.camberPosition = inputs.camberPosition;
    control.side = inputs.side;
    control.roll = inputs.roll;
    control.ribThickness = inputs.ribThickness;
    control.hingeFraction = inputs.hingeFraction;
    control.deflection = inputs.deflection;
    control.hingeRadius = inputs.sparRadius / 2;
  }
}
