MT DivideLine {
  descriptor {
    version "0.11"; usage Template;
  }
  naturalLanguage { summary "MT-authored equal parameter subdivision of a straight line, including both endpoints. This is not arbitrary-curve arc-length division."; useWhen "Use it to split a straight line into equal parameter segments, for equal-length spacing on any curve use DivideCurve."; }
  methodSignature {
    values configuration;
    output List<Point> points source algorithm.points;
    output List<Real> parameters source algorithm.parameters;
  }
  configuration {
    parameter Line baseline required;
    parameter Integer divisions domain [1,128] default 16;
  }
  algorithm {

    module Collections.Sequences.Range indices;


    indices.start = 0;
    indices.step = 1;
    indices.count = inputs.divisions + 1;

    let List<Real> parameters = [];
    for each index in algorithm.indices.values {
      let Real parameter = index / inputs.divisions;
      append parameter to parameters;
    }
    let List<Point> points = [];
    for each parameter in algorithm.parameters {

      module Geometry.Points.PointXYZ point;


      point.x = inputs.baseline.startPoint.coordinates[0] + parameter * (inputs.baseline.endPoint.coordinates[0] - inputs.baseline.startPoint.coordinates[0]);
      point.y = inputs.baseline.startPoint.coordinates[1] + parameter * (inputs.baseline.endPoint.coordinates[1] - inputs.baseline.startPoint.coordinates[1]);
      point.z = inputs.baseline.startPoint.coordinates[2] + parameter * (inputs.baseline.endPoint.coordinates[2] - inputs.baseline.startPoint.coordinates[2]);

      append point.point to points;
    }
  }

}
