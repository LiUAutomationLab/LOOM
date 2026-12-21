MT PressureHull extends AircraftConfiguratorV2.library.Fuselages.SectionedFuselage {
  descriptor { usage Template; }
  naturalLanguage { summary "Sectioned body of a conceptual pressure hull: the shared fuselage assembly with the submarine station law."; }
  algorithm { redeclare shape = SubmarineHull.library.SubmarineStations; }
}
