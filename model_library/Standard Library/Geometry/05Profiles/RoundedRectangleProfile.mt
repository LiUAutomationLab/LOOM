MT RoundedRectangleProfile {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "Closed planar polygon of a rectangle with circular-arc corners, centred on a point and spanned by two in-plane unit directions u (width) and v (height). The caller supplies perpendicular unit vectors; corner arcs are approximated by straight segments."; }
  methodSignature {
    input Length centerX source configuration.centerX;
    input Length centerY source configuration.centerY;
    input Length centerZ source configuration.centerZ;
    input Real ux source configuration.ux;
    input Real uy source configuration.uy;
    input Real uz source configuration.uz;
    input Real vx source configuration.vx;
    input Real vy source configuration.vy;
    input Real vz source configuration.vz;
    input Length width source configuration.width;
    input Length height source configuration.height;
    input Length cornerRadius source configuration.cornerRadius;
    input Integer cornerSegments source configuration.cornerSegments;
    output List<Point> points source algorithm.points;
    output ClosedProfile profile source algorithm.outline.profile;
  }
  configuration {
    parameter Length centerX default 0 m;
    parameter Length centerY default 0 m;
    parameter Length centerZ default 0 m;
    parameter Real ux default 1; parameter Real uy default 0; parameter Real uz default 0;
    parameter Real vx default 0; parameter Real vy default 0; parameter Real vz default 1;
    parameter Length width domain [0.001 m,100 m] default 0.3 m;
    parameter Length height domain [0.001 m,100 m] default 0.4 m;
    parameter Length cornerRadius domain [0.001 m,50 m] default 0.08 m;
    parameter Integer cornerSegments domain [1,30] default 4;
  }
  algorithm {
    check 2 * inputs.cornerRadius < inputs.width;
    check 2 * inputs.cornerRadius < inputs.height;
    module Geometry.Profiles.ClosedPolygonProfile outline;
    let List<Point> points = [];
    // Corner centres, counter-clockwise from (+u, +v); each corner sweeps 90 degrees.
    let List<Real> su = [1, -1, -1, 1];
    let List<Real> sv = [1, 1, -1, -1];
    let Length hu = inputs.width / 2 - inputs.cornerRadius;
    let Length hv = inputs.height / 2 - inputs.cornerRadius;
    for each c in range(4) {
      // The corner centre in space, then the arc points around it.
      let Length cx = inputs.centerX + su[c] * hu * inputs.ux + sv[c] * hv * inputs.vx;
      let Length cy = inputs.centerY + su[c] * hu * inputs.uy + sv[c] * hv * inputs.vy;
      let Length cz = inputs.centerZ + su[c] * hu * inputs.uz + sv[c] * hv * inputs.vz;
      for each k in range(inputs.cornerSegments + 1) {
        let Angle a = c * 90 deg + k * 90 deg / inputs.cornerSegments;
        let Length du = inputs.cornerRadius * cos(a);
        let Length dv = inputs.cornerRadius * sin(a);
        module Geometry.Points.PointXYZ p;
        p.x = cx + du * inputs.ux + dv * inputs.vx;
        p.y = cy + du * inputs.uy + dv * inputs.vy;
        p.z = cz + du * inputs.uz + dv * inputs.vz;
        append p.point to points;
      }
    }
    outline.points = points;
  }
}
