MT NextJointFrame {
  descriptor { classId "07b8a20fb5b324841861321beb81d32d6263b4d54cbdc731111e10fb00aef4c1"; usage Template; }
  naturalLanguage { summary "Translate by the requested centre distance, then explicitly orient the next revolute joint. Base rise follows negative local Z; other links follow local X."; }
  methodSignature {
    input RigidFrame frame source configuration.frame;
    input Length length source configuration.length;
    input String axis source configuration.axis;
    input Boolean vertical source configuration.vertical;
    output RigidFrame frame source algorithm.next.frame;
  }
  configuration {
    parameter RigidFrame frame required;
    parameter Length length default 0.3 m;
    parameter String axis default "Z";
    parameter Boolean vertical default false;
  }
  algorithm {
    check inputs.axis == "X" or inputs.axis == "Y" or inputs.axis == "Z";
    module Geometry.Planes.ComposeFrame next;
    next.parent = inputs.frame;
    next.origin = {coordinates: if inputs.vertical then [0 m,0 m,-inputs.length] else [inputs.length,0 m,0 m]};
    next.axes = if inputs.axis == "X" then [[0 / 1,0 / 1,-1 / 1],[0 / 1,1 / 1,0 / 1],[1 / 1,0 / 1,0 / 1]] else (if inputs.axis == "Y" then [[1 / 1,0 / 1,0 / 1],[0 / 1,0 / 1,-1 / 1],[0 / 1,1 / 1,0 / 1]] else [[1 / 1,0 / 1,0 / 1],[0 / 1,1 / 1,0 / 1],[0 / 1,0 / 1,1 / 1]]);
  }
}
