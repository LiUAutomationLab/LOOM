MT Footprint {
  descriptor { version "0.10"; usage Template; }
  naturalLanguage { summary "Four MT-authored XY corners define the wall footprint, its ordered closed profile and +Z plane."; }
  methodSignature {
    value Length length source configuration.length;
    value Length thickness source configuration.thickness;
    value Length profileCenterX source configuration.profileCenterX;
    value Length profileCenterY source configuration.profileCenterY;
    output List<Point> corners source geometry.corners;
    output ClosedProfile profile source geometry.boundary.profile;
    output Plane plane source geometry.plane.plane;
  }
  configuration {
    parameter Length length domain [0.001 m,1000 m] required;
    parameter Length thickness domain [0.001 m,1000 m] required;
    parameter Length profileCenterX required;
    parameter Length profileCenterY required;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m,0 m,0 m]; rotation [0,0,0,1]; scale [1,1,1]; }
    let Length left = inputs.profileCenterX - inputs.length / 2;
    let Length right = inputs.profileCenterX + inputs.length / 2;
    let Length front = inputs.profileCenterY - inputs.thickness / 2;
    let Length back = inputs.profileCenterY + inputs.thickness / 2;
    module Geometry.Points.PointXYZ p0 { x = left; y = front; z = 0 m; };
    module Geometry.Points.PointXYZ p1 { x = right; y = front; z = 0 m; };
    module Geometry.Points.PointXYZ p2 { x = right; y = back; z = 0 m; };
    module Geometry.Points.PointXYZ p3 { x = left; y = back; z = 0 m; };
    let List<Point> corners = [geometry.p0.point,geometry.p1.point,geometry.p2.point,geometry.p3.point];
    module Geometry.Profiles.ClosedPolygonProfile boundary { points = geometry.corners; };
    module Geometry.Planes.PlaneThroughPointNormal plane { point = geometry.p0.point; nx = 0; ny = 0; nz = 1; };
  }
}
