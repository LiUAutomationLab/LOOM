MT ConnectPointPairs {
  descriptor {
    version "0.13"; usage Template;
  }
  naturalLanguage { summary "One actual TwoPointLine per corresponding pair, with strict list matching."; }
  methodSignature {
    value List<Point> startPoints source configuration.startPoints;
    value List<Point> endPoints source configuration.endPoints;
    output List<Line> lines source algorithm.lines;
  }
  configuration {
    parameter List<Point> startPoints required;
    parameter List<Point> endPoints required;
  }
  algorithm {

    module Collections.Lists.ZipStrict<Point,Point> paired;


    paired.left = inputs.startPoints;
    paired.right = inputs.endPoints;

    let List<Line> lines = [];
    for each index in range(algorithm.paired.count) {

      module Geometry.Curves.TwoPointLine line;


      line.startPoint = algorithm.paired.first[index];
      line.endPoint = algorithm.paired.second[index];

      append line.line to lines;
    }
  }

}

