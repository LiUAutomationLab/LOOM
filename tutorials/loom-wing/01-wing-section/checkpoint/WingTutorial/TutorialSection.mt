MT TutorialSection {
  descriptor { usage Template; }
  naturalLanguage { summary "One wing section. Configure chord and the two tangent strengths, then inspect the reused section and Standard Library implementation."; }
  methodSignature {
    input Length chord source configuration.chord;
    input Real upperStrength source configuration.upperStrength;
    input Real lowerStrength source configuration.lowerStrength;
    output SplineCurve upper source algorithm.section.upper;
    output SplineCurve lower source algorithm.section.lower;
  }
  configuration {
    parameter Length chord domain [0.01 m, 100 m] default 2 m;
    parameter Real upperStrength domain [0.05, 1.5] default 0.5;
    parameter Real lowerStrength domain [0.05, 1.5] default 0.35;
  }
  algorithm {
    module WingTutorial.library.TutorialWingSection section;
    section.chord = inputs.chord;
    section.upperStrength = inputs.upperStrength;
    section.lowerStrength = inputs.lowerStrength;
  }
}
