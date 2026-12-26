MT RoundedRectangleProfile {
  descriptor { version "0.1"; usage Template; }
  about { summary "Closed planar outline of a rectangle with circular-arc corners, centred on a point and spanned by two in-plane unit directions u (width) and v (height). The caller supplies perpendicular unit vectors; the corners of the profile are true arcs. cornerSegments is how many straight pieces stand for each corner in the points output and where a tool needs straight sides (a lofted bend)."; useWhen "Use it to create a closed rectangular profile with rounded corners, defined by center, width, height, and corner radius."; }
  outputs {
    value Length centerX source parameters.centerX;
    value Length centerY source parameters.centerY;
    value Length centerZ source parameters.centerZ;
    value Real ux source parameters.ux;
    value Real uy source parameters.uy;
    value Real uz source parameters.uz;
    value Real vx source parameters.vx;
    value Real vy source parameters.vy;
    value Real vz source parameters.vz;
    output List<Point> points source steps.points;
    output ClosedProfile profile source steps.outline.profile;
  }
  parameters {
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
  steps {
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
    // The profile itself: the four sharp corners, each rounded with a true arc (straight pieces met at angles too shallow to fillet cleanly).
    let List<Point> sharp = [];
    for each c in range(4) {
      module Geometry.Points.PointXYZ q;
      q.x = inputs.centerX + su[c] * inputs.width / 2 * inputs.ux + sv[c] * inputs.height / 2 * inputs.vx;
      q.y = inputs.centerY + su[c] * inputs.width / 2 * inputs.uy + sv[c] * inputs.height / 2 * inputs.vy;
      q.z = inputs.centerZ + su[c] * inputs.width / 2 * inputs.uz + sv[c] * inputs.height / 2 * inputs.vz;
      append q.point to sharp;
    }
    outline.points = sharp;
    outline.cornerRadius = inputs.cornerRadius;
    outline.cornerSegments = inputs.cornerSegments;
  }
}
