MT BlendedAircraft extends AircraftConfiguratorV2.Aircraft {
  descriptor { usage Template; }
  naturalLanguage { summary "Reuse the complete aircraft assembly with the BlendedWingBody implementation and its attachment policies."; }
  algorithm { redeclare fuselage = AircraftConfiguratorV2.library.Fuselages.BlendedWingBody; }
}
