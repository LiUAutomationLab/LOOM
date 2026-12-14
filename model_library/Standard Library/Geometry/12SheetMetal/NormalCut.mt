MT NormalCut {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native sheet-metal normal cut: a profile on a plane cut all the way through the sheet along the plane normal, both ways, so it goes through bends and flanges too. Cutting nothing is an error."; useWhen "Use it to cut a closed profile through the entire sheet thickness, including bends and flanges."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid sheet required;
    parameter ClosedProfile profile required;
    parameter Plane plane required;
  }
  algorithm {
    operation sheetNormalCut;
  }
}
