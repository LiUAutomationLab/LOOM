MT Refold {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Refold an unfolded sheet (Unfold): the folded part again, with everything cut out of the flat since it was unfolded. A cut on the base stays where it is, a cut on a flange goes back with the flange, and a cut across a bend zone is wrapped around the bend (a length along the zone becomes that share of the bend angle). Edge flanges and the other features then go on as on any folded sheet. bends: points on the flat bend zones to fold back (pick them in the 3D view); the others stay flat (unset: every bend). Cuts made on the flat are carried back as on a full refold."; useWhen "Use it to fold a flat sheet back into its 3D shape after adding cuts or features to the unfolded state."; }
  methodSignature {
    value Solid sheet source configuration.sheet;
    value List<Point> bends source configuration.bends;
    output Solid solid;
  }
  configuration {
    parameter Solid sheet required;
    parameter List<Point> bends default [];
  }
  algorithm {
    operation sheetRefold;
  }
}
