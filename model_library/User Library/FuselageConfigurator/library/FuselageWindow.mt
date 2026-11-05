MT FuselageWindow {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "One window pane: a rounded rectangle in the plane tangent to a circular fuselage at a belt angle above the horizontal, on the right (side 1) or left (side -1), extruded radially and centred on the skin."; }
  methodSignature {
    input Length station source configuration.station;
    input Real side source configuration.side;
    input Length radius source configuration.radius;
    input Angle beltAngle source configuration.beltAngle;
    input Length width source configuration.width;
    input Length height source configuration.height;
    input Length cornerRadius source configuration.cornerRadius;
    input Length paneThickness source configuration.paneThickness;
    output Solid pane source algorithm.pane.solid;
    output List<Point> outlinePoints source algorithm.outline.points;
  }
  configuration {
    parameter Length station default 0 m;
    parameter Real side domain [-1,1] default 1;
    parameter Length radius domain [0.2 m,10 m] default 1.5 m;
    parameter Angle beltAngle domain [-60 deg,60 deg] default 10 deg;
    parameter Length width domain [0.05 m,2 m] default 0.25 m;
    parameter Length height domain [0.05 m,2 m] default 0.35 m;
    parameter Length cornerRadius domain [0.001 m,1 m] default 0.08 m;
    parameter Length paneThickness domain [0.002 m,0.2 m] default 0.02 m;
  }
  algorithm {
    check inputs.side * inputs.side == 1;
    // Unit radial direction n and the upward tangent v around the fuselage.
    let Real ny = inputs.side * cos(inputs.beltAngle);
    let Real nz = sin(inputs.beltAngle);
    let Real vy = -inputs.side * sin(inputs.beltAngle);
    let Real vz = cos(inputs.beltAngle);
    // The pane's inner face sits half a thickness inside the skin.
    let Length r = inputs.radius - inputs.paneThickness / 2;
    module Geometry.Profiles.RoundedRectangleProfile outline;
    module Geometry.Points.PointXYZ centre;
    module Geometry.Planes.PlaneThroughPointNormal panePlane;
    module Geometry.Solids.ExtrudeClosedProfile pane;
    outline.centerX = inputs.station; outline.centerY = r * ny; outline.centerZ = r * nz;
    outline.ux = 1; outline.uy = 0; outline.uz = 0;
    outline.vx = 0; outline.vy = vy; outline.vz = vz;
    outline.width = inputs.width; outline.height = inputs.height; outline.cornerRadius = inputs.cornerRadius;
    centre.x = inputs.station; centre.y = r * ny; centre.z = r * nz;
    panePlane.point = centre.point; panePlane.nx = 0; panePlane.ny = ny; panePlane.nz = nz;
    pane.profile = outline.profile; pane.plane = panePlane.plane; pane.distance = inputs.paneThickness;
  }
}
