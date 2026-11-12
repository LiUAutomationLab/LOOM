MT AxisMembersConstructor {
  descriptor { role Interface; }
  naturalLanguage {
    summary "One closed circular member per oriented straight axis in the supplied order. The radius specifies each member's outer envelope.";
    concepts { Language.MethodInterface; Geometry.Solid; Engineering.StructuralMember; }
  }
  contract {
    interface Method axisMembers {
      input List<Line> axes;
      input Length radius;
      output List<Solid> solids;
    }
  }
}
