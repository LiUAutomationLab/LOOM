MT Fuselage {
  descriptor { version "0.4"; usage Instance; designId "aircraft"; componentId "fuselage"; savedRevision 3; }
  naturalLanguage { summary "Primary product"; }
  configuration {
    parameter Length length default 38.0 m;
    parameter Length max_diameter default 4.0 m;
    parameter Length nose_radius default 2.0 m;
  }
  engineering {
    product product { label "Twin-Engine Passenger Aircraft"; }
    function generate_thrust { label "Generate Thrust"; }
    function support_structure { label "Support Structure"; }
    function generate_lift { label "Generate Lift"; }
    function control_flight { label "Control Flight"; }
    function accommodate_passengers { label "Accommodate Passengers"; }
    function support_landing { label "Support Landing"; }
    component fuselage { label "Fuselage"; parent product; quantity 1; role "Primary structure"; functions [support_structure, accommodate_passengers]; geometry geometryObjects; }
    component wing { label "Wing"; parent product; quantity 2; role "Lifting surface"; functions [support_structure, generate_lift]; }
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
    object GeometricAssembly assembly {
      owner fuselage; label "Fuselage Assembly"; origin Provided; state Placeholder; frame modelWorld;
    }
    object Surface skin_surface {
      owner fuselage; label "Fuselage Skin"; origin Provided; state Placeholder; frame modelWorld;
    }
    object Line centerline {
      owner fuselage; label "Fuselage Centerline"; origin Provided; state Placeholder; frame modelWorld;
    }
    object Point nose_point {
      owner fuselage; label "Nose Point"; origin Provided; state Placeholder; frame modelWorld;
    }
    object Point tail_point {
      owner fuselage; label "Tail Point"; origin Provided; state Placeholder; frame modelWorld;
    }
    object Profile nose_profile {
      owner fuselage; label "Nose Profile"; origin Provided; state Placeholder; frame modelWorld;
    }
    object Circle max_diameter_circle {
      owner fuselage; label "Max Diameter Circle"; origin Provided; state Placeholder; frame modelWorld;
    }
    object Point max_diameter_center {
      owner fuselage; label "Max Diameter Center"; origin Provided; state Placeholder; frame modelWorld;
    }
    object Point nose_center {
      owner fuselage; label "Nose Center"; origin Provided; state Placeholder; frame modelWorld;
    }
    relationships {
    }
  }
  geometryMethods {
  }
  annotation {
    identities {
      object "assembly" id "fuselage_assembly";
      object "skin_surface" id "fuselage_skin_surface";
      object "centerline" id "fuselage_centerline";
      object "nose_point" id "fuselage_nose_point";
      object "tail_point" id "fuselage_tail_point";
      object "nose_profile" id "fuselage_nose_profile";
      object "max_diameter_circle" id "fuselage_max_diameter_circle";
      object "max_diameter_center" id "fuselage_max_diameter_center";
      object "nose_center" id "fuselage_nose_center";
      parameter "length" id "fuselage_length";
      parameter "max_diameter" id "fuselage_max_diameter";
      parameter "nose_radius" id "fuselage_nose_radius";
    }
    diagram {
    }
  }
}
