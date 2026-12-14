MT MeasurementReport {
  descriptor { role Document; id "MTS-REPORT"; title "Touch current measurement report"; revision A; status draft; profile norm; genre report; origin internal; }
  naturalLanguage { summary "Invented measurements of the touch current of three samples, written in English with a Swedish translation."; }
  languages {
    written en;
    sv {
      "1 Purpose" = "1 Syfte";
      "2 Equipment" = "2 Utrustning";
      "3 Results" = "3 Resultat";
      "4 Conclusion" = "4 Slutsats";
      "This report gives the touch current measured on three samples of the charger." = "Rapporten redovisar beröringsströmmen uppmätt på tre prover av laddaren.";
      "Each sample was measured in normal condition and with a single fault." = "Varje prov mättes i normalt tillstånd och med ett enkelfel.";
      "A touch current meter was used with the charger connected to the mains." = "En mätare för beröringsström användes med laddaren ansluten till nätet.";
      "The meter was calibrated before the measurements." = "Mätaren kalibrerades före mätningarna.";
      "Measured touch current" = "Uppmätt beröringsström";
      Sample = Prov;
      Condition = Villkor;
      Normal = Normalt;
      "Single fault" = Enkelfel;
      "Measured [mA]" = "Uppmätt [mA]";
      "Close to the limit" = "Nära gränsvärdet";
      "All samples are below the limit of 0.5 mA." = "Alla prover ligger under gränsvärdet 0,5 mA.";
      "The charger meets the touch current limit in both conditions." = "Laddaren uppfyller gränsvärdet för beröringsström i båda villkoren.";
      "Touch current measurement report" = "Rapport över mätning av beröringsström";
      "Invented measurements of the touch current of three samples, written in English with a Swedish translation." = "Påhittade mätningar av beröringsströmmen hos tre prover, skrivna på engelska med svensk översättning.";
    }
  }
  document {
    section "1 Purpose" {
      paragraph "This report gives the touch current measured on three samples of the charger.";
      paragraph "Each sample was measured in normal condition and with a single fault.";
    }
    section "2 Equipment" {
      paragraph "A touch current meter was used with the charger connected to the mains.";
      note "The meter was calibrated before the measurements.";
    }
    section "3 Results" {
      table T-1 "Measured touch current" {
        axis Sample A, B, C;
        axis Condition Normal, "Single fault";
        values "Measured [mA]";
        view across Condition down Sample;
        A.Normal = 0.08;
        A."Single fault" = 0.31;
        B.Normal = 0.09;
        B."Single fault" = 0.46 mark a "Close to the limit";
        C.Normal = 0.07;
        C."Single fault" = 0.28;
      }
      paragraph "All samples are below the limit of 0.5 mA.";
    }
    section "4 Conclusion" {
      paragraph "The charger meets the touch current limit in both conditions.";
    }
  }
}
