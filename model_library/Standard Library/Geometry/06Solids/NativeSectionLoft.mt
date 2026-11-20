MT NativeSectionLoft {
  descriptor { usage Template; implementation Primitive; }
  naturalLanguage { summary "Build a smooth closed native solid through 2 to 32 supplied spline-boundary sections. Section order, placement and boundary orientations are caller-defined."; }
  methodSignature {
    input List<List<SplineCurve>> sections source configuration.sections;
    input List<Boolean> reversed source configuration.reversed;
    input Integer maxDegree source configuration.maxDegree;
    input Length tolerance source configuration.tolerance;
    output Solid solid;
  }
  configuration {
    parameter List<List<SplineCurve>> sections required;
    parameter List<Boolean> reversed required;
    parameter Integer maxDegree default 5;
    parameter Length tolerance default 0.0000001 m;
  }
  algorithm {
    operation nativeSectionLoft;
    arguments { sections = inputs.sections; reversed = inputs.reversed; maxDegree = inputs.maxDegree; tolerance = inputs.tolerance; }
  }
}
