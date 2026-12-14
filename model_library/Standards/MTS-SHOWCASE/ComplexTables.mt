MT ComplexTables {
  descriptor { role Document; id "MTS-SHOWCASE"; title "Showcase of difficult tables (invented values)"; revision A; status draft; profile norm; genre specification; origin internal; }
  naturalLanguage { summary "Invented tables that use the layouts real standards use, in the shortest form: a signature after the title (inputs with their members, then what a cell holds), paths with * for every member, grids, marks and meanings written beside the value. The values mean nothing; the layouts are the point."; }
  document {
    section "1 Leakage current" {
      paragraph "Three inputs. A * stands for every member, so one line covers a value that spans both equipment types; rest is what the paper prints everywhere else. The view puts condition and type across, so the headings nest.";
      table T-1 "Maximum touch current" ("Body contact" = External, Internal; Condition = Normal, "Single fault"; Type = Isolated, "Non-isolated") -> "Max current [mA]" {
        view across Condition, Type down "Body contact";
        External.Normal.* = 0.1;
        External."Single fault".* = 0.5;
        Internal.Normal.Isolated = 0.01 mark a "Tested cold";
        Internal."Single fault".Isolated = 0.05;
        rest = "Not allowed" means forbidden;
        check External.Normal."Non-isolated" expect 0.1;
        check Internal.Normal.Isolated expect 0.01;
      }
    }
    section "2 A family of measures" {
      paragraph "Tol1, Tol2 and Tol3 are defined in the cells of their own rows, and the limit of Tol2 mentions Tol1.";
      table T-2 "Tolerance rules" (Measure) -> Rule, Limit, See {
        row Tol1, "0.105 - 0.07 * Load", "<= 0.2", "Figure 3";
        row Tol2, "0.065 + 0.194 / dT", "<= Tol1", "Figure 4";
        row Tol3, "0.5 * Tol2", "<= 0.05", "Figure 5";
      }
    }
    section "3 Numbers as printed" {
      paragraph "Decimal commas, ranges with a dash or the word to, bounds, a footnote mark after a value, and a dash that means no value.";
      table T-3 "Printed forms" (Grade) -> "Yield [MPa]", "Elongation [%]", "Notch energy [J]" {
        row A, "235", "<= 26", "27";
        row B, "275", "20 to 23", 27 mark a "Tested at minus 20 degrees";
        row C, "355 - 380", "18", "-";
        row D, "420,5", "min 17", "40";
        read { absent "-" = none; }
      }
    }
    section "4 Units that change from row to row" {
      paragraph "Each row writes its own unit; the column says none.";
      table T-4 "Test pressures" (Class) -> Pressure {
        row Low, "300 kPa";
        row Medium, "1.6 MPa";
        row High, "25 bar";
      }
    }
    section "5 A block of rows under one label" {
      paragraph "Two inputs and every cell stated: a grid, with the material written once for each block.";
      table T-5 "Torque by material and size" (Material = Steel, Aluminium; Size = M5, M6) -> "Torque [Nm]" {
        grid {
          Steel: "3.4 - 4.8", "5.9 - 8.2";
          Aluminium: "2.0 - 2.8", "3.5 - 4.9";
        }
        check Aluminium.M6 expect "3.5 - 4.9";
      }
    }
    section "6 Rows that hold in some situations" {
      paragraph "One cell, two lines: each holds in its own situation.";
      table T-6 "Seal allowance" (Joint = Flange) -> "Allowance [mm]" {
        Flange = 0.5 applies when "the joint is wet";
        Flange = 0.2 applies when "the joint is dry";
      }
    }
    section "7 A value that depends on a measurement" {
      paragraph "Load and dT are variables, not lists of members: a lookup gives them and gets the number and how it was worked out. Tol3 is computed from the cell of Tol2, so a question about it needs dT as well.";
      table T-7 "Tolerance by load" (Measure = Tol1, Tol2, Tol3; "Load [%]"; "dT [K]") -> "Tol [mm]" {
        Tol1 = 0.105 - 0.07 * Load;
        Tol2 = 0.065 + 0.194 / dT;
        Tol3 = 0.5 * Tol2;
        check Tol2 where dT = 10 expect 0.0844;
        check Tol3 where dT = 20 expect 0.03735;
      }
    }
  }
}
