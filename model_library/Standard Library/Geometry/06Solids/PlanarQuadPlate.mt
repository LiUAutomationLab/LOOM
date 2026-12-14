MT PlanarQuadPlate {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "Solid plate on four coplanar corner points A, B, C, D given in order. The plate normal follows the right-hand rule A to B to C (counter-clockwise seen from the normal side) and the plate is extruded one thickness along it. The normal is the cross product of the diagonals AC and BD; a check refuses corners that lie further than tolerance from one plane."; useWhen "Use it to create a solid plate from four specific coplanar corner points and a thickness."; }
  methodSignature {
    value Length ax source configuration.ax;
    value Length ay source configuration.ay;
    value Length az source configuration.az;
    value Length bx source configuration.bx;
    value Length by source configuration.by;
    value Length bz source configuration.bz;
    value Length cx source configuration.cx;
    value Length cy source configuration.cy;
    value Length cz source configuration.cz;
    value Length dx source configuration.dx;
    value Length dy source configuration.dy;
    value Length dz source configuration.dz;
    values configuration;
    output Solid solid source algorithm.plate.solid;
    output List<Point> corners source algorithm.corners;
    output Real nx source algorithm.nx;
    output Real ny source algorithm.ny;
    output Real nz source algorithm.nz;
  }
  configuration {
    parameter Length ax default 0 m; parameter Length ay default 0 m; parameter Length az default 0 m;
    parameter Length bx default 1 m; parameter Length by default 0 m; parameter Length bz default 0 m;
    parameter Length cx default 1 m; parameter Length cy default 1 m; parameter Length cz default 0 m;
    parameter Length dx default 0 m; parameter Length dy default 1 m; parameter Length dz default 0 m;
    parameter Length thickness domain [0.0001 m,10 m] default 0.02 m;
    parameter Length tolerance domain [0.000001 m,1 m] default 0.0001 m;
  }
  algorithm {
    // Diagonals AC and BD, as plain numbers in metres.
    let Real px = (inputs.cx - inputs.ax) / 1 m;
    let Real py = (inputs.cy - inputs.ay) / 1 m;
    let Real pz = (inputs.cz - inputs.az) / 1 m;
    let Real qx = (inputs.dx - inputs.bx) / 1 m;
    let Real qy = (inputs.dy - inputs.by) / 1 m;
    let Real qz = (inputs.dz - inputs.bz) / 1 m;
    // Normal = AC x BD, then made unit length.
    let Real mx = py * qz - pz * qy;
    let Real my = pz * qx - px * qz;
    let Real mz = px * qy - py * qx;
    module Collections.Math.SquareRootReal normLength;
    normLength.value = mx * mx + my * my + mz * mz;
    check normLength.root > 0.000000001;
    let Real nx = mx / normLength.root;
    let Real ny = my / normLength.root;
    let Real nz = mz / normLength.root;
    // B must lie in the plane through A with that normal (D then does too).
    let Real offB = ((inputs.bx - inputs.ax) * nx + (inputs.by - inputs.ay) * ny + (inputs.bz - inputs.az) * nz) / 1 m;
    let Real tol = inputs.tolerance / 1 m;
    check offB * offB < tol * tol;
    module Geometry.Points.PointXYZ a;
    module Geometry.Points.PointXYZ b;
    module Geometry.Points.PointXYZ c;
    module Geometry.Points.PointXYZ d;
    a.x = inputs.ax; a.y = inputs.ay; a.z = inputs.az;
    b.x = inputs.bx; b.y = inputs.by; b.z = inputs.bz;
    c.x = inputs.cx; c.y = inputs.cy; c.z = inputs.cz;
    d.x = inputs.dx; d.y = inputs.dy; d.z = inputs.dz;
    let List<Point> corners = [a.point, b.point, c.point, d.point];
    module Geometry.Profiles.ClosedPolygonProfile outline;
    module Geometry.Planes.PlaneThroughPointNormal platePlane;
    module Geometry.Solids.ExtrudeClosedProfile plate;
    outline.points = corners;
    platePlane.point = a.point;
    platePlane.nx = nx;
    platePlane.ny = ny;
    platePlane.nz = nz;
    plate.profile = outline.profile; plate.plane = platePlane.plane; plate.distance = inputs.thickness;
  }
}
