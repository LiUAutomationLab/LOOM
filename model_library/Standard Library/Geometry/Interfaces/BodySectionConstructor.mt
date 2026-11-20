MT BodySectionConstructor {
  descriptor { role Interface; }
  naturalLanguage { summary "A closed, ordered tangent-spline section in the YZ plane at x. Width and height are the outside dimensions."; }
  contract {
    interface Method section {
      input Length x;
      input Length width;
      input Length height;
      output List<SplineCurve> curves;
    }
  }
}
