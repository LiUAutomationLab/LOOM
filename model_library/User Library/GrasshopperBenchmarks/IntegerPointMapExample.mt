MT IntegerPointMapExample {
  descriptor {
    version "0.7"; usage Template;
  }
  about { summary "The same generic MT Map applied to configured Integer values and a Point adapter."; }
  outputs {
    value List<Integer> items source parameters.items;
    static Method<Integer, Point> method source parameters.method;
    output List<Point> points source steps.pointsOutput.value;
  }
  parameters {
    parameter List<Integer> items default [3, 1, 4];
    parameter Method<Integer, Point> method default Geometry.Points.IndexToPoint;
  }

  steps {
    module Collections.Inputs.ListInput<Integer> itemsInput;
    module Collections.Maps.Map<Integer, Point> mapped;
    module Collections.Outputs.ListOutput<Point> pointsOutput;

    itemsInput.value = inputs.items;
    mapped.items = steps.itemsInput.value;
    mapped.method = inputs.method;
    pointsOutput.value = steps.mapped.results;
  }
}
