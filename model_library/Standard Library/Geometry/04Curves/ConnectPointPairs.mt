MT ConnectPointPairs {
  descriptor {
    version "0.13"; usage Template;
  }
  about { summary "One actual TwoPointLine per corresponding pair, with strict list matching."; useWhen "Use it to create a list of straight lines connecting corresponding points from two separate lists."; }
  outputs {
    output List<Line> lines source steps.lines;
  }
  parameters {
    parameter List<Point> startPoints required;
    parameter List<Point> endPoints required;
  }
  steps {

    module Collections.Lists.ZipStrict<Point,Point> paired;


    paired.left = inputs.startPoints;
    paired.right = inputs.endPoints;

    let List<Line> lines = [];
    for each index in range(steps.paired.count) {

      module Geometry.Curves.TwoPointLine line;


      line.startPoint = steps.paired.first[index];
      line.endPoint = steps.paired.second[index];

      append line.line to lines;
    }
  }

}

