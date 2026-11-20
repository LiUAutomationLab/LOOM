MT DoubleBubbleStationBody extends Geometry.Solids.SplineStationBody {
  descriptor { usage Template; }
  naturalLanguage { summary "Use the same ordered-station body construction with eight-edge twin-lobed tangent sections."; }
  methodSignature {
    implements Geometry.Interfaces.StationBodyConstructor {
      positions source configuration.positions; widths source configuration.widths; heights source configuration.heights;
      railSamples source configuration.railSamples;
      solid source algorithm.body.solid;
      sections source algorithm.sections;
      rails source algorithm.body.rails;
    }
  }
  algorithm { redeclare section = Geometry.Profiles.TangentDoubleBubbleSection; }
}
