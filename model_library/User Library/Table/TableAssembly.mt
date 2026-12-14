MT TableAssembly {
  // This file's kind (role) and whether it is reusable (Template).
  descriptor { role Assembly; version "0.1"; usage Template; }

  // One plain sentence for the library.
  naturalLanguage { summary "The parametric table as an assembly: an oak top lifted to leg height, four round legs fixed under its corners, and a storage box and a glass cup standing on it. Each part is its own file in library/."; }

  // What comes out: each part, as the joints placed it.
  methodSignature {
    values configuration;
    output Solid top source algorithm.topOnLegs.solid;
    output Solid leg1 source algorithm.leg1Under.solid;
    output Solid leg2 source algorithm.leg2Under.solid;
    output Solid leg3 source algorithm.leg3Under.solid;
    output Solid leg4 source algorithm.leg4Under.solid;
    output Solid box source algorithm.boxOnTop.solid;
    output Solid cup source algorithm.cupOnTop.solid;
  }

  // Changeable inputs: the same names as Table.mt, so a study can move between them.
  configuration {
    parameter Length tableLength domain [0.1 m,10 m] default 1.6 m;
    parameter Length tableWidth domain [0.1 m,10 m] default 0.9 m;
    parameter Length legHeight domain [0.1 m,3 m] default 0.72 m;
    parameter Length topThickness domain [0.01 m,0.5 m] default 0.04 m;
    parameter Length legRadius domain [0.005 m,0.3 m] default 0.04 m;
    parameter Length inset domain [0 m,1 m] default 0.08 m;
  }

  // Steps: bring in the parts, lift the top to leg height, then fix the legs under it and the box and cup on it.
  algorithm {
    // parts, each from its own file in library/
    module Table.library.OakTableTop topPart;
    topPart.length = inputs.tableLength;
    topPart.width = inputs.tableWidth;
    topPart.thickness = inputs.topThickness;
    module Table.library.TableLeg legPart;
    legPart.height = inputs.legHeight;
    legPart.radius = inputs.legRadius;
    module Table.library.StorageBox boxPart;
    module Table.library.Cup cupPart;

    // frames on the parts: each part's own origin, and the head of a leg
    module Geometry.Points.PointXYZ partOrigin;
    partOrigin.x = 0 m; partOrigin.y = 0 m; partOrigin.z = 0 m;
    module Geometry.Points.PointXYZ legHead;
    legHead.x = 0 m; legHead.y = 0 m; legHead.z = inputs.legHeight;

    // frames in the table: the top's corner at leg height, the four leg places under it, the two places on it
    module Geometry.Points.PointXYZ underCorner;
    underCorner.x = 0 m; underCorner.y = 0 m; underCorner.z = inputs.legHeight;
    module Geometry.Points.PointXYZ under_1;
    under_1.x = inputs.inset; under_1.y = inputs.inset; under_1.z = inputs.legHeight;
    module Geometry.Points.PointXYZ under_2;
    under_2.x = inputs.tableLength - inputs.inset; under_2.y = inputs.inset; under_2.z = inputs.legHeight;
    module Geometry.Points.PointXYZ under_3;
    under_3.x = inputs.inset; under_3.y = inputs.tableWidth - inputs.inset; under_3.z = inputs.legHeight;
    module Geometry.Points.PointXYZ under_4;
    under_4.x = inputs.tableLength - inputs.inset; under_4.y = inputs.tableWidth - inputs.inset; under_4.z = inputs.legHeight;
    module Geometry.Points.PointXYZ boxPlace;
    boxPlace.x = 0.5 m; boxPlace.y = 0.3 m; boxPlace.z = inputs.legHeight + inputs.topThickness;
    module Geometry.Points.PointXYZ cupPlace;
    cupPlace.x = 1.1 m; cupPlace.y = 0.45 m; cupPlace.z = inputs.legHeight + inputs.topThickness;

    // the top: its corner lifted to leg height
    module Geometry.Joints.RigidJoint topOnLegs;
    topOnLegs.solid = topPart.solid;
    topOnLegs.fromPoint = partOrigin.point;
    topOnLegs.toPoint = underCorner.point;

    // the legs: each leg's head fixed under the top, inset from a corner
    module Geometry.Joints.RigidJoint leg1Under;
    leg1Under.solid = legPart.solid; leg1Under.parent = topOnLegs.solid;
    leg1Under.fromPoint = legHead.point; leg1Under.toPoint = under_1.point;
    module Geometry.Joints.RigidJoint leg2Under;
    leg2Under.solid = legPart.solid; leg2Under.parent = topOnLegs.solid;
    leg2Under.fromPoint = legHead.point; leg2Under.toPoint = under_2.point;
    module Geometry.Joints.RigidJoint leg3Under;
    leg3Under.solid = legPart.solid; leg3Under.parent = topOnLegs.solid;
    leg3Under.fromPoint = legHead.point; leg3Under.toPoint = under_3.point;
    module Geometry.Joints.RigidJoint leg4Under;
    leg4Under.solid = legPart.solid; leg4Under.parent = topOnLegs.solid;
    leg4Under.fromPoint = legHead.point; leg4Under.toPoint = under_4.point;

    // the box and the cup stand on the top
    module Geometry.Joints.RigidJoint boxOnTop;
    boxOnTop.solid = boxPart.solid; boxOnTop.parent = topOnLegs.solid;
    boxOnTop.fromPoint = partOrigin.point; boxOnTop.toPoint = boxPlace.point;
    module Geometry.Joints.RigidJoint cupOnTop;
    cupOnTop.solid = cupPart.solid; cupOnTop.parent = topOnLegs.solid;
    cupOnTop.fromPoint = partOrigin.point; cupOnTop.toPoint = cupPlace.point;
  }
}
