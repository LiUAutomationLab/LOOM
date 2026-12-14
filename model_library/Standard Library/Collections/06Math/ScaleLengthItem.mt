MT ScaleLengthItem {
  descriptor {
    version "0.8"; usage Template;
  }
  methodSignature {
    values configuration;
    output Length result source algorithm.operation.scaled;
  }
  configuration {
    parameter Real item required;
    parameter Length context required;
  }

  algorithm {
    module Collections.Math.ScaleLength operation;

    operation.length = inputs.context;
    operation.factor = inputs.item;
  }
  naturalLanguage {
    summary "Scale one real item by a shared length context."; useWhen "Use it to scale a real number by a length context, unlike ScaleLength which multiplies a length by a dimensionless factor.";
  }
}
