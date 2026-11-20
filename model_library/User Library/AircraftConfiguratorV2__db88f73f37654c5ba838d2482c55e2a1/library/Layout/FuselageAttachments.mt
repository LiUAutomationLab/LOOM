MT FuselageAttachments {
  descriptor { usage Template; }
  naturalLanguage { summary "Named aircraft attachment frames, left first and right second, on the common aircraft axes."; }
  methodSignature {
    input Length wingX source configuration.wingX;
    input Length wingHalfWidth source configuration.wingHalfWidth;
    input Length tailX source configuration.tailX;
    input Length tailZ source configuration.tailZ;
    output List<PlanarFrame> wingRoots source algorithm.wingRoots;
    output PlanarFrame tailRoot source algorithm.tailRoot;
  }
  configuration {
    parameter Length wingX default 9 m;
    parameter Length wingHalfWidth domain [0.1 m, 30 m] default 1.4 m;
    parameter Length tailX default 20 m;
    parameter Length tailZ default 0.7 m;
  }
  algorithm {
    let List<PlanarFrame> wingRoots = [
      {origin: {coordinates: [inputs.wingX, -inputs.wingHalfWidth, 0 m]}, heading: 0 deg},
      {origin: {coordinates: [inputs.wingX, inputs.wingHalfWidth, 0 m]}, heading: 0 deg}];
    let PlanarFrame tailRoot = {origin: {coordinates: [inputs.tailX, 0 m, inputs.tailZ]}, heading: 0 deg};
  }
}
