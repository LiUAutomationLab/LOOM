MT SectionLoftSurface {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "An open surface lofted through any number of section curves of any shape, in order: splines, polylines, sketch paths, section lines, open or closed (all alike). ruled joins neighbouring sections with straight lines; otherwise the surface runs smoothly through all of them. closed carries the loft on from the last section back to the first, as round a ring. Use it for a skin through wing ribs or hull stations; thicken it with ThickenSurface. LoftSurface and SmoothLoftSurface take circles only. guides (two or more curves, the outer two from the ends of the first section to the ends of the last) hold the sides of the loft; the inner guides and the inner sections are curves it passes through. startSurface with startContinuity G1 (tangent) or G2 (curvature continuous) carries the loft on smoothly from a surface that ends along the first section; endSurface and endContinuity do the same at the last. Guides and end continuity loft open sections of one curve each, smoothly (not ruled, not closed). crown raises the middle of the loft along its normal by that height (negative: the other way)."; useWhen "Use it to create a surface passing through multiple section curves in order, for a single sweep use ExtrudeSurface."; }
  methodSignature {
    value List<Curve> sections source configuration.sections;
    value Boolean ruled source configuration.ruled;
    value Boolean closed source configuration.closed;
    value List<Curve> guides source configuration.guides;
    value Surface startSurface source configuration.startSurface optional;
    value String startContinuity source configuration.startContinuity;
    value Surface endSurface source configuration.endSurface optional;
    value String endContinuity source configuration.endContinuity;
    value Length crown source configuration.crown;
    output Surface surface;
  }
  configuration {
    parameter List<Curve> sections required;
    parameter Boolean ruled default false;
    parameter Boolean closed default false;
    parameter List<Curve> guides default [];
    parameter Surface startSurface optional;
    parameter String startContinuity domain ["G0", "G1", "G2"] default "G0";
    parameter Surface endSurface optional;
    parameter String endContinuity domain ["G0", "G1", "G2"] default "G0";
    parameter Length crown domain [-1 m,1 m] default 0 m;
  }
  algorithm {
    operation sectionLoftSurface;
  }
}
