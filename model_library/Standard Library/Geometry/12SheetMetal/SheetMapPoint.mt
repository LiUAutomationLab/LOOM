MT SheetMapPoint {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native sheet-metal point mapping, as CATIA's: direction to folded places a point given on the flat pattern of sheet onto the folded part (in a bend zone it is wrapped round the bend, along the zone round the neutral arc and through the thickness out from the inside radius; on a flange it moves back with the flange); to flat does the opposite. Give the folded sheet either way. Straight bends only."; useWhen "Use it to put a hole, a mark or a sketch point where it must land on the blank, or to find where a point of the part lies when flat."; }
  methodSignature {
    values configuration;
    output Point point;
  }
  configuration {
    parameter Solid sheet required;
    parameter Point point required;
    parameter String direction domain ["to folded", "to flat"] default "to folded";
  }
  algorithm {
    operation sheetMapPoint;
  }
}
