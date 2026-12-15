MT StationToProfileWide {
  descriptor {
    version "0.7"; usage Template;
  }
  about { summary "Alternate typed geometry adapter for the Configure method selector: scale a Station radius in MT."; }
  outputs {
    value Station item source parameters.item;
    output Profile result source steps.section.profile;
  }
  parameters {
    parameter Station item required;
    parameter Ratio radiusScale domain [0.1, 4] default 2;
  }

  steps {
    module Geometry.Profiles.CircularSection section;

    section.position = inputs.item.position;
    section.radius = inputs.item.radius * parameters.radiusScale;
    section.nx = inputs.item.normal[0];
    section.ny = inputs.item.normal[1];
    section.nz = inputs.item.normal[2];
  }
}
