MT BooleanDifference {
  descriptor { implementation Primitive; }
  naturalLanguage {
    summary "Subtracts a tool solid from a target solid.";
    concepts {
      Geometry.Solid;
    }
  }

  methodSignature {
    input Solid target source configuration.target;
    input Solid tool source configuration.tool;
    output Solid solid;
  }

  configuration {
    parameter Solid target required;
    parameter Solid tool required;
  }

  algorithm {
    operation booleanDifference;
    arguments {
      target = inputs.target;
      tool = inputs.tool;
    }
  }

}

