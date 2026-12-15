MT NormalCut {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Native sheet-metal normal cut: a profile on a plane cut all the way through the sheet along the plane normal, both ways, so it goes through bends and flanges too. Cutting nothing is an error."; useWhen "Use it to cut a closed profile through the entire sheet thickness, including bends and flanges."; }
  outputs {
    output Solid solid;
  }
  parameters {
    parameter Solid sheet required;
    parameter ClosedProfile profile required;
    parameter Plane plane required;
  }
  steps {
    operation sheetNormalCut;
  }
}
