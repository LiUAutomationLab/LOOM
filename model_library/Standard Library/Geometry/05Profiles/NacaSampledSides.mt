MT NacaSampledSides extends Geometry.Profiles.NacaFourDigitProfile {
  descriptor { usage Template; }
  naturalLanguage { summary "Reuse the existing MT NACA equations and expose their ordered upper/lower samples for native interpolation."; }
  methodSignature {
    output List<Point> upperPoints source algorithm.upperPoints;
    output List<Point> lowerPoints source algorithm.lowerPoints;
  }
}
