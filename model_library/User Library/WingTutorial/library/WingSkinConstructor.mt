MT WingSkinConstructor {
  descriptor { role Interface; }
  naturalLanguage { summary "The four surfaces of a left half wing in local coordinates. The root is at Y=0 and the tip is at Y=-span/2."; }
  contract {
    interface Method skin {
      input Length span;
      input Angle sweep;
      input Length rootChord;
      input Length tipChord;
      input Real upperStrength;
      input Real lowerStrength;
      output Surface upperSkin;
      output Surface lowerSkin;
      output Surface rootCap;
      output Surface tipCap;
    }
  }
}
