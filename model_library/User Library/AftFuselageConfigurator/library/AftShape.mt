MT AftShape {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "Circular section of an aft fuselage at a distance d behind the joint with the barrel: a straight cabin part of the full radius, then a tail cone that narrows to endRadius and whose centre rises by upsweep at the tail end. The cone uses the NoseShape law measured forward from the tail end, offset by the end radius."; }
  methodSignature {
    input Length d source configuration.d;
    input Length cabinLength source configuration.cabinLength;
    input Length coneLength source configuration.coneLength;
    input Length radius source configuration.radius;
    input Length endRadius source configuration.endRadius;
    input Real bluntness source configuration.bluntness;
    input Length upsweep source configuration.upsweep;
    output Length sectionRadius source algorithm.sectionRadius;
    output Length centerZ source algorithm.law.centerZ;
  }
  configuration {
    parameter Length d default 0 m;
    parameter Length cabinLength domain [0 m,20 m] default 3 m;
    parameter Length coneLength domain [0.5 m,30 m] default 6 m;
    parameter Length radius domain [0.2 m,10 m] default 1.5 m;
    parameter Length endRadius domain [0.01 m,5 m] default 0.25 m;
    parameter Real bluntness domain [0,1] default 0.2;
    parameter Length upsweep domain [-3 m,5 m] default 0.9 m;
  }
  algorithm {
    check inputs.d >= 0 m;
    check inputs.d <= inputs.cabinLength + inputs.coneLength;
    check inputs.endRadius < inputs.radius;
    // Distance forward from the tail end; the cone is a nose seen from behind.
    let Length s = inputs.cabinLength + inputs.coneLength - inputs.d;
    module NoseConfigurator.library.NoseShape law;
    law.s = s; law.noseLength = inputs.coneLength; law.radius = 1 m;
    law.bluntness = inputs.bluntness; law.droop = -inputs.upsweep;
    let Length sectionRadius = inputs.endRadius + (inputs.radius - inputs.endRadius) * (law.sectionRadius / 1 m);
  }
}
