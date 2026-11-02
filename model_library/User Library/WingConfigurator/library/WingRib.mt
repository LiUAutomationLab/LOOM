MT WingRib {
  descriptor { version "0.4"; usage Template; }
  naturalLanguage { summary "One solid rib plate at a spanwise station. Chord, sweep, rise and twist vary linearly from root to tip; the section is a NACA four-digit airfoil. Version 0.2: the surface can be mirrored (side -1), rolled about the chord axis (0 deg wing, 90 deg fin), start rootOffset from the plane of symmetry, and carry a control surface aft of hingeFraction, deflected about its hinge. Version 0.3: the whole surface can be placed with originX, originY, originZ (the root leading edge at the plane of symmetry moves there). The defaults give the version 0.1 rib. Version 0.4: The thickness ratio can change linearly from root to tip (thicknessChange)."; }
  methodSignature {
    value Length station source configuration.station;
    value Length span source configuration.span;
    value Length rootChord source configuration.rootChord;
    value Length tipChord source configuration.tipChord;
    value Length sweep source configuration.sweep;
    value Length tipRise source configuration.tipRise;
    value Angle tipTwist source configuration.tipTwist;
    value Real maxCamber source configuration.maxCamber;
    value Real camberPosition source configuration.camberPosition;
    value Real thickness source configuration.thickness;
    value Integer pointsPerSide source configuration.pointsPerSide;
    value Length ribThickness source configuration.ribThickness;
    value Real frontSpar source configuration.frontSpar;
    value Real rearSpar source configuration.rearSpar;
    value Length sparRadius source configuration.sparRadius;
    value Real side source configuration.side;
    value Angle roll source configuration.roll;
    value Length rootOffset source configuration.rootOffset;
    value Real hingeFraction source configuration.hingeFraction;
    value Angle deflection source configuration.deflection;
    value Length originX source configuration.originX;
    value Length originY source configuration.originY;
    value Length originZ source configuration.originZ;
    value Real thicknessChange source configuration.thicknessChange;
    output Solid plate source algorithm.plate.solid;
    output List<Point> section source algorithm.airfoil.points;
    output Point frontSparPoint source algorithm.front.point;
    output Point rearSparPoint source algorithm.rear.point;
    output List<Solid> controlPlates source algorithm.controlPlates;
    output List<Point> hingePoints source algorithm.hingePoints;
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
    check inputs.station >= 0 m;
    check inputs.station <= inputs.span;
    check inputs.side * inputs.side == 1;
    check inputs.rearSpar < inputs.hingeFraction;
    // Fraction of the span: 0 at the root, 1 at the tip.
    let Real eta = inputs.station / inputs.span;
    // Thickness ratio of this rib: thickness at the root, thickness + thicknessChange at the tip.
    let Real localThickness = inputs.thickness + eta * inputs.thicknessChange;
    let Length chord = inputs.rootChord + eta * (inputs.tipChord - inputs.rootChord);
    let Angle twist = eta * inputs.tipTwist;
    // Span direction (0, sy, sz) and rise direction (0, ty, tz), both perpendicular to x.
    let Real sy = inputs.side * cos(inputs.roll);
    let Real sz = sin(inputs.roll);
    let Real ty = -inputs.side * sin(inputs.roll);
    let Real tz = cos(inputs.roll);
    let Length along = inputs.rootOffset + inputs.station;
    let Length rise = eta * inputs.tipRise;
    // Leading edge of this rib: placed from the origin along the span and rise directions.
    let Length leX = inputs.originX + eta * inputs.sweep;
    let Length leY = inputs.originY + along * sy + rise * ty;
    let Length leZ = inputs.originZ + along * sz + rise * tz;
    let Length half = inputs.ribThickness / 2;
    module Geometry.Profiles.NacaFourDigitProfile airfoil;
    module Geometry.Points.PointXYZ origin;
    module Geometry.Planes.PlaneThroughPointNormal ribPlane;
    module Geometry.Solids.ExtrudeClosedProfile plate;
    module Geometry.Profiles.NacaCamberPoint front;
    module Geometry.Profiles.NacaCamberPoint rear;
    // The section starts half a plate thickness before the station, so the plate is centred on it.
    airfoil.chord = chord;
    airfoil.maxCamber = inputs.maxCamber; airfoil.camberPosition = inputs.camberPosition;
    airfoil.thickness = algorithm.localThickness; airfoil.pointsPerSide = inputs.pointsPerSide;
    airfoil.leadingEdgeX = leX; airfoil.leadingEdgeY = leY - half * sy; airfoil.leadingEdgeZ = leZ - half * sz;
    airfoil.twist = twist; airfoil.endFraction = inputs.hingeFraction;
    airfoil.roll = inputs.roll; airfoil.side = inputs.side;
    origin.x = leX; origin.y = leY - half * sy; origin.z = leZ - half * sz;
    ribPlane.point = origin.point;
    ribPlane.nx = 0; ribPlane.ny = sy; ribPlane.nz = sz;
    plate.profile = airfoil.profile; plate.plane = ribPlane.plane; plate.distance = inputs.ribThickness;
    // Spar centres on the camber line, in the rib's centre plane. Each spar must fit inside the section.
    front.chord = chord; front.maxCamber = inputs.maxCamber; front.camberPosition = inputs.camberPosition;
    front.thickness = algorithm.localThickness; front.fraction = inputs.frontSpar;
    front.leadingEdgeX = leX; front.leadingEdgeY = leY; front.leadingEdgeZ = leZ;
    front.twist = twist; front.roll = inputs.roll; front.side = inputs.side;
    rear.chord = chord; rear.maxCamber = inputs.maxCamber; rear.camberPosition = inputs.camberPosition;
    rear.thickness = algorithm.localThickness; rear.fraction = inputs.rearSpar;
    rear.leadingEdgeX = leX; rear.leadingEdgeY = leY; rear.leadingEdgeZ = leZ;
    rear.twist = twist; rear.roll = inputs.roll; rear.side = inputs.side;
    check inputs.sparRadius < front.halfThickness;
    check inputs.sparRadius < rear.halfThickness;
    // Control surface: the section aft of the hinge, turned about the hinge, and the hinge point itself.
    let List<Solid> controlPlates = [];
    let List<Point> hingePoints = [];
    if inputs.hingeFraction < 1 {
      module Geometry.Profiles.NacaFourDigitProfile flap;
      module Geometry.Solids.ExtrudeClosedProfile flapPlate;
      module Geometry.Profiles.NacaCamberPoint hinge;
      flap.chord = chord;
      flap.maxCamber = inputs.maxCamber; flap.camberPosition = inputs.camberPosition;
      // The control part is short, so half the points per side are enough.
      flap.thickness = algorithm.localThickness; flap.pointsPerSide = 8;
      flap.leadingEdgeX = leX; flap.leadingEdgeY = leY - half * sy; flap.leadingEdgeZ = leZ - half * sz;
      flap.twist = twist; flap.startFraction = inputs.hingeFraction; flap.deflection = inputs.deflection;
      flap.roll = inputs.roll; flap.side = inputs.side;
      flapPlate.profile = flap.profile; flapPlate.plane = ribPlane.plane; flapPlate.distance = inputs.ribThickness;
      hinge.chord = chord; hinge.maxCamber = inputs.maxCamber; hinge.camberPosition = inputs.camberPosition;
      hinge.thickness = algorithm.localThickness; hinge.fraction = inputs.hingeFraction;
      hinge.leadingEdgeX = leX; hinge.leadingEdgeY = leY; hinge.leadingEdgeZ = leZ;
      hinge.twist = twist; hinge.roll = inputs.roll; hinge.side = inputs.side;
      check inputs.sparRadius / 2 < hinge.halfThickness;
      append flapPlate.solid to controlPlates;
      append hinge.point to hingePoints;
    }
  }
}
