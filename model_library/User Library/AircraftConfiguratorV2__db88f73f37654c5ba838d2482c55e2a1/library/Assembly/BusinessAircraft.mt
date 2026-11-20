MT BusinessAircraft extends AircraftConfiguratorV2.Aircraft {
  descriptor { usage Template; }
  naturalLanguage { summary "Reuse the complete aircraft assembly with the BusinessFuselage implementation and its attachment policies."; }
  algorithm { redeclare fuselage = AircraftConfiguratorV2.library.Fuselages.BusinessFuselage; }
}
