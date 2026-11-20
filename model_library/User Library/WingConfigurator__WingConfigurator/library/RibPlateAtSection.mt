MT RibPlateAtSection {
  descriptor { usage Template; }
  naturalLanguage { summary "Build one solid rib plate from a chord interval on the offset section plane. The same method makes fixed and deflectable plates."; }
  methodSignature {
    input Plane platePlane source configuration.platePlane;
    input Length chord source configuration.chord;
    input Angle twist source configuration.twist;
    input Real thicknessRatio source configuration.thicknessRatio;
    input Real maxCamber source configuration.maxCamber;
    input Real camberPosition source configuration.camberPosition;
    input Integer pointsPerSide source configuration.pointsPerSide;
    input Real side source configuration.side;
    input Angle roll source configuration.roll;
    input Length ribThickness source configuration.ribThickness;
    input Real startFraction source configuration.startFraction;
    input Real endFraction source configuration.endFraction;
    input Angle deflection source configuration.deflection;
    output Solid plate source algorithm.extrusion.solid;
    output List<Point> section source algorithm.airfoil.points;
  }
  configuration {
    parameter Plane platePlane required;
    parameter Length chord required;
    parameter Angle twist required;
    parameter Real thicknessRatio required;
    parameter Real maxCamber required;
    parameter Real camberPosition required;
    parameter Integer pointsPerSide required;
    parameter Real side required;
    parameter Angle roll required;
    parameter Length ribThickness required;
    parameter Real startFraction default 0;
    parameter Real endFraction default 1;
    parameter Angle deflection default 0 deg;
  }
  algorithm {
    module Geometry.Profiles.NacaFourDigitProfile airfoil;
    airfoil.chord = inputs.chord;
    airfoil.twist = inputs.twist;
    airfoil.thickness = inputs.thicknessRatio;
    airfoil.maxCamber = inputs.maxCamber;
    airfoil.camberPosition = inputs.camberPosition;
    airfoil.pointsPerSide = inputs.pointsPerSide;
    airfoil.side = inputs.side;
    airfoil.roll = inputs.roll;
    airfoil.leadingEdgeX = inputs.platePlane.origin[0];
    airfoil.leadingEdgeY = inputs.platePlane.origin[1];
    airfoil.leadingEdgeZ = inputs.platePlane.origin[2];
    airfoil.startFraction = inputs.startFraction;
    airfoil.endFraction = inputs.endFraction;
    airfoil.deflection = inputs.deflection;

    module Geometry.Solids.ExtrudeClosedProfile extrusion;
    extrusion.profile = airfoil.profile;
    extrusion.plane = inputs.platePlane;
    extrusion.distance = inputs.ribThickness;
  }
}
