MT AnnularSectorProfile {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "Closed planar polygon of a ring sector in the plane x = centerX: the outer arc from startAngle to endAngle, then the inner arc back. Angles are measured from +y towards +z. The sweep must be below 360 degrees so the polygon stays simple."; }
  methodSignature {
    value Length centerX source configuration.centerX;
    value Length centerY source configuration.centerY;
    value Length centerZ source configuration.centerZ;
    value Length innerRadius source configuration.innerRadius;
    value Length outerRadius source configuration.outerRadius;
    value Angle startAngle source configuration.startAngle;
    value Angle endAngle source configuration.endAngle;
    value Integer segments source configuration.segments;
    output List<Point> points source algorithm.points;
    output ClosedProfile profile source algorithm.outline.profile;
  }
  configuration {
    parameter Length centerX default 0 m;
    parameter Length centerY default 0 m;
    parameter Length centerZ default 0 m;
    parameter Length innerRadius domain [0.001 m,100 m] default 0.9 m;
    parameter Length outerRadius domain [0.001 m,100 m] default 1 m;
    parameter Angle startAngle default 0 deg;
    parameter Angle endAngle default 180 deg;
    parameter Integer segments domain [1,63] default 16;
  }
  algorithm {
    check inputs.innerRadius < inputs.outerRadius;
    check inputs.endAngle > inputs.startAngle;
    check inputs.endAngle - inputs.startAngle < 360 deg;
    module Geometry.Profiles.ClosedPolygonProfile outline;
    let List<Point> points = [];
    let List<Point> innerPoints = [];
    let Angle step = (inputs.endAngle - inputs.startAngle) / inputs.segments;
    // Outer arc, start to end. The inner point at the same angle is kept for later.
    for each k in range(inputs.segments + 1) {
      let Angle a = inputs.startAngle + k * step;
      let Real c = cos(a);
      let Real sn = sin(a);
      module Geometry.Points.PointXYZ outer;
      module Geometry.Points.PointXYZ inner;
      outer.x = inputs.centerX; outer.y = inputs.centerY + inputs.outerRadius * c; outer.z = inputs.centerZ + inputs.outerRadius * sn;
      inner.x = inputs.centerX; inner.y = inputs.centerY + inputs.innerRadius * c; inner.z = inputs.centerZ + inputs.innerRadius * sn;
      append outer.point to points;
      append inner.point to innerPoints;
    }
    // Inner arc, end back to start.
    for each k in range(inputs.segments, -1, -1) {
      append innerPoints[k] to points;
    }
    outline.points = points;
  }
}
