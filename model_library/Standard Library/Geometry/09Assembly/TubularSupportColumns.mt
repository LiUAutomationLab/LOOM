MT TubularSupportColumns extends Geometry.Assembly.SupportColumns {
  descriptor { usage Template; }
  naturalLanguage {
    summary "Inherit the support axes and their order, and use tubular solids for the column members.";
    concepts { Language.Inheritance; Language.ReplaceableComponent; Engineering.StructuralMember; }
  }
  algorithm {
    redeclare members = Geometry.Solids.TubesAlongLines;
  }
}
