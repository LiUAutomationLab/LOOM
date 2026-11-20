MT SolidRib {
  descriptor { usage Template; }
  naturalLanguage { summary "Cut a rib from the actual selected wing solid. The wing supplies the section frame; no profile is regenerated."; }
  methodSignature {
    implements Geometry.Interfaces.RibConstructor {
      instanceName source configuration.instanceName;
      wing source configuration.wing;
      section source configuration.section;
      chord source configuration.chord;
      thickness source configuration.thickness;
      solid source algorithm.namedSolid;
    }
  }
  configuration {
    parameter String instanceName default "rib";
    parameter Solid wing required;
    parameter PlanarFrame section required;
    parameter Length chord domain [0.3 m, 15 m] default 2 m;
    parameter Length thickness domain [0.001 m, 0.2 m] default 0.03 m;
  }
  algorithm {
    module Geometry.Solids.SliceAtPlanarFrame blank;
    blank.solid = inputs.wing; blank.frame = inputs.section; blank.thickness = inputs.thickness;
    let Solid namedSolid = labelGeometry(blank.solid, inputs.instanceName);
  }
}
