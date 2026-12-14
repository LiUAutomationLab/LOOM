MT ISO273 {
  descriptor {
    role Document;
    id "ISO 273";
    title "Clearance holes for bolts and screws";
    revision "snapshot";
    status draft;
    date "2026-11-12";
    profile norm;
    documentType "Documents.Types.Standards.DimensionalStandard";
    genre specification;
    origin external;
    rights "Values only, transcribed for MT Studio. The text of the standard is not held here; check each row against your licensed copy and mark it reviewed.";
  }
  naturalLanguage { summary "Clearance holes for bolts and screws: the values MT Studio uses, as a typed table."; }
  document {
    section "1 Values used by MT Studio" {
      paragraph "These values were transcribed into MT Studio by its developers and drive the hole wizard and the fasteners. The text of the standard is not held here. Check each row against your licensed copy of the standard and mark it reviewed.";
      table T-1 "Clearance hole diameters, fine and medium series" {
        columns "Size", "Fine [mm]", "Medium [mm]";
        row "M3", 3.2, 3.4 review extracted;
        row "M4", 4.3, 4.5 review extracted;
        row "M5", 5.3, 5.5 review extracted;
        row "M6", 6.4, 6.6 review extracted;
        row "M8", 8.4, 9 review extracted;
        row "M10", 10.5, 11 review extracted;
        row "M12", 13, 13.5 review extracted;
        row "M16", 17, 17.5 review extracted;
        row "M20", 21, 22 review extracted;
      }
      note "MT Studio's hole wizard calls the fine series 'close' and the medium series 'normal'.";
    }
  }
}
