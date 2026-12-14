MT MTSHoles {
  descriptor {
    role Document;
    id "MTS-HOLES";
    title "Hole wizard sizes of MT Studio";
    revision "snapshot";
    status draft;
    date "2026-11-12";
    profile norm;
    genre description;
    origin internal;
  }
  naturalLanguage { summary "Hole wizard sizes of MT Studio: the values MT Studio uses, as a typed table."; }
  document {
    section "1 Values used by MT Studio" {
      paragraph "These are the values the hole wizard of MT Studio uses.";
      table T-1 "Thread size, pitch, tap drill, counterbore and countersink sizes" {
        columns "Size", "Nominal diameter [mm]", "Pitch [mm]", "Tap drill [mm]", "Counterbore diameter [mm]", "Counterbore depth [mm]", "Countersink diameter [mm]";
        row "M3", 3, 0.5, 2.5, 6.5, 3.4, 6.7;
        row "M4", 4, 0.7, 3.3, 8, 4.4, 9;
        row "M5", 5, 0.8, 4.2, 9.5, 5.4, 11.2;
        row "M6", 6, 1, 5, 11, 6.5, 13.5;
        row "M8", 8, 1.25, 6.8, 15, 8.6, 17.9;
        row "M10", 10, 1.5, 8.5, 18, 10.6, 22.4;
        row "M12", 12, 1.75, 10.2, 20, 12.6, 26.9;
        row "M16", 16, 2, 14, 26, 16.6, 33;
        row "M20", 20, 2.5, 17.5, 33, 20.8, 40;
      }
      note "Pitches are the ISO 261 coarse pitches. The tap drills, counterbore and countersink sizes are the values MT Studio chose for its hole wizard; they are not taken from one standard.";
    }
  }
}
