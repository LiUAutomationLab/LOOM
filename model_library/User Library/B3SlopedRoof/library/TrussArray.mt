MT TrussArray {
  descriptor { usage Template; }
  naturalLanguage { summary "Repeat the actual B2 Truss at MT-authored Y stations and heights. Preserve each truss branch; explicitly gather flat geometry for preview."; }
  methodSignature {
    input Integer trussCount source configuration.trussCount;
    input Integer runCount source configuration.runCount;
    input Length length source configuration.length;
    input Length spacing source configuration.spacing;
    input Length baseHeight source configuration.baseHeight;
    input Length heightStep source configuration.heightStep;
    input Length jointRadius source configuration.jointRadius;
    output List<List<Curve>> beamRows source algorithm.beamRows;
    output List<List<Point>> jointRows source algorithm.jointRows;
    output List<List<Solid>> jointSolids source algorithm.solidRows;
    output List<Curve> beams source algorithm.flatBeams.items;
    output List<Solid> joints source algorithm.flatJoints.items;
  }
  configuration {
    parameter Integer trussCount domain [2,16] default 5;
    parameter Integer runCount domain [2,32] default 8;
    parameter Length length domain [0.01 m,100 m] default 8 m;
    parameter Length spacing domain [0.01 m,100 m] default 2 m;
    parameter Length baseHeight domain [0.01 m,100 m] default 2 m;
    parameter Length heightStep default 0.25 m;
    parameter Length jointRadius domain [0.000001 m,1 m] default 0.04 m;
  }

  algorithm {
    module Collections.Lists.Flatten<Curve> flatBeams;
    module Collections.Lists.Flatten<Solid> flatJoints;

    let List<List<Curve>> beamRows = [];
    let List<List<Point>> jointRows = [];
    let List<List<Solid>> solidRows = [];
    for each trussIndex in range(inputs.trussCount) {

      module Geometry.Curves.LineAlongX baseline;
      module B2SimpleTruss.library.Truss truss;

      baseline.originY = trussIndex * inputs.spacing;
      baseline.length = inputs.length;
      truss.baseline = baseline.line;
      truss.runCount = inputs.runCount;
      truss.height = inputs.baseHeight + trussIndex * inputs.heightStep;
      truss.jointRadius = inputs.jointRadius;
      append truss.beams to beamRows;
      append truss.jointCenters to jointRows;
      append truss.joints to solidRows;
    }
    flatBeams.rows = algorithm.beamRows;
    flatJoints.rows = algorithm.solidRows;
  }
}
