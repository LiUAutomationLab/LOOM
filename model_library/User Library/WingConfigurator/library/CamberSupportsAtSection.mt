MT CamberSupportsAtSection {
  descriptor { usage Template; }
  naturalLanguage { summary "Sample ordered spar or hinge positions on a section's centre plane and check that each tube fits at its chord fraction."; }
  methodSignature {
    input Point leadingEdge source configuration.leadingEdge;
    input Length chord source configuration.chord;
    input Angle twist source configuration.twist;
    input Real thicknessRatio source configuration.thicknessRatio;
    input Real maxCamber source configuration.maxCamber;
    input Real camberPosition source configuration.camberPosition;
    input Real side source configuration.side;
    input Angle roll source configuration.roll;
    input List<Real> fractions source configuration.fractions;
    input Length radius source configuration.radius;
    output List<Point> points source algorithm.points;
  }
  configuration {
    parameter Point leadingEdge required;
    parameter Length chord required;
    parameter Angle twist required;
    parameter Real thicknessRatio required;
    parameter Real maxCamber required;
    parameter Real camberPosition required;
    parameter Real side required;
    parameter Angle roll required;
    parameter List<Real> fractions required;
    parameter Length radius required;
  }
  algorithm {
    let List<Point> points = [];
    for each fraction in inputs.fractions {
      module Geometry.Profiles.NacaCamberPoint support;
      support.chord = inputs.chord;
      support.twist = inputs.twist;
      support.thickness = inputs.thicknessRatio;
      support.maxCamber = inputs.maxCamber;
      support.camberPosition = inputs.camberPosition;
      support.side = inputs.side;
      support.roll = inputs.roll;
      support.leadingEdgeX = inputs.leadingEdge.coordinates[0];
      support.leadingEdgeY = inputs.leadingEdge.coordinates[1];
      support.leadingEdgeZ = inputs.leadingEdge.coordinates[2];
      support.fraction = fraction;
      check inputs.radius < support.halfThickness;
      append support.point to points;
    }
  }
}
