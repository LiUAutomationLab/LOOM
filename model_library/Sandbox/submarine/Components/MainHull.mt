MT MainHull {
  descriptor { version "0.4"; usage Instance; designId "submarine"; componentId "main_hull"; savedRevision 12; }
  naturalLanguage { summary "Underwater vessel for maritime operations"; }
  configuration {
    parameter Length length default 74.0 m;
    parameter Length diameter default 6.7 m;
    parameter Length wall_thickness default 0.05 m;
  }
  engineering {
    product product { label "Kilo-class Submarine"; }
    function provide_buoyancy { label "Provide buoyancy"; }
    function provide_hydrodynamic_lift { label "Provide hydrodynamic lift"; }
    function provide_directional_control { label "Provide directional control"; }
    function provide_propulsion { label "Provide propulsion"; }
    function provide_structural_housing { label "Provide structural housing"; }
    component main_hull { label "Main Outer Hull"; parent product; quantity 1; role "Primary pressure hull and structural body"; functions [provide_buoyancy, provide_structural_housing]; geometry geometryObjects; }
    component sail { label "Sail"; parent main_hull; quantity 1; role "Conning tower and sensor housing"; functions [provide_structural_housing]; }
    component sail_planes { label "Sail Planes"; parent sail; quantity 2; role "Hydroplanes for depth control"; functions [provide_hydrodynamic_lift]; }
    component rudder { label "Rudder"; parent main_hull; quantity 1; role "Rear steering plane"; functions [provide_directional_control]; }
    component stern_planes { label "Stern Planes"; parent main_hull; quantity 2; role "Rear hydroplanes for depth control"; functions [provide_hydrodynamic_lift]; }
    component propeller { label "Propeller"; parent main_hull; quantity 1; role "Propulsion screw"; functions [provide_propulsion]; }
    relationship AttachedTo sail_on_hull { from sail; to main_hull; role "Sail mounted on top of hull"; }
    relationship AttachedTo sail_planes_on_sail { from sail_planes; to sail; role "Planes attached to sail structure"; }
    relationship AttachedTo rudder_at_stern { from rudder; to main_hull; role "Rudder attached to rear of hull"; }
    relationship AttachedTo stern_planes_at_stern { from stern_planes; to main_hull; role "Stern planes attached to rear of hull"; }
    relationship AttachedTo propeller_at_stern { from propeller; to main_hull; role "Propeller attached to rear of hull"; }
  }
  geometryObjects {
    conventions { lengthUnit m; angleUnit rad; handedness Right; }
    frame CoordinateFrame modelWorld { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    object GeometricAssembly assembly {
      owner main_hull; label "Main Hull Assembly"; origin Provided; state Placeholder; frame modelWorld;
    }
    object Surface outer_surface {
      owner main_hull; label "Outer Hull Surface"; origin Provided; state Placeholder; frame modelWorld;
    }
    object Surface inner_surface {
      owner main_hull; label "Inner Pressure Hull Surface"; origin Provided; state Placeholder; frame modelWorld;
    }
    object Line centerline {
      owner main_hull; label "Hull Centerline"; origin Provided; state Placeholder; frame modelWorld;
    }
    object Point nose_point {
      owner main_hull; label "Nose Point"; origin Provided; state Placeholder; frame modelWorld;
    }
    object Point stern_point {
      owner main_hull; label "Stern Point"; origin Provided; state Placeholder; frame modelWorld;
    }
    object CrossSection midship_section {
      owner main_hull; label "Midship Cross Section"; origin Provided; state Placeholder; frame modelWorld;
    }
    object Circle midship_circle {
      owner main_hull; label "Midship Circular Profile"; origin Provided; state Placeholder; frame modelWorld;
    }
    object Point midship_center {
      owner main_hull; label "Midship Circle Center"; origin Provided; state Placeholder; frame modelWorld;
    }
    object Plane midship_plane {
      owner main_hull; label "Midship Transverse Plane"; origin Provided; state Placeholder; frame modelWorld;
    }
    object Point outer_midship_point {
      owner main_hull; label "Outer Hull Midship Point"; origin Provided; state Placeholder; frame modelWorld;
    }
    object Point inner_midship_point {
      owner main_hull; label "Inner Hull Midship Point"; origin Provided; state Placeholder; frame modelWorld;
    }
    relationships {
    }
  }
  geometryMethods {
  }
  annotation {
    identities {
      object "assembly" id "main_hull_assembly";
      object "outer_surface" id "main_hull_outer_surface";
      object "inner_surface" id "main_hull_inner_surface";
      object "centerline" id "main_hull_centerline";
      object "nose_point" id "main_hull_nose_point";
      object "stern_point" id "main_hull_stern_point";
      object "midship_section" id "main_hull_midship_section";
      object "midship_circle" id "main_hull_midship_circle";
      object "midship_center" id "main_hull_midship_center";
      object "midship_plane" id "main_hull_midship_plane";
      object "outer_midship_point" id "main_hull_outer_midship_point";
      object "inner_midship_point" id "main_hull_inner_midship_point";
      parameter "length" id "main_hull_length";
      parameter "diameter" id "main_hull_diameter";
      parameter "wall_thickness" id "main_hull_wall_thickness";
    }
    diagram {
    }
  }
}
