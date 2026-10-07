MT Wing {
  descriptor { version "0.4"; usage Instance; designId "aircraft"; componentId "wing"; savedRevision 19; }
  naturalLanguage { summary "Primary product"; }
  configuration {
    parameter Length span default 40.0 m;
    parameter Length chord_root default 4.5 m;
    parameter Length chord_tip default 2.0 m;
    parameter Angle dihedral default 5.0 deg;
    parameter Angle sweep default 30.0 deg;
    parameter Ratio thickness_ratio default 0.12 dimensionless;
  }
  engineering {
    product product { label "Twin-Engine Passenger Aircraft"; }
    function generate_thrust { label "Generate Thrust"; }
    function support_structure { label "Support Structure"; }
    function generate_lift { label "Generate Lift"; }
    function control_flight { label "Control Flight"; }
    function accommodate_passengers { label "Accommodate Passengers"; }
    function support_landing { label "Support Landing"; }
    component fuselage { label "Fuselage"; parent product; quantity 1; role "Primary structure"; functions [support_structure, accommodate_passengers]; }
    component wing { label "Wing"; parent product; quantity 2; role "Lifting surface"; functions [support_structure, generate_lift]; geometry geometryObjects; }
    component engine { label "Engine"; parent product; quantity 3; role "Propulsion unit"; functions [generate_thrust]; }
    component verticaltail { label "Vertical tail Assembly"; parent product; quantity 1; role "Stabilization and control"; functions [support_structure, control_flight]; }
    component horizontaltail { label "Horizontal tail Assembly"; parent product; quantity 1; role "Stabilization and control"; functions [support_structure, control_flight]; }
    relationship AttachedTo wing_attached_to_fuselage { from wing; to fuselage; role "Structural attachment"; }
    relationship AttachedTo engine_attached_to_wing { from engine; to wing; role "Propulsion mounting"; }
    relationship AttachedTo vtail_attached_to_fuselage { from verticaltail; to fuselage; role "Rear structural attachment"; }
    relationship AttachedTo htail_attached_to_fuselage { from horizontaltail; to fuselage; role "Rear structural attachment"; }
  }
  geometryObjects {
    conventions { lengthUnit m; angleUnit rad; handedness Right; }
    frame CoordinateFrame modelWorld { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    object Surface surface {
      owner wing; label "Wing Surface"; origin Provided; state Placeholder; frame modelWorld;
    }
    relationships {
    }
  }
  geometryMethods {
  }
  annotation {
    identities {
      object "surface" id "wing_surface";
      parameter "span" id "wing_span";
      parameter "chord_root" id "wing_chord_root";
      parameter "chord_tip" id "wing_chord_tip";
      parameter "dihedral" id "wing_dihedral";
      parameter "sweep" id "wing_sweep";
      parameter "thickness_ratio" id "wing_thickness_ratio";
    }
    diagram {
    }
  }
}
