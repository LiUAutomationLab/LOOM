MT LightenedRib extends AircraftConfiguratorV2.library.Structure.SolidRib {
  descriptor { usage Template; }
  naturalLanguage { summary "Reuse the actual wing slice and subtract a native circular through-hole at forty percent of local chord."; }
  methodSignature {
    implements Geometry.Interfaces.RibConstructor {
      instanceName source configuration.instanceName;
      wing source configuration.wing;
      section source configuration.section;
      chord source configuration.chord;
      thickness source configuration.thickness;
      solid source algorithm.namedLightened;
    }
  }
  algorithm {
    module Geometry.Solids.CircularHoleAtFrame hole;
    hole.solid = blank.solid; hole.frame = inputs.section; hole.offset = 0.4 * inputs.chord;
    hole.radius = 0.02 * inputs.chord; hole.depth = 2 * inputs.thickness;
    let Solid namedLightened = labelGeometry(hole.solid, inputs.instanceName);
  }
}
