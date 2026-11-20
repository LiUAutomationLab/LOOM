MT ComposeFrame {
  descriptor { usage Template; }
  naturalLanguage { summary "Compose an explicit local translation and basis with a rigid parent frame. No robot layout is inferred."; }
  methodSignature {
    input RigidFrame parent source configuration.parent;
    input Point origin source configuration.origin;
    input List<List<Real>> axes source configuration.axes;
    output RigidFrame frame source algorithm.frame;
  }
  configuration {
    parameter RigidFrame parent required;
    parameter Point origin default {coordinates: [0 m,0 m,0 m]};
    parameter List<List<Real>> axes default [[1,0,0],[0,1,0],[0,0,1]];
  }
  algorithm {
    check count(inputs.axes) == 3 and count(inputs.parent.axes) == 3;
    let List<Length> p = inputs.origin.coordinates;
    let Point origin = {coordinates: [inputs.parent.origin.coordinates[k] + inputs.parent.axes[0][k] * p[0] + inputs.parent.axes[1][k] * p[1] + inputs.parent.axes[2][k] * p[2] for k in range(3)]};
    let List<List<Real>> axes = [[inputs.parent.axes[0][k] * row[0] + inputs.parent.axes[1][k] * row[1] + inputs.parent.axes[2][k] * row[2] for k in range(3)] for row in inputs.axes];
    let RigidFrame frame = {origin: origin, axes: axes};
  }
}
