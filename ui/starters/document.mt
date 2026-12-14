MT NewModel {
  // This file's kind (role Document) plus its id, title and revision.
  descriptor {
    role Document;
    id "DOC-1";
    title "A new document";
    revision "A";
    status draft;
    profile norm;
    genre specification;
    origin internal;
  }

  // One plain sentence for the library. Rewrite it for your document.
  naturalLanguage { summary "A new document: one section with a paragraph and a typed table."; }

  // The content, in order: sections of paragraphs and tables.
  document {
    section "1 Scope" {
      paragraph "Say what this document covers and who it is for.";
      table T-1 "Values" {
        columns "Item", "Value [mm]";
        row "Width", 100;
        row "Depth", 60;
      }
    }
  }
}
