MT IntegerPointMapExample {
  descriptor {
    version "0.7"; usage Template;
  }
  naturalLanguage { summary "The same generic MT Map applied to configured Integer values and a Point adapter."; }
  methodSignature {
    value List<Integer> items source configuration.items;
    static Method<Integer, Point> method source configuration.method;
    output List<Point> points source algorithm.pointsOutput.value;
  }
  configuration {
    parameter List<Integer> items default [3, 1, 4];
    parameter Method<Integer, Point> method default Geometry.Points.IndexToPoint;
  }

  algorithm {
    module Collections.Inputs.ListInput<Integer> itemsInput;
    module Collections.Maps.Map<Integer, Point> mapped;
    module Collections.Outputs.ListOutput<Point> pointsOutput;

    itemsInput.value = inputs.items;
    mapped.items = algorithm.itemsInput.value;
    mapped.method = inputs.method;
    pointsOutput.value = algorithm.mapped.results;
  }
}
