MT WeldedTableFrameDemo {
  descriptor { version "0.1"; usage Instance; }
  naturalLanguage { summary "A welded table frame from standard stock with StructuralMember: a mitred top rectangle of SHS (corner miter), four legs that tee into its corners (corner butt keeps them square), and a round-tube cross brace. Each member carries its stock, cut length and end cuts: Weldments > Cut list downloads them grouped and totalled. Change the profile, size or wall and every member recuts."; }
  methodSignature {
    values configuration;
    output List<Solid> top source algorithm.top.members;
    output List<Solid> legs source algorithm.legs.members;
    output List<Solid> brace source algorithm.brace.members;
  }
  configuration {
    parameter Length length domain [0.2 m,5 m] default 1.2 m;
    parameter Length width domain [0.2 m,5 m] default 0.6 m;
    parameter Length height domain [0.2 m,5 m] default 0.75 m;
    parameter Length section domain [0.02 m,0.2 m] default 0.04 m;
    parameter Length wall domain [0.001 m,0.02 m] default 0.003 m;
  }
  algorithm {
    module Geometry.Points.PointXYZ t0;
    t0.x = 0 m;
    t0.y = 0 m;
    t0.z = inputs.height;
    module Geometry.Points.PointXYZ t1;
    t1.x = inputs.length;
    t1.y = 0 m;
    t1.z = inputs.height;
    module Geometry.Points.PointXYZ t2;
    t2.x = inputs.length;
    t2.y = inputs.width;
    t2.z = inputs.height;
    module Geometry.Points.PointXYZ t3;
    t3.x = 0 m;
    t3.y = inputs.width;
    t3.z = inputs.height;
    module Geometry.Curves.PolylineSegments rim;
    rim.points = [t0.point, t1.point, t2.point, t3.point];
    rim.closed = true;
    module Geometry.Weldments.StructuralMember top;
    top.paths = rim.lines;
    top.profile = "SHS";
    top.width = inputs.section;
    top.wall = inputs.wall;
    top.corner = "miter";
    module Geometry.Points.PointXYZ f0;
    f0.x = 0 m;
    f0.y = 0 m;
    f0.z = 0 m;
    module Geometry.Points.PointXYZ f1;
    f1.x = inputs.length;
    f1.y = 0 m;
    f1.z = 0 m;
    module Geometry.Points.PointXYZ f2;
    f2.x = inputs.length;
    f2.y = inputs.width;
    f2.z = 0 m;
    module Geometry.Points.PointXYZ f3;
    f3.x = 0 m;
    f3.y = inputs.width;
    f3.z = 0 m;
    module Geometry.Points.PointXYZ u0;
    u0.x = 0 m;
    u0.y = 0 m;
    u0.z = inputs.height - inputs.section / 2;
    module Geometry.Points.PointXYZ u1;
    u1.x = inputs.length;
    u1.y = 0 m;
    u1.z = inputs.height - inputs.section / 2;
    module Geometry.Points.PointXYZ u2;
    u2.x = inputs.length;
    u2.y = inputs.width;
    u2.z = inputs.height - inputs.section / 2;
    module Geometry.Points.PointXYZ u3;
    u3.x = 0 m;
    u3.y = inputs.width;
    u3.z = inputs.height - inputs.section / 2;
    module Geometry.Curves.TwoPointLine l0; l0.startPoint = f0.point; l0.endPoint = u0.point;
    module Geometry.Curves.TwoPointLine l1; l1.startPoint = f1.point; l1.endPoint = u1.point;
    module Geometry.Curves.TwoPointLine l2; l2.startPoint = f2.point; l2.endPoint = u2.point;
    module Geometry.Curves.TwoPointLine l3; l3.startPoint = f3.point; l3.endPoint = u3.point;
    module Geometry.Weldments.StructuralMember legs;
    legs.paths = [l0.line, l1.line, l2.line, l3.line];
    legs.profile = "SHS";
    legs.width = inputs.section;
    legs.wall = inputs.wall;
    legs.corner = "none";
    module Geometry.Points.PointXYZ m0;
    m0.x = 0 m;
    m0.y = inputs.width / 2;
    m0.z = inputs.height / 3;
    module Geometry.Points.PointXYZ m1;
    m1.x = inputs.length;
    m1.y = inputs.width / 2;
    m1.z = inputs.height / 3;
    module Geometry.Curves.TwoPointLine rail; rail.startPoint = m0.point; rail.endPoint = m1.point;
    module Geometry.Weldments.StructuralMember brace;
    brace.paths = [rail.line];
    brace.profile = "CHS";
    brace.width = 0.0334 m;
    brace.wall = 0.0032 m;
    brace.corner = "none";
  }
}
