MT PlanarSplineFace {
  descriptor { usage Template; implementation Primitive; }
  naturalLanguage { summary "Native planar face bounded by an explicitly ordered closed chain of cubic splines. The caller supplies one reversal flag per curve; no boundary or cap is inferred."; }
  methodSignature {
    input List<SplineCurve> boundaryCurves source configuration.boundaryCurves;
    input List<Boolean> reversed source configuration.reversed;
    output Surface surface;
  }
  configuration {
    parameter List<SplineCurve> boundaryCurves required;
    parameter List<Boolean> reversed required;
  }
  algorithm {
    operation planarSplineFace;
    arguments { boundaryCurves = inputs.boundaryCurves; reversed = inputs.reversed; }
  }
}
