MT CircularSections {
  descriptor {
    version "0.6"; usage Template;
  }
  naturalLanguage { summary "Ordered profiles from the explicit MT-authored MapStationsToProfiles definition."; useWhen "Use it to generate a list of circular profiles from a list of stations, for a single station use StationToProfile."; }
  methodSignature {
    value List<Station> stations source configuration.stations;
    output List<Profile> profiles source algorithm.profilesOutput.value;
  }
  configuration { parameter List<Station> stations default []; }

  algorithm {
    module Collections.Inputs.StationListInput stationsInput;
    module Collections.Maps.MapStationsToProfiles sections;
    module Collections.Outputs.ProfileListOutput profilesOutput;

    stationsInput.value = inputs.stations;
    sections.items = algorithm.stationsInput.value;
    profilesOutput.value = algorithm.sections.results;
  }
}
