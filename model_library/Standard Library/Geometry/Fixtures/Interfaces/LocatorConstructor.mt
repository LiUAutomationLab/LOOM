MT LocatorConstructor {
  descriptor { role Interface; }
  naturalLanguage { summary "Explicit locator replacement contract. Contact frame Z is the contact normal; X points from the pedestal toward contact."; }
  contract {
    interface Method construct {
      input FixtureContact contact;
      input Length baseTop;
      input Length reach;
      input Boolean open;
      output List<Solid> solids;
      output Point contactTip;
      output Point foot;
    }
  }
}
