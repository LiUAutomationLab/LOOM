MT ContactHoles {
  descriptor { usage Template; }
  naturalLanguage { summary "Drill native through-holes on the same named contact frames consumed by the locator units."; }
  methodSignature {
    input Solid solid source configuration.solid;
    input List<FixtureContact> contacts source configuration.contacts;
    output Solid solid source algorithm.solid;
  }
  configuration {
    parameter Solid solid required;
    parameter List<FixtureContact> contacts required;
  }
  algorithm {
    let List<Solid> stages = [inputs.solid];
    for each c in inputs.contacts {
      if c.role == "locator" {
        let Solid previous = stages[count(stages) - 1];
        let List<Length> p = c.frame.origin.coordinates;
        let List<Real> n = c.frame.axes[2];
        module Geometry.Solids.Cylinder hole;
        hole.axis = {startPoint: {coordinates: [p[k] - n[k] * 20 mm for k in range(3)]},endPoint: {coordinates: [p[k] + n[k] * 20 mm for k in range(3)]}};
        hole.radius = c.holeRadius;
        module Geometry.Boolean.BooleanDifference cut;
        cut.target = previous; cut.tool = hole.solid;
        append cut.solid to stages;
      }
    }
    let Solid solid = stages[count(stages) - 1];
  }
}
