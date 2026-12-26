MT TableAssembly {
  // What this file is: an assembly others can use with their own sizes.
  descriptor { role Assembly; version "0.1"; usage Template; }

  // What the assembly is and what it is for, as the library shows it.
  about { summary "The parametric table as an assembly: an oak top lifted to leg height, four round legs fixed under its corners, and a storage box and a glass cup standing on it. Each part is its own file in Parts/Made/."; }

  // What comes out: each part, as the joints placed it.
  outputs {
    output Solid top source steps.topOnLegs.solid;
    output Solid leg1 source steps.leg1Under.solid;
    output Solid leg2 source steps.leg2Under.solid;
    output Solid leg3 source steps.leg3Under.solid;
    output Solid leg4 source steps.leg4Under.solid;
    output Solid box source steps.boxOnTop.solid;
    output Solid cup source steps.cupOnTop.solid;
  }

  // Changeable inputs: the sizes of the table.
  parameters {
    parameter Length tableLength domain [0.1 m,10 m] default 1.6 m;
    parameter Length tableWidth domain [0.1 m,10 m] default 0.9 m;
    parameter Length legHeight domain [0.1 m,3 m] default 0.72 m;
    parameter Length topThickness domain [0.01 m,0.5 m] default 0.04 m;
    parameter Length legRadius domain [0.005 m,0.3 m] default 0.04 m;
    parameter Length inset domain [0 m,1 m] default 0.08 m;
  }

  // Steps: bring in the parts, lift the top to leg height, then fix the legs under it and the box and cup on it.
  steps {
    // parts, each from its own file in Parts/Made/
    module Table.Parts.Made.OakTableTop topPart;
    topPart.length = inputs.tableLength;
    topPart.width = inputs.tableWidth;
    topPart.thickness = inputs.topThickness;
    topPart.inset = inputs.inset;
    module Table.Parts.Made.TableLeg legPart;
    legPart.height = inputs.legHeight;
    legPart.radius = inputs.legRadius;
    module Table.Parts.Made.StorageBox boxPart;
    module Table.Parts.Made.Cup cupPart;

    // each part's own origin, and the place of the top's corner: at leg height
    module Geometry.Points.PointXYZ partOrigin;
    partOrigin.x = 0 m; partOrigin.y = 0 m; partOrigin.z = 0 m;
    module Geometry.Points.PointXYZ underCorner;
    underCorner.x = 0 m; underCorner.y = 0 m; underCorner.z = inputs.legHeight;

    // the top: its corner lifted to leg height
    module Geometry.Joints.RigidJoint topOnLegs;
    topOnLegs.solid = topPart.solid;
    topOnLegs.fromPoint = partOrigin.point;
    topOnLegs.toPoint = underCorner.point;

    // the legs: each leg's head fixed to its place under the top, so it follows the top
    module Geometry.Joints.RigidJoint leg1Under;
    leg1Under.solid = legPart.solid; leg1Under.parent = topOnLegs.solid;
    leg1Under.fromPoint = legPart.top; leg1Under.toPoint = topPart.leg1; leg1Under.toFrame = "parent";
    module Geometry.Joints.RigidJoint leg2Under;
    leg2Under.solid = legPart.solid; leg2Under.parent = topOnLegs.solid;
    leg2Under.fromPoint = legPart.top; leg2Under.toPoint = topPart.leg2; leg2Under.toFrame = "parent";
    module Geometry.Joints.RigidJoint leg3Under;
    leg3Under.solid = legPart.solid; leg3Under.parent = topOnLegs.solid;
    leg3Under.fromPoint = legPart.top; leg3Under.toPoint = topPart.leg3; leg3Under.toFrame = "parent";
    module Geometry.Joints.RigidJoint leg4Under;
    leg4Under.solid = legPart.solid; leg4Under.parent = topOnLegs.solid;
    leg4Under.fromPoint = legPart.top; leg4Under.toPoint = topPart.leg4; leg4Under.toFrame = "parent";

    // the box and the cup stand in their places on the top
    module Geometry.Joints.RigidJoint boxOnTop;
    boxOnTop.solid = boxPart.solid; boxOnTop.parent = topOnLegs.solid;
    boxOnTop.fromPoint = partOrigin.point; boxOnTop.toPoint = topPart.box; boxOnTop.toFrame = "parent";
    module Geometry.Joints.RigidJoint cupOnTop;
    cupOnTop.solid = cupPart.solid; cupOnTop.parent = topOnLegs.solid;
    cupOnTop.fromPoint = partOrigin.point; cupOnTop.toPoint = topPart.cup; cupOnTop.toFrame = "parent";
  }
}
