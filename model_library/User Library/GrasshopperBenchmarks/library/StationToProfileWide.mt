MT StationToProfileWide {
  descriptor {
    version "0.7"; usage Template;
  }
  naturalLanguage { summary "Alternate typed geometry adapter for the Configure method selector: scale a Station radius in MT."; }
  methodSignature {
    value Station item source configuration.item;
    output Profile result source algorithm.section.profile;
  }
  configuration {
    parameter Station item required;
    parameter Ratio radiusScale domain [0.1, 4] default 2;
  }

  algorithm {
    module Geometry.Profiles.CircularSection section;

    section.position = inputs.item.position;
    section.radius = inputs.item.radius * configuration.radiusScale;
    section.nx = inputs.item.normal[0];
    section.ny = inputs.item.normal[1];
    section.nz = inputs.item.normal[2];
  }
}
