MT JointChainDemo {
  descriptor { version "0.1"; usage Instance; }
  naturalLanguage { summary "A three-link arm made of boxes, posed with RotateJoint: one statement per joint. q1 turns the whole arm about the vertical base axis, q2 turns link 2 and link 3 about the shoulder, q3 turns link 3 about the elbow."; }
  methodSignature {
    values configuration;
    output List<Solid> arm source algorithm.j1.posed;
  }
  configuration {
    parameter Angle q1 domain [-360 deg,360 deg] default 0 deg;
    parameter Angle q2 domain [-360 deg,360 deg] default 0 deg;
    parameter Angle q3 domain [-360 deg,360 deg] default 0 deg;
  }
  algorithm {
    module Geometry.Points.PointXYZ o;
    o.x = 0 m;
    o.y = 0 m;
    o.z = 0 m;
    module Geometry.Points.PointXYZ a1E;
    a1E.x = 0 m;
    a1E.y = 0 m;
    a1E.z = 1 m;
    module Geometry.Curves.TwoPointLine axis_1; axis_1.startPoint = o.point; axis_1.endPoint = a1E.point;
    module Geometry.Points.PointXYZ sh;
    sh.x = 0 m;
    sh.y = 0 m;
    sh.z = 0.4 m;
    module Geometry.Points.PointXYZ shE;
    shE.x = 0 m;
    shE.y = 1 m;
    shE.z = 0.4 m;
    module Geometry.Curves.TwoPointLine axis_2; axis_2.startPoint = sh.point; axis_2.endPoint = shE.point;
    module Geometry.Points.PointXYZ el;
    el.x = 0.5 m;
    el.y = 0 m;
    el.z = 0.4 m;
    module Geometry.Points.PointXYZ elE;
    elE.x = 0.5 m;
    elE.y = 1 m;
    elE.z = 0.4 m;
    module Geometry.Curves.TwoPointLine axis_3; axis_3.startPoint = el.point; axis_3.endPoint = elE.point;
    module Geometry.Points.PointXYZ c1;
    c1.x = -0.1 m;
    c1.y = -0.1 m;
    c1.z = 0 m;
    module Geometry.Solids.Box base;
    base.corner = c1.point;
    base.sizeX = 0.2 m;
    base.sizeY = 0.2 m;
    base.sizeZ = 0.4 m;
    module Geometry.Points.PointXYZ c2;
    c2.x = -0.05 m;
    c2.y = -0.05 m;
    c2.z = 0.35 m;
    module Geometry.Solids.Box link_2;
    link_2.corner = c2.point;
    link_2.sizeX = 0.6 m;
    link_2.sizeY = 0.1 m;
    link_2.sizeZ = 0.1 m;
    module Geometry.Points.PointXYZ c3;
    c3.x = 0.45 m;
    c3.y = -0.04 m;
    c3.z = 0.36 m;
    module Geometry.Solids.Box link_3;
    link_3.corner = c3.point;
    link_3.sizeX = 0.5 m;
    link_3.sizeY = 0.08 m;
    link_3.sizeZ = 0.08 m;
    module Geometry.Joints.RotateJoint j3;
    j3.solids = [link_3.solid];
    j3.axis = axis_3.line;
    j3.angle = inputs.q3;
    module Geometry.Joints.RotateJoint j2;
    j2.solids = [link_2.solid];
    j2.carried = j3.posed;
    j2.axis = axis_2.line;
    j2.angle = inputs.q2;
    module Geometry.Joints.RotateJoint j1;
    j1.solids = [base.solid];
    j1.carried = j2.posed;
    j1.axis = axis_1.line;
    j1.angle = inputs.q1;
  }
}
