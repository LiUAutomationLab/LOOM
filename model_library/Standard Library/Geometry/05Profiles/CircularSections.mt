MT CircularSections {
  descriptor {
    version "0.6"; usage Template;
  }
  about { summary "Ordered profiles from the explicit MT-authored MapStationsToProfiles definition."; useWhen "Use it to generate a list of circular profiles from a list of stations, for a single station use StationToProfile."; }
  outputs {
    value List<Station> stations source parameters.stations;
    output List<Profile> profiles source steps.profilesOutput.value;
  }
  parameters { parameter List<Station> stations default []; }

  steps {
    module Collections.Inputs.StationListInput stationsInput;
    module Collections.Maps.MapStationsToProfiles sections;
    module Collections.Outputs.ProfileListOutput profilesOutput;

    stationsInput.value = inputs.stations;
    sections.items = steps.stationsInput.value;
    profilesOutput.value = steps.sections.results;
  }
}
