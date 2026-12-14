MT PaperPlaneSpec {
  descriptor {
    role Document;
    id "PP-SPEC-001";
    title "Paper plane product specification";
    revision A;
    status draft;
    date "2026-11-12";
    profile norm;
    genre specification;
    phase "A-requirements";
    origin internal;
    issuer "MT Studio";
  }
  about { object PaperPlane; level type; }
  naturalLanguage { summary "What the A4 paper dart must achieve: its size, its mass and how it is made."; }
  document {
    section "1 Scope" {
      paragraph "This specification covers the A4 paper dart PaperPlane. Its span is {PaperPlane.span} and its length is {PaperPlane.length}.";
    }
    section "2 Size" {
      requirement R-2.1 shall "Span limit" : PaperPlane.span <= 0.3 m;
      requirement R-2.2 shall "Folds from one A4 sheet" : PaperPlane.length <= 297 mm;
      requirement R-2.3 should "Dihedral for roll stability" : PaperPlane.dihedral >= 5 deg;
    }
    section "3 Mass" {
      assumption A-1 "Paper of 80 g/m2; one steel paper clip.";
      requirement R-3.1 shall "Light enough to glide" {
        check mass <= 6 g by geometry.mass;
        rationale "An A4 sheet at 80 g/m2 weighs 5 g; the clip may add at most 1 g.";
        when A-1;
      }
    }
    section "4 Making" {
      requirement R-4.1 should "Folds by hand in under two minutes" { verify demonstration; }
      table T-1 "Main dimensions" {
        columns "Quantity", "Value";
        row "Length", PaperPlane.length;
        row "Span", PaperPlane.span;
        row "Dihedral", PaperPlane.dihedral;
      }
    }
  }
}
