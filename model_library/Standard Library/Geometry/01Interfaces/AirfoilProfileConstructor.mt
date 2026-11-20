MT AirfoilProfileConstructor {
  descriptor { role Interface; }
  naturalLanguage { summary "Geometry-neutral airfoil constructor. Both curves run leading edge to trailing edge in an XZ plane at the supplied Y station. Specialized shape parameters belong to implementations."; }
  contract { interface Method section {
    input Length chord;
    input Length leadingEdgeX;
    input Length station;
    output SplineCurve upper;
    output SplineCurve lower;
  } }
}
