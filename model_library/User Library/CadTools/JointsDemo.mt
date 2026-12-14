MT JointsDemo {
  descriptor { version "0.1"; usage Instance; }
  naturalLanguage { summary "A base plate with a flap hinged along its back edge (RevoluteJoint, stops at 0 and 100 deg) and a block on a slide along its top (SliderJoint, stops at 0 and 100 mm). Drive joints gives flapAngle and slide sliders that stop at those limits, and open (the factor of ExplodeSolids) opens the whole assembly into an exploded view: 0 is as designed. Interference in Assemble > Motion checks the parts at any pose."; }
  methodSignature {
    values configuration;
    output List<Solid> parts source algorithm.view.exploded;
  }
  configuration {
    parameter Angle flapAngle domain [0 deg,100 deg] default 0 deg;
    parameter Length slide domain [0 m,0.1 m] default 0.02 m;
    parameter Real open domain [0,3] default 0;
  }
  algorithm {
    module Geometry.Points.PointXYZ origin;
    origin.x = 0 m;
    origin.y = 0 m;
    origin.z = 0 m;
    module Geometry.Solids.Box base;
    base.corner = origin.point;
    base.sizeX = 140 mm;
    base.sizeY = 80 mm;
    base.sizeZ = 10 mm;
    module Geometry.Solids.Box flapPlate;
    flapPlate.corner = origin.point;
    flapPlate.sizeX = 140 mm;
    flapPlate.sizeY = 30 mm;
    flapPlate.sizeZ = 4 mm;
    module Geometry.Points.PointXYZ hinge;
    hinge.x = 0 m;
    hinge.y = 80 mm;
    hinge.z = 10 mm;
    module Geometry.Joints.RevoluteJoint flap;
    flap.solid = flapPlate.solid;
    flap.fromPoint = origin.point;
    flap.toPoint = hinge.point;
    flap.fromNx = 1;
    flap.fromNy = 0;
    flap.fromNz = 0;
    flap.toNx = 1;
    flap.toNy = 0;
    flap.toNz = 0;
    flap.angle = inputs.flapAngle; flap.angleMin = 0 deg; flap.angleMax = 100 deg;
    module Geometry.Solids.Box blockBody;
    blockBody.corner = origin.point;
    blockBody.sizeX = 30 mm;
    blockBody.sizeY = 30 mm;
    blockBody.sizeZ = 20 mm;
    module Geometry.Points.PointXYZ rail;
    rail.x = 0 m;
    rail.y = 25 mm;
    rail.z = 10 mm;
    module Geometry.Joints.SliderJoint block;
    block.solid = blockBody.solid;
    block.fromPoint = origin.point;
    block.toPoint = rail.point;
    block.fromNx = 1;
    block.fromNy = 0;
    block.fromNz = 0;
    block.toNx = 1;
    block.toNy = 0;
    block.toNz = 0;
    block.offset = inputs.slide; block.offsetMin = 0 mm; block.offsetMax = 100 mm;
    module Geometry.Points.PointXYZ middle;
    middle.x = 70 mm;
    middle.y = 40 mm;
    middle.z = 0 m;
    module Geometry.Assembly.ExplodeSolids view;
    view.solids = [base.solid, flap.solid, block.solid];
    view.centre = middle.point;
    view.factor = inputs.open;
  }
}
