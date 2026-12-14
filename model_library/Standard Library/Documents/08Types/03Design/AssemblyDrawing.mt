MT AssemblyDrawing extends Documents.Profiles.DrawingProfile {
  descriptor { role Declaration; spsMapping "placeholder"; layer "catalogue"; profile "draw"; family ""; catalogue ""; }
  naturalLanguage {
    summary "The drawing that shows how parts go together.";
    concepts {
      Documents.Type;
      SPS.Core.Profile;
    }
  }

  engineering {
    module Documents.Interfaces.DocumentInterface document;
    expose interface document.contract as documentPort cardinality [1, 1];
  }

}
