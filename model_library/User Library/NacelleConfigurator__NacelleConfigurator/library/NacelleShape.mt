MT NacelleShape {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "Outer (cowl) and inner (duct) radius of a nacelle at a distance x behind the inlet lip. The cowl rises from the highlight radius to maxRadius over lipLength with the NoseShape blend of an ellipse and a parabola, then closes in a parabolic boattail to the exit; the duct blends from the highlight radius to the engine-face radius at faceStation, then to the exit radius, with cosine blends."; }
  methodSignature {
    input Length x source configuration.x;
    input Length length source configuration.length;
    input Length maxRadius source configuration.maxRadius;
    input Length highlightRadius source configuration.highlightRadius;
    input Length faceRadius source configuration.faceRadius;
    input Length exitRadius source configuration.exitRadius;
    input Length lipLength source configuration.lipLength;
    input Length faceStation source configuration.faceStation;
    input Real bluntness source configuration.bluntness;
    input Length exitThickness source configuration.exitThickness;
    output Length outerRadius source algorithm.outerRadius;
    output Length innerRadius source algorithm.innerRadius;
  }
  configuration {
    parameter Length x default 0 m;
    parameter Length length domain [0.5 m,20 m] default 4 m;
    parameter Length maxRadius domain [0.1 m,5 m] default 1.2 m;
    parameter Length highlightRadius domain [0.1 m,5 m] default 1 m;
    parameter Length faceRadius domain [0.1 m,5 m] default 1.05 m;
    parameter Length exitRadius domain [0.1 m,5 m] default 0.85 m;
    parameter Length lipLength domain [0.05 m,10 m] default 1.2 m;
    parameter Length faceStation domain [0.05 m,10 m] default 1 m;
    parameter Real bluntness domain [0,1] default 0.6;
    parameter Length exitThickness domain [0.002 m,0.5 m] default 0.03 m;
  }
  algorithm {
    check inputs.x >= 0 m;
    check inputs.x <= inputs.length;
    check inputs.lipLength < inputs.length;
    check inputs.faceStation < inputs.length;
    // Cowl forebody: the NoseShape law on a unit nose, scaled from the highlight to the maximum radius.
    module NoseConfigurator.library.NoseShape lip;
    lip.s = inputs.x / inputs.lipLength * 1 m; lip.noseLength = 1 m; lip.radius = 1 m;
    lip.bluntness = inputs.bluntness; lip.droop = 0 m;
    let Real rise = lip.sectionRadius / 1 m;
    // Cowl afterbody: a parabolic boattail down to the exit, one exitThickness outside the duct.
    let Real tail = (inputs.x - inputs.lipLength) / (inputs.length - inputs.lipLength);
    let Length exitOuter = inputs.exitRadius + inputs.exitThickness;
    let Length outerRadius = if inputs.x < inputs.lipLength then inputs.highlightRadius + (inputs.maxRadius - inputs.highlightRadius) * rise else inputs.maxRadius - (inputs.maxRadius - exitOuter) * tail * tail;
    // Duct: cosine blends, highlight to engine face, then engine face to exit.
    let Real front = (1 - cos(inputs.x / inputs.faceStation * 180 deg)) / 2;
    let Real back = (1 - cos((inputs.x - inputs.faceStation) / (inputs.length - inputs.faceStation) * 180 deg)) / 2;
    let Length innerRadius = if inputs.x < inputs.faceStation then inputs.highlightRadius + (inputs.faceRadius - inputs.highlightRadius) * front else inputs.faceRadius + (inputs.exitRadius - inputs.faceRadius) * back;
    check outerRadius >= innerRadius;
  }
}
