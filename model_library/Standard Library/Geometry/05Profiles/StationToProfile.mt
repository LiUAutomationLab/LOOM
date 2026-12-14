MT StationToProfile {
  descriptor {
    version "0.7"; usage Template;
  }
  naturalLanguage { summary "Typed geometric adapter: construct a CircularSection from one Station and export its profile."; useWhen "Use it to convert a single Station into a Profile, specifically when you need a CircularSection from that station."; }
  methodSignature {
    value Station item source configuration.item;
    output Profile result source algorithm.section.profile;
  }
  configuration { parameter Station item required; }

  algorithm {
    module Geometry.Profiles.CircularSection section;

    section.position = inputs.item.position;
    section.radius = inputs.item.radius;
    section.nx = inputs.item.normal[0];
    section.ny = inputs.item.normal[1];
    section.nz = inputs.item.normal[2];
  }
}
