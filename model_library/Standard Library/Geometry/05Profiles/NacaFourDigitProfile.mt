MT NacaFourDigitProfile {
  descriptor { version "0.2"; usage Template; }
  naturalLanguage { summary "NACA four-digit airfoil, or the part of it between two chord fractions, as a closed planar polygon at a given leading edge. Cosine-like spacing, closed trailing edge, thickness added normal to the chord line. The part can be deflected about its forward end on the camber line (a control surface; positive moves the trailing edge down), twist rotates the section about its leading edge (positive is nose up), roll turns the section plane about the chord (x) axis (0 deg: thickness along +z, as for a wing; 90 deg: thickness along -y, as for a fin) and side -1 mirrors the section offsets to negative y."; }
  methodSignature {
    input Length chord source configuration.chord;
    input Real maxCamber source configuration.maxCamber;
    input Real camberPosition source configuration.camberPosition;
    input Real thickness source configuration.thickness;
    input Integer pointsPerSide source configuration.pointsPerSide;
    input Length leadingEdgeX source configuration.leadingEdgeX;
    input Length leadingEdgeY source configuration.leadingEdgeY;
    input Length leadingEdgeZ source configuration.leadingEdgeZ;
    input Angle twist source configuration.twist;
    input Real startFraction source configuration.startFraction;
    input Real endFraction source configuration.endFraction;
    input Angle deflection source configuration.deflection;
    input Angle roll source configuration.roll;
    input Real side source configuration.side;
    output List<Point> points source algorithm.points;
    output ClosedProfile profile source algorithm.outline.profile;
  }
  configuration {
    parameter Length chord domain [0.001 m,100 m] default 1 m;
    parameter Real maxCamber domain [0,0.095] default 0.02;
    parameter Real camberPosition domain [0.1,0.9] default 0.4;
    parameter Real thickness domain [0.01,0.4] default 0.12;
    parameter Integer pointsPerSide domain [4,60] default 16;
    parameter Length leadingEdgeX default 0 m;
    parameter Length leadingEdgeY default 0 m;
    parameter Length leadingEdgeZ default 0 m;
    parameter Angle twist domain [-30 deg,30 deg] default 0 deg;
    parameter Real startFraction domain [0,0.99] default 0;
    parameter Real endFraction domain [0.01,1] default 1;
    parameter Angle deflection domain [-40 deg,40 deg] default 0 deg;
    parameter Angle roll domain [-180 deg,180 deg] default 0 deg;
    parameter Real side domain [-1,1] default 1;
  }
  algorithm {
    check inputs.startFraction < inputs.endFraction;
    check inputs.side * inputs.side == 1;
    module Geometry.Profiles.ClosedPolygonProfile outline;
    // Chord positions x = t^2 with t running from sqrt(start) to sqrt(end), so sqrt(x) is exact.
    module Collections.Math.SquareRootReal rootStart;
    module Collections.Math.SquareRootReal rootEnd;
    rootStart.value = inputs.startFraction; rootEnd.value = inputs.endFraction;
    let Real t0 = rootStart.root;
    let Real dt = rootEnd.root - rootStart.root;
    let Real p = inputs.camberPosition;
    let Real m = inputs.maxCamber;
    // Hinge: the camber line at startFraction. The part turns about it by deflection, then the
    // whole section turns about the leading edge by twist: together one turn by twist + deflection
    // about the hinge, which itself moves to (hu, hw).
    let Real hx = inputs.startFraction;
    let Real hz = if m == 0 then 0 else (if hx < p then m / (p * p) * (2 * p * hx - hx * hx) else m / ((1 - p) * (1 - p)) * (1 - 2 * p + 2 * p * hx - hx * hx));
    let Real ct = cos(inputs.twist);
    let Real st = sin(inputs.twist);
    let Real hu = hx * ct + hz * st;
    let Real hw = hz * ct - hx * st;
    let Real ca = cos(inputs.twist + inputs.deflection);
    let Real sa = sin(inputs.twist + inputs.deflection);
    // Section plane: chord along x, thickness along (0, -side sin(roll), cos(roll)).
    let Real ty = -inputs.side * sin(inputs.roll);
    let Real tz = cos(inputs.roll);
    // One pass makes the upper and the lower point at each chord position.
    let List<Point> upperPoints = [];
    let List<Point> lowerPoints = [];
    for each k in range(inputs.pointsPerSide + 1) {
      let Real t = t0 + dt * sin(k * 90 deg / inputs.pointsPerSide);
      let Real x = t * t;
      let Real halfThickness = 5 * inputs.thickness * (0.2969 * t - x * (0.1260 + x * (0.3516 - x * (0.2843 - 0.1036 * x))));
      let Real camber = if m == 0 then 0 else (if x < p then m / (p * p) * (2 * p * x - x * x) else m / ((1 - p) * (1 - p)) * (1 - 2 * p + 2 * p * x - x * x));
      let Real ex = x - hx;
      let Real ezUpper = camber + halfThickness - hz;
      let Real ezLower = camber - halfThickness - hz;
      let Real wUpper = hw + ezUpper * ca - ex * sa;
      let Real wLower = hw + ezLower * ca - ex * sa;
      module Geometry.Points.PointXYZ upper;
      module Geometry.Points.PointXYZ lower;
      upper.x = inputs.leadingEdgeX + inputs.chord * (hu + ex * ca + ezUpper * sa);
      upper.y = inputs.leadingEdgeY + inputs.chord * wUpper * ty;
      upper.z = inputs.leadingEdgeZ + inputs.chord * wUpper * tz;
      lower.x = inputs.leadingEdgeX + inputs.chord * (hu + ex * ca + ezLower * sa);
      lower.y = inputs.leadingEdgeY + inputs.chord * wLower * ty;
      lower.z = inputs.leadingEdgeZ + inputs.chord * wLower * tz;
      append upper.point to upperPoints;
      append lower.point to lowerPoints;
    }
    // Outline: upper surface from the end of the part to its start, then the lower surface back.
    // A shared leading-edge or trailing-edge point is used once.
    let List<Point> points = [];
    for each k in range(inputs.pointsPerSide, -1, -1) {
      append upperPoints[k] to points;
    }
    let Integer firstLower = if inputs.startFraction == 0 then 1 else 0;
    let Integer stopLower = if inputs.endFraction == 1 then inputs.pointsPerSide else inputs.pointsPerSide + 1;
    for each k in range(firstLower, stopLower) {
      append lowerPoints[k] to points;
    }
    outline.points = points;
  }
}
