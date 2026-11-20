MT SerialAxisLayout {
  descriptor { classId "51f94cdc3f73a969e3125653435ccecd5edebf36abd4433052929f068f8fbae8"; usage Template; }
  naturalLanguage { summary "Explicit relative joint-axis layouts for four to seven revolute axes. Each token orients the next stator axis in the current output frame."; }
  methodSignature {
    input Integer count source configuration.count;
    output List<String> axes source algorithm.axes;
  }
  configuration {
    parameter Integer count default 6;
  }
  algorithm {
    check inputs.count >= 4 and inputs.count <= 7;
    let List<String> axes = if inputs.count == 4 then ["Y","Z","X","Z"] else (if inputs.count == 5 then ["Y","Z","Z","X","Z"] else (if inputs.count == 6 then ["Y","Z","X","Y","X","Z"] else ["Y","X","Y","X","Y","X","Z"]));
  }
}
