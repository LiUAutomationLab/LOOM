MT ControlRibAtSection {
  descriptor { usage Template; }
  naturalLanguage { summary "Build the optional plate aft of the hinge and its centre-plane hinge point. A hinge fraction of one leaves both lists empty."; }
  methodSignature {
    input Plane platePlane source configuration.platePlane;
    input Point leadingEdge source configuration.leadingEdge;
    input Length chord source configuration.chord;
    input Angle twist source configuration.twist;
    input Real thicknessRatio source configuration.thicknessRatio;
    input Real maxCamber source configuration.maxCamber;
    input Real camberPosition source configuration.camberPosition;
    input Real side source configuration.side;
    input Angle roll source configuration.roll;
    input Length ribThickness source configuration.ribThickness;
    input Real hingeFraction source configuration.hingeFraction;
    input Angle deflection source configuration.deflection;
    input Length hingeRadius source configuration.hingeRadius;
    output List<Solid> plates source algorithm.plates;
    output List<Point> hingePoints source algorithm.hingePoints;
  }
  configuration {
    parameter Plane platePlane required;
    parameter Point leadingEdge required;
    parameter Length chord required;
    parameter Angle twist required;
    parameter Real thicknessRatio required;
    parameter Real maxCamber required;
    parameter Real camberPosition required;
    parameter Real side required;
    parameter Angle roll required;
    parameter Length ribThickness required;
    parameter Real hingeFraction required;
    parameter Angle deflection required;
    parameter Length hingeRadius required;
  }
  algorithm {
    let List<Solid> plates = [];
    let List<Point> hingePoints = [];
    if inputs.hingeFraction < 1 {
      module WingConfigurator.library.RibPlateAtSection flap;
      flap.platePlane = inputs.platePlane;
      flap.chord = inputs.chord;
      flap.twist = inputs.twist;
      flap.thicknessRatio = inputs.thicknessRatio;
      flap.maxCamber = inputs.maxCamber;
      flap.camberPosition = inputs.camberPosition;
      flap.pointsPerSide = 8;
      flap.side = inputs.side;
      flap.roll = inputs.roll;
      flap.ribThickness = inputs.ribThickness;
      flap.startFraction = inputs.hingeFraction;
      flap.deflection = inputs.deflection;

      module WingConfigurator.library.CamberSupportsAtSection hinge;
      hinge.leadingEdge = inputs.leadingEdge;
      hinge.chord = inputs.chord;
      hinge.twist = inputs.twist;
      hinge.thicknessRatio = inputs.thicknessRatio;
      hinge.maxCamber = inputs.maxCamber;
      hinge.camberPosition = inputs.camberPosition;
      hinge.side = inputs.side;
      hinge.roll = inputs.roll;
      hinge.fractions = [inputs.hingeFraction];
      hinge.radius = inputs.hingeRadius;
      append flap.plate to plates;
      append hinge.points[0] to hingePoints;
    }
  }
}
