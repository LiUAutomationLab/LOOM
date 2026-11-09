MT RuledSplineSurface {
  descriptor { usage Template; implementation Primitive; }
  naturalLanguage { summary "Native open ruled face between two cubic SplineCurve boundaries in matching parameter order. No capping or sewing is implied."; }
  methodSignature {
    input SplineCurve first source configuration.first;
    input SplineCurve second source configuration.second;
    output Surface surface;
  }
  configuration {
    parameter SplineCurve first required;
    parameter SplineCurve second required;
  }
  algorithm {
    operation ruledSplineSurface;
    arguments { first = inputs.first; second = inputs.second; }
  }
}
