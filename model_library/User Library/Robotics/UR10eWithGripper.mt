MT UR10eWithGripper {
  descriptor { version "0.1"; usage Instance; }
  about { summary "The UR10e with a Robotiq Hand-E on its flange, ready for a pick and place in Robotics. Both are used as they are, by reference: a change in UR10e or RobotiqHandE shows here. To swap the gripper, change the class of the `gripper` step to another one that has a `parts` output drawn with its mounting face at the origin and z pointing out. Joints turn with q1..q6; opening is the gap between the fingertips. The fingertips are 156.5 mm beyond the flange face."; }
  outputs {
    output List<Solid> base source steps.robot.base;
    output List<Solid> arm source steps.robot.arm;
    output List<Solid> tool source steps.tool;
    output Point flangePoint source steps.robot.toolPoint;
  }
  parameters {
    parameter Angle q1 domain [-360 deg,360 deg] default 0 deg;
    parameter Angle q2 domain [-360 deg,360 deg] default 0 deg;
    parameter Angle q3 domain [-360 deg,360 deg] default 0 deg;
    parameter Angle q4 domain [-360 deg,360 deg] default 0 deg;
    parameter Angle q5 domain [-360 deg,360 deg] default 0 deg;
    parameter Angle q6 domain [-360 deg,360 deg] default 0 deg;
    parameter Length opening domain [0 mm,50 mm] default 50 mm;
  }
  steps {
    module Robotics.UR10e robot;
    robot.q1 = inputs.q1; robot.q2 = inputs.q2; robot.q3 = inputs.q3; robot.q4 = inputs.q4; robot.q5 = inputs.q5; robot.q6 = inputs.q6;
    module Robotics.RobotiqHandE gripper; gripper.opening = inputs.opening;

    // wrist 3 is the last part of the arm; it is drawn with its flange face at the origin, z out, so a tool drawn the same way takes its moves
    let Solid flange = robot.arm[24];
    let List<Solid> tool = [];
    for each part in gripper.parts {
      // half a turn, so the gripper's dowel hole meets the one in the flange
      module Geometry.Operations.PlaceByMatrix turned; turned.solid = part; turned.m11 = -1; turned.m22 = -1;
      module Geometry.Joints.AsBuiltJoint mounted; mounted.solid = turned.solid; mounted.kind = "rigid"; mounted.parent = flange;
      append mounted.solid to tool;
    }
  }
}
