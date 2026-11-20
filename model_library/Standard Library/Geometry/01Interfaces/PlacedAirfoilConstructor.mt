MT PlacedAirfoilConstructor {
  descriptor { role Interface; }
  naturalLanguage { summary "Scale and place an ordered unit-chord airfoil prototype, retaining its selected native curve family."; }
  contract { interface Method section {
    input List<SplineCurve> profile;
    input Length chord;
    input Length leadingEdgeX;
    input Length station;
    output SplineCurve upper;
    output SplineCurve lower;
  } }
}
