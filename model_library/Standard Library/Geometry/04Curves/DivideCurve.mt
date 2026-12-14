MT DivideCurve {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Points an equal length apart along any curve (Open CASCADE uniform abscissa), both ends included: count pieces give count + 1 points, step is the length of each piece. The curve itself comes first, so the class shows it."; useWhen "Pick it to place points at equal distances along any curve; for a straight line use DivideLine."; }
  methodSignature {
    values configuration;
    output Curve curve;
    output List<Point> points;
    output Length step;
  }
  configuration {
    parameter Curve curve required;
    parameter Integer count domain [1,10000] default 10;
  }
  algorithm {
    operation divideCurve;
  }
}
