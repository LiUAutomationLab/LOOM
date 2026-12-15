MT SheetMapCurve {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Native sheet-metal curve mapping, as CATIA's: direction to folded wraps a curve drawn on the flat pattern of sheet onto the folded part, round its bends (a straight line across a bend becomes an arc); to flat lays a curve on the folded part out flat. The result is a spline through the curve's samples carried across. Give the folded sheet either way. Straight bends only."; useWhen "Use it to draw an engraving, a cut line or a decal outline on the blank and see it on the part, or the other way."; }
  outputs {
    output Curve curve;
  }
  parameters {
    parameter Solid sheet required;
    parameter Curve curve required;
    parameter String direction domain ["to folded", "to flat"] default "to folded";
  }
  steps {
    operation sheetMapCurve;
  }
}
